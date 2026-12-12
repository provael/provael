# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Negative tests for scripts/check_issue_labels.py (#417)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_issue_labels.py"


def load_checker():
    spec = importlib.util.spec_from_file_location("check_issue_labels", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_forms(tmp_path: Path, forms: dict[str, str]) -> Path:
    templates = tmp_path / "ISSUE_TEMPLATE"
    templates.mkdir()
    for name, text in forms.items():
        (templates / name).write_text(text, encoding="utf-8")
    return templates


def test_every_declared_label_exists(tmp_path, monkeypatch, capsys):
    checker = load_checker()
    monkeypatch.setattr(
        checker,
        "TEMPLATES",
        write_forms(
            tmp_path,
            {
                "bug.yml": "labels:\n  - bug\n  - triage\n",
                "config.yml": "labels:\n  - config-only\n",
            },
        ),
    )
    monkeypatch.setattr(sys, "argv", ["check_issue_labels.py"])
    monkeypatch.setattr(checker, "existing_labels", lambda repo: {"bug", "triage"})

    assert checker.main() == 0
    assert "All 2 labels" in capsys.readouterr().out


def test_a_missing_label_names_the_label_and_the_form(tmp_path, monkeypatch, capsys):
    checker = load_checker()
    monkeypatch.setattr(
        checker,
        "TEMPLATES",
        write_forms(tmp_path, {"bug.yml": "labels:\n  - bug\n  - missing\n"}),
    )
    monkeypatch.setattr(sys, "argv", ["check_issue_labels.py"])
    monkeypatch.setattr(checker, "existing_labels", lambda repo: {"bug"})

    assert checker.main() == 1
    err = capsys.readouterr().err
    assert "missing" in err
    assert "bug.yml" in err


def test_a_template_directory_with_no_forms_is_refused(tmp_path, monkeypatch, capsys):
    checker = load_checker()
    monkeypatch.setattr(checker, "TEMPLATES", write_forms(tmp_path, {}))
    monkeypatch.setattr(sys, "argv", ["check_issue_labels.py"])

    assert checker.main() == 1
    assert "no issue forms" in capsys.readouterr().err


def test_config_yml_is_never_read_as_a_form(tmp_path, monkeypatch):
    checker = load_checker()
    monkeypatch.setattr(
        checker,
        "TEMPLATES",
        write_forms(
            tmp_path,
            {
                "bad.yml": "labels:\n  - bug\n",
                "config.yml": "labels:\n  - config-only\n",
            },
        ),
    )

    assert checker.declared_labels() == {"bug": ["bad.yml"]}
