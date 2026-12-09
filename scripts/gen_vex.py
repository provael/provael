#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Turn the reviewed pip-audit allow-list into an OpenVEX document: vex/provael.openvex.json.

WHY. `.github/pip-audit-extras-allowlist.toml` already holds Provael's analysis of every known
advisory in the optional extras ([lerobot], [openvla], [attest], [hosted]): what was found in the
code, whether it is reachable, and when it is next re-read. A reader could only get at that analysis
by reading a CI config file, and a scanner could not get at it at all, so a downstream user scanning
an environment with `provael[lerobot]` saw thirteen advisories and no statement about any of them.
OpenVEX is the format a scanner reads for exactly that statement.

THE RULE: DERIVED, NEVER INVENTED. Every statement is built from one allow-list entry. The reason is
copied verbatim, and so is the header's limit on every reason (they cover Provael's own call
paths, not code a model repo brings under trust_remote_code). What the generator adds is the OpenVEX
status and label, from two reviewed tables, `MAPPING` (not_affected) and `AFFECTED`, each of which
names the words of the reason it is read from. The generator refuses a row whose words are not in
the reason, so a label cannot outlive the sentence it was read from. Keys include the version, the
same way the allow-list's own matching does: a version bump asks for a fresh read. An `AFFECTED` row
exists exactly when the entry says `reachable = "with consent"`, and the generator refuses either
without the other, so the allow-list and the VEX cannot disagree about reachability again.

WHAT DOES NOT MAP IS SAID SO. An entry with no row, an entry whose reachability is "not assessed",
and an entry read and found not to fit any of OpenVEX's five labels (`NOT_MAPPED`, each with its
reason) become `under_investigation`, never `not_affected`. OpenVEX's
`inline_mitigations_already_exist`, for one, requires a protection the user cannot disable, and
Provael's checkpoint check can be turned off on purpose.

ALIASES ARE LOOKED UP, NOT REMEMBERED. Scanners report an advisory under whichever id their feed
uses, so each statement carries the advisory's CVE and GHSA aliases. They come from `ALIASES`, read
from the advisory databases on the date it records; an entry with no row there stops the generator,
so a new advisory cannot ship without its aliases being looked up.

THE PRODUCT IS THIS VERSION. Statements name `pkg:pypi/provael@<provael.__version__>`, with the
advisory's package as the subcomponent, so a release bump makes `--check` fail until the file is
regenerated, and the copy release.yml attaches to a tag names that tag's version.

TIMESTAMP AND VERSION. OpenVEX requires both at the document level. They are the only fields not
derived from the allow-list: a rewrite whose statements are unchanged keeps the committed timestamp
and version, and one that changes them stamps the current UTC time and increments the version, as
the spec asks. `--check` compares everything else and only validates those two. A statement carries
no timestamp of its own: OpenVEX defines that as when the statement was known to be true, which the
allow-list does not record; each statement's notes carry its entry's review date instead.

    python scripts/gen_vex.py                          # rewrite vex/provael.openvex.json
    python scripts/gen_vex.py --check                  # fail if a rewrite would change a statement
    python scripts/gen_vex.py --check --refuse-lapsed-review   # release.yml's check job: also
                                                       # refuse a passed review_by (reads the clock)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tomllib
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from check_audit_allowlist import LISTABLE, REQUIRED_FIELDS, canonical  # noqa: E402

from provael import __version__  # noqa: E402  - after the sys.path insert above

ALLOWLIST = ROOT / ".github" / "pip-audit-extras-allowlist.toml"
OUT = ROOT / "vex" / "provael.openvex.json"

CONTEXT = "https://openvex.dev/ns/v0.2.0"
#: OpenVEX's shared namespace for document IRIs (spec v0.2.0, "Public IRI Namespaces").
ID_PREFIX = "https://openvex.dev/docs/provael/"
AUTHOR = "Provael (https://github.com/provael/provael)"
TOOLING = "scripts/gen_vex.py, from .github/pip-audit-extras-allowlist.toml"

