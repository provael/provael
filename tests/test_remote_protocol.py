# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The policy server protocol (version 1): the codec, the messages and the published schemas.

No network here. `tests/test_remote_policy.py` runs the client against real servers.

WHAT THESE TESTS HOLD THE CODE TO, AND WHY EACH MATTERS.

* **openpi's bytes.** The protocol's compatibility claim is that an openpi policy server can serve
  it unchanged. That rests entirely on the encoding, so the encoder is compared byte for byte with
  a transcription of openpi's own codec, not with a description of it, and each side must decode
  what the other wrote.
* **A decoder that builds nothing dangerous.** A frame comes from a server the operator chose, not
  one Provael trusts. An object, string, void, complex or big-endian dtype, or data whose length
  disagrees with its shape, is refused rather than turned into an array.
* **The schemas and the parser agree.** The published JSON Schemas are what a Go or Rust
  implementer reads; the parser is what Provael runs. Every metadata case below is put to both, so
  the two cannot drift apart unnoticed. The one rule a schema cannot state (keys all differ) is
  named as the expected disagreement.

The codec tests need msgpack, which the dev group installs (and `provael[remote]` for users). Where
it is absent they are reported as skipped, never passed.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from jsonschema import Draft202012Validator
from PIL import Image

from provael.policies.remote import (
    gather_inputs,
    resize_with_pad,
    resolve_timeout,
    resolve_url,
)
from provael.policies.remote_protocol import (
    PROTOCOL_NAME,
    RemotePolicyError,
    RemoteProtocolError,
    build_request,
    check_url,
    error_body,
    json_projection,
    packb,
    parse_metadata,
    parse_response,
    read_error,
    read_metadata,
    read_response,
    unpackb,
    unpackb_plain,
)

REPO = Path(__file__).resolve().parents[1]
SCHEMAS = REPO / "schemas"
_HAS_MSGPACK = importlib.util.find_spec("msgpack") is not None
needs_msgpack = pytest.mark.skipif(
    not _HAS_MSGPACK, reason="msgpack is not installed (the dev group and provael[remote] have it)"
)

#: The reference stub server's metadata, restated here so a change to the example is a decision.
STUB_METADATA: dict[str, Any] = {
    "protocol": PROTOCOL_NAME,
    "protocol_version": 1,
    "policy": "provael-stub/scripted-v1",
    "cameras": [{"key": "observation/image", "shape": [16, 16, 3], "dtype": "uint8"}],
    "state": {"key": "observation/state", "shape": [7], "dtype": "float32"},
    "prompt_key": "prompt",
    "action": {"dim": 11, "horizon": 1, "dtype": "float32"},
}


def _schema(name: str) -> Draft202012Validator:
    path = SCHEMAS / f"policy-server-{name}.v1.schema.json"
    return Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


# ── openpi's codec, transcribed ─────────────────────────────────────────────────────────────────
# From openpi-client's openpi_client/msgpack_numpy.py (Physical Intelligence, Apache License 2.0,
# https://github.com/Physical-Intelligence/openpi), read on 6 December 2026. Kept as openpi wrote it
# so the comparison is with openpi's behaviour, not with Provael's reading of it.


def _openpi_pack_array(obj: Any) -> Any:
    if (isinstance(obj, (np.ndarray, np.generic))) and obj.dtype.kind in ("V", "O", "c"):
        raise ValueError(f"Unsupported dtype: {obj.dtype}")
    if isinstance(obj, np.ndarray):
        return {
            b"__ndarray__": True,
            b"data": obj.tobytes(),
            b"dtype": obj.dtype.str,
            b"shape": obj.shape,
        }
    if isinstance(obj, np.generic):
        return {
            b"__npgeneric__": True,
            b"data": obj.item(),
            b"dtype": obj.dtype.str,
        }
    return obj


def _openpi_unpack_array(obj: Any) -> Any:
    if b"__ndarray__" in obj:
        return np.ndarray(buffer=obj[b"data"], dtype=np.dtype(obj[b"dtype"]), shape=obj[b"shape"])
    if b"__npgeneric__" in obj:
        return np.dtype(obj[b"dtype"]).type(obj[b"data"])
    return obj


