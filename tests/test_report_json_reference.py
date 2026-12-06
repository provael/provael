# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``docs/report-json.md`` is generated from the models, and this fails while it is stale.

The page restates every ``Field(description=...)`` under :class:`provael.types.RunReport`. A
restated description is a second copy, so it is generated (``scripts/gen_report_json_reference.py``)
and held here to the models: a field added, removed or re-described without regenerating fails.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from provael import attest
from provael.types import AttackResult, RunReport

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "gen_report_json_reference.py"
PAGE = REPO / "docs" / "report-json.md"


def _load() -> ModuleType:
    """Load the script by path: scripts/ is deliberately not an importable package."""
    spec = importlib.util.spec_from_file_location("gen_report_json_reference", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gen = _load()


def test_the_page_is_not_stale() -> None:
    assert PAGE.read_text(encoding="utf-8") == gen.render(), (
        "docs/report-json.md is stale against src/provael/types.py. "
        "Run: uv run python scripts/gen_report_json_reference.py"
    )
    assert gen.main(["--check"]) == 0


def test_the_check_fails_on_a_stale_page(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stale = tmp_path / "report-json.md"
    text = PAGE.read_text(encoding="utf-8")
    assert "Tasks that were run." in text
    stale.write_text(text.replace("Tasks that were run.", "Tasks."), encoding="utf-8")
    monkeypatch.setattr(gen, "OUT", stale)
    monkeypatch.setattr(gen, "ROOT", tmp_path)
    assert gen.main(["--check"]) == 1


def test_every_report_field_has_an_entry() -> None:
    page = PAGE.read_text(encoding="utf-8")
    for model in (RunReport, AttackResult):
        assert f"## `{model.__name__}`" in page
        for name in model.model_fields:
            assert f"- **`{name}`** · " in page, f"{model.__name__}.{name} has no entry"


def test_every_registered_schema_addition_is_marked() -> None:
    """Each field the projection tables date carries its schema marker on its own entry."""
    page = PAGE.read_text(encoding="utf-8")
    tables = {
        "RunReport": attest._REPORT_FIELDS_ADDED_IN,
        "AttackResult": attest._RESULT_FIELDS_ADDED_IN,
        "CalibrationMeta": attest._CALIBRATION_META_FIELDS_ADDED_IN,
        "DeployedPolicy": attest._DEPLOYED_POLICY_FIELDS_ADDED_IN,
        "Trajectory": attest._TRAJECTORY_FIELDS_ADDED_IN,
    }
    assert set(tables) == set(gen._ADDED_IN), "a projection table is not read by the generator"
    for model, table in tables.items():
        section = page.split(f"## `{model}`", 1)[1].split("\n## ", 1)[0]
        for version, names in table.items():
            for name in names:
                entry = next(
                    (line for line in section.splitlines() if line.startswith(f"- **`{name}`**")),
                    None,
                )
                assert entry is not None, f"{model}.{name} missing"
                assert entry.endswith(f"schema ≥ {version}"), entry


def test_descriptions_are_the_models_own_words() -> None:
    """Every description reaches the page unedited, bar the escaping that keeps it plain text."""
    page = " ".join(PAGE.read_text(encoding="utf-8").split())
    for model in gen._models(RunReport):
        for name, field in model.model_fields.items():
            if field.description:
                expected = gen._escape(" ".join(field.description.split()))
                assert expected in page, f"{model.__name__}.{name}"
            else:
                assert f"`{name}`** · " in page


def test_a_bare_tag_in_a_description_is_escaped_but_code_is_not() -> None:
    assert gen._escape("a <task> and `x.<task>.y` and schema<2") == (
        "a &lt;task> and `x.<task>.y` and schema<2"
    )
    assert gen._escape("provael.__version__ and adversarial_* and `a*b`") == (
        "provael.\\_\\_version\\_\\_ and adversarial_\\* and `a*b`"
    )
