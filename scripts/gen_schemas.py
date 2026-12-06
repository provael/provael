# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Regenerate the published JSON Schemas under ``schemas/`` from the evidence-kind registry.

The registry is :data:`provael.evidence_schemas.KINDS`.

Run after ANY change to a model a schema is generated from (``RunReport``, ``Leaderboard``,
``ExecutionManifest``, ``ReleaseDecision``, ... — the registry names each one) or to
:mod:`provael.handwritten_schemas`; ``tests/test_published_schemas.py`` fails until you do.
Generated rather than hand-written wherever a model exists, so the published contract cannot
describe a model that has moved — the failure mode a third party would hit first and report last.

``--check`` writes nothing: it exits 1 and names every current schema whose committed bytes differ
from what this script would write, or that is missing. It compares whole files, descriptions
included, which is stricter than the test suite (the suite compares property names for generated
schemas, so a docstring edit does not turn it red). Superseded schemas (an older ``v<N>``) are
never written or checked here: they are frozen at their published URL.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from provael.evidence_schemas import KINDS, render_schema

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "schemas"


def stale_schemas(out: Path = OUT) -> list[str]:
    """Names of current schema files that are missing or differ from their rendering."""
    return [
        kind.schema_file
        for kind in KINDS
        if not (out / kind.schema_file).is_file()
        or (out / kind.schema_file).read_text(encoding="utf-8") != render_schema(kind)
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="Fail if a schema is stale; write nothing."
    )
    args = parser.parse_args(argv)
    if args.check:
        stale = stale_schemas()
        for name in stale:
            print(f"stale: schemas/{name} (run scripts/gen_schemas.py)", file=sys.stderr)
        return 1 if stale else 0
    OUT.mkdir(exist_ok=True)
    for kind in KINDS:
        path = OUT / kind.schema_file
        path.write_text(render_schema(kind), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