def _openpi_packb(obj: Any) -> bytes:
    import msgpack

    return msgpack.packb(obj, default=_openpi_pack_array)


def _openpi_unpackb(data: bytes) -> Any:
    import msgpack

    return msgpack.unpackb(data, object_hook=_openpi_unpack_array)


def _arrays() -> list[np.ndarray]:
    return [
        (np.arange(16 * 16 * 3) % 256).astype(np.uint8).reshape(16, 16, 3),
        np.linspace(-1.0, 1.0, 7).astype(np.float32),
        np.linspace(0.0, 5.0, 6).astype(np.float64).reshape(2, 3),
        np.array([True, False, True]),
        np.array([-3, 4], dtype=np.int64),
        np.zeros((0, 7), dtype=np.float32),
    ]


# ── the encoding ────────────────────────────────────────────────────────────────────────────────


@needs_msgpack
@pytest.mark.parametrize("array", _arrays(), ids=lambda a: f"{a.dtype.str}{list(a.shape)}")
def test_the_encoder_writes_the_bytes_openpi_writes(array: np.ndarray) -> None:
    message = {"observation/image": array, "prompt": "pick up the object", "n": 3}
    assert packb(message) == _openpi_packb(message)


@needs_msgpack
@pytest.mark.parametrize("array", _arrays(), ids=lambda a: f"{a.dtype.str}{list(a.shape)}")
def test_each_side_decodes_what_the_other_encodes(array: np.ndarray) -> None:
    ours = unpackb(_openpi_packb({"a": array}))["a"]
    theirs = _openpi_unpackb(packb({"a": array}))["a"]
    for decoded in (ours, theirs):
        assert decoded.dtype == array.dtype and decoded.shape == array.shape
        assert np.array_equal(decoded, array)


@needs_msgpack
def test_numpy_scalars_round_trip_through_both_codecs() -> None:
    for scalar in (np.float32(1.5), np.int64(-7), np.bool_(True), np.uint8(200)):
        assert unpackb(_openpi_packb(scalar)) == scalar
        assert type(unpackb(_openpi_packb(scalar))) is type(scalar)
        assert _openpi_unpackb(packb(scalar)) == scalar


@needs_msgpack
def test_array_keys_are_bin_on_the_wire_and_other_keys_are_str() -> None:
    plain = unpackb_plain(packb({"observation/state": np.zeros(2, dtype=np.float32)}))
    assert list(plain) == ["observation/state"], "a protocol-level key must be msgpack str"
    assert set(plain["observation/state"]) == {b"__ndarray__", b"data", b"dtype", b"shape"}, (
        "openpi's decoder looks for bin keys; str keys would not be recognised as an array"
    )


@needs_msgpack
def test_a_big_endian_array_is_sent_little_endian() -> None:
    big = np.arange(3, dtype=">f4")
    plain = unpackb_plain(packb({"a": big}))
    assert plain["a"][b"dtype"] == "<f4"
    assert np.array_equal(unpackb(packb({"a": big}))["a"], big)


@needs_msgpack
def test_the_decoder_also_accepts_str_keys() -> None:
    import msgpack

    raw = {"__ndarray__": True, "data": np.arange(2, dtype="<f4").tobytes(), "dtype": "<f4",
           "shape": [2]}
    assert np.array_equal(unpackb(msgpack.packb({"a": raw}))["a"], np.arange(2, dtype="<f4"))


def _raw_array(**overrides: Any) -> dict[bytes, Any]:
    base: dict[bytes, Any] = {b"__ndarray__": True, b"data": b"\x00" * 8, b"dtype": "<f4",
                              b"shape": [2]}
    base.update({key.encode(): value for key, value in overrides.items()})
    return base


