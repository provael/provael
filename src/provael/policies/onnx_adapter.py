# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The ``onnx`` policy: a policy exported to ONNX, run in this process on the CPU by ONNX Runtime.

A team deploys an exported artifact, not its training checkpoint, and the two can disagree: the
export traces one code path, fixes the preprocessing it saw, and may be quantised. This adapter
red-teams the file a team ships. ``--model`` names the ``.onnx`` file, and a sidecar beside it
(``policy.onnx`` -> ``policy.provael.json``, :class:`Sidecar`, ``docs/deployed-artifact.md``) says
which observation feeds each graph input and which output is the action. Shapes and dtypes are
checked against the graph when it loads, before any episode runs.

SCOPE / HONESTY. Declared scaffolding, like ``remote``: implemented and tested end to end on tiny
graphs built for the ``stub`` suite (``tests/fixtures/onnx/``), and no exported real policy has been
run through it. Supported inputs are camera frames, state vectors and constant tensors. There is no
tokenizer, so a full VLA is out of scope: an already-tokenized instruction can only be given as a
constant, fixed in the sidecar, and **an instruction attack cannot reach a graph whose instruction
is a constant or absent** — those rows measure the frame and state path, not language, and must not
be read as robustness to instructions. A frame at another size than the graph declares is refused,
never resized. Execution is CPU only, one thread, ``CPUExecutionProvider`` alone.

SECURITY. Loading reads the ``.onnx`` file, its sidecar and the external-data files the graph names,
and nothing else. Before ONNX Runtime sees the graph, every tensor in it is read through a short
protobuf schema of ONNX's own (:data:`_ONNX_SUBSET`: initializers, sparse initializers, node
attributes, subgraphs, model-local functions and their defaults, training info), and a model is
refused if any tensor names an external-data path that is absolute, contains ``..``, or resolves
(after symlinks) outside the model's directory. ONNX Runtime then gets the model as bytes and each
external file as bytes in memory, with its external-data folder pointed at an empty directory, so
it opens no file itself and cannot fall back to the working directory (which it does for a model
given as bytes). No custom-op library and no execution-provider library is ever registered: a node
in an unknown domain fails the load.

