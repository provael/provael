# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The `validate` command: check evidence files against their published schemas.

One line per file on stdout, so a CI log reads as a list; the errors behind an ``invalid`` line go
to stderr beneath it. The kind comes from the file name (:func:`provael.evidence_schemas
.detect_kind`) or from ``--kind``, never from sniffing the content.

EXIT CODES, and why 2 outranks 1. 0: every file is valid. 1: every file was checked and at least
one is invalid. 2: at least one file could not be checked at all (unreadable, or no kind for its
name), whatever the others showed — a file that was never checked has not been shown valid, so a
gate reading only "non-zero" must not be able to take a partial check for a clean one. A file that
was read but does not parse as JSON (or YAML) is invalid, not unreadable.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import typer

from provael.cli._output import emit
from provael.cli._shared import _fail, app
from provael.evidence_schemas import (
    KINDS,
    EvidenceKind,
    detect_kind,
    external_format,
    kind_named,
    summarise,
    validate_bytes,
)

EXIT_VALID = 0
EXIT_INVALID = 1
EXIT_UNCHECKED = 2

_KIND_NAMES = ", ".join(k.name for k in KINDS)


def _no_kind_reason(path: Path) -> str:
    standard = external_format(path)
    if standard is not None:
        return f"a {standard} file, not a Provael evidence kind: check it with its own tooling"
    return f"no evidence kind for this file name; pass --kind (one of: {_KIND_NAMES})"


def _record(path: Path, status: str, kind: EvidenceKind | None = None,
            errors: list[str] | None = None, reason: str | None = None) -> dict[str, Any]:
    """One file's entry in the ``--json`` result: the same facts as its printed line."""
    return {
        "path": path, "status": status,
        "kind": kind.name if kind is not None else None,
        "version": kind.version if kind is not None else None,
        "errors": errors or [], "reason": reason,
    }


def _check_one(path: Path, forced: EvidenceKind | None) -> tuple[int, dict[str, Any]]:
    """Validate one file, print its line (and any errors), and return its exit code and record.

    The file is read before its kind is looked up, so a missing ``report.json`` and a missing
    ``notes.json`` both say unreadable rather than one of them saying unknown.
    """
    try:
        data = path.read_bytes()
    except OSError as exc:
        reason = str(exc.strerror or exc)
        typer.echo(f"unreadable: {path} ({reason})")
        return EXIT_UNCHECKED, _record(path, "unreadable", reason=reason)
    kind = forced or detect_kind(path)
    if kind is None:
        reason = _no_kind_reason(path)
        typer.echo(f"unknown: {path} ({reason})")
        return EXIT_UNCHECKED, _record(path, "unknown", reason=reason)
    label = f"{kind.name} v{kind.version}"
    errors = validate_bytes(kind, data, path.suffix)
    if not errors:
        typer.echo(f"ok: {path} [{label}]")
        return EXIT_VALID, _record(path, "ok", kind)
    more = f" (and {len(errors) - 1} more)" if len(errors) > 1 else ""
    typer.echo(f"invalid: {path} [{label}] {errors[0]}{more}")
    for line in summarise(errors[1:]):
        typer.echo(f"    {line}", err=True)
    return EXIT_INVALID, _record(path, "invalid", kind, errors=errors)


@app.command("validate")
def validate_cmd(
    files: Annotated[
        list[Path],
        typer.Argument(help="Evidence files to check (report.json, execution-manifest.json, "
                       "attestation.json, ...). The kind comes from each file's name."),
    ],
    kind: Annotated[
        str | None,
        typer.Option("--kind", help=f"Validate every file as this kind instead of detecting it "
                     f"from the name: {_KIND_NAMES}."),
    ] = None,
) -> None:
    """Validate evidence files against Provael's published JSON Schemas (schemas/).

    Each file is loaded through the pydantic model its schema is generated from, as provael loads
    the files it reads back; the four kinds with no model (evidence-manifest, campaign, dossier,
    timing) are checked against their hand-written schema. A version or format id the schema does
    not document is refused. Prints one line per file: ok, invalid, unknown or unreadable.

    Exit codes: 0 all valid; 1 at least one invalid (every file was checked); 2 at least one file
    could not be checked (unreadable, or no kind for its name) — 2 outranks 1. An unknown --kind
    exits 2 before any file is read.
    """
    forced: EvidenceKind | None = None
    if kind is not None:
        forced = kind_named(kind)
        if forced is None:
            _fail(f"unknown --kind {kind!r}; one of: {_KIND_NAMES}", EXIT_UNCHECKED)
    checked = [_check_one(path, forced) for path in files]
    emit({"files": [record for _, record in checked]})
    codes = [code for code, _ in checked]
    if EXIT_UNCHECKED in codes:
        raise typer.Exit(EXIT_UNCHECKED)
    if EXIT_INVALID in codes:
        raise typer.Exit(EXIT_INVALID)