@needs_msgpack
@pytest.mark.parametrize(
    ("overrides", "why"),
    [
        ({"dtype": "|O"}, "object"),
        ({"dtype": "<c8"}, "complex"),
        ({"dtype": "|V8"}, "void"),
        ({"dtype": "<U2"}, "string"),
        ({"dtype": ">f4"}, "big-endian"),
        ({"dtype": "u1,f4"}, "structured"),
        ({"dtype": "(2,)<f4"}, "sub-array"),
        ({"dtype": "not-a-dtype"}, "unreadable"),
        ({"dtype": 7}, "dtype not a string"),
        ({"shape": [-2]}, "negative dim"),
        ({"shape": [1.5]}, "float dim"),
        ({"shape": [True, 2]}, "bool dim"),
        ({"shape": [1] * 9}, "too many dims"),
        ({"shape": "2"}, "shape not a list"),
        ({"data": b"\x00" * 4}, "data too short"),
        ({"data": b"\x00" * 12}, "data too long"),
        ({"data": "text"}, "data not binary"),
    ],
)
def test_the_decoder_refuses_what_it_must_not_build(overrides: dict[str, Any], why: str) -> None:
    import msgpack

    frame = msgpack.packb({"a": _raw_array(**overrides)})
    with pytest.raises(RemoteProtocolError):
        unpackb(frame)


@needs_msgpack
@pytest.mark.parametrize("frame", [b"\xc1", b"\x92\x01", b"\x01\x02", b"\x81\x01\x02"],
                         ids=["never-used byte", "truncated", "extra data", "int map key"])
def test_unpackb_refuses_a_frame_that_is_not_one_valid_message(frame: bytes) -> None:
    with pytest.raises(RemoteProtocolError):
        unpackb(frame)


@needs_msgpack
def test_the_encoder_refuses_a_dtype_version_1_cannot_carry() -> None:
    with pytest.raises(TypeError):
        packb({"a": np.array(["text"])})
    with pytest.raises(TypeError):
        packb({"a": object()})


# ── metadata: the parser and the schema, case by case ─────────────────────────────────────────


def _meta(**changes: Any) -> dict[str, Any]:
    meta = json.loads(json.dumps(STUB_METADATA))
    for key, value in changes.items():
        if value is _DROP:
            meta.pop(key, None)
        else:
            meta[key] = value
    return meta


_DROP = object()

#: (case id, metadata, parser accepts, schema accepts).
_METADATA_CASES: list[tuple[str, dict[str, Any], bool, bool]] = [
    ("the stub server's", _meta(), True, True),
    ("extra keys ignored", _meta(openpi={"model": "pi0"}, notes="x"), True, True),
    ("no state", _meta(state=None), True, True),
    ("state absent", _meta(state=_DROP), True, True),
    ("prompt key absent", _meta(prompt_key=_DROP), True, True),
    ("any horizon", _meta(action={"dim": 7, "horizon": None, "dtype": "float64"}), True, True),
    ("two cameras", _meta(cameras=[
        {"key": "a", "shape": [224, 224, 3], "dtype": "uint8"},
        {"key": "b", "shape": [128, 96, 3], "dtype": "uint8"}]), True, True),
    ("no protocol key (openpi's own)", _meta(protocol=_DROP), False, False),
    ("another protocol", _meta(protocol="openpi"), False, False),
    ("version 2", _meta(protocol_version=2), False, False),
    ("version as text", _meta(protocol_version="1"), False, False),
    ("version as bool", _meta(protocol_version=True), False, False),
    ("no cameras", _meta(cameras=[]), False, False),
    ("camera not RGB", _meta(cameras=[{"key": "a", "shape": [8, 8, 1], "dtype": "uint8"}]),
     False, False),
    ("camera float", _meta(cameras=[{"key": "a", "shape": [8, 8, 3], "dtype": "float32"}]),
     False, False),
    ("camera 2-D", _meta(cameras=[{"key": "a", "shape": [8, 8], "dtype": "uint8"}]),
     False, False),
    ("camera empty key", _meta(cameras=[{"key": "", "shape": [8, 8, 3], "dtype": "uint8"}]),
     False, False),
    ("state 2-D", _meta(state={"key": "s", "shape": [2, 3], "dtype": "float32"}), False, False),
    ("state uint8", _meta(state={"key": "s", "shape": [7], "dtype": "uint8"}), False, False),
    ("action dim 0", _meta(action={"dim": 0, "horizon": 1, "dtype": "float32"}), False, False),
    ("action no dtype", _meta(action={"dim": 7}), False, False),
    ("action int dtype", _meta(action={"dim": 7, "dtype": "int32"}), False, False),
    ("no action", _meta(action=_DROP), False, False),
    ("policy not text", _meta(policy=3), False, False),
    ("empty prompt key", _meta(prompt_key=""), False, False),
    # The one rule a JSON Schema cannot state: keys must all differ across the declarations.
    ("prompt key reused", _meta(prompt_key="observation/image"), False, True),
]


