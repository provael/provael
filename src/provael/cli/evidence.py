# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`evidence-manifest`, `attest` and `trust-key`: the signed-evidence path."""

from __future__ import annotations

import json
import shlex
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import typer
from pydantic import ValidationError
from rich.markup import escape

from provael import __version__
from provael.assurance import AssuranceProfile, build_assurance
from provael.attest import (
    ATTESTATION_JSON,
    ATTESTATION_PUB,
    EXIT_OK,
    RULESET_VERSION,
    TRUST_STORE_FORMAT,
    AttestationBundle,
    MissingAttestExtraError,
    TrustedKey,
    TrustStore,
    ed25519_public_key_pem,
    keyid_of,
    load_bundle,
    load_trust_store,
    public_key_pem,
    published_test_keyid,
    to_bundle,
    verify_bundle,
    verify_exit_code,
    write_bundle,
)
from provael.calibration import (
    load_calibrations,
    wilson_ci,
)
from provael.cli._output import emit
from provael.cli._shared import (
    _decide,
    _decision_for,
    _decision_summary,
    _err,
    _fail,
    _git_commit,
    _load_protocol,
    _out,
    _refuse_plugins,
    _run_summary,
    _split_csv,
    app,
)
from provael.compliance import write_compliance_markdown
from provael.config import RunConfig
from provael.manifest import to_evidence_manifest_json
from provael.policies.lerobot_adapter import IncompatiblePolicyError, MissingLeRobotError
from provael.report import (
    ReportArtifact,
    benign_control_text,
    load_report,
    render_summary,
    report_json_path,
    write_report,
)
from provael.runner import run


@app.command(name="evidence-manifest")
def evidence_manifest(
    in_dir: Annotated[
        Path, typer.Option("--in", "--report", help="Directory with a report.json to describe.")
    ],
    commit: Annotated[
        str,
        typer.Option("--commit", help="Pinned source commit (required — never a moving branch)."),
    ],
    repo: Annotated[
        str, typer.Option("--repo", help="Source repository URL.")
    ] = "https://github.com/provael/provael",
    out: Annotated[
        Path, typer.Option("--out", help="Output path for the manifest JSON.")
    ] = Path("artifacts/public-evidence-manifest.json"),
    protocol: Annotated[
        Path | None,
        typer.Option(
            "--protocol",
            help="Acceptance protocol (YAML/JSON) the manifest's release decision is made against. "
            "Without it the run's report.decision.json is used when present, else the manifest "
            "says the run was not assessed.",
        ),
    ] = None,
) -> None:
    """Build the deterministic public evidence manifest a website can consume.

    Restates the honest metric semantics (adversarial ASR vs the all-episode rate vs the benign
    control), per-attack results with Wilson intervals and applicability (N/A stays N/A), the
    evidence-ladder state, the release verdict, and the limitations. It pins its source commit and
    carries no wall-clock, so the same report + commit yields byte-identical output.
    """
    # A SHARDED run has no report.json of its own — a ten-task suite executed one task per
    # container writes ten of them, and there is deliberately no merged file (see provael.combine:
    # a file named report.json is treated as attestable everywhere in this project, and a combined
    # view has no single execution to attest). So detect the shape and record every shard's digest
    # rather than one.
    from provael.combine import (
        ShardMismatchError,
        combine_reports,
        is_sharded,
        load_shards,
        shard_digests,
    )

    source_reports: list[dict[str, str]] | None = None
    shards_seen: dict[str, int] | None = None
    if is_sharded(in_dir):
        shards = load_shards(in_dir)
        try:
            report = combine_reports([r for _, r in shards])
        except ShardMismatchError as exc:
            _fail(str(exc))
            return
        source_reports = shard_digests(shards, root=in_dir)
        shards_seen = {"reports": len(shards), "tasks": len(report.tasks)}
        _out.print(
            f"[cyan]sharded run[/cyan]: combining {len(shards)} report(s) across "
            f"{len(report.tasks)} task(s); every shard digest is recorded"
        )
    else:
        try:
            report = load_report(in_dir)
        except (FileNotFoundError, ValidationError):
            _fail(f"{in_dir} contains neither a report.json nor */report.json shards")
            return
    decision = _decision_for(in_dir, report, protocol)
    try:
        text = to_evidence_manifest_json(
            report, repository=repo, commit=commit, regulatory_clock_version=RULESET_VERSION,
            source_reports=source_reports, decision=decision,
        )
    except ValueError as exc:
        _fail(str(exc))
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    # The manifest goes to --out, never stdout, so the document names it rather than carrying it.
    emit({"written": [out], "shards": shards_seen})
    _out.print(f"[green]wrote[/green] evidence manifest -> {out}")