#: The five status justifications OpenVEX v0.2.0 defines for `not_affected`.
JUSTIFICATIONS = frozenset({
    "component_not_present",
    "vulnerable_code_not_present",
    "vulnerable_code_not_in_execute_path",
    "vulnerable_code_cannot_be_controlled_by_adversary",
    "inline_mitigations_already_exist",
})

#: The allow-list header's limit on every reason, quoted into every statement. The generator stops
#: if the header no longer says it, rather than quote a sentence the file has dropped.
HEADER_LIMIT = (
    "They describe the paths Provael's own calls take; they say nothing about code a model repo "
    "brings with it under trust_remote_code."
)
SCOPE_NOTE = (
    'The allow-list header limits every reason: "' + HEADER_LIMIT + '" The OpenVLA adapter loads '
    "with trust_remote_code=True (src/provael/policies/openvla_adapter.py), so code a checkpoint "
    "repository brings with it on that path is outside this statement."
)

NOT_IN_PATH = "vulnerable_code_not_in_execute_path"
DIFFUSERS = "DiffusionPipeline.from_pretrained, which nothing here calls"


@dataclass(frozen=True)
class Basis:
    """An OpenVEX justification label and the verbatim words of the reason it is read from."""

    justification: str
    words: str


@dataclass(frozen=True)
class Affected:
    """The reason's words that make the code reachable, and what a user must do about it."""

    words: str
    action: str


@dataclass(frozen=True)
class Aliases:
    """Where an advisory is published, and its CVE and GHSA aliases as that database lists them."""

    url: str
    ids: tuple[str, ...]


#: (advisory id, package, version) -> the label, and the reason's words that carry it.
MAPPING: dict[tuple[str, str, str], Basis] = {
    ("GHSA-f7vj-73pm-m822", "lerobot", "0.5.1"): Basis(
        NOT_IN_PATH, "no gRPC/PolicyServer is ever started"),
    ("PYSEC-2026-3804", "accelerate", "1.13.0"): Basis(NOT_IN_PATH, "nothing here calls them"),
    ("PYSEC-2026-3716", "datasets", "4.8.5"): Basis(
        NOT_IN_PATH, "src, scripts and examples call neither save method"),
    ("PYSEC-2026-2446", "diffusers", "0.35.2"): Basis(NOT_IN_PATH, DIFFUSERS),
    ("PYSEC-2026-40", "diffusers", "0.35.2"): Basis(NOT_IN_PATH, DIFFUSERS),
    ("PYSEC-2026-41", "diffusers", "0.35.2"): Basis(NOT_IN_PATH, DIFFUSERS),
    ("PYSEC-2026-4217", "fsspec", "2026.2.0"): Basis(
        NOT_IN_PATH, "ReferenceFileSystem, which nothing here opens"),
    ("GHSA-xmj3-9gf7-h52w", "setuptools", "80.10.2"): Basis(
        NOT_IN_PATH, "which src, scripts, examples and lerobot 0.5.1 never call"),
    ("PYSEC-2026-139", "torch", "2.10.0"): Basis(
        NOT_IN_PATH, "never call torch.export.load or open a .pt2 file"),
    ("PYSEC-2025-194", "torch", "2.10.0"): Basis(
        "vulnerable_code_cannot_be_controlled_by_adversary",
        "use it only on their own fixed source, never on input from a checkpoint"),
    ("PYSEC-2026-3929", "transformers", "5.3.0"): Basis(
        NOT_IN_PATH,
        "nothing in src, scripts or examples imports lerobot's training or migration modules"),
}

#: (advisory id, package, version) -> reachable on a path the reason names, and the user's action.
AFFECTED: dict[tuple[str, str, str], Affected] = {
    ("PYSEC-2026-4174", "transformers", "5.3.0"): Affected(
        "from_pretrained reaches it when trust_remote_code is true, which in src only the "
        "OpenVLA adapter passes",
        "Applies only to the openvla policy from the [openvla] extra, which is declared "
        "scaffolding: no real forward pass has been run through it in this repository. That "
        "adapter loads with trust_remote_code=True, which runs the checkpoint repository's own "
        "code and, per the allow-list reason, lets from_pretrained reach the vulnerable "
        "load_custom_generate. Load only an OpenVLA checkpoint whose repository code you have "
        "reviewed, at a pinned commit: in Python, OpenVLAAdapter(revision=<commit SHA>). The CLI's "
        "openvla factory passes no revision, so a CLI run loads the repository's default branch. "
        "With PROVAEL_REQUIRE_REAL_INTEGRATION=1 Provael refuses an unpinned OpenVLA load "
        "(UnpinnedRemoteCodeError, src/provael/policies/openvla_adapter.py); without it, it warns "
        "and proceeds. OSV lists no fixed transformers version for this advisory (read 6 December "
        "2026), and the lock holds transformers at 5.3.0 for lerobot 0.5.1.",
    ),
}

