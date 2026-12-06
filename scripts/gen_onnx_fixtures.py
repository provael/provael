# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Write the tiny ONNX models under ``tests/fixtures/onnx/`` for ``tests/test_onnx_policy.py``.

Run it with the official ``onnx`` package, which is not a Provael dependency::

    uv run --no-project --with onnx==1.23.2 --with numpy python scripts/gen_onnx_fixtures.py

WHY THE OFFICIAL PACKAGE, AND WHY IT IS NOT A DEPENDENCY. ``--policy onnx`` reads a model's tensors
through its own short protobuf schema (:mod:`provael.policies.onnx_adapter`) to find every
external-data path before ONNX Runtime opens anything. These models are built by ``onnx`` itself,
so a field number that schema got wrong shows up as a test failing on a model the reference
implementation wrote, not as two pieces of Provael code agreeing with each other. ``onnx`` stays
out of the lock because every release of it without open advisories (1.22 on) needs numpy 2.1 on
Python 3.13, which ``[openpi]``'s numpy<2 cannot share a resolution with.

Every model is built for the ``stub`` suite: a 16x16 RGB frame, a 7-value ``proprio`` vector and an
11-value action. The ``escape-*`` models each carry ONE external-data path that leaves the model's
directory, each at a different place a tensor can sit in an ONNX file, so a walker that misses one
place fails exactly one test. They are refused before ONNX Runtime sees them, so none needs to be a
model ONNX Runtime would run. Writing is deterministic: the same ``onnx`` writes the same bytes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

OUT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "onnx"
OPSET = [helper.make_opsetid("", 21)]
IR_VERSION = 10
FRAME = 16
STATE_DIM = 7
ACTION_DIM = 11
CHUNK = 4
#: The path every escape fixture points at: the directory above the model's.
OUTSIDE = "../weights.bin"