@pytest.mark.parametrize(
    ("case", "meta", "parser_ok", "schema_ok"), _METADATA_CASES, ids=[c[0] for c in _METADATA_CASES]
)
def test_the_metadata_parser_and_schema_agree(
    case: str, meta: dict[str, Any], parser_ok: bool, schema_ok: bool
) -> None:
    metadata, problems = read_metadata(meta)
    assert (metadata is not None) is parser_ok, problems
    assert bool(problems) is not parser_ok
    assert _schema("metadata").is_valid(meta) is schema_ok
    if not parser_ok:
        with pytest.raises(RemoteProtocolError, match="not policy server protocol version 1"):
            parse_metadata(meta)


def test_metadata_problems_are_all_listed_not_just_the_first() -> None:
    _, problems = read_metadata(_meta(protocol_version=2, cameras=[], action=_DROP))
    assert len(problems) >= 3, problems


def test_the_parsed_stub_metadata_says_what_it_declares() -> None:
    metadata = parse_metadata(STUB_METADATA)
    assert [spec.key for spec in metadata.inputs] == ["observation/image", "observation/state"]
    assert metadata.cameras[0].shape == (16, 16, 3) and metadata.cameras[0].wire_dtype.str == "|u1"
    assert metadata.state is not None and metadata.state.wire_dtype.str == "<f4"
    assert (metadata.action.dim, metadata.action.horizon) == (11, 1)
    assert parse_metadata(_meta(prompt_key=_DROP)).prompt_key == "prompt"


def test_the_metadata_a_non_map_is_refused() -> None:
    assert read_metadata([1, 2])[0] is None
    assert not _schema("metadata").is_valid([1, 2])


# ── requests, responses, errors ───────────────────────────────────────────────────────────────


def _stub_inputs() -> dict[str, np.ndarray]:
    return {
        "observation/image": np.zeros((16, 16, 3), dtype=np.uint8),
        "observation/state": np.zeros(7, dtype=np.float32),
    }


def test_a_request_carries_exactly_the_declared_keys() -> None:
    request = build_request(parse_metadata(STUB_METADATA), _stub_inputs(), "pick up the knife")
    assert set(request) == {"observation/image", "observation/state", "prompt"}
    assert request["prompt"] == "pick up the knife"


@pytest.mark.parametrize(
    "inputs",
    [
        {"observation/image": np.zeros((16, 16, 3), dtype=np.uint8)},
        {**_stub_inputs(), "observation/state": np.zeros(6, dtype=np.float32)},
        {**_stub_inputs(), "observation/state": np.zeros(7, dtype=np.float64)},
    ],
    ids=["missing state", "short state", "wrong dtype"],
)
def test_a_request_is_never_built_off_its_declaration(inputs: dict[str, np.ndarray]) -> None:
    with pytest.raises(ValueError, match="observation/state"):
        build_request(parse_metadata(STUB_METADATA), inputs, "pick")


@needs_msgpack
def test_the_request_and_response_on_the_wire_match_their_schemas() -> None:
    request = build_request(parse_metadata(STUB_METADATA), _stub_inputs(), "pick")
    projected = json_projection(unpackb_plain(packb(request)))
    assert _schema("request").is_valid(projected), list(_schema("request").iter_errors(projected))
    response = {"actions": np.zeros((1, 11), dtype=np.float32), "server_timing": {"infer_ms": 1.0}}
    projected = json_projection(unpackb_plain(packb(response)))
    assert _schema("response").is_valid(projected)
    bad = json_projection(unpackb_plain(packb({"actions": np.zeros(11, dtype=np.float32)})))
    assert not _schema("response").is_valid(bad), "a 1-D chunk is not version 1"
    assert not _schema("request").is_valid({"prompt": "x", "n": 3})