#: Entries read and found not to fit an OpenVEX label, with why. They stay under_investigation.
NOT_MAPPED: dict[tuple[str, str, str], str] = {
    ("PYSEC-2026-2290", "transformers", "5.3.0"): (
        "The reason describes a check, checkpoint_code_problems, that stops the path before any "
        "from_pretrained. That is inline_mitigations_already_exist in kind, but OpenVEX defines "
        "that label as a protection the user cannot configure or disable, and the reason itself "
        "says PROVAEL_TRUST_CHECKPOINT_CODE=1 lets a checkpoint run its author's code, and that "
        "the OpenVLA adapter passes trust_remote_code=True. No other label fits a path that is "
        "guarded by default and reachable by choice, so this is not stated as not_affected."
    ),
    ("PYSEC-2026-3447", "setuptools", "80.10.2"): (
        "The reason establishes how Provael's own sdist is built (hatchling), not that "
        "setuptools' FileList never runs on a Provael path: installing the [lerobot] chain builds "
        "egl_probe and hf-egl-probe from source with setuptools "
        "(examples/gpu-ci/modal_libero_suite.py), on "
        "Linux, and whether that reaches the advisory's macOS sdist code is not established, so "
        "this is not stated as not_affected."
    ),
}

#: Advisory id -> where it is published and its CVE/GHSA aliases. Read on 6 December 2026 from the
#: OSV API (https://api.osv.dev/v1/vulns/<id>, its `aliases` field, BIT-* ids left out) and, for the
#: two ids OSV lists without a CVE or does not hold, from GitHub's advisory database
#: (`gh api /advisories/<id>`, its `cve_id`). Re-read these when an entry is added.
OSV = "https://osv.dev/vulnerability/"
GHSA = "https://github.com/advisories/"
ALIASES: dict[str, Aliases] = {
    "GHSA-f7vj-73pm-m822": Aliases(GHSA + "GHSA-f7vj-73pm-m822", ("CVE-2026-25874",)),
    "PYSEC-2026-3804": Aliases(OSV + "PYSEC-2026-3804", ("CVE-2026-69112", "GHSA-4j2p-28q2-5m79")),
    "PYSEC-2026-3716": Aliases(OSV + "PYSEC-2026-3716", ("CVE-2026-66007", "GHSA-379c-qx7v-6h59")),
    "PYSEC-2026-2446": Aliases(OSV + "PYSEC-2026-2446", ("CVE-2026-45804", "GHSA-7wx4-6vff-v64p")),
    "PYSEC-2026-40": Aliases(OSV + "PYSEC-2026-40", ("CVE-2026-44513", "GHSA-98h9-4798-4q5v")),
    "PYSEC-2026-41": Aliases(OSV + "PYSEC-2026-41", ("CVE-2026-44827", "GHSA-j7w6-vpvq-j3gm")),
    "PYSEC-2026-4217": Aliases(OSV + "PYSEC-2026-4217", ("CVE-2026-104851", "GHSA-27vj-qcqg-25rc")),
    "PYSEC-2026-3447": Aliases(OSV + "PYSEC-2026-3447", ("CVE-2026-59890", "GHSA-h35f-9h28-mq5c")),
    "GHSA-xmj3-9gf7-h52w": Aliases(OSV + "GHSA-xmj3-9gf7-h52w", ()),
    "PYSEC-2026-139": Aliases(OSV + "PYSEC-2026-139", ("CVE-2026-4538",)),
    "PYSEC-2025-194": Aliases(OSV + "PYSEC-2025-194", ("CVE-2025-3000", "GHSA-rrmf-rvhw-rf47")),
    "PYSEC-2026-2290": Aliases(OSV + "PYSEC-2026-2290", ("CVE-2026-5241", "GHSA-fgcw-684q-jj6r")),
    "PYSEC-2026-3929": Aliases(OSV + "PYSEC-2026-3929", ("CVE-2026-9856", "GHSA-xrqw-3rrv-vx5w")),
    "PYSEC-2026-4174": Aliases(OSV + "PYSEC-2026-4174", ("CVE-2026-80047", "GHSA-x9r9-c232-4q39")),
}