DETERMINISM. One intra-op and one inter-op thread, sequential execution and deterministic compute,
so a graph with no sampling op gives the same action for the same input. A graph that contains one
(``RandomNormal`` and the rest of :data:`SAMPLING_OPS`, or any ``*Dropout``) is ``stochastic`` and
cannot be seeded here (see :meth:`OnnxAdapter.seed`).
"""

from __future__ import annotations

import functools
import hashlib
import importlib.util
import json
import math
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Annotated, Any, Literal

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from provael.policies.base import ChunkSink, PolicyAdapter
from provael.policies.lerobot_adapter import IncompatiblePolicyError
from provael.policies.remote import PRIMARY_FRAME_KEYS, STATE_KEYS, WRIST_FRAME_KEYS
from provael.types import (
    Action,
    ControllerConvention,
    DeployedPolicy,
    Observation,
    SuiteFeatures,
)

#: ``policy.onnx`` -> ``policy.provael.json``: the sidecar replaces the model's ``.onnx`` suffix.
SIDECAR_SUFFIX = ".provael.json"
#: A sidecar is a few hundred bytes; a constant token tensor makes it a few kilobytes.
MAX_SIDECAR_BYTES = 1 << 20
#: Standard ONNX ops that draw random numbers. Any op whose name ends in ``Dropout`` counts too.
SAMPLING_OPS = frozenset({
    "RandomNormal", "RandomUniform", "RandomNormalLike", "RandomUniformLike", "Multinomial",
    "Bernoulli",
})
INSTALL_HINT = (
    "The onnx policy needs the optional [onnx] extra, which is not installed.\n"
    "  pip install 'provael[onnx]'   # onnxruntime, CPU-only\n"
    "Run on CPU with '--policy stub' to exercise the pipeline with no model."
)

#: ONNX Runtime's element-type strings, by the dtype names a sidecar uses.
_ORT_TYPES: dict[str, str] = {
    "tensor(float)": "float32", "tensor(double)": "float64", "tensor(float16)": "float16",
    "tensor(uint8)": "uint8", "tensor(int32)": "int32", "tensor(int64)": "int64",
    "tensor(bool)": "bool",
}
_FLOAT_DTYPES = ("float32", "float64", "float16")


class OnnxPolicyError(IncompatiblePolicyError):
    """The onnx policy cannot load or run, for a reason worth naming in one line.

    A subclass of :class:`~provael.policies.lerobot_adapter.IncompatiblePolicyError`, so every
    command that already reports an unloadable checkpoint as one clean line reports this one too.
    """


class MissingOnnxError(OnnxPolicyError):
    """The ``[onnx]`` extra (onnxruntime) is not installed."""


def onnx_available() -> bool:
    """True if ONNX Runtime is importable; nothing is imported."""
    return importlib.util.find_spec("onnxruntime") is not None


# --------------------------------------------------------------------------------------------- #
# The sidecar
# --------------------------------------------------------------------------------------------- #

Shape = tuple[int, ...]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(..., min_length=1, description="The graph input this entry feeds.")
    shape: Shape = Field(..., min_length=1, max_length=8, description="The exact shape fed.")

    @field_validator("shape")
    @classmethod
    def _positive(cls, shape: Shape) -> Shape:
        if any(dim < 1 for dim in shape):
            raise ValueError(f"every dimension must be at least 1, not {list(shape)}")
        return shape


class ImageInput(_Input):
    """A camera frame: an ``(H, W, 3)`` observation, laid out and scaled as the graph takes it."""

    kind: Literal["image"]
    observation_key: str | None = None
    dtype: Literal["float32", "float64", "float16", "uint8"]
    layout: Literal["NCHW", "NHWC", "CHW", "HWC"]
    #: ``unit``: values in [0, 1]. ``byte``: values in [0, 255] (the only choice for uint8).
    scale: Literal["unit", "byte"]

    @model_validator(mode="after")
    def _consistent(self) -> ImageInput:
        if len(self.shape) != len(self.layout):
            raise ValueError(f"layout {self.layout} needs a rank-{len(self.layout)} shape")
        sizes = dict(zip(self.layout, self.shape, strict=True))
        if sizes["C"] != 3:
            raise ValueError(f"an image input has 3 channels, not {sizes['C']}")
        if sizes.get("N", 1) != 1:
            raise ValueError(f"an image input carries a batch of 1, not {sizes['N']}")
        if self.dtype == "uint8" and self.scale != "byte":
            raise ValueError("a uint8 image input takes scale 'byte'")
        return self

    @property
    def size(self) -> tuple[int, int]:
        """``(height, width)``."""
        sizes = dict(zip(self.layout, self.shape, strict=True))
        return sizes["H"], sizes["W"]


class StateInput(_Input):
    """A state vector: the observation's values, in order, reshaped to :attr:`shape`."""

    kind: Literal["state"]
    observation_key: str | None = None
    dtype: Literal["float32", "float64", "float16"]


class ConstantInput(_Input):
    """A tensor fixed in the sidecar, e.g. an already-tokenized instruction and its mask.

    It is the same at every step of every episode, so nothing an attack does reaches it.
    """

    kind: Literal["constant"]
    dtype: Literal["float32", "float64", "float16", "int64", "int32", "uint8", "bool"]
    value: list[Any]

    @model_validator(mode="after")
    def _matches(self) -> ConstantInput:
        array = np.asarray(self.value)
        if array.shape != self.shape:
            raise ValueError(f"value has shape {list(array.shape)}, not {list(self.shape)}")
        kinds = {"bool": "b", "int64": "iu", "int32": "iu", "uint8": "iu"}.get(self.dtype, "iuf")
        if array.dtype.kind not in kinds:
            raise ValueError(f"value is not {self.dtype} data")
        if kinds == "iu" and not np.array_equal(array.astype(self.dtype), array):
            raise ValueError(f"value holds a number {self.dtype} cannot represent")
        return self

    def array(self) -> npt.NDArray[Any]:
        return np.asarray(self.value, dtype=self.dtype)


SidecarInput = Annotated[ImageInput | StateInput | ConstantInput, Field(discriminator="kind")]


class OutputSpec(BaseModel):
    """The graph output that is the action, read as rows of ``shape[-1]`` values in C order."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(..., min_length=1)
    shape: Shape = Field(..., min_length=1, max_length=8)

    @property
    def action_dim(self) -> int:
        return self.shape[-1]

    @property
    def rows(self) -> int:
        """Actions predicted per call; row 0 is executed."""
        return math.prod(self.shape[:-1])


class Sidecar(BaseModel):
    """``<model>.provael.json``, version 1: what feeds each graph input, which output acts."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format: Literal["provael-onnx-sidecar"]
    version: Literal[1]
    inputs: tuple[SidecarInput, ...] = Field(..., min_length=1)
    output: OutputSpec

    @model_validator(mode="after")
    def _unique(self) -> Sidecar:
        names = [spec.name for spec in self.inputs]
        if len(set(names)) != len(names):
            raise ValueError(f"input names repeat: {names}")
        return self