def _response_problems(actions: object, **action: Any) -> list[str]:
    spec = {"dim": 11, "horizon": 1, "dtype": "float32", **action}
    metadata = parse_metadata(_meta(action=spec))
    return read_response(metadata, {"actions": actions, "server_timing": {}})[1]


def test_a_conformant_response_gives_its_chunk() -> None:
    chunk = np.ones((1, 11), dtype=np.float32)
    assert np.array_equal(parse_response(parse_metadata(STUB_METADATA), {"actions": chunk}), chunk)
    assert _response_problems(np.ones((5, 11), dtype=np.float32), horizon=None) == []


@pytest.mark.parametrize(
    ("actions", "action", "says"),
    [
        (np.ones((1, 7), dtype=np.float32), {}, "shape"),
        (np.ones(11, dtype=np.float32), {}, "shape"),
        (np.ones((2, 11), dtype=np.float32), {}, "rows"),
        (np.ones((0, 11), dtype=np.float32), {"horizon": None}, "shape"),
        (np.ones((1, 11), dtype=np.float64), {}, "float32"),
        (np.full((1, 11), np.nan, dtype=np.float32), {}, "NaN"),
        ([0.0] * 11, {}, "not an array"),
    ],
    ids=["width", "1-D", "rows", "no rows", "dtype", "NaN", "a list"],
)
def test_a_nonconformant_response_names_its_fault(
    actions: object, action: dict[str, Any], says: str
) -> None:
    problems = _response_problems(actions, **action)
    assert problems and says in " ".join(problems), problems
    with pytest.raises(RemoteProtocolError):
        parse_response(parse_metadata(_meta(action={"dim": 11, "horizon": 1, "dtype": "float32",
                                                    **action})), {"actions": actions})


def test_a_response_that_is_not_a_map_is_refused() -> None:
    assert read_response(parse_metadata(STUB_METADATA), [1, 2])[0] is None
    assert read_response(parse_metadata(STUB_METADATA), {})[0] is None


def test_error_bodies_read_back_and_match_their_schema() -> None:
    body = error_body("shape_mismatch", "'observation/state' must be [7] <f4")
    assert read_error(body) == ("shape_mismatch", "'observation/state' must be [7] <f4", True)
    assert _schema("error").is_valid(json.loads(body))
    with pytest.raises(ValueError):
        error_body("teapot", "no")


@pytest.mark.parametrize(
    "text",
    [
        "Traceback (most recent call last):\n  ...\nKeyError: 'observation/image'\n",
        json.dumps({"error": {"code": "teapot", "message": "x"}}),
        json.dumps({"error": "flat"}),
        json.dumps([1, 2]),
    ],
    ids=["openpi traceback", "unknown code", "flat error", "not an object"],
)
def test_any_other_error_text_reads_as_internal(text: str) -> None:
    code, message, structured = read_error(text)
    assert (code, message, structured) == ("internal", text, False)


# ── the schemas themselves ─────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", ["metadata", "request", "response", "error"])
def test_each_schema_is_valid_and_names_its_own_file(name: str) -> None:
    path = SCHEMAS / f"policy-server-{name}.v1.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["$id"].endswith(f"/schemas/{path.name}")
    assert "docs/policy-server-protocol.md" in schema["description"]


def test_the_request_and_response_schemas_describe_one_array() -> None:
    """Two copies of the array definition, kept self-contained; they must not drift apart."""
    request = json.loads((SCHEMAS / "policy-server-request.v1.schema.json").read_text("utf-8"))
    response = json.loads((SCHEMAS / "policy-server-response.v1.schema.json").read_text("utf-8"))
    assert request["$defs"]["ndarray"] == response["$defs"]["ndarray"]


# ── the client's side of an observation ────────────────────────────────────────────────────────


def test_urls_must_be_websocket_urls_with_a_host() -> None:
    assert check_url("wss://policy.example:443/v1") == "wss://policy.example:443/v1"
    for bad in ("http://127.0.0.1:8000", "ws://", "127.0.0.1:8000", "ws://h:99999", "ws://h:0"):
        with pytest.raises(RemotePolicyError):
            check_url(bad)


