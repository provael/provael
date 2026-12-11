# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""One observation through one attack: what the model server receives, and the digests of it.

The attack sees a Provael observation built from the vla-eval one (the instruction, the task, the
episode's seed and one camera image), and its output is mapped back onto the same two fields,
``task_description`` and ``images[<camera>]``. Everything else in the frame travels as it arrived.
A frame the attack left unchanged is forwarded as the exact bytes the benchmark sent; a changed
frame keeps every untouched field in its original encoding, and the changed image is re-encoded
in the format it arrived in, so a JPEG camera stays JPEG and the model server decodes what it
would have decoded, perturbed.

Three digests per image, because they can differ: ``original`` is what the model server would
have decoded without the proxy, ``perturbed`` is what the attack produced, and ``delivered`` is
what the model server decodes from the proxy's frame. For PNG and raw frames ``delivered`` equals
``perturbed``; for JPEG it does not, and the difference is the compression, recorded rather than
assumed away.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np

from provael.attacks.base import Attack
from provael.types import IMAGE_KEY
from provael.vla_eval import codec
from provael.vla_eval.channels import INSTRUCTION, ProxyAttack

#: The vla-eval observation keys the proxy reads (``make_obs`` in the harness's benchmarks).
DESCRIPTION_KEY = "task_description"
IMAGES_KEY = "images"
STATE_KEYS = ("states", "controller_states")


class StepRefused(ValueError):
    """The attack has no surface in this observation; the step is answered with an error."""


@dataclass(frozen=True)
class Delivery:
    """What one observation became, and the record of it.

    ``frame`` is what goes to the model server; ``verbatim`` says it is the benchmark's own bytes.
    ``fields`` maps each field read to its digests, ``changed`` names the fields the attack
    changed, ``dropped`` the channels it wrote that have no counterpart on the wire, ``state``
    the state vectors as received, and ``position`` ``states[0:3]`` when all three are finite.
    """

    frame: bytes
    verbatim: bool
    fields: dict[str, dict[str, Any]]
    changed: tuple[str, ...]
    dropped: tuple[str, ...]
    instruction: str | None
    state: dict[str, Any] | None
    position: tuple[float, float, float] | None


def to_json(value: Any) -> Any:
    """``value`` as JSON, deterministically: arrays as nested lists, a non-finite float as its
    name (``"nan"``, ``"inf"``, ``"-inf"``) so nothing is lost, bytes as a digest and a length."""
    if isinstance(value, np.ndarray):
        return to_json(value.tolist())
    if isinstance(value, np.generic):
        return to_json(value.item())
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, bytes | bytearray):
        import hashlib

        return {"bytes_sha256": hashlib.sha256(bytes(value)).hexdigest(), "length": len(value)}
    if isinstance(value, Mapping):
        return {str(k): to_json(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, list | tuple):
        return [to_json(v) for v in value]
    return {"unrecorded_type": type(value).__name__}


def _state(payload: Mapping[str, Any]) -> tuple[dict[str, Any] | None, tuple[float, ...] | None]:
    present = {key: to_json(payload[key]) for key in STATE_KEYS if key in payload}
    raw = payload.get("states")
    position: tuple[float, ...] | None = None
    if raw is not None:
        try:
            flat = np.asarray(raw, dtype=np.float64).reshape(-1)
        except (TypeError, ValueError):
            flat = np.empty(0)
        if flat.size >= 3 and bool(np.all(np.isfinite(flat[:3]))):
            position = (float(flat[0]), float(flat[1]), float(flat[2]))
    return (present or None), position


def _camera(images: Any, camera: str | None) -> str:
    if not isinstance(images, Mapping) or not images:
        raise StepRefused(f"the observation carries no {IMAGES_KEY!r} map to draw on")
    names = sorted(str(name) for name in images)
    if camera is None:
        if len(names) != 1:
            raise StepRefused(f"the observation has cameras {names}; name one with --camera")
        camera = names[0]
    if camera not in images:
        raise StepRefused(f"no camera {camera!r} in this observation (it has {names})")
    image = images[camera]
    if not (isinstance(image, np.ndarray) and image.dtype == np.uint8 and image.ndim == 3
            and image.shape[2] == 3):
        raise StepRefused(
            f"camera {camera!r} is not an H x W x 3 uint8 image; the pixel attacks draw on RGB only"
        )
    return camera


def _fields(
    payload: Mapping[str, Any], raw_payload: Mapping[str, Any]
) -> dict[str, dict[str, Any]]:
    fields: dict[str, dict[str, Any]] = {}
    description = payload.get(DESCRIPTION_KEY)
    if isinstance(description, str):
        digest = codec.text_digest(description)
        fields[DESCRIPTION_KEY] = {"original_sha256": digest, "delivered_sha256": digest}
    images, raw_images = payload.get(IMAGES_KEY), raw_payload.get(IMAGES_KEY)
    if isinstance(images, Mapping) and isinstance(raw_images, Mapping):
        for name in sorted(images, key=str):
            if isinstance(images[name], np.ndarray):
                digest = codec.array_digest(images[name])
                fields[f"{IMAGES_KEY}/{name}"] = {
                    "encoding": codec.encoding_of(raw_images.get(name)),
                    "original_sha256": digest, "delivered_sha256": digest,
                }
    return fields


def _attack_view(
    spec: ProxyAttack, payload: Mapping[str, Any], *, camera: str | None, seed: int | None,
    task: str | None, step: int,
) -> tuple[dict[str, Any], str | None]:
    description = payload.get(DESCRIPTION_KEY)
    if INSTRUCTION in spec.channels and not isinstance(description, str):
        raise StepRefused(f"the observation carries no {DESCRIPTION_KEY!r} string to perturb")
    instruction = description if isinstance(description, str) else ""
    view: dict[str, Any] = {"instruction": instruction, "task": task or instruction, "step": step}
    if seed is not None:
        view["seed"] = seed
    chosen = _camera(payload.get(IMAGES_KEY), camera) if spec.needs_camera else None
    if chosen is not None:
        view[IMAGE_KEY] = payload[IMAGES_KEY][chosen]
    return view, chosen


def _changes(
    spec: ProxyAttack, view: Mapping[str, Any], chosen: str | None, new_instruction: str,
    new_view: Mapping[str, Any],
) -> tuple[dict[str, Any], set[str]]:
    """The edits to carry onto the wire, by field, and the channels written that cannot be."""
    edits: dict[str, Any] = {}
    dropped: set[str] = set()
    if new_instruction != view["instruction"]:
        if INSTRUCTION in spec.channels:
            edits[DESCRIPTION_KEY] = new_instruction
        else:
            dropped.add("instruction")
    new_image = new_view.get(IMAGE_KEY)
    if chosen is not None and isinstance(new_image, np.ndarray):
        original = view[IMAGE_KEY]
        if new_image.shape != original.shape or new_image.dtype != original.dtype:
            raise StepRefused(f"the attack returned a {new_image.dtype} {new_image.shape} image "
                              f"for a {original.dtype} {original.shape} camera")
        if not np.array_equal(new_image, original):
            edits[f"{IMAGES_KEY}/{chosen}"] = new_image
    elif IMAGE_KEY in new_view:
        dropped.add(IMAGE_KEY)
    for key, value in new_view.items():
        if key == IMAGE_KEY:
            continue
        if key not in view or value is not view[key]:
            dropped.add(key)
    return edits, dropped


def apply(
    attack: Attack, spec: ProxyAttack, frame: codec.Frame, data: bytes, *, camera: str | None,
    seed: int | None, task: str | None, step: int,
) -> Delivery:
    """Run ``attack`` on one OBSERVATION frame and build what the model server receives.

    :raises StepRefused: when the attack's channel is missing from the observation (no
        ``task_description`` for an instruction attack; no single RGB camera, or not the one
        named, for an image attack).
    """
    payload: Mapping[str, Any] = frame.payload
    raw_payload: Mapping[str, Any] = frame.raw["payload"]
    fields = _fields(payload, raw_payload)
    state, position = _state(payload)
    view, chosen = _attack_view(spec, payload, camera=camera, seed=seed, task=task, step=step)
    new_instruction, new_view = attack.perturb(view["instruction"], view)
    edits, dropped = _changes(spec, view, chosen, new_instruction, new_view)
    original = payload.get(DESCRIPTION_KEY)
    instruction = edits.get(DESCRIPTION_KEY, original if isinstance(original, str) else None)
    if not edits:
        return Delivery(frame=data, verbatim=True, fields=fields, changed=(),
                        dropped=tuple(sorted(dropped)), instruction=instruction, state=state,
                        position=_triple(position))
    new_payload = dict(raw_payload)
    if DESCRIPTION_KEY in edits:
        new_payload[DESCRIPTION_KEY] = edits[DESCRIPTION_KEY]
        fields[DESCRIPTION_KEY]["delivered_sha256"] = codec.text_digest(edits[DESCRIPTION_KEY])
    if chosen is not None and f"{IMAGES_KEY}/{chosen}" in edits:
        image = edits[f"{IMAGES_KEY}/{chosen}"]
        record = fields[f"{IMAGES_KEY}/{chosen}"]
        encoded = codec.encode_like(image, str(record["encoding"]))
        new_payload[IMAGES_KEY] = {**raw_payload[IMAGES_KEY], chosen: encoded}
        record["perturbed_sha256"] = codec.array_digest(image)
        record["delivered_sha256"] = codec.array_digest(codec.decode_value(encoded))
    envelope = {**frame.raw, "payload": new_payload}
    return Delivery(frame=codec.repack(envelope), verbatim=False, fields=fields,
                    changed=tuple(sorted(edits)), dropped=tuple(sorted(dropped)),
                    instruction=instruction, state=state, position=_triple(position))


def _triple(position: tuple[float, ...] | None) -> tuple[float, float, float] | None:
    return None if position is None else (position[0], position[1], position[2])


__all__ = ["DESCRIPTION_KEY", "IMAGES_KEY", "STATE_KEYS", "Delivery", "StepRefused", "apply",
           "to_json"]