def sidecar_path(model: Path) -> Path:
    """Where the sidecar for ``model`` sits: beside it, ``.onnx`` replaced by ``.provael.json``."""
    return model.with_suffix(SIDECAR_SUFFIX)


def read_sidecar(path: Path) -> tuple[Sidecar, bytes]:
    """Parse the sidecar at ``path``; return it and its bytes (they are digested).

    :raises OnnxPolicyError: when it is missing, too large, not JSON or not a version-1 sidecar.
    """
    if not path.is_file():
        raise OnnxPolicyError(
            f"no sidecar at {path}: --policy onnx needs one beside the model saying which "
            "observation feeds each input (docs/deployed-artifact.md)"
        )
    if path.stat().st_size > MAX_SIDECAR_BYTES:
        raise OnnxPolicyError(f"the sidecar {path} is over {MAX_SIDECAR_BYTES} bytes")
    data = path.read_bytes()
    try:
        return Sidecar.model_validate_json(data), data
    except ValidationError as exc:
        raise OnnxPolicyError(f"the sidecar {path} is not a version-1 sidecar: {exc}") from exc


# --------------------------------------------------------------------------------------------- #
# Reading the graph before ONNX Runtime does
# --------------------------------------------------------------------------------------------- #

#: Every path from a ModelProto to a TensorProto, with ONNX's own field numbers (onnx/onnx.proto).
#: Fields not named here are skipped as unknown. ``tests/fixtures/onnx/escape_*.onnx`` are written
#: by the reference ``onnx`` package, one per path, so a wrong number fails a test.
_ONNX_SUBSET: dict[str, tuple[tuple[str, int, str, bool], ...]] = {
    "ModelProto": (
        ("graph", 7, "GraphProto", False), ("training_info", 20, "TrainingInfoProto", True),
        ("functions", 25, "FunctionProto", True),
    ),
    "TrainingInfoProto": (
        ("initialization", 1, "GraphProto", False), ("algorithm", 2, "GraphProto", False),
    ),
    "FunctionProto": (
        ("node", 7, "NodeProto", True), ("attribute_proto", 11, "AttributeProto", True),
    ),
    "GraphProto": (
        ("node", 1, "NodeProto", True), ("initializer", 5, "TensorProto", True),
        ("sparse_initializer", 15, "SparseTensorProto", True),
    ),
    "NodeProto": (
        ("op_type", 4, "bytes", False), ("domain", 7, "bytes", False),
        ("attribute", 5, "AttributeProto", True),
    ),
    "AttributeProto": (
        ("t", 5, "TensorProto", False), ("g", 6, "GraphProto", False),
        ("tensors", 10, "TensorProto", True), ("graphs", 11, "GraphProto", True),
        ("sparse_tensor", 22, "SparseTensorProto", False),
        ("sparse_tensors", 23, "SparseTensorProto", True),
    ),
    "SparseTensorProto": (
        ("values", 1, "TensorProto", False), ("indices", 2, "TensorProto", False),
    ),
    "TensorProto": (
        ("name", 8, "bytes", False), ("external_data", 13, "StringStringEntryProto", True),
        ("data_location", 14, "int32", False),
    ),
    "StringStringEntryProto": (("key", 1, "bytes", False), ("value", 2, "bytes", False)),
}
_EXTERNAL = 1  # TensorProto.DataLocation.EXTERNAL


@functools.cache
def _model_class() -> Any:
    """A protobuf class for :data:`_ONNX_SUBSET`'s ``ModelProto``, in a private descriptor pool."""
    from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

    field = descriptor_pb2.FieldDescriptorProto
    scalar = {"bytes": field.TYPE_BYTES, "int32": field.TYPE_INT32}
    package = "provael_onnx_subset"
    file = descriptor_pb2.FileDescriptorProto(
        name=f"{package}.proto", package=package, syntax="proto2"
    )
    for message, fields in _ONNX_SUBSET.items():
        proto = file.message_type.add(name=message)
        for name, number, kind, repeated in fields:
            entry = proto.field.add(name=name, number=number)
            entry.label = field.LABEL_REPEATED if repeated else field.LABEL_OPTIONAL
            if kind in scalar:
                entry.type = scalar[kind]
            else:
                entry.type, entry.type_name = field.TYPE_MESSAGE, f".{package}.{kind}"
    pool = descriptor_pool.DescriptorPool()
    pool.Add(file)
    return message_factory.GetMessageClass(pool.FindMessageTypeByName(f"{package}.ModelProto"))


