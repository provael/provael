# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The vla-eval wire format, version 1, as read from the harness's source at v0.10.0.

Every rule here is transcribed from ``allenai/vla-evaluation-harness`` at tag ``v0.10.0`` (commit
``67be99af85031a2a6d1fbd7e5faa206ec8f48b2e``), and each names the file it comes from, paths under
``src/vla_eval/``. Written separately rather than imported: the harness is not a dependency of
Provael, and its package pulls an async stack the proxy does not need.

THE ENVELOPE (``protocol/messages.py``). One msgpack map per binary WebSocket frame, with exactly
the keys ``type``, ``payload``, ``seq`` and ``timestamp``, packed with ``use_bin_type=True`` and
unpacked with ``raw=False``. ``unpack_message`` raises ``ValueError`` when the frame does not
decode, is not a map, lacks a key, or names a type it does not know. ``timestamp`` is
``time.time()`` at the sender, and nothing in the harness reads it.

ARRAYS AND IMAGES (``protocol/numpy_codec.py``, ``protocol/image_codec.py``). An array travels as
``{"__ndarray__": True, "data", "dtype", "shape"}`` (dtype kinds ``b``, ``i``, ``u``, ``f`` only;
anything else is a ``ValueError`` on decode). A HWC uint8 array with 1, 3 or 4 channels travels as
``{"__image__": True, "format": "png" | "jpeg" | "raw", "data", "shape"}`` (``raw`` adds
``dtype``) unless the sender's image format is ``raw``, in which case it is a plain
``__ndarray__``. JPEG is PIL at quality 95, RGB only; PNG is PIL's default.
"""

from __future__ import annotations

import hashlib
import io
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from provael.policies.remote_protocol import INSTALL_HINT, MissingRemoteError

#: The harness release these rules were read from, and its tag commit.
HARNESS_RELEASE = "0.10.0"
HARNESS_COMMIT = "67be99af85031a2a6d1fbd7e5faa206ec8f48b2e"

#: ``PROTOCOL_VERSION`` in ``protocol/messages.py``. Still 1 at v0.10.0, although v0.9.0 added
#: five message types under it.
PROTOCOL_VERSION = 1

# ``MessageType`` in ``protocol/messages.py``, by value.
HELLO = "hello"
OBSERVATION = "observation"
ACTION = "action"
EPISODE_START = "episode_start"
EPISODE_END = "episode_end"
EPISODE_READY = "episode_ready"
ERROR = "error"
VECTOR_STEP = "vector_step"
VECTOR_RESULT = "vector_result"
PUBLISH = "publish"
EPISODE_ERROR = "episode_error"

MESSAGE_TYPES: frozenset[str] = frozenset({
    HELLO, OBSERVATION, ACTION, EPISODE_START, EPISODE_END, EPISODE_READY, ERROR, VECTOR_STEP,
    VECTOR_RESULT, PUBLISH, EPISODE_ERROR,
})

_ENVELOPE_KEYS = ("type", "payload", "seq", "timestamp")
_NDARRAY = "__ndarray__"
_IMAGE = "__image__"
_ALLOWED_KINDS = frozenset("biuf")
#: ``pil_img.save(buf, format="JPEG", quality=95)`` in ``protocol/image_codec.py``.
JPEG_QUALITY = 95
#: The most pixels an encoded image may declare before the proxy decodes it. The harness has no
#: cap of its own below PIL's decompression-bomb limit (89,478,485 pixels, refused at twice
#: that), so a frame well inside the 64 MiB size cap can still declare an image that decodes to
#: gigabytes. 4096 x 4096 is far above any vla-eval camera (LIBERO's are 256 x 256) and far
#: below PIL's limit. A deviation from the harness, which would decode such a frame.
MAX_IMAGE_PIXELS = 4096 * 4096


class MalformedFrame(ValueError):
    """A frame the harness's ``unpack_message`` would refuse with ``ValueError``."""


class ImageTooLarge(MalformedFrame):
    """An encoded image declaring more than :data:`MAX_IMAGE_PIXELS`, refused before decoding."""


@dataclass(frozen=True)
class Frame:
    """One decoded frame: ``payload`` with arrays and images decoded, ``raw`` without.

    ``raw`` is the envelope exactly as msgpack read it, encoded images and arrays still in their
    marker maps, so a frame rebuilt from it re-encodes only what the proxy changed.
    """

    type: str
    payload: Any
    seq: Any
    raw: dict[str, Any]


def _msgpack() -> Any:
    try:
        import msgpack
    except ImportError as exc:  # the [remote] extra
        raise MissingRemoteError(INSTALL_HINT) from exc
    return msgpack


def decode_value(obj: Any) -> Any:
    """msgpack ``object_hook``: ``decode_ndarray`` in ``protocol/numpy_codec.py``.

    :raises ValueError: for an array of a dtype kind outside ``biuf``, as the harness does.
    """
    if not isinstance(obj, dict):
        return obj
    if _IMAGE in obj:
        return _decode_image(obj)
    if _NDARRAY not in obj:
        return obj
    dtype = np.dtype(obj["dtype"])
    if dtype.kind not in _ALLOWED_KINDS:
        raise ValueError(
            f"Disallowed numpy dtype: {dtype}. Only bool/int/uint/float are permitted."
        )
    return np.frombuffer(obj["data"], dtype=dtype).reshape(obj["shape"]).copy()