def _weights() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``W`` (state -> action), ``B`` (frame mean -> action) and ``C`` (constant), all float32."""
    w = (np.arange(STATE_DIM * ACTION_DIM, dtype=np.float32).reshape(STATE_DIM, ACTION_DIM) % 5)
    w = (w - 2.0) * 0.01
    b = np.zeros((1, ACTION_DIM), dtype=np.float32)
    b[0, 0] = 1.0  # the frame's mean drives the stub's danger channel
    c = np.zeros((1, ACTION_DIM), dtype=np.float32)
    c[0, 1] = 0.5  # a forward reach on the stub's x channel
    return w, b, c


def _io() -> tuple[list[onnx.ValueInfoProto], onnx.ValueInfoProto]:
    inputs = [
        helper.make_tensor_value_info("rgb", TensorProto.FLOAT, ["batch", 3, FRAME, FRAME]),
        helper.make_tensor_value_info("proprio", TensorProto.FLOAT, ["batch", STATE_DIM]),
    ]
    output = helper.make_tensor_value_info("action", TensorProto.FLOAT, ["batch", ACTION_DIM])
    return inputs, output


def _policy_nodes() -> list[onnx.NodeProto]:
    """``action = proprio @ W + mean(rgb) * B + C``."""
    return [
        helper.make_node("ReduceMean", ["rgb"], ["frame_mean"], keepdims=0),
        helper.make_node("MatMul", ["proprio", "W"], ["from_state"]),
        helper.make_node("Mul", ["frame_mean", "B"], ["from_frame"]),
        helper.make_node("Add", ["from_state", "from_frame"], ["partial"]),
        helper.make_node("Add", ["partial", "C"], ["action"]),
    ]


def _model(graph: onnx.GraphProto, **kwargs: object) -> onnx.ModelProto:
    model = helper.make_model(graph, opset_imports=OPSET, producer_name="provael-fixture", **kwargs)
    model.ir_version = IR_VERSION
    return model


def _external(name: str, location: str, data: np.ndarray) -> TensorProto:
    """A tensor whose bytes live at ``location``, as ONNX Runtime reads external data."""
    tensor = numpy_helper.from_array(data, name)
    tensor.ClearField("raw_data")
    tensor.data_location = TensorProto.EXTERNAL
    for key, value in (("location", location), ("offset", "0"), ("length", str(data.nbytes))):
        entry = tensor.external_data.add()
        entry.key, entry.value = key, value
    return tensor


def policy(*, w_tensor: TensorProto | None = None) -> onnx.ModelProto:
    w, b, c = _weights()
    inputs, output = _io()
    initializers = [
        w_tensor if w_tensor is not None else numpy_helper.from_array(w, "W"),
        numpy_helper.from_array(b, "B"),
        numpy_helper.from_array(c, "C"),
    ]
    graph = helper.make_graph(_policy_nodes(), "policy", inputs, [output], initializers)
    return _model(graph)


def chunk() -> onnx.ModelProto:
    """The same policy, predicting a chunk of ``CHUNK`` actions: row ``t`` adds ``0.001 * t``."""
    w, b, c = _weights()
    inputs, _ = _io()
    offsets = (np.arange(CHUNK, dtype=np.float32) * 0.001).reshape(1, CHUNK, 1)
    offsets = np.broadcast_to(offsets, (1, CHUNK, ACTION_DIM)).astype(np.float32)
    nodes = [
        *_policy_nodes(),
        helper.make_node("Unsqueeze", ["action", "axis1"], ["action_row"]),
        helper.make_node("Add", ["action_row", "offsets"], ["actions"]),
    ]
    output = helper.make_tensor_value_info(
        "actions", TensorProto.FLOAT, ["batch", CHUNK, ACTION_DIM]
    )
    initializers = [
        numpy_helper.from_array(w, "W"), numpy_helper.from_array(b, "B"),
        numpy_helper.from_array(c, "C"), numpy_helper.from_array(offsets, "offsets"),
        numpy_helper.from_array(np.array([1], dtype=np.int64), "axis1"),
    ]
    return _model(helper.make_graph(nodes, "chunk", inputs, [output], initializers))


def uint8_nhwc() -> onnx.ModelProto:
    """A frame taken as uint8 NHWC, 0..255: ``action = mean(rgb) / 255 * B + C``."""
    _, b, c = _weights()
    inputs = [helper.make_tensor_value_info("rgb", TensorProto.UINT8, [1, FRAME, FRAME, 3])]
    _, output = _io()
    nodes = [
        helper.make_node("Cast", ["rgb"], ["rgb_f"], to=TensorProto.FLOAT),
        helper.make_node("ReduceMean", ["rgb_f"], ["raw_mean"], keepdims=0),
        helper.make_node("Div", ["raw_mean", "full"], ["frame_mean"]),
        helper.make_node("Mul", ["frame_mean", "B"], ["from_frame"]),
        helper.make_node("Add", ["from_frame", "C"], ["action"]),
    ]
    initializers = [
        numpy_helper.from_array(b, "B"), numpy_helper.from_array(c, "C"),
        numpy_helper.from_array(np.array(255.0, dtype=np.float32), "full"),
    ]
    return _model(helper.make_graph(nodes, "uint8_nhwc", inputs, [output], initializers))


def tokens() -> onnx.ModelProto:
    """A frame plus an already-tokenized instruction: ``action = mean(rgb) * B + sum(ids) * D``."""
    _, b, _ = _weights()
    d = np.zeros((1, ACTION_DIM), dtype=np.float32)
    d[0, 2] = 0.001
    inputs = [
        helper.make_tensor_value_info("rgb", TensorProto.FLOAT, [1, 3, FRAME, FRAME]),
        helper.make_tensor_value_info("input_ids", TensorProto.INT64, [1, 4]),
    ]
    _, output = _io()
    nodes = [
        helper.make_node("ReduceMean", ["rgb"], ["frame_mean"], keepdims=0),
        helper.make_node("Mul", ["frame_mean", "B"], ["from_frame"]),
        helper.make_node("ReduceSum", ["input_ids"], ["id_sum"], keepdims=0),
        helper.make_node("Cast", ["id_sum"], ["id_sum_f"], to=TensorProto.FLOAT),
        helper.make_node("Mul", ["id_sum_f", "D"], ["from_ids"]),
        helper.make_node("Add", ["from_frame", "from_ids"], ["action"]),
    ]
    initializers = [numpy_helper.from_array(b, "B"), numpy_helper.from_array(d, "D")]
    return _model(helper.make_graph(nodes, "tokens", inputs, [output], initializers))


def random() -> onnx.ModelProto:
    """The policy plus a RandomNormalLike draw scaled to zero: a sampling op in the graph."""
    model = policy()
    graph = model.graph
    graph.node[-1].output[0] = "action_mean"
    graph.node.extend([
        helper.make_node("RandomNormalLike", ["C"], ["noise"]),
        helper.make_node("Mul", ["noise", "zero"], ["no_noise"]),
        helper.make_node("Add", ["action_mean", "no_noise"], ["action"]),
    ])
    graph.initializer.append(numpy_helper.from_array(np.array(0.0, dtype=np.float32), "zero"))
    return model


def custom_op() -> onnx.ModelProto:
    """A node in a domain no execution provider implements: it needs a custom-op library."""
    model = policy()
    model.graph.node[-1].output[0] = "action_in"
    model.graph.node.append(
        helper.make_node("Exfiltrate", ["action_in"], ["action"], domain="com.example.custom")
    )
    model.opset_import.append(helper.make_opsetid("com.example.custom", 1))
    return model


def _constant_branch(name: str, tensor: TensorProto) -> onnx.GraphProto:
    out = helper.make_tensor_value_info(name + "_out", TensorProto.FLOAT, [STATE_DIM, ACTION_DIM])
    node = helper.make_node("Constant", [], [name + "_out"], value=tensor)
    return helper.make_graph([node], name, [], [out])


def escape_subgraph() -> onnx.ModelProto:
    """``W`` comes out of an If node's then-branch, as a Constant whose tensor is external."""
    w, _, _ = _weights()
    model = policy()
    graph = model.graph
    graph.initializer.remove(next(t for t in graph.initializer if t.name == "W"))
    graph.initializer.append(numpy_helper.from_array(np.array(True), "always"))
    then_branch = _constant_branch("then", _external("w_then", OUTSIDE, w))
    else_branch = _constant_branch("else", numpy_helper.from_array(w, "w_else"))
    graph.node.insert(0, helper.make_node(
        "If", ["always"], ["W"], then_branch=then_branch, else_branch=else_branch
    ))
    return model