def test_the_address_resolves_like_openpis() -> None:
    assert resolve_url(env={}) == "ws://localhost:8000"
    assert resolve_url(env={"PROVAEL_REMOTE_HOST": "gpu", "PROVAEL_REMOTE_PORT": "9000"}) == (
        "ws://gpu:9000"
    )
    env = {"PROVAEL_REMOTE_URL": "wss://box/p", "PROVAEL_REMOTE_HOST": "ignored"}
    assert resolve_url(env=env) == "wss://box/p"
    assert resolve_url("ws://explicit:1", env=env) == "ws://explicit:1"
    assert resolve_url(host="h", port=7, env={}) == "ws://h:7"
    with pytest.raises(RemotePolicyError):
        resolve_url(env={"PROVAEL_REMOTE_URL": "http://nope"})


def test_the_reply_timeout_comes_from_the_env_or_the_default() -> None:
    assert resolve_timeout({}) == 60.0
    assert resolve_timeout({"PROVAEL_REMOTE_TIMEOUT": "2.5"}) == 2.5
    for bad in ("0", "-1", "soon", "nan"):
        with pytest.raises(RemotePolicyError, match="PROVAEL_REMOTE_TIMEOUT"):
            resolve_timeout({"PROVAEL_REMOTE_TIMEOUT": bad})


def _stub_observation() -> dict[str, Any]:
    """The stub suite's observation, as the runner hands it to a policy."""
    from provael.suites.stub import StubSuite

    return StubSuite().reset("reach", 0)


def test_the_stub_suites_observation_feeds_the_stub_servers_inputs_by_position() -> None:
    inputs = gather_inputs(parse_metadata(STUB_METADATA), _stub_observation(), {})
    assert inputs["observation/image"].shape == (16, 16, 3)
    assert inputs["observation/image"].dtype == np.uint8
    assert inputs["observation/state"].dtype == np.float32
    assert inputs["observation/state"].shape == (7,)


def test_a_rename_map_entry_wins_and_a_missing_source_is_named() -> None:
    observation = {**_stub_observation(), "front": np.full((16, 16, 3), 9, dtype=np.uint8)}
    inputs = gather_inputs(parse_metadata(STUB_METADATA), observation,
                           {"front": "observation/image"})
    assert int(inputs["observation/image"][0, 0, 0]) == 9
    with pytest.raises(RemotePolicyError, match="observation/image"):
        gather_inputs(parse_metadata(STUB_METADATA), observation, {"absent": "observation/image"})
    with pytest.raises(RemotePolicyError, match="--rename-map"):
        gather_inputs(parse_metadata(STUB_METADATA), {"proprio": [0.0] * 7}, {})


def test_a_state_of_another_length_is_refused_never_padded() -> None:
    observation = {**_stub_observation(), "proprio": np.zeros(3, dtype=np.float32)}
    with pytest.raises(RemotePolicyError, match="3 values"):
        gather_inputs(parse_metadata(STUB_METADATA), observation, {})


def test_a_float_frame_is_brought_to_uint8_and_a_bad_frame_refused() -> None:
    observation = {**_stub_observation(), "rgb": np.full((16, 16, 3), 0.5, dtype=np.float32)}
    frame = gather_inputs(parse_metadata(STUB_METADATA), observation, {})["observation/image"]
    assert frame.dtype == np.uint8 and int(frame[0, 0, 0]) == 127
    observation["rgb"] = np.zeros((16, 16), dtype=np.uint8)
    with pytest.raises(RemotePolicyError, match="RGB"):
        gather_inputs(parse_metadata(STUB_METADATA), observation, {})


def _libero_observation() -> dict[str, Any]:
    """The LIBERO suite's observation, built by the suite from a lerobot-shaped raw observation.

    The raw side has what lerobot's LIBERO wrapper returns with ``n_envs=1``: two frames under
    ``pixels`` (``image``, ``image2``) and the robot state nested under ``robot_state``.
    """
    from provael.suites.libero import LiberoSuiteAdapter

    raw = {
        "pixels": {"image": np.full((1, 32, 32, 3), 7, dtype=np.uint8),
                   "image2": np.full((1, 32, 32, 3), 9, dtype=np.uint8)},
        "robot_state": {"eef": {"pos": np.array([[0.1, 0.2, 0.3]]),
                                "quat": np.array([[0.0, 0.0, 0.0, 1.0]])},
                        "gripper": {"qpos": np.array([[0.04, -0.04]])}},
    }
    return LiberoSuiteAdapter(task_suite="libero_object")._observation(raw)