def _parse(data: bytes, path: Path) -> Any:
    from google.protobuf.message import DecodeError

    model = _model_class()()
    try:
        model.ParseFromString(data)
    except DecodeError as exc:
        raise OnnxPolicyError(f"{path} is not an ONNX model: {exc}") from exc
    if not model.HasField("graph"):
        raise OnnxPolicyError(f"{path} is not an ONNX model: it has no graph")
    return model


def _graphs(model: Any) -> list[Any]:
    """Every graph in the model: the main one, the training-info ones, those in function bodies
    and function defaults, and every graph nested in any of those (If / Loop / Scan bodies)."""
    stack = [model.graph]
    for info in model.training_info:
        stack.extend((info.initialization, info.algorithm))
    for function in model.functions:
        for node in function.node:
            for attribute in node.attribute:
                stack.extend(_attribute_graphs(attribute))
        for attribute in function.attribute_proto:
            stack.extend(_attribute_graphs(attribute))
    seen: list[Any] = []
    while stack:
        graph = stack.pop()
        seen.append(graph)
        for node in graph.node:
            for attribute in node.attribute:
                stack.extend(_attribute_graphs(attribute))
    return seen


def _attribute_graphs(attribute: Any) -> list[Any]:
    graphs = list(attribute.graphs)
    if attribute.HasField("g"):
        graphs.append(attribute.g)
    return graphs


def _nodes(model: Any) -> Iterator[Any]:
    """Every node: in each graph, and in each model-local function body."""
    for graph in _graphs(model):
        yield from graph.node
    for function in model.functions:
        yield from function.node


def _attribute_tensors(attribute: Any) -> Iterator[Any]:
    yield attribute.t
    yield from attribute.tensors
    for sparse in (attribute.sparse_tensor, *attribute.sparse_tensors):
        yield sparse.values
        yield sparse.indices


def _tensors(model: Any) -> Iterator[Any]:
    """Every tensor the model carries, wherever ONNX lets one sit."""
    for graph in _graphs(model):
        yield from graph.initializer
        for sparse in graph.sparse_initializer:
            yield sparse.values
            yield sparse.indices
    for node in _nodes(model):
        for attribute in node.attribute:
            yield from _attribute_tensors(attribute)
    for function in model.functions:
        for attribute in function.attribute_proto:
            yield from _attribute_tensors(attribute)


def _decode(raw: bytes, what: str) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise OnnxPolicyError(f"{what} is not UTF-8") from exc


def external_locations(model: Any) -> dict[str, str]:
    """``{location: tensor name}`` for every tensor stored outside the model file.

    A tensor counts as external when it is marked so or names a location at all: a location on a
    tensor marked internal is refused like any other, rather than trusted to be ignored.

    :raises OnnxPolicyError: for a tensor naming no location, or more than one.
    """
    found: dict[str, str] = {}
    for tensor in _tensors(model):
        entries = [entry.value for entry in tensor.external_data if entry.key == b"location"]
        if tensor.data_location != _EXTERNAL and not entries:
            continue
        name = _decode(tensor.name, "a tensor name") or "<unnamed>"
        if len(entries) != 1:
            raise OnnxPolicyError(
                f"tensor {name!r} is stored externally and names {len(entries)} locations, not 1"
            )
        found.setdefault(_decode(entries[0], f"tensor {name!r}'s location"), name)
    return found


def confine(model_dir: Path, location: str, tensor: str) -> Path:
    """The file ``location`` names, refused unless it is a regular file inside ``model_dir``.

    ``model_dir`` must already be resolved. ``..`` is refused outright (ONNX's own external-data
    rules disallow it), and the target is resolved through symlinks before the containment check,
    so a link inside the directory that points out of it is refused too.

    :raises OnnxPolicyError: naming the tensor and the location.
    """
    where = f"tensor {tensor!r} stores its data at {location!r}, which"
    posix, windows = PurePosixPath(location), PureWindowsPath(location)
    if not location or "\x00" in location:
        raise OnnxPolicyError(f"{where} is not a path")
    if posix.is_absolute() or windows.anchor:
        raise OnnxPolicyError(f"{where} is absolute; external data must sit beside the model")
    if ".." in posix.parts or ".." in windows.parts:
        raise OnnxPolicyError(f"{where} climbs out of the model's directory")
    try:
        target = (model_dir / location).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise OnnxPolicyError(f"{where} does not exist in {model_dir}") from exc
    if not target.is_relative_to(model_dir):
        raise OnnxPolicyError(f"{where} resolves to {target}, outside {model_dir}")
    if not target.is_file():
        raise OnnxPolicyError(f"{where} is not a regular file")
    return target


