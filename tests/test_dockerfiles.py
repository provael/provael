# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Both Dockerfiles pin their bases by digest, and the GPU image stays the CPU image plus [lerobot].

WHY. The CPU `Dockerfile` pins its two bases by digest and explains why: a tag is a moving pointer,
and "which base did this run on" has to have one answer. Nothing checked it, and `Dockerfile.gpu`
(6 December 2026) adds two more `FROM` lines. Three further things are easy to break without a red
build:

* the GPU image is described everywhere as the CPU image's install plus the `[lerobot]` extra; an
  extra dropped from one file and not the other makes that sentence false;
* its CUDA base follows the CUDA line torch pulls in through uv.lock; a torch bump that moves to
  another CUDA line would leave the base on the old one;
* this project built the GPU image and never ran it on a GPU, and the page that documents the image
  says so. Whoever first runs it can delete that sentence, and this test with it.

It reads text only; nothing here runs Docker.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CPU = ROOT / "Dockerfile"
GPU = ROOT / "Dockerfile.gpu"
DIGEST_PIN = re.compile(r"^[\w./-]+@sha256:[0-9a-f]{64}$")


def _from_lines(path: Path) -> list[tuple[str, str | None]]:
    """(image, stage name) for every FROM line."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?\s*$", line, re.I):
            out.append((m.group(1), m.group(2)))
    return out


def _sync_extras(path: Path) -> list[set[str]]:
    """The extras each `uv sync` line installs, one set per line."""
    text = path.read_text(encoding="utf-8").replace("\\\n", " ")
    lines = [line for line in text.splitlines() if "uv sync" in line and not line.lstrip().startswith("#")]
    assert lines, f"{path.name} has no `uv sync` line"
    for line in lines:
        assert "--locked" in line, f"{path.name}: a uv sync without --locked: {line.strip()}"
        assert "--no-dev" in line, f"{path.name}: a uv sync that installs the dev group"
    return [set(re.findall(r"--extra\s+(\S+)", line)) for line in lines]


@pytest.mark.parametrize("path", [CPU, GPU], ids=lambda p: p.name)
def test_every_base_is_pinned_by_digest(path: Path) -> None:
    froms = _from_lines(path)
    assert froms, f"{path.name} has no FROM line"
    stages: set[str] = set()
    for image, stage in froms:
        if image not in stages:
            assert DIGEST_PIN.match(image), f"{path.name}: `FROM {image}` is a moving tag"
        if stage:
            stages.add(stage)


@pytest.mark.parametrize("path", [CPU, GPU], ids=lambda p: p.name)
def test_both_install_phases_install_the_same_extras(path: Path) -> None:
    phases = _sync_extras(path)
    assert len(phases) == 2, f"{path.name}: expected the two-phase install, found {len(phases)}"
    assert phases[0] == phases[1], f"{path.name}: the phases install different extras: {phases}"


def test_the_gpu_image_is_the_cpu_install_plus_lerobot() -> None:
    (cpu,) = {frozenset(p) for p in _sync_extras(CPU)}
    (gpu,) = {frozenset(p) for p in _sync_extras(GPU)}
    assert gpu == cpu | {"lerobot"}, f"CPU installs {sorted(cpu)}, GPU {sorted(gpu)}"
    assert "lerobot" not in cpu, "the CPU image is the CPU core; [lerobot] belongs in the GPU image"


def test_the_gpu_image_uses_the_cpu_images_uv() -> None:
    def uv_pins(path: Path) -> set[str]:
        return {image for image, _ in _from_lines(path) if image.startswith("ghcr.io/astral-sh/uv@")}

    assert uv_pins(GPU) == uv_pins(CPU) != set(), "the two images resolve uv.lock with different uv"


def test_the_cuda_base_follows_the_lock() -> None:
    """The base's CUDA line is the one torch's nvidia-cuda-runtime-cu12 wheel in uv.lock carries."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    (runtime,) = [p["version"] for p in lock["package"] if p["name"] == "nvidia-cuda-runtime-cu12"]
    major_minor = ".".join(runtime.split(".")[:2])
    text = GPU.read_text(encoding="utf-8")
    named = re.findall(r"nvidia/cuda:(\d+\.\d+)\.\d+-runtime-ubuntu[\d.]+, resolved", text)
    assert named, "Dockerfile.gpu does not name the tag its CUDA digest was resolved from"
    assert set(named) == {major_minor}, (
        f"uv.lock's torch pulls CUDA {major_minor} (nvidia-cuda-runtime-cu12 {runtime}); "
        f"Dockerfile.gpu's base is CUDA {sorted(set(named))}"
    )
    cuda = {image for image, _ in _from_lines(GPU) if image.startswith("nvidia/cuda@")}
    assert len(cuda) == 1, f"the build and runtime stages use different CUDA bases: {cuda}"


@pytest.mark.parametrize("path", [CPU, GPU], ids=lambda p: p.name)
def test_the_image_runs_provael_as_an_unprivileged_user_in_a_writable_home(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    final = text[text.rindex("\nFROM ") :]
    assert "useradd --create-home --uid 10001 provael" in final
    assert re.search(r"^USER provael$", final, re.M)
    assert re.search(r"^WORKDIR /home/provael$", final, re.M), "runs/ must be writable (see Dockerfile)"
    assert '\nENTRYPOINT ["provael"]' in final


def test_the_gpu_image_is_documented_as_never_run_on_a_gpu() -> None:
    assert "NEVER RUN ON A GPU BY THIS PROJECT" in GPU.read_text(encoding="utf-8")
    page = (ROOT / "docs" / "any-stack.md").read_text(encoding="utf-8")
    assert "X.Y.Z-gpu" in page
    assert re.search(r"has not been run on a GPU", page), (
        "docs/any-stack.md documents the GPU image without saying this project never ran it"
    )