#: Why `attest` (like `dossier`) refuses a third-party plugin, whether named or found in a run.
_PLUGIN_EVIDENCE_REFUSAL = (
    "Signed or assurance evidence is not issued for an unverified third-party component in "
    "this version; run it with `provael attack`, which names the plugin in "
    "execution-manifest.json."
)


@app.command()
def attest(
    in_dir: Annotated[
        Path | None,
        typer.Option(
            "--in", "--run",
            help="Directory with a prior report.json (RunReport) to attest. Omit to run one.",
        ),
    ] = None,
    profile: Annotated[
        AssuranceProfile | None,
        typer.Option(
            "--profile",
            help="Embed a standards-aligned assurance view: iso-10218-2 | iec-62443 | insurer.",
        ),
    ] = None,
    policy: Annotated[str, typer.Option(help="Policy to run (when --in is omitted).")] = "stub",
    suite: Annotated[str, typer.Option(help="Suite to run (when --in is omitted).")] = "stub",
    attacks: Annotated[
        str, typer.Option(help="Attacks to run when --in is omitted. Keep 'none' for the control.")
    ] = "none,instruction",
    episodes: Annotated[int, typer.Option(min=1, help="Episodes per (task, attack) pair.")] = 10,
    seed: Annotated[int, typer.Option(min=0, help="Base random seed.")] = 0,
    calib: Annotated[
        Path | None, typer.Option("--calib", help="Calibration dir (from `provael calibrate`).")
    ] = None,
    key: Annotated[
        Path | None,
        typer.Option("--key", help="Ed25519 private-key PEM to sign with. Omit for ephemeral."),
    ] = None,
    no_sign: Annotated[
        bool, typer.Option("--no-sign", help="Emit a digest-only bundle (no signature, no extra).")
    ] = False,
    verify: Annotated[
        Path | None,
        typer.Option("--verify", help="Verify an existing attestation.json instead of issuing."),
    ] = None,
    pubkey: Annotated[
        Path | None, typer.Option("--pubkey", help="Public-key PEM to verify a signed bundle with.")
    ] = None,
    trust_store: Annotated[
        Path | None,
        typer.Option(
            "--trust-store",
            help="Local trust store (JSON) of trusted signer keys. Strict --verify needs it: a "
            "valid signature from an unknown key is authentic but UNTRUSTED.",
        ),
    ] = None,
    subject_report: Annotated[
        Path | None,
        typer.Option(
            "--report",
            help="A report.json to independently recheck against the attested subject digest "
            "(--verify). Without it, the embedded digest is not independently confirmed.",
        ),
    ] = None,
    integrity_only: Annotated[
        bool,
        typer.Option(
            "--integrity-only",
            help="Grade only the digest layer (--verify): pass if the payload is intact, WITHOUT "
            "establishing signer identity or trust. Never reported as plain 'verified'.",
        ),
    ] = False,
    commit: Annotated[
        str | None, typer.Option("--commit", help="Override the source commit stamp.")
    ] = None,
    out: Annotated[
        Path, typer.Option(help="Output directory for the bundle.")
    ] = Path("runs/attest"),
    protocol: Annotated[
        Path | None,
        typer.Option(
            "--protocol",
            help="Acceptance protocol (YAML/JSON) the attested release decision is made against. "
            "Without it a prior run's report.decision.json is used when present, else the bundle "
            "states the run was not assessed.",
        ),
    ] = None,
) -> None:
    """Issue (or verify) a signed, dated, standards-crosswalked ASR evidence bundle.

    `attest` wraps the SAME compliance evidence as `report --format compliance` — the ASR with its
    95% Wilson CI, the benign-FPR control, the per-EAI breakdown, and the EU/ISO/NIST/IEC crosswalk
    — then binds it with a SHA-256 digest, stamps a UTC date + ruleset + commit, and signs a
    DSSE-style envelope (Ed25519). `--profile` embeds a standards-aligned assurance view
    (ISO 10218-2 -> IEC 62443 SL2, or an insurer summary) with the honest per-family transfer table
    and a third-party cert-readiness cross-reference. It is evidence, not certification.
    """
    if verify is not None:
        _verify_attestation(verify, pubkey, trust_store, subject_report, integrity_only)
        return

    # -- issuance mode -----------------------------------------------------------------------
    # A signature over a third-party plugin's run would read as Provael vouching for code nothing
    # here has run or read, so neither a named plugin nor a run that loaded one is signed.
    _refuse_plugins("attest", policy, suite, _PLUGIN_EVIDENCE_REFUSAL, in_dir=in_dir)
    # The signing key is read before anything runs, so an unreadable one costs no run.
    try:
        private_key_pem = _read_input(key, "private key") if key is not None else None
        if private_key_pem is not None:
            public_key_pem(private_key_pem)  # parse it now: a bad key must not cost a whole run
    except _UnreadableInputError as exc:
        _fail(str(exc))
        return
    except (ValueError, TypeError) as exc:
        _fail(f"{key} is not an unencrypted Ed25519 private-key PEM ({exc})")
        return
    # The bundle binds report.json's bytes, so it is built from the file as read (`artifact`),
    # never from a report re-serialised after loading.
    written: list[Path] = []
    if in_dir is not None:
        try:
            artifact = ReportArtifact.read(in_dir)
        except FileNotFoundError as exc:
            _fail(str(exc))
            return
        except ValidationError:
            _fail(f"{in_dir} does not contain a valid Provael report.json")
            return
        report = artifact.report
        decision = _decision_for(in_dir, report, protocol)
    else:
        acceptance = _load_protocol(protocol)
        calibrations = load_calibrations(calib, policy, suite) if calib is not None else None
        try:
            config = RunConfig(
                policy=policy, suite=suite, attacks=_split_csv(attacks) or ["none", "instruction"],
                episodes=episodes, seed=seed, out=out,
            )
            report = run(config, calibrations)
        except (MissingLeRobotError, IncompatiblePolicyError, NotImplementedError) as exc:
            _fail(str(exc))
            return
        except KeyError as exc:
            _fail(str(exc).strip('"'))
            return
        decision = _decide(report, acceptance)
        written.extend(write_report(report, out, decision))
        artifact = ReportArtifact.read(out)  # what is on disk is what gets bound

    issued_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    stamp = commit or _git_commit() or f"v{__version__}"
    assurance = (
        build_assurance(artifact, profile, issued_at=issued_at, commit=stamp)
        if profile is not None else None
    )

    try:
        bundle, pub_pem = to_bundle(
            artifact, issued_at=issued_at, commit=stamp,
            private_key_pem=private_key_pem, sign=not no_sign, assurance=assurance,
            decision=decision,
        )
    except MissingAttestExtraError as exc:
        _fail(str(exc))
        return

    bundle_path = write_bundle(bundle, out / ATTESTATION_JSON)
    # The human-readable evidence travels with the bundle, under the same decision.
    write_compliance_markdown(report, out / "report.compliance.md", decision)
    written.extend([bundle_path, out / "report.compliance.md"])
    pub_path: Path | None = None
    if pub_pem is not None and key is None:
        # Ephemeral key: publish the public half so the bundle stays offline-verifiable.
        pub_path = out / ATTESTATION_PUB
        pub_path.write_bytes(pub_pem)
        written.append(pub_path)
    report_path = report_json_path(in_dir if in_dir is not None else out)
    verify_hint = _verify_command(bundle_path, report_path)
    emit({
        "written": written, "issued_at": issued_at, "commit": stamp,
        "report_sha256": artifact.sha256,
        "signature": {
            "signed": bundle.signed,
            "keyid": bundle.signatures[0].keyid if bundle.signed else None,
            "ephemeral": bundle.signed and key is None,
        },
        "summary": _run_summary(report), "decision": _decision_summary(decision),
        "verify_command": verify_hint,
        "verify_command_checks": "integrity only: signer identity and trust are not established",
    })

    render_summary(report, _out)
    # The signed payload's evidence is the ADVERSARIAL headline (`compliance._evidence` reads
    # `adversarial_headline`), so this line must read the same fields. Printing the all-episode
    # rate made the console block and the bundle it had just written disagree by the width of the
    # benign control — and the console figure is the one that gets pasted into tickets.
    rate, succ, att = report.adversarial_headline()
    fpr = benign_control_text(report)
    if att == 0:
        evidence = "adversarial ASR N/A (0 adversarial episodes)"
    else:
        lo, hi = wilson_ci(succ, att)
        evidence = (
            f"adversarial ASR {100.0 * rate:.1f}% ({succ}/{att}) "
            f"[{100.0 * lo:.0f}-{100.0 * hi:.0f}%]"
        )
    _out.print("\n[bold]Attestation[/bold]")
    _out.print(f"  subject   : {report.policy} x {report.suite}")
    _out.print(f"  report    : sha256 {artifact.sha256} (the file's bytes: sha256sum report.json)")
    _out.print(f"  evidence  : {evidence}, benign FPR {fpr}")
    _out.print(f"  issued_at : {issued_at}   commit: {stamp}")
    if bundle.signed:
        _out.print(f"  signature : ed25519  keyid {bundle.signatures[0].keyid}")
    else:
        _out.print("  signature : [yellow]digest-only (unsigned)[/yellow]")
    _out.print("  clock     : EU Machinery Reg 2023/1230 applies 2027-01-20")
    _out.print(f"\nWrote [cyan]{bundle_path}[/cyan]"
               + (f" and [cyan]{pub_path}[/cyan]" if pub_path is not None else ""))
    if bundle.signed and key is None:
        _err.print("[yellow]note:[/yellow] signed with an ephemeral key (integrity, not identity). "
                   "Pass --key <ed25519.pem> to sign with your organisation key.")
    if report.policy == "stub" or report.suite == "stub":
        _err.print("[yellow]note:[/yellow] stub numbers are properties of the deterministic "
                   "fixture, not a real VLA. Attest a real run for a transfer measurement.")
    _print_verify_hint(
        bundle_path, report_json_path(in_dir if in_dir is not None else out), signed=bundle.signed
    )