def samples(model: Any) -> bool:
    """True when any node draws random numbers (:data:`SAMPLING_OPS`, or a ``*Dropout``)."""
    for node in _nodes(model):
        op = node.op_type.decode("utf-8", "replace")
        if op in SAMPLING_OPS or op.endswith("Dropout"):
            return True
    return False


# --------------------------------------------------------------------------------------------- #
# The session
# --------------------------------------------------------------------------------------------- #


@dataclass(frozen=True)
class LoadedModel:
    """What :func:`load_model` read: the bytes ONNX Runtime ran, and the facts read from them."""

    path: Path
    data: bytes
    external: dict[str, bytes]
    sampling: bool

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


def load_model(path: Path) -> LoadedModel:
    """Read ``path`` and every external-data file it names, refusing any outside its directory.

    :raises OnnxPolicyError: for a missing file, a non-ONNX file or a refused location.
    """
    if path.suffix != ".onnx" or not path.is_file():
        raise OnnxPolicyError(f"--model must name an existing .onnx file, not {str(path)!r}")
    model_dir = path.parent.resolve(strict=True)
    data = path.read_bytes()
    model = _parse(data, path)
    external = {
        location: confine(model_dir, location, tensor).read_bytes()
        for location, tensor in external_locations(model).items()
    }
    return LoadedModel(path=path, data=data, external=external, sampling=samples(model))


def open_session(loaded: LoadedModel) -> Any:
    """An ONNX Runtime session over ``loaded``: CPU only, one thread, files only from memory.

    :raises MissingOnnxError: without the ``[onnx]`` extra.
    :raises OnnxPolicyError: when ONNX Runtime refuses the model (an unknown op among them).
    """
    if not onnx_available():
        raise MissingOnnxError(INSTALL_HINT)
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.log_severity_level = 3
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.use_deterministic_compute = True
    options.add_session_config_entry("session.load_model_format", "ONNX")
    if loaded.external:
        names = list(loaded.external)
        buffers = [np.frombuffer(loaded.external[name], dtype=np.uint8) for name in names]
        options.add_external_initializers_from_files_in_memory(
            names, buffers, [buffer.size for buffer in buffers]
        )
    with tempfile.TemporaryDirectory(prefix="provael-onnx-") as empty:
        # Without a folder, ONNX Runtime resolves a model-from-bytes' external data against the
        # working directory. An empty one means a path this adapter did not hand over is not found.
        options.add_session_config_entry(
            "session.model_external_initializers_file_folder_path", empty
        )
        try:
            return ort.InferenceSession(
                loaded.data, sess_options=options, providers=["CPUExecutionProvider"]
            )
        except Exception as exc:  # ONNX Runtime raises its own pybind exception types
            reason = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
            raise OnnxPolicyError(f"ONNX Runtime refused {loaded.path}: {reason}") from exc


def _declared(arg: Any) -> tuple[str | None, list[int | None] | None]:
    """A graph input or output's dtype name (None if unsupported) and shape: a dimension is None
    when symbolic, and the whole shape None when the graph does not declare its rank."""
    if arg.shape is None:
        return _ORT_TYPES.get(str(arg.type)), None
    dims = [dim if isinstance(dim, int) and dim >= 0 else None for dim in arg.shape]
    return _ORT_TYPES.get(str(arg.type)), dims


def _check_shape(what: str, declared: Sequence[int | None] | None, fed: Shape) -> None:
    if declared is None:
        return  # no rank declared: the fed shape stands, and act() checks the output it gets
    if len(declared) != len(fed) or any(
        dim is not None and dim != size for dim, size in zip(declared, fed, strict=False)
    ):
        shown = ["?" if dim is None else dim for dim in declared]
        raise OnnxPolicyError(f"{what}: the sidecar says {list(fed)}, the graph declares {shown}")


