# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Every GitHub issue form carries the private-material notice, labels, and unique field ids.

WHY. ``CONTRIBUTING.md`` says private material never belongs in a public issue and that every
issue template says so at the top, pointing reporters to ``hello@provael.com``. Without an offline
check, a new or edited form under ``.github/ISSUE_TEMPLATE/`` can drop the top warning, omit
``labels``, or duplicate a field ``id`` (which GitHub rejects). Checking whether each declared
label exists on GitHub is ``scripts/check_issue_labels.py``'s job; this module enforces what can
be checked offline from the YAML alone.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
ISSUE_TEMPLATE_DIR = ROOT / ".github" / "ISSUE_TEMPLATE"
ISSUE_FORMS = tuple(
    path for path in sorted(ISSUE_TEMPLATE_DIR.glob("*.yml")) if path.name != "config.yml"
)

PRIVATE_NOTICE_PHRASE = "Do not upload private material"
PRIVATE_CONTACT_EMAIL = "hello@provael.com"


def _load_form(path: Path) -> dict[str, Any]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(doc, dict), f"{path.name} did not parse to a YAML mapping"
    return doc


def test_issue_forms_are_discovered() -> None:
    """Guard against an empty glob silently passing every parametrized check."""
    assert ISSUE_FORMS, f"no issue forms found under {ISSUE_TEMPLATE_DIR}"


@pytest.mark.parametrize("path", ISSUE_FORMS, ids=lambda p: p.name)
def test_issue_form_starts_with_private_material_notice(path: Path) -> None:
    doc = _load_form(path)
    body = doc.get("body")
    assert isinstance(body, list) and body, f"{path.name} has an empty or missing 'body'"

    first = body[0]
    assert isinstance(first, dict), f"{path.name}: first body item is not a mapping"
    assert first.get("type") == "markdown", (
        f"{path.name}: first body item must have type 'markdown', got {first.get('type')!r}"
    )

    attributes = first.get("attributes")
    assert isinstance(attributes, dict), f"{path.name}: first body item is missing 'attributes'"
    value = attributes.get("value")
    assert isinstance(value, str), f"{path.name}: first markdown item has no string 'value'"
    assert PRIVATE_NOTICE_PHRASE in value, (
        f"{path.name}: top markdown notice must mention {PRIVATE_NOTICE_PHRASE!r}"
    )
    assert PRIVATE_CONTACT_EMAIL in value, (
        f"{path.name}: top markdown notice must mention {PRIVATE_CONTACT_EMAIL!r}"
    )


@pytest.mark.parametrize("path", ISSUE_FORMS, ids=lambda p: p.name)
def test_issue_form_declares_non_empty_labels(path: Path) -> None:
    doc = _load_form(path)
    labels = doc.get("labels")
    assert isinstance(labels, list) and labels, (
        f"{path.name}: 'labels' must be a non-empty list, got {labels!r}"
    )
    assert all(isinstance(label, str) and label.strip() for label in labels), (
        f"{path.name}: every label must be a non-empty string, got {labels!r}"
    )


@pytest.mark.parametrize("path", ISSUE_FORMS, ids=lambda p: p.name)
def test_issue_form_body_ids_are_unique(path: Path) -> None:
    doc = _load_form(path)
    body = doc.get("body")
    assert isinstance(body, list) and body, f"{path.name} has an empty or missing 'body'"

    ids: list[str] = []
    for item in body:
        if isinstance(item, dict) and "id" in item:
            field_id = item["id"]
            assert isinstance(field_id, str) and field_id.strip(), (
                f"{path.name}: body item id must be a non-empty string, got {field_id!r}"
            )
            ids.append(field_id)

    duplicates = sorted(field_id for field_id, count in Counter(ids).items() if count > 1)
    assert not duplicates, f"{path.name}: duplicate body field id(s): {duplicates}"