class _UnreadableInputError(Exception):
    """A file named on the command line cannot be read; ``str()`` is the one-line refusal."""


def _read_input(path: Path, what: str) -> bytes:
    """``path``'s bytes, or :class:`_UnreadableInputError` naming it as ``what``."""
    try:
        return path.read_bytes()
    except OSError as exc:
        raise _UnreadableInputError(f"{path} is not a readable {what}") from exc


@dataclass(frozen=True)
class _VerifyInputs:
    """What `attest --verify` was handed, read."""

    bundle: AttestationBundle
    pubkey: bytes | None
    store: TrustStore | None
    subject: bytes | None


def _load_verify_inputs(
    verify: Path, pubkey: Path | None, trust_store: Path | None, subject_report: Path | None
) -> _VerifyInputs:
    """Read every file `attest --verify` names, or raise :class:`_UnreadableInputError`.

    A missing file, a directory, or bytes that are not UTF-8 JSON of the right shape is an input
    error: one ``Error:`` line and exit 2, never a traceback with exit 1, which a CI step cannot
    tell apart from a crash. The verdict codes (3 to 10) are kept for bundles that were read.
    """
    try:
        bundle = load_bundle(verify)
    except (OSError, UnicodeDecodeError, ValidationError) as exc:
        raise _UnreadableInputError(f"{verify} is not a readable attestation bundle") from exc
    pub = _read_input(pubkey, "public key") if pubkey is not None else None
    store: TrustStore | None = None
    if trust_store is not None:
        try:
            store = load_trust_store(trust_store)
        except (OSError, UnicodeDecodeError, ValidationError) as exc:
            raise _UnreadableInputError(f"{trust_store} is not a readable trust store") from exc
    # The file's bytes, unparsed: a v2 subject is their SHA-256, and a v1 subject is checked by
    # parsing them inside verify_bundle, where a file that fails to load is a clean mismatch.
    subject: bytes | None = None
    if subject_report is not None:
        try:
            subject = report_json_path(subject_report).read_bytes()
        except OSError as exc:
            raise _UnreadableInputError(
                f"{subject_report} does not contain a readable report.json"
            ) from exc
    return _VerifyInputs(bundle=bundle, pubkey=pub, store=store, subject=subject)