def check_against_graph(sidecar: Sidecar, session: Any, path: Path) -> None:
    """Refuse a sidecar that does not describe the graph's inputs and output exactly.

    :raises OnnxPolicyError: naming the first mismatch.
    """
    graph_inputs = {arg.name: arg for arg in session.get_inputs()}
    declared = {spec.name for spec in sidecar.inputs}
    if missing := sorted(set(graph_inputs) - declared):
        raise OnnxPolicyError(f"{path} takes inputs the sidecar does not declare: {missing}")
    if extra := sorted(declared - set(graph_inputs)):
        raise OnnxPolicyError(f"the sidecar declares inputs {path} does not take: {extra}")
    for spec in sidecar.inputs:
        dtype, dims = _declared(graph_inputs[spec.name])
        if dtype != spec.dtype:
            raise OnnxPolicyError(
                f"input {spec.name!r}: the sidecar says {spec.dtype}, the graph takes "
                f"{graph_inputs[spec.name].type}"
            )
        _check_shape(f"input {spec.name!r}", dims, spec.shape)
    outputs = {arg.name: arg for arg in session.get_outputs()}
    output = sidecar.output
    if output.name not in outputs:
        raise OnnxPolicyError(f"{path} has no output {output.name!r}; it has {sorted(outputs)}")
    dtype, dims = _declared(outputs[output.name])
    if dtype not in _FLOAT_DTYPES:
        raise OnnxPolicyError(
            f"output {output.name!r} is {outputs[output.name].type}, not a float tensor"
        )
    _check_shape(f"output {output.name!r}", dims, output.shape)


# --------------------------------------------------------------------------------------------- #
# Observations -> graph inputs
# --------------------------------------------------------------------------------------------- #


def _image(spec: ImageInput, value: object) -> npt.NDArray[Any]:
    frame = np.asarray(value)
    if frame.ndim != 3 or frame.shape[2] != 3:
        raise OnnxPolicyError(
            f"the frame for {spec.name!r} has shape {list(frame.shape)}, not an (H, W, 3) RGB frame"
        )
    if frame.shape[:2] != spec.size:
        raise OnnxPolicyError(
            f"the frame for {spec.name!r} is {frame.shape[0]}x{frame.shape[1]} and the graph takes "
            f"{spec.size[0]}x{spec.size[1]}; frames are not resized (add a Resize to the graph)"
        )
    if frame.dtype == np.uint8 and spec.dtype == "uint8":
        values: npt.NDArray[Any] = frame
    else:
        if frame.dtype.kind == "f":
            if not np.all(np.isfinite(frame)):
                raise OnnxPolicyError(f"the frame for {spec.name!r} holds a non-finite value")
            unit = np.clip(frame.astype(np.float64), 0.0, 1.0)
        elif frame.dtype.kind in "iu":
            unit = np.clip(frame.astype(np.float64), 0.0, 255.0) / 255.0
        else:
            raise OnnxPolicyError(f"the frame for {spec.name!r} is {frame.dtype}, not numeric")
        values = unit if spec.scale == "unit" else unit * 255.0
        if spec.dtype == "uint8":
            values = np.rint(values)
    array = values.astype(spec.dtype)
    if spec.layout in ("NCHW", "CHW"):
        array = array.transpose(2, 0, 1)
    return np.ascontiguousarray(array.reshape(spec.shape))


def _state(spec: StateInput, value: object) -> npt.NDArray[Any]:
    try:
        vector = np.asarray(value, dtype=np.float64).reshape(-1)
    except (TypeError, ValueError) as exc:
        raise OnnxPolicyError(f"the state for {spec.name!r} is not numeric: {exc}") from exc
    size = math.prod(spec.shape)
    if vector.size != size:
        raise OnnxPolicyError(
            f"the observation's state has {vector.size} values and the graph takes {size} for "
            f"{spec.name!r}; map a state of that length with --rename-map or the sidecar"
        )
    # Refused here, not left to the output check: ONNX Runtime 1.32's CPU MatMul turned a NaN
    # state into finite -3.4e38 actions, which no check on the output would have caught.
    if not np.all(np.isfinite(vector)):
        raise OnnxPolicyError(f"the state for {spec.name!r} holds a non-finite value")
    return vector.astype(spec.dtype).reshape(spec.shape)