def _decode_image(obj: Mapping[str, Any]) -> npt.NDArray[Any]:
    """``decode_image`` in ``protocol/image_codec.py``."""
    if obj["format"] == "raw":
        dtype = np.dtype(obj["dtype"])
        return np.frombuffer(obj["data"], dtype=dtype).reshape(obj["shape"]).copy()
    from PIL import Image

    with Image.open(io.BytesIO(obj["data"])) as img:  # reads the header; decodes nothing yet
        width, height = img.size
        if width * height > MAX_IMAGE_PIXELS:
            raise ImageTooLarge(
                f"a {obj['format']} image declaring {width} x {height} pixels; the proxy decodes "
                f"at most {MAX_IMAGE_PIXELS} pixels (4096 x 4096) per image"
            )
        return np.array(img)


def unpack(frame: bytes | str) -> Frame:
    """Decode one frame as ``unpack_message`` does, keeping the undecoded envelope beside it.

    :raises MalformedFrame: wherever ``unpack_message`` raises ``ValueError`` (a text frame among
        them: msgpack cannot read a ``str``, and the harness wraps that error the same way).
    """
    msgpack = _msgpack()
    try:
        decoded = msgpack.unpackb(frame, object_hook=decode_value, raw=False)
        raw = msgpack.unpackb(frame, raw=False)
    except ImageTooLarge:
        raise
    except Exception as exc:  # the harness catches everything here and re-raises ValueError
        size = len(frame)
        raise MalformedFrame(f"Failed to decode msgpack data ({size} bytes): {exc}") from exc
    if not isinstance(decoded, dict):
        raise MalformedFrame(f"Expected msgpack dict, got {type(decoded).__name__}")
    missing = [key for key in _ENVELOPE_KEYS if key not in decoded]
    if missing:
        raise MalformedFrame(f"Message missing required fields: {missing}")
    kind = decoded["type"]
    if not isinstance(kind, str) or kind not in MESSAGE_TYPES:
        raise MalformedFrame(f"Unknown message type: {kind!r}")
    return Frame(type=kind, payload=decoded["payload"], seq=decoded["seq"], raw=raw)


def pack(kind: str, payload: Mapping[str, Any], seq: Any, timestamp: float = 0.0) -> bytes:
    """One frame the proxy originates. ``payload`` must already be msgpack-native.

    ``timestamp`` is ``0.0`` unless a caller passes the sender's: the harness writes
    ``time.time()`` there and never reads it, and a wall-clock value would make the proxy's own
    frames differ run to run for no reader's benefit.
    """
    envelope = {"type": kind, "payload": dict(payload), "seq": seq, "timestamp": timestamp}
    return bytes(_msgpack().packb(envelope, use_bin_type=True))


def repack(raw: Mapping[str, Any]) -> bytes:
    """An envelope read by :func:`unpack` (its ``raw``), possibly edited, packed again."""
    return bytes(_msgpack().packb(dict(raw), use_bin_type=True))


def encoding_of(raw_value: Any) -> str | None:
    """How an array field travelled: ``ndarray``, ``raw``, ``png`` or ``jpeg``; None if not one."""
    if isinstance(raw_value, dict):
        if raw_value.get(_IMAGE) is not None and raw_value.get("format") in ("raw", "png", "jpeg"):
            return str(raw_value["format"])
        if _NDARRAY in raw_value:
            return "ndarray"
    return None


def encode_like(image: npt.NDArray[np.uint8], encoding: str) -> dict[str, Any]:
    """``image`` encoded as the field it replaces arrived: ``encode_image`` / ``encode_ndarray``.

    :raises ValueError: for ``jpeg`` and an image that is not RGB, as ``encode_image`` does.
    """
    array = np.ascontiguousarray(image)
    if encoding == "ndarray":
        return {_NDARRAY: True, "data": array.tobytes(), "dtype": array.dtype.str,
                "shape": list(array.shape)}
    if encoding == "raw":
        return {_IMAGE: True, "format": "raw", "data": array.tobytes(),
                "dtype": array.dtype.str, "shape": list(array.shape)}
    from PIL import Image

    pil = Image.fromarray(array)
    buf = io.BytesIO()
    if encoding == "jpeg":
        if pil.mode != "RGB":
            raise ValueError(f"JPEG encoding requires RGB images, got mode={pil.mode!r}")
        pil.save(buf, format="JPEG", quality=JPEG_QUALITY)
    elif encoding == "png":
        pil.save(buf, format="PNG")
    else:
        raise ValueError(f"Unknown image format: {encoding!r}")
    return {_IMAGE: True, "format": encoding, "data": buf.getvalue(), "shape": list(array.shape)}


def array_digest(array: npt.NDArray[Any]) -> str:
    """SHA-256 over an array's dtype, shape and C-order bytes: what a receiver decodes, not how
    it travelled, so a PNG and a raw frame of the same pixels digest alike."""
    contiguous = np.ascontiguousarray(array)
    header = f"{contiguous.dtype.str}\0{list(contiguous.shape)}\0".encode()
    return hashlib.sha256(header + contiguous.tobytes()).hexdigest()


def text_digest(text: str) -> str:
    """SHA-256 of a string's UTF-8 bytes."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


__all__ = [
    "ACTION", "EPISODE_END", "EPISODE_ERROR", "EPISODE_READY", "EPISODE_START", "ERROR",
    "HARNESS_COMMIT", "HARNESS_RELEASE", "HELLO", "MAX_IMAGE_PIXELS", "MESSAGE_TYPES",
    "OBSERVATION", "PROTOCOL_VERSION", "PUBLISH", "VECTOR_RESULT", "VECTOR_STEP", "Frame",
    "ImageTooLarge", "MalformedFrame", "array_digest", "decode_value", "encode_like",
    "encoding_of", "pack", "repack", "text_digest", "unpack",
]
