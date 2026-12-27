# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""A macOS job in ci.yml runs on pull requests only.

Five of the eighteen CI runs on main from 14 to 26 December 2026 failed because GitHub had no macOS
runner to give the smoke job. No step of it ran, and the README's CI badge read "failing". A pull
request still runs the job, on a branch the ruleset requires to be up to date with main.
"""

from __future__ import annotations

from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

CI = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"

def test_macos_jobs_run_on_pull_requests_only() -> None:
    doc = yaml.safe_load(CI.read_text(encoding="utf-8"))
    # YAML 1.1 reads the key `on` as True.
    assert "pull_request" in doc[True], "ci.yml no longer runs on pull requests"
    macos = {k: j for k, j in doc["jobs"].items() if "macos" in str(j.get("runs-on"))}
    assert "macos-smoke" in macos, "ci.yml lost its macOS smoke job"
    for name, job in macos.items():
        assert job.get("if") == "github.event_name == 'pull_request'", (
            f"{name} would run on a push to main, where a missing macOS runner turns CI red"
        )