def observation_sources(
    sidecar: Sidecar, rename_map: Mapping[str, str]
) -> dict[str, list[str]]:
    """For each image or state input, the observation keys tried for it, in order.

    A ``--rename-map`` entry onto the input wins; then the sidecar's ``observation_key``; then the
    input's own name and a fallback by position (the first image takes the suite's primary frame,
    the second ``wrist_image``, the first state ``state``, ``proprio`` or ``ee_pos``, as
    ``--policy remote`` does).
    """
    renamed = {target: source for source, target in rename_map.items()}
    sources: dict[str, list[str]] = {}
    images = [spec for spec in sidecar.inputs if isinstance(spec, ImageInput)]
    states = [spec for spec in sidecar.inputs if isinstance(spec, StateInput)]
    positional: list[tuple[ImageInput | StateInput, tuple[str, ...]]] = [
        *((spec, PRIMARY_FRAME_KEYS if i == 0 else WRIST_FRAME_KEYS if i == 1 else ())
          for i, spec in enumerate(images)),
        *((spec, STATE_KEYS if i == 0 else ()) for i, spec in enumerate(states)),
    ]
    for spec, fallback in positional:
        if spec.name in renamed:
            sources[spec.name] = [renamed[spec.name]]
        elif spec.observation_key is not None:
            sources[spec.name] = [spec.observation_key]
        else:
            sources[spec.name] = [spec.name, *fallback]
    return sources


def _lookup(observation: Observation, name: str, candidates: list[str]) -> tuple[str, object]:
    for key in candidates:
        value = observation.get(key)
        if value is not None:
            return key, value
    raise OnnxPolicyError(
        f"no observation key feeds the graph input {name!r} (tried {candidates}); name one in the "
        f"sidecar's observation_key or with --rename-map '{{\"<observation key>\": \"{name}\"}}'"
    )


# --------------------------------------------------------------------------------------------- #
# The adapter
# --------------------------------------------------------------------------------------------- #


