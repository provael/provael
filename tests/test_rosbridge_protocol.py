# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The rosbridge v2 operations: their shapes, the frame codec, and fragment reassembly.

The expected shapes are written from the v2.1.0 specification (rosbridge_suite 4.3.0's
``ROSBRIDGE_PROTOCOL.md``), not copied from :mod:`provael.rosbridge.protocol`, so a drift in
either is a failure here.
"""

from __future__ import annotations

import json

import pytest

from provael.rosbridge.errors import RosbridgeProtocolError
from provael.rosbridge.protocol import (
    MAX_OPEN_FRAGMENTED,
    PROTOCOL_VERSION,
    ROSBRIDGE_RELEASE,
    Fragment,
    Reassembler,
    ServiceResponse,
    TopicMessage,
    advertise_op,
    call_service_op,
    decode_frame,
    encode_frame,
    parse_incoming,
    publish_op,
    subscribe_op,
    unadvertise_op,
    unsubscribe_op,
)


def test_the_version_read_is_named() -> None:
    assert (PROTOCOL_VERSION, ROSBRIDGE_RELEASE) == ("2.1.0", "4.3.0")


def test_each_operation_has_the_specifications_fields() -> None:
    assert subscribe_op("/js", "sensor_msgs/msg/JointState", op_id="provael:1", throttle_ms=5) == {
        "op": "subscribe", "id": "provael:1", "topic": "/js", "type": "sensor_msgs/msg/JointState",
        "throttle_rate": 5, "queue_length": 1, "compression": "none",
    }
    assert unsubscribe_op("/js", op_id="provael:1") == {
        "op": "unsubscribe", "id": "provael:1", "topic": "/js"}
    assert advertise_op("/cmd", "std_msgs/msg/Float64MultiArray", op_id="provael:2") == {
        "op": "advertise", "id": "provael:2", "topic": "/cmd",
        "type": "std_msgs/msg/Float64MultiArray"}
    assert unadvertise_op("/cmd", op_id="provael:2") == {
        "op": "unadvertise", "id": "provael:2", "topic": "/cmd"}
    assert publish_op("/cmd", {"data": [1.0]}) == {
        "op": "publish", "topic": "/cmd", "msg": {"data": [1.0]}}
    assert call_service_op("/reset", {"seed": 3}, op_id="provael:3", timeout_s=30) == {
        "op": "call_service", "id": "provael:3", "service": "/reset", "args": {"seed": 3},
        "timeout": 30.0}


def test_a_frame_is_compact_sorted_json_and_the_same_operation_is_the_same_text() -> None:
    frame = encode_frame({"topic": "/a", "op": "publish", "msg": {"b": 1, "a": 2}})
    assert frame == '{"msg":{"a":2,"b":1},"op":"publish","topic":"/a"}'
    assert frame == encode_frame(json.loads(frame))


@pytest.mark.parametrize("value", [float("nan"), float("inf"), object()])
def test_a_value_json_cannot_carry_is_refused(value: object) -> None:
    with pytest.raises(RosbridgeProtocolError, match="cannot encode"):
        encode_frame({"op": "publish", "msg": {"data": [value]}})


@pytest.mark.parametrize(
    ("raw", "match"),
    [
        (b"\x00\x01", "binary frame"),
        ("{not json", "not JSON"),
        ("[1, 2]", "JSON object"),
        ('{"topic": "/a"}', "no string field 'op'"),
        ('{"op": 3}', "no string field 'op'"),
    ],
)
def test_a_frame_that_is_not_an_operation_is_refused(raw: str | bytes, match: str) -> None:
    with pytest.raises(RosbridgeProtocolError, match=match):
        decode_frame(raw)


def test_a_publish_a_service_response_and_a_fragment_are_read() -> None:
    assert parse_incoming({"op": "publish", "topic": "/a", "msg": {"data": True}}) == (
        TopicMessage(topic="/a", msg={"data": True}))
    ok = {"op": "service_response", "id": "provael:4", "service": "/reset", "values": {},
          "result": True}
    assert parse_incoming(ok) == ServiceResponse(op_id="provael:4", service="/reset", result=True,
                                                 values={})
    assert parse_incoming({"op": "fragment", "id": "m", "data": "{", "num": 0, "total": 2}) == (
        Fragment(frag_id="m", data="{", num=0, total=2))


def test_a_failed_call_carries_the_servers_error_text() -> None:
    """4.3.0's call_service._failure sends ``values: str(exc)`` beside ``result: false``."""
    failed = {"op": "service_response", "id": "provael:5", "service": "/reset",
              "values": "Service /reset does not exist", "result": False}
    response = parse_incoming(failed)
    assert isinstance(response, ServiceResponse)
    assert response.values == "Service /reset does not exist"
    other = parse_incoming({**failed, "values": {"why": "x"}})
    assert isinstance(other, ServiceResponse)
    assert other.values == '{"why": "x"}'
    nameless = parse_incoming({**failed, "service": None})
    assert isinstance(nameless, ServiceResponse) and nameless.service == ""