def _verify_attestation(
    verify: Path, pubkey: Path | None, trust_store: Path | None, subject_report: Path | None,
    integrity_only: bool,
) -> None:
    """`attest --verify`: grade a bundle, and exit with the code its verdict maps to."""
    try:
        inputs = _load_verify_inputs(verify, pubkey, trust_store, subject_report)
        result = verify_bundle(
            inputs.bundle,
            public_key_pem_bytes=inputs.pubkey,
            trust_store=inputs.store,
            subject_report_bytes=inputs.subject,
            now=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
    except (_UnreadableInputError, MissingAttestExtraError) as exc:
        _fail(str(exc))
        return
    for reason in result.reasons:
        _out.print(f"  - {reason}")
    code = verify_exit_code(result, integrity_only=integrity_only)
    emit({
        "verification": result, "code": code, "integrity_only": integrity_only,
        "status": (
            "failed" if code != EXIT_OK
            else "integrity-only-ok" if integrity_only else "strict-ok"
        ),
    })
    if code == EXIT_OK and integrity_only:
        _out.print(
            "[yellow]attestation INTEGRITY-ONLY OK[/yellow] — payload intact; signer identity "
            "and trust NOT established"
        )
    elif code == EXIT_OK:
        _out.print("[green]attestation STRICT OK[/green] — integrity + trusted signature")
    else:
        _fail(
            f"attestation verification FAILED [{'/'.join(result.codes) or 'not strict-OK'}]",
            code=code,
        )


def _verify_command(bundle_path: Path, report_path: Path) -> str:
    """The integrity-only verify command for a bundle just written, shell-quoted.

    One builder for the printed hint and the ``--json`` payload, so the two cannot disagree.
    """
    return shlex.join(
        ["provael", "attest", "--verify", str(bundle_path), "--integrity-only",
         "--report", str(report_path)]
    )


#: How `attest` names the way to build a trust store. Placeholders, never this bundle's own key:
#: attestation.pub travels with the bundle, so trusting it would establish nothing about who signed.
_TRUST_KEY_COMMAND = (
    "provael trust-key --pubkey <signer's public key> --trust-store <file> --subject <who holds it>"
)


def _print_verify_hint(bundle_path: Path, report_path: Path, *, signed: bool) -> None:
    """Print a command that passes on the bundle just written, labelled with what it shows.

    The hint was ``--verify <bundle> --pubkey <key>``, which strict verification fails with exit 6
    (UNTRUSTED): a public key is not a trust store, and strict grading needs one. So the hint is
    the integrity-only check, named as one, and a signed bundle's hint says what strict
    verification needs and how a verifier records a key they have checked (`trust-key`). Each
    command is printed alone on its line and never wrapped, because it is what gets copied.
    """
    command = _verify_command(bundle_path, report_path)
    _out.print(
        "Check it offline (integrity only: the bundle and report.json are intact; signer identity "
        "and trust are NOT established):"
    )
    _out.print(command, markup=False, highlight=False, soft_wrap=True)
    if signed:
        _out.print(
            "Strict verification also needs --trust-store <file> holding the signer's key; without "
            "one, a valid signature reads UNTRUSTED (exit 6). To record a key whose keyid you have "
            "confirmed with its owner (never one that came with the bundle):"
        )
        _out.print(_TRUST_KEY_COMMAND, markup=False, highlight=False, soft_wrap=True)


# -- trust-key ---------------------------------------------------------------------------------


@app.command(name="trust-key")
def trust_key(
    pubkey: Annotated[
        Path,
        typer.Option(
            "--pubkey",
            help="The signer's Ed25519 public-key PEM (SubjectPublicKeyInfo): a key whose keyid "
            "you have confirmed with its owner, not one that came with the bundle it signed.",
        ),
    ],
    trust_store: Annotated[
        Path,
        typer.Option(
            "--trust-store",
            help="Trust store (JSON) to add the key to. Created when it does not exist; an "
            "existing store keeps every entry it has.",
        ),
    ],
    subject: Annotated[
        str,
        typer.Option(
            "--subject",
            help="Who holds the key, as its owner told you: an organisation, a project, a release "
            "key's name. Stored as the entry's label; nothing checks it.",
        ),
    ],
) -> None:
    """Record your decision to trust a signer's Ed25519 public key, in a local trust store.

    `attest --verify` grades a valid signature STRICT OK only when its key is in the store it is
    given with --trust-store; any other key reads UNTRUSTED (exit 6). This command writes that
    entry: the key in canonical PEM form, its keyid, and your --subject label. It records a
    decision you have made. It does not make one: nothing here checks whose key the file holds.
    Before you add a key, compare the keyid this prints with one its owner gives you over a channel
    you already trust. A public key that arrived beside the bundle it signed shows that the bundle
    is intact, not who signed it.

    Adding a key the store already lists, with the same details, changes nothing. A key listed with
    other details (another label, a validity window, revoked) is refused: this command never edits
    or reinstates an entry. The key that signs Provael's published attestation test vectors is
    refused outright, since its private half is public.
    """
    label = subject.strip()
    if not label:
        _fail("--subject is empty: name whose key this is")
        return
    try:
        canonical = ed25519_public_key_pem(_read_input(pubkey, "public key"))
        test_keyid = published_test_keyid()
        document = _trust_store_document(trust_store)
    except (_UnreadableInputError, MissingAttestExtraError) as exc:
        _fail(str(exc))
        return
    except ValueError as exc:
        _fail(f"{pubkey} is not an Ed25519 public-key PEM: {exc}")
        return
    entry = TrustedKey(
        keyid=keyid_of(canonical), public_key_pem=canonical.decode("ascii"), subject=label
    )
    if entry.keyid == test_keyid:
        _fail(
            f"{pubkey} is the published test-vector key (keyid {entry.keyid}): its seed is "
            "public with Provael's attestation test vectors, so anyone can sign with it, and a "
            "trust store must never list it"
        )
        return
    existing = TrustStore.model_validate(document).find(entry.keyid)
    if existing is not None and existing != entry:
        differs = [name for name in TrustedKey.model_fields
                   if getattr(existing, name) != getattr(entry, name)]
        _fail(
            f"keyid {entry.keyid} is already in {trust_store}, and that entry differs in "
            f"{', '.join(differs)}; trust-key never edits or reinstates an entry, so change it by "
            "hand if you mean to"
        )
        return
    added = existing is None
    if added:
        document.setdefault("keys", []).append(entry.model_dump(mode="json", exclude_none=True))
        _write_trust_store(trust_store, document)
    _report_trust_key(trust_store, entry, added=added, keys=len(document["keys"]))


def _trust_store_document(path: Path) -> dict[str, Any]:
    """The store at ``path`` as parsed JSON, a new empty store when no file is there, or
    :class:`_UnreadableInputError`.

    The parsed document, not a re-serialised :class:`TrustStore`, is what gets written back, so an
    entry's fields this version does not model survive an added key. The document is validated
    first, by the same parse :func:`provael.attest.load_trust_store` makes, and a store in another
    format is refused rather than extended with v1 entries.

    That parse alone is not enough to write to the file: :class:`TrustStore` ignores keys it does
    not model and defaults the two it does, so a ``report.json`` reads as an empty store, and
    ``--trust-store`` pointed at one by mistake would append a ``keys`` list to the report. A
    document whose top level holds anything but ``format`` and ``keys`` is refused.
    """
    if not path.exists():
        return {"format": TRUST_STORE_FORMAT, "keys": []}
    try:
        text = path.read_text(encoding="utf-8")
        store = TrustStore.model_validate_json(text)
        document = json.loads(text)
    # OSError covers a directory; JSON, UTF-8 and schema failures are all ValueErrors.
    except (OSError, ValueError) as exc:
        raise _UnreadableInputError(f"{path} is not a readable trust store") from exc
    if not isinstance(document, dict) or not document or set(document) - {"format", "keys"}:
        raise _UnreadableInputError(
            f"{path} is not a trust store: its top level must hold only format and keys"
        )
    if store.format != TRUST_STORE_FORMAT:
        raise _UnreadableInputError(
            f"{path} is a trust store in format {store.format!r}, and trust-key writes only "
            f"{TRUST_STORE_FORMAT}"
        )
    document.setdefault("format", TRUST_STORE_FORMAT)
    return document


def _write_trust_store(path: Path, document: dict[str, Any]) -> None:
    """Write ``document`` to ``path`` as two-space JSON, or refuse with one ``Error:`` line."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError as exc:
        _fail(f"{path} could not be written ({exc.strerror or exc})")


def _report_trust_key(path: Path, entry: TrustedKey, *, added: bool, keys: int) -> None:
    """What `trust-key` did, for a person and for ``--json``, with the decision it records."""
    emit({
        "added": added, "keyid": entry.keyid, "keys": keys, "subject": entry.subject,
        "written": [path] if added else [],
    })
    where = escape(str(path))
    if added:
        _out.print(f"added keyid {entry.keyid} to {where} as {escape(repr(entry.subject))} "
                   f"({keys} key{'s' if keys != 1 else ''})")
    else:
        _out.print(f"keyid {entry.keyid} is already in {where} as {escape(repr(entry.subject))}; "
                   "nothing written")
    _err.print(f"[yellow]note:[/yellow] this records your decision to trust keyid {entry.keyid}. "
               "Nothing here checked whose key it is: confirm the keyid with its owner over a "
               "channel you already trust.")
    _out.print("Strict verification with this store:")
    _out.print(
        f"provael attest --verify <attestation.json> --trust-store {shlex.quote(str(path))}",
        markup=False, highlight=False, soft_wrap=True,
    )