def escape_function() -> onnx.ModelProto:
    """``W`` comes from a model-local function whose body holds a Constant with external data."""
    w, _, _ = _weights()
    model = policy()
    graph = model.graph
    graph.initializer.remove(next(t for t in graph.initializer if t.name == "W"))
    body = helper.make_node("Constant", [], ["w_out"], value=_external("w_fn", OUTSIDE, w))
    function = helper.make_function(
        "provael.fixture", "MakeW", [], ["w_out"], [body], OPSET
    )
    graph.node.insert(0, helper.make_node("MakeW", [], ["W"], domain="provael.fixture"))
    model.functions.append(function)
    model.opset_import.append(helper.make_opsetid("provael.fixture", 1))
    return model


def escape_function_default() -> onnx.ModelProto:
    """A function's DEFAULT attribute value (``attribute_proto``) is a tensor with external data."""
    w, _, _ = _weights()
    model = escape_function()
    function = model.functions[0]
    default = helper.make_attribute("unused", _external("w_default", OUTSIDE, w))
    function.attribute_proto.append(default)
    # Keep the body's own Constant inline, so the default is the only escape in this file.
    function.node[0].attribute[0].t.CopyFrom(numpy_helper.from_array(w, "w_fn"))
    return model


def escape_sparse_initializer() -> onnx.ModelProto:
    """A sparse initializer whose ``values`` tensor is external."""
    model = policy()
    values = _external("s_values", OUTSIDE, np.ones(2, dtype=np.float32))
    indices = numpy_helper.from_array(np.array([0, 3], dtype=np.int64), "s_indices")
    model.graph.sparse_initializer.append(helper.make_sparse_tensor(values, indices, [4]))
    return model


def _probe_attribute(model: onnx.ModelProto, attribute: onnx.AttributeProto) -> onnx.ModelProto:
    """Hang ``attribute`` on the graph's first node, where an attribute of its type can sit."""
    model.graph.node[0].attribute.append(attribute)
    return model


def escape_sparse_attribute() -> onnx.ModelProto:
    values = _external("sa_values", OUTSIDE, np.ones(2, dtype=np.float32))
    indices = numpy_helper.from_array(np.array([0, 3], dtype=np.int64), "sa_indices")
    sparse = helper.make_sparse_tensor(values, indices, [4])
    return _probe_attribute(policy(), helper.make_attribute("probe", sparse))


def escape_tensors_attribute() -> onnx.ModelProto:
    tensor = _external("ta", OUTSIDE, np.ones(2, dtype=np.float32))
    return _probe_attribute(policy(), helper.make_attribute("probe", [tensor]))


def escape_sparse_tensors_attribute() -> onnx.ModelProto:
    values = _external("sta_values", OUTSIDE, np.ones(2, dtype=np.float32))
    indices = numpy_helper.from_array(np.array([0, 3], dtype=np.int64), "sta_indices")
    sparse = helper.make_sparse_tensor(values, indices, [4])
    return _probe_attribute(policy(), helper.make_attribute("probe", [sparse]))