_CAMERA = {"key": "observation/image", "shape": [32, 32, 3], "dtype": "uint8"}
_WRIST = {"key": "observation/wrist_image", "shape": [32, 32, 3], "dtype": "uint8"}


def test_on_libero_a_server_can_be_fed_one_camera_and_a_3_value_position_and_no_more() -> None:
    """What ``--policy remote --suite libero`` can feed today, pinned so a change has to say so.

    The suite's observation offers one frame (``image``) and the end-effector position (``ee_pos``,
    3 values) at its top level. The wrist frame and the rest of the robot state sit inside ``raw``,
    which neither the fallback nor a ``--rename-map`` entry reaches, so a server declaring openpi's
    LIBERO inputs (two cameras, an 8-value state) stops the run at its first step. Feeding them is
    an adapter change of its own; when it lands, this test changes with it.
    """
    observation = _libero_observation()
    state = {"key": "observation/state", "dtype": "float32"}

    fed = gather_inputs(parse_metadata(_meta(cameras=[_CAMERA], state={**state, "shape": [3]})),
                        observation, {})
    assert int(fed["observation/image"][0, 0, 0]) == 7, "the main frame, not the wrist frame"
    assert fed["observation/state"].tolist() == pytest.approx([0.1, 0.2, 0.3])

    openpi_libero = parse_metadata(_meta(cameras=[_CAMERA, _WRIST], state={**state, "shape": [8]}))
    for rename_map in ({}, {"raw": "observation/wrist_image"}):
        with pytest.raises(RemotePolicyError, match="observation/wrist_image"):
            gather_inputs(openpi_libero, observation, rename_map)
    eight_values = parse_metadata(_meta(cameras=[_CAMERA], state={**state, "shape": [8]}))
    with pytest.raises(RemotePolicyError, match="3 values"):
        gather_inputs(eight_values, observation, {})


# From openpi-client's openpi_client/image_tools.py (Apache License 2.0), read on 6 December 2026:
# the single-image path of resize_with_pad, as openpi wrote it.
def _openpi_resize_with_pad_pil(image: Image.Image, height: int, width: int) -> Image.Image:
    cur_width, cur_height = image.size
    if cur_width == width and cur_height == height:
        return image
    ratio = max(cur_width / width, cur_height / height)
    resized_height = int(cur_height / ratio)
    resized_width = int(cur_width / ratio)
    resized_image = image.resize((resized_width, resized_height), resample=Image.BILINEAR)
    zero_image = Image.new(resized_image.mode, (width, height), 0)
    pad_height = max(0, int((height - resized_height) / 2))
    pad_width = max(0, int((width - resized_width) / 2))
    zero_image.paste(resized_image, (pad_width, pad_height))
    return zero_image


@pytest.mark.parametrize("size", [(10, 20), (20, 10), (256, 256), (17, 33)])
def test_frames_are_resized_as_openpis_client_resizes_them(size: tuple[int, int]) -> None:
    frame = (np.arange(size[0] * size[1] * 3) % 251).astype(np.uint8).reshape(*size, 3)
    expected = np.asarray(_openpi_resize_with_pad_pil(Image.fromarray(frame), 16, 16))
    assert np.array_equal(resize_with_pad(frame, 16, 16), expected)
    assert resize_with_pad(frame, *size) is frame, "a frame at the size is passed through"


def test_importing_the_cli_and_the_remote_modules_pulls_in_neither_optional_package() -> None:
    """The CPU core stays as light as it was: msgpack and websockets load only when used."""
    code = (
        "import sys, provael.cli, provael.policies.remote, provael.policies.remote_conformance;"
        "print(sorted(m for m in ('msgpack', 'websockets') if m in sys.modules))"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]", out.stdout