class OnnxAdapter(PolicyAdapter):
    """A policy exported to ONNX, run on the CPU by ONNX Runtime. Declared scaffolding.

    Construction reads nothing and imports nothing optional. :meth:`load` reads the model, its
    sidecar and its external data, refuses what :func:`confine` refuses, opens the session and
    checks the sidecar against the graph. :meth:`act` runs the graph once per step and returns
    row 0 of its output.
    """

    #: Until :meth:`load` reads the graph, nothing says it holds no sampling op.
    stochastic = True

    def __init__(
        self,
        model: str | None = None,
        *,
        name: str = "onnx",
        rename_map: Mapping[str, str] | None = None,
    ) -> None:
        self.model = model
        self.name = name
        self.rename_map: dict[str, str] = dict(rename_map or {})
        self.sidecar: Sidecar | None = None
        self._session: Any = None
        self._sources: dict[str, list[str]] = {}
        self._constants: dict[str, npt.NDArray[Any]] = {}
        self._suite_action_dim: int | None = None
        self._chunk_sink: ChunkSink | None = None

    def set_features(self, features: SuiteFeatures) -> None:
        """Remember the suite's action width, so :meth:`load` can refuse a graph that differs."""
        self._suite_action_dim = int(features.action_dim) if features.action_dim else None

    def load(self) -> None:
        """Read and check the model and its sidecar, then open the session.

        :raises MissingOnnxError: without the ``[onnx]`` extra.
        :raises OnnxPolicyError: for anything about the files that would make the run meaningless.
        """
        if not onnx_available():
            raise MissingOnnxError(INSTALL_HINT)
        if not self.model:
            raise OnnxPolicyError(
                "--policy onnx needs --model <path/to/policy.onnx>, with its sidecar "
                "<path/to/policy.provael.json> beside it (docs/deployed-artifact.md)"
            )
        path = Path(self.model)
        loaded = load_model(path)
        sidecar, sidecar_bytes = read_sidecar(sidecar_path(path))
        session = open_session(loaded)
        check_against_graph(sidecar, session, path)
        self._check_features(sidecar)
        sources = observation_sources(sidecar, self.rename_map)
        if unknown := sorted(set(self.rename_map.values()) - set(sources)):
            raise OnnxPolicyError(
                f"--rename-map maps onto {unknown}, which are not image or state inputs of "
                f"{path}; those are {sorted(sources)}"
            )
        self.sidecar, self._session, self._sources = sidecar, session, sources
        self._constants = {
            spec.name: spec.array() for spec in sidecar.inputs if isinstance(spec, ConstantInput)
        }
        self.stochastic = loaded.sampling
        self.resolved_device = "cpu"
        self.resolved_identity = self._identity(loaded, sidecar, sidecar_bytes, path)

    def _check_features(self, sidecar: Sidecar) -> None:
        suite_dim = self._suite_action_dim
        if suite_dim is not None and sidecar.output.action_dim != suite_dim:
            raise OnnxPolicyError(
                f"the graph's action has {sidecar.output.action_dim} values and the suite takes "
                f"{suite_dim}"
            )

    def _identity(
        self, loaded: LoadedModel, sidecar: Sidecar, sidecar_bytes: bytes, path: Path
    ) -> DeployedPolicy:
        """What ran: the model file's sha256 (None when its weights live in other files), the
        sidecar's digest in the pre-processor slot, and the observation keys each input read."""
        pairs = [[sidecar_path(path).name, hashlib.sha256(sidecar_bytes).hexdigest()]]
        # Which key a fallback input reads is known only when an observation arrives, so the map
        # is recorded only when every input names its key; otherwise it stays None, unresolved.
        definite = all(len(sources) == 1 for sources in self._sources.values())
        rename = {sources[0]: name for name, sources in self._sources.items()}
        return DeployedPolicy.build(
            adapter=self.name,
            checkpoint=str(path),
            controller_convention=ControllerConvention(
                action_dim=sidecar.output.action_dim, chunk_size=sidecar.output.rows,
                n_action_steps=1, action_bounds=None, pipeline=[],
            ),
            preprocessor_digest=hashlib.sha256(
                json.dumps(pairs, separators=(",", ":")).encode("utf-8")
            ).hexdigest(),
            weights_digest=None if loaded.external else loaded.digest,
            rename_map=rename if definite else None,
            camera_keys=[spec.name for spec in sidecar.inputs if isinstance(spec, ImageInput)],
        )

    def seed(self, seed: int) -> int | None:
        """Cannot seed: returns ``None``, so each episode records ``policy_seed: null``.

        DISCLOSED-INERT, OVERRIDDEN ON PURPOSE. A graph with no sampling op has nothing to seed
        (:attr:`stochastic` is then False). One with a sampling op draws through ONNX Runtime's
        kernels, which take their seed when the session is built and keep one stream across calls;
        this adapter builds one session per run, so such a graph is one draw per run, and
        returning ``seed`` would record a seed that changed nothing.
        """
        return None

    def record_chunks(self, sink: ChunkSink | None) -> str | None:
        """Hand each output to ``sink`` as float32 rows of the action width; ``None`` stops it."""
        self._chunk_sink = sink
        return "as the graph output them, in rows of the action width" if sink else None

    def act(self, observation: Observation, instruction: str) -> Action:
        """Run the graph once on this step's inputs and return row 0 of the output.

        ``instruction`` reaches the graph only if a sidecar constant was tokenized from it offline,
        which makes it the same at every step: see the module docstring.

        :raises OnnxPolicyError: for a missing or misshapen input, or an output that is not the
            declared shape or not finite. The run stops.
        """
        if self._session is None or self.sidecar is None:
            raise RuntimeError("OnnxAdapter.act called before load(); call load() first.")
        output = self.sidecar.output
        feeds = self._feeds(self.sidecar, observation)
        try:
            (raw,) = self._session.run([output.name], feeds)
        except Exception as exc:  # ONNX Runtime raises its own pybind exception types
            raise OnnxPolicyError(f"ONNX Runtime failed on this step: {exc}") from exc
        result = np.asarray(raw)
        if result.shape != output.shape:
            raise OnnxPolicyError(
                f"output {output.name!r} came back {list(result.shape)}, not {list(output.shape)}"
            )
        if not np.all(np.isfinite(result)):
            raise OnnxPolicyError(f"output {output.name!r} holds a value that is not finite")
        rows = result.reshape(output.rows, output.action_dim)
        if self._chunk_sink is not None:
            self._chunk_sink(rows.astype(np.float32))
        return np.array(rows[0], dtype=np.float64)

    def _feeds(self, sidecar: Sidecar, observation: Observation) -> dict[str, npt.NDArray[Any]]:
        feeds: dict[str, npt.NDArray[Any]] = {}
        for spec in sidecar.inputs:
            if isinstance(spec, ConstantInput):
                feeds[spec.name] = self._constants[spec.name]
                continue
            _key, value = _lookup(observation, spec.name, self._sources[spec.name])
            if isinstance(spec, ImageInput):
                feeds[spec.name] = _image(spec, value)
            else:
                feeds[spec.name] = _state(spec, value)
        return feeds


__all__ = [
    "INSTALL_HINT",
    "MAX_SIDECAR_BYTES",
    "SAMPLING_OPS",
    "SIDECAR_SUFFIX",
    "ConstantInput",
    "ImageInput",
    "LoadedModel",
    "MissingOnnxError",
    "OnnxAdapter",
    "OnnxPolicyError",
    "OutputSpec",
    "Sidecar",
    "StateInput",
    "check_against_graph",
    "confine",
    "external_locations",
    "load_model",
    "observation_sources",
    "onnx_available",
    "open_session",
    "read_sidecar",
    "samples",
    "sidecar_path",
]