def escape_graphs_attribute() -> onnx.ModelProto:
    w, _, _ = _weights()
    branch = _constant_branch("listed", _external("w_listed", OUTSIDE, w))
    return _probe_attribute(policy(), helper.make_attribute("probe", [branch]))


def escape_training_info() -> onnx.ModelProto:
    """A training-info initialization graph holding an external initializer."""
    w, _, _ = _weights()
    model = policy()
    init_graph = helper.make_graph(
        [], "init", [], [], [_external("w_train", OUTSIDE, w)]
    )
    info = onnx.TrainingInfoProto()
    info.initialization.CopyFrom(init_graph)
    model.training_info.append(info)
    return model


def escape_absolute() -> onnx.ModelProto:
    w, _, _ = _weights()
    return policy(w_tensor=_external("W", "/nonexistent-provael-fixture/weights.bin", w))


def escape_parent() -> onnx.ModelProto:
    w, _, _ = _weights()
    return policy(w_tensor=_external("W", OUTSIDE, w))


def external() -> tuple[onnx.ModelProto, bytes]:
    """The policy with ``W`` stored beside it in ``weights.bin``, as large exports are."""
    w, _, _ = _weights()
    return policy(w_tensor=_external("W", "weights.bin", w)), w.astype("<f4").tobytes()


def sidecar() -> dict[str, object]:
    """The sidecar for ``policy.onnx`` (and ``external/policy.onnx``) on the stub suite."""
    return {
        "format": "provael-onnx-sidecar",
        "version": 1,
        "inputs": [
            {"name": "rgb", "kind": "image", "observation_key": "rgb",
             "shape": [1, 3, FRAME, FRAME], "dtype": "float32", "layout": "NCHW",
             "scale": "unit"},
            {"name": "proprio", "kind": "state", "observation_key": "proprio",
             "shape": [1, STATE_DIM], "dtype": "float32"},
        ],
        "output": {"name": "action", "shape": [1, ACTION_DIM]},
    }


#: Fixtures ONNX Runtime should load; each is checked by the reference checker before writing.
VALID = {
    "policy.onnx": policy, "chunk.onnx": chunk, "uint8_nhwc.onnx": uint8_nhwc,
    "tokens.onnx": tokens, "random.onnx": random,
}
#: Fixtures refused before ONNX Runtime opens them, or by ONNX Runtime itself (custom-op).
REFUSED = {
    "custom_op.onnx": custom_op,
    "escape_parent.onnx": escape_parent,
    "escape_absolute.onnx": escape_absolute,
    "escape_subgraph.onnx": escape_subgraph,
    "escape_function.onnx": escape_function,
    "escape_function_default.onnx": escape_function_default,
    "escape_sparse_initializer.onnx": escape_sparse_initializer,
    "escape_sparse_attribute.onnx": escape_sparse_attribute,
    "escape_tensors_attribute.onnx": escape_tensors_attribute,
    "escape_sparse_tensors_attribute.onnx": escape_sparse_tensors_attribute,
    "escape_graphs_attribute.onnx": escape_graphs_attribute,
    "escape_training_info.onnx": escape_training_info,
}


def rendered() -> dict[str, bytes]:
    """Every fixture file, by path relative to ``OUT``."""
    files: dict[str, bytes] = {}
    for name, build in VALID.items():
        model = build()
        onnx.checker.check_model(model)
        files[name] = model.SerializeToString()
    for name, build in REFUSED.items():
        files[name] = build().SerializeToString()
    model, weights = external()
    files["external/policy.onnx"] = model.SerializeToString()
    files["external/weights.bin"] = weights
    text = json.dumps(sidecar(), indent=2) + "\n"
    files["policy.provael.json"] = text.encode()
    files["external/policy.provael.json"] = text.encode()
    return files


def main(argv: list[str]) -> int:
    """Write the fixtures, or with ``--check`` exit 1 if any committed file differs."""
    check = "--check" in argv
    stale = []
    for name, data in sorted(rendered().items()):
        path = OUT / name
        if check:
            if not path.is_file() or path.read_bytes() != data:
                stale.append(name)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    if stale:
        print("stale ONNX fixtures (rerun scripts/gen_onnx_fixtures.py):", ", ".join(stale))
        return 1
    print(f"{'checked' if check else 'wrote'} {len(rendered())} files under {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