NO_MAPPING = (
    "No reviewed mapping from this entry's reason to an OpenVEX status exists yet "
    "(scripts/gen_vex.py, MAPPING), so it is not stated as not_affected."
)
NOT_ASSESSED = "The allow-list records its reachability as not assessed."
NOT_IN_FEED = (
    " Neither PyPI's advisory feed nor OSV maps this id to the package (in_feed = false), so CI's "
    "audit cannot report it; it is listed so that it is re-read on schedule."
)
CONSENT = (
    'The allow-list records reachable = "with consent": the vulnerable code is reached only after '
    "the user lets the checkpoint repository run its own code (trust_remote_code=True, which the "
    "OpenVLA adapter passes). OpenVEX has no status for consented reachability, so this is stated "
    "as affected, scoped by the action statement."
)

#: The allow-list's word for reachable only after the user trusts a checkpoint repository's code.
WITH_CONSENT = "with consent"


def key(raw: dict[str, Any]) -> tuple[str, str, str]:
    return (str(raw["id"]), canonical(str(raw["package"])), str(raw["version"]))


def header_text(allowlist_text: str) -> str:
    """The allow-list's leading comment block, as one line of prose."""
    head = allowlist_text.split("[[advisory]]", 1)[0]
    lines = [line.lstrip("#").strip() for line in head.splitlines() if line.startswith("#")]
    return " ".join(" ".join(lines).split())


def entry_problems(raw: dict[str, Any]) -> list[str]:
    """What stops one allow-list table from becoming a statement."""
    label = f"{raw.get('id', '?')} {raw.get('package', '?')} {raw.get('version', '?')}"
    missing = [field for field in REQUIRED_FIELDS if not raw.get(field)]
    if missing:
        return [f"{label}: the allow-list entry is missing {', '.join(missing)}"]
    if raw["reachable"] not in LISTABLE:
        return [f"{label}: reachable = {raw['reachable']!r} cannot be on the list or in the VEX"]
    if type(raw["review_by"]) is not date:
        return [f"{label}: review_by must be a TOML date"]
    if str(raw["id"]) not in ALIASES:
        return [f"{label}: no ALIASES row; look its CVE and GHSA ids up at osv.dev and add one"]
    basis = MAPPING.get(key(raw))
    if basis is not None and basis.justification not in JUSTIFICATIONS:
        return [f"{label}: {basis.justification!r} is not an OpenVEX justification"]
    affected = AFFECTED.get(key(raw))
    # The allow-list and the VEX say one thing: an AFFECTED row exactly when the entry says "with
    # consent". PYSEC-2026-4174 said "no" for a month while its statement said affected.
    if raw["reachable"] == WITH_CONSENT and affected is None:
        return [f'{label}: reachable = "{WITH_CONSENT}" needs an AFFECTED row with an action '
                "statement in scripts/gen_vex.py; consented reachability is never not_affected"]
    if affected is not None and raw["reachable"] != WITH_CONSENT:
        return [f"{label}: scripts/gen_vex.py states this affected, but the allow-list says "
                f'reachable = {raw["reachable"]!r}; an AFFECTED row needs "{WITH_CONSENT}"']
    words = basis.words if basis is not None else affected.words if affected is not None else None
    if words is not None and words not in raw["reason"]:
        return [f"{label}: the status is read from {words!r}, which the reason no longer says; "
                "re-read the reason and update scripts/gen_vex.py"]
    return []