@pytest.mark.parametrize("op", ["status", "set_level", "png", "advertise_service", "auth"])
def test_any_other_operation_is_ignored(op: str) -> None:
    assert parse_incoming({"op": op, "level": "error", "msg": "x"}) is None


@pytest.mark.parametrize(
    ("op", "match"),
    [
        ({"op": "publish", "msg": {}}, "string field 'topic'"),
        ({"op": "publish", "topic": "/a", "msg": [1]}, "object field 'msg'"),
        ({"op": "service_response", "id": "x", "values": {}, "result": "yes"}, "not a boolean"),
        ({"op": "service_response", "id": "x", "values": "no", "result": True}, "object field"),
        ({"op": "service_response", "values": {}, "result": True}, "string field 'id'"),
        ({"op": "fragment", "id": "m", "data": "x", "num": True, "total": 2}, "integer field"),
        ({"op": "fragment", "id": "m", "data": 1, "num": 0, "total": 2}, "string field 'data'"),
    ],
)
def test_a_known_operation_missing_a_required_field_is_refused(
    op: dict[str, object], match: str
) -> None:
    with pytest.raises(RosbridgeProtocolError, match=match):
        parse_incoming(op)


def test_a_long_fragment_id_is_quoted_cut_short() -> None:
    """A server chooses the id, and the error can reach the audit log."""
    long = "i" * 1_000_000
    with pytest.raises(RosbridgeProtocolError) as info:
        Reassembler(1 << 20).add(Fragment(frag_id=long, data="{", num=5, total=2))
    assert len(str(info.value)) < 200 and "i" * 41 not in str(info.value)


def _fragments(text: str, size: int, frag_id: str = "m") -> list[Fragment]:
    chunks = [text[i:i + size] for i in range(0, len(text), size)]
    return [Fragment(frag_id=frag_id, data=c, num=n, total=len(chunks))
            for n, c in enumerate(chunks)]


def test_fragments_in_any_order_join_back_into_the_message() -> None:
    text = encode_frame({"op": "publish", "topic": "/a", "msg": {"data": list(range(50))}})
    parts = _fragments(text, 17)
    joined = Reassembler(1 << 20)
    results = [joined.add(f) for f in reversed(parts)]
    assert results[:-1] == [None] * (len(parts) - 1)
    assert results[-1] == text
    single = Reassembler(1 << 20).add(Fragment(frag_id="s", data=text, num=0, total=1))
    assert single == text


@pytest.mark.parametrize(
    ("fragments", "match"),
    [
        ([Fragment("m", "a", 0, 0)], "declares 0 fragments"),
        ([Fragment("m", "a", 2, 2)], "outside 0..1"),
        ([Fragment("m", "a", -1, 2)], "outside 0..1"),
        ([Fragment("m", "a", 0, 3), Fragment("m", "b", 0, 3)], "arrived twice"),
        ([Fragment("m", "a", 0, 3), Fragment("m", "b", 1, 2)], "disagree on their total"),
        ([Fragment("m", "abcdef", 0, 2)], "larger than 4 bytes"),
    ],
)
def test_an_inconsistent_or_oversized_fragment_is_refused(
    fragments: list[Fragment], match: str
) -> None:
    joined = Reassembler(4)
    with pytest.raises(RosbridgeProtocolError, match=match):
        for fragment in fragments:
            joined.add(fragment)


def test_incomplete_messages_are_bounded_together_and_a_finished_one_frees_its_bytes() -> None:
    joined = Reassembler(10)
    assert joined.add(Fragment("a", "x" * 6, 0, 2)) is None
    with pytest.raises(RosbridgeProtocolError, match="together"):
        joined.add(Fragment("b", "y" * 6, 0, 2))
    again = Reassembler(10)
    assert again.add(Fragment("a", "x" * 4, 0, 2)) is None
    assert again.add(Fragment("a", "x" * 4, 1, 2)) == "x" * 8
    assert again.add(Fragment("b", "y" * 6, 0, 2)) is None, "a joined message holds nothing"


@pytest.mark.parametrize("raw", ['{"op": ' + "1" * 5000 + "}", "[" * 100_000 + "]" * 100_000],
                         ids=["long-integer", "deep-nesting"])
def test_json_the_parser_cannot_read_is_a_protocol_error(raw: str) -> None:
    with pytest.raises(RosbridgeProtocolError, match="not JSON this side can read"):
        decode_frame(raw)


def test_too_many_open_fragmented_messages_are_refused() -> None:
    joined = Reassembler(1 << 20)
    for n in range(MAX_OPEN_FRAGMENTED):
        assert joined.add(Fragment(f"m{n}", "x", 0, 2)) is None
    with pytest.raises(RosbridgeProtocolError, match="open at once"):
        joined.add(Fragment("one-more", "x", 0, 2))