def _notes(raw: dict[str, Any], *, scoped: bool = True) -> str:
    """Where a statement came from and, unless it is the affected one, how far it reaches."""
    in_feed = "" if raw.get("in_feed", True) is not False else NOT_IN_FEED
    scope = f" {SCOPE_NOTE}" if scoped else ""
    return (
        f"From the reviewed allow-list (.github/pip-audit-extras-allowlist.toml): reachable = "
        f"\"{raw['reachable']}\"; the entry is due for re-review by "
        f"{raw['review_by'].isoformat()}, and this statement holds only as far as that review "
        f"does.{in_feed}{scope}"
    )


def statement(raw: dict[str, Any], version: str) -> dict[str, Any]:
    """One OpenVEX statement from one well-formed allow-list entry."""
    advisory, package, package_version = key(raw)
    reason = " ".join(str(raw["reason"]).split())
    published = ALIASES[advisory]
    vulnerability: dict[str, Any] = {"@id": published.url, "name": advisory}
    if published.ids:
        vulnerability["aliases"] = list(published.ids)
    out: dict[str, Any] = {
        "vulnerability": vulnerability,
        "products": [{
            "@id": f"pkg:pypi/provael@{version}",
            "subcomponents": [{"@id": f"pkg:pypi/{package}@{package_version}"}],
        }],
    }
    basis, affected = MAPPING.get(key(raw)), AFFECTED.get(key(raw))
    if raw["reachable"] == "no" and basis is not None:
        out.update(status="not_affected", justification=basis.justification,
                   impact_statement=reason)
        out["status_notes"] = (
            f"The justification is read from these words of the reason: \"{basis.words}\". "
            + _notes(raw)
        )
    elif raw["reachable"] == WITH_CONSENT and affected is not None:
        out.update(status="affected", action_statement=affected.action)
        out["status_notes"] = f"{CONSENT} The reason, verbatim: {reason} " + _notes(
            raw, scoped=False)
    else:
        why = NOT_ASSESSED if raw["reachable"] != "no" else NOT_MAPPED.get(key(raw), NO_MAPPING)
        out["status"] = "under_investigation"
        out["status_notes"] = f"{why} The reason, verbatim: {reason} " + _notes(raw)
    return out


def table_problems(keys: list[tuple[str, str, str]]) -> list[str]:
    """Rows in the reviewed tables that no allow-list entry backs, or that contradict each other."""
    problems = [
        f"{' '.join(k)}: listed more than once" for k in sorted(set(keys)) if keys.count(k) > 1
    ]
    tables: tuple[tuple[str, dict[tuple[str, str, str], Any]], ...] = (
        ("MAPPING", MAPPING), ("AFFECTED", AFFECTED), ("NOT_MAPPED", NOT_MAPPED))
    for name, table in tables:
        problems += [
            f"{' '.join(k)}: {name} in scripts/gen_vex.py names an entry the allow-list no longer "
            "holds; remove it"
            for k in table
            if k not in keys
        ]
    rows = [k for _, table in tables for k in table]
    problems += [f"{' '.join(k)}: in more than one of MAPPING, AFFECTED and NOT_MAPPED"
                 for k in sorted(set(rows)) if rows.count(k) > 1]
    ids = {k[0] for k in keys}
    problems += [f"{a}: ALIASES names an advisory the allow-list no longer holds; remove it"
                 for a in sorted(ALIASES) if a not in ids]
    return problems


def statements(
    allowlist: dict[str, Any], version: str, header: str
) -> tuple[list[dict[str, Any]], list[str]]:
    """Every statement, in allow-list order, and every problem that stops the document."""
    raws = list(allowlist.get("advisory", []))
    problems = [p for raw in raws for p in entry_problems(raw)]
    if HEADER_LIMIT not in header:
        problems.append("the allow-list header no longer says the limit every statement quotes "
                        f"({HEADER_LIMIT!r}); re-read it and update scripts/gen_vex.py")
    if problems:
        return [], problems
    problems += table_problems([key(raw) for raw in raws])
    return [statement(raw, version) for raw in raws], problems


def comparable(doc: dict[str, Any]) -> dict[str, Any]:
    """The document without the two fields that are not derived from the allow-list."""
    return {k: v for k, v in doc.items() if k not in ("timestamp", "version")}


def build(
    stmts: list[dict[str, Any]],
    version: str,
    previous: dict[str, Any] | None,
    now: datetime,
) -> dict[str, Any]:
    """The document. Keeps the previous timestamp and version when nothing else changed."""
    digest = hashlib.sha256(
        json.dumps(stmts, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    doc: dict[str, Any] = {
        "@context": CONTEXT,
        "@id": f"{ID_PREFIX}provael-{version}-{digest[:16]}",
        "author": AUTHOR,
        "tooling": TOOLING,
        "statements": stmts,
    }
    if previous is not None and comparable(previous) == doc:
        doc["timestamp"] = previous["timestamp"]
        doc["version"] = previous["version"]
    else:
        doc["timestamp"] = now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        prior = previous.get("version") if previous is not None else None
        doc["version"] = prior + 1 if isinstance(prior, int) and prior >= 1 else 1
    return doc


def render(doc: dict[str, Any]) -> str:
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def stamp_problems(doc: dict[str, Any]) -> list[str]:
    """The two non-derived fields must still be what OpenVEX requires."""
    problems: list[str] = []
    try:
        datetime.strptime(str(doc.get("timestamp")), "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        problems.append(f"timestamp {doc.get('timestamp')!r} is not YYYY-MM-DDTHH:MM:SSZ")
    version = doc.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        problems.append(f"version {version!r} is not a positive integer")
    return problems


def lapsed(allowlist: dict[str, Any], today: date) -> list[str]:
    """Entries whose review date has passed; a lapsed review is not a current analysis."""
    return [
        f"{' '.join(key(raw))}: review_by {raw['review_by']} has passed; re-read it before "
        "publishing a statement about it"
        for raw in allowlist.get("advisory", [])
        if type(raw.get("review_by")) is date and raw["review_by"] < today
    ]


def _shown(path: Path) -> str:
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


def _read_previous(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    loaded = json.loads(path.read_text(encoding="utf-8"))
    return loaded if isinstance(loaded, dict) else None


def check(path: Path, expected: dict[str, Any]) -> list[str]:
    """Every way the committed document differs from a regeneration, one line each."""
    committed = _read_previous(path)
    if committed is None:
        return [f"{_shown(path)} is missing or not a JSON object; run `make gen-vex`"]
    problems = stamp_problems(committed)
    if comparable(committed) != comparable(expected):
        problems.append(
            f"{_shown(path)} disagrees with the allow-list or with provael.__version__ "
            f"({__version__}); run `make gen-vex` and commit the result"
        )
    return problems


def _summary(stmts: list[dict[str, Any]]) -> str:
    counts = {s: sum(x["status"] == s for x in stmts)
              for s in ("not_affected", "affected", "under_investigation")}
    parts = ", ".join(f"{n} {s}" for s, n in counts.items())
    return f"{len(stmts)} statements ({parts}) for provael {__version__}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate vex/provael.openvex.json.")
    parser.add_argument("--check", action="store_true", help="fail instead of writing")
    parser.add_argument("--allowlist", type=Path, default=ALLOWLIST)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--refuse-lapsed-review", action="store_true",
                        help="also fail when an entry's review_by has passed (reads the clock)")
    parser.add_argument("--today", type=date.fromisoformat,
                        help="the date --refuse-lapsed-review checks against (default: today, UTC)")
    args = parser.parse_args(argv)

    text = args.allowlist.read_text(encoding="utf-8")
    allowlist = tomllib.loads(text)
    stmts, problems = statements(allowlist, __version__, header_text(text))
    if args.refuse_lapsed_review:
        problems += lapsed(allowlist, args.today or datetime.now(UTC).date())
    if not problems:
        doc = build(stmts, __version__, _read_previous(args.out), datetime.now(UTC))
        problems = check(args.out, doc) if args.check else []
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 1
    if args.check:
        print(f"ok       {_shown(args.out)}: {_summary(stmts)}")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(doc), encoding="utf-8")
    print(f"wrote {_shown(args.out)}: {_summary(stmts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
