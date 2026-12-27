# The Provael™ open-core promise

**Version 1.1 — 2026-12-26** (first published as 1.0 on 2026-07-23). A durable stewardship
pledge. This page states, plainly and with a date, what will **always** be free in Provael™ and what
is paid — so a team can
adopt the open core without worrying it will be hollowed out later. It complements the technical
[open-core boundary](https://github.com/provael/provael/blob/main/README.md#open-core-boundary-free-vs-paid)
in the README; where the two ever disagree, **the more generous reading of this promise wins.**

## Always free — Apache-2.0, forever

Everything you need to red-team a VLA policy and produce evidence is free, open-source
(Apache-2.0), and runs on a plain CPU with no account and no key:

- The **CLI** and the entire engine (policies, suites, runner, report).
- **Every attack family** — including the EAI03 `backdoor` objective-decoupled trigger *screen*.
  New attack families we ship are free too.
- The **ASR + 95% Wilson CI + benign false-positive control + clean-task-success control**, and
  **predicate calibration**.
- The per-family **transfer-test** (rate + CI + benign-FPR + honest `real-transfer` /
  `stub-validated` label).
- Every **evidence export**: SARIF, OSCAL, AVID, the CycloneDX ML-BOM, and the compliance crosswalk.
- The **GitHub Action** for CI gating.
- The **Embodied AI Security Top 10** — a separate, CC-BY-SA community document (see below).
- **Local `attest`** — a digest-bound, Ed25519-signed attestation **signed with *your own* key**,
  including the `--profile` assurance views.
- The **self-hosted reference server** (`provael serve`, the `[hosted]` extra) producing
  *self-signed* attestations.

## What is paid

Two kinds of thing are sold. Neither is code, and neither takes anything off the free list.

**Work done for you, available today.** One person does it, and the same tool you can run yourself
does the measuring. You pay for the time, the judgment and the written report:

- a report or assessment on your own checkpoint, confidential unless you agree to publish it;
- the same red-team repeated as your policy changes, by subscription.

The offers and prices are stated once, on [provael.com/pricing](https://www.provael.com/pricing).

**An operated service, not built yet:**

- An attestation signed with a **published, stable project key** — one key an insurer or Notified
  Body can add to its trust store, rather than verifying a different operator key per run — and
  the **compliance report** built on top of it.

  Deliberately not called *authoritative*: a signature proves who signed, never that the signer
  is to be believed. Trust is the verifier's decision, made by adding a key to their own store
  (see :mod:`provael.attest`), and the reference server labels every signature it makes as
  untrusted for exactly that reason.

Tests on a physical robot arm are not offered today.

The paid entitlement check lives **only** on the operated service; it never touches the free core,
and the open tool never gates the local stub or real-model path.

## The commitment

- **We will never move a feature from free to paid.** A capability that is free today stays free.
- The free core will **never be crippled** to sell the paid work — no artificial limits, no
  "community edition" nerfs, no telemetry required to run it.
- If a future paid capability is added, it will be **additive** (new work or a new operated service), and this
  page will be updated with a new dated version — the free list above only ever grows.
- The **Embodied AI Security Top 10** is a community standard under **CC-BY-SA**, kept deliberately
  **unbranded and donatable** — it is not a Provael™ product and will never be paywalled. Provael™
  (the tool + name) is an unregistered mark with a published policy; the standard is separate. See
  [TRADEMARKS.md](https://github.com/provael/provael/blob/main/TRADEMARKS.md).

*Signed by the maintainer, 2026-07-23 (v1.0) and 2026-12-26 (v1.1).*

### What version 1.1 changes

Version 1.0 said "exactly one thing is sold", the signed attestation service. That service is not
built, and the website offers reports and assessments done by a person. Version 1.1 lists that
work as paid, and drops a line further down that also named a signed leaderboard entry as paid:
submitting to the leaderboard is free. The free list, the pledge never to move a feature from free to paid, and
the pledge never to cripple the free core have not changed. Version 1.0 is kept in the
[0.51.0 release](https://github.com/provael/provael/blob/v0.51.0/docs/open-core-promise.md).

## The commercial surface

> *Moved here from the repository README on 20 September 2026, when the README was cut to what a new reader needs. The text is as it stood there, with links re-pointed, except the sentence on what is paid, rewritten for version 1.1.*


Provael is open core. The CLI, every attack family, calibration, SARIF/OSCAL/ML-BOM, and the
GitHub Action are Apache-2.0, forever. What is paid is listed [above](https://docs.provael.com/latest/open-core-promise/#what-is-paid).


The rungs and their prices are stated once, on the website, which computes its entry price from
the rungs rather than restating it: [provael.com/pricing](https://www.provael.com/pricing).
[/pricing](https://www.provael.com/pricing) wins on any disagreement.

The free scan is an offer of its own, and you do not have to buy anything to get one: you name the
checkpoint you ship, and the maintainer runs the measurement with you
([what it covers](https://www.provael.com/pricing)). Provael is maintained by one
person, and every commercial page says so before you commit to anything.

Run Provael? Add yourself to [docs/adopters.md](https://docs.provael.com/latest/adopters/) via PR — the self-reported
sign-up sheet, which is empty. The measured distribution figures are a separate page at
[provael.com/adopters](https://provael.com/adopters); an empty sign-up sheet is not an empty user
base.

## The boundary, capability by capability

> *Moved here from the repository README on 20 September 2026, when the README was cut to what a new reader needs. The text is as it stood there, with links re-pointed, except the sentence on paid work, rewritten for version 1.1.*


Provael is **open-core**. Everything needed to red-team a policy and produce evidence is free and
Apache-2.0 — a durable, dated commitment:
**[the open-core promise](https://docs.provael.com/latest/open-core-promise/)** (we will never move a feature from free to paid).
Work done for you on your own checkpoint is paid, and is not a capability of the tool. The table
covers the tool and a **future operated service**; the in-repo hosted server is an
**experimental reference**, not that service.

| Capability | Free (Apache-2.0) | Future operated service |
| --- | :---: | :---: |
| CLI, all attack families (incl. the `backdoor` EAI03 screen), ASR + 95% CI + benign control | ✅ | |
| `transfer-test`, SARIF, the GitHub Action, the Embodied AI Security Top 10 | ✅ | |
| Measured defenses (`--defense`), `provael mitigation`, the Action's `defense` input | ✅ | |
| `provael dossier` incl. the `risk_reduction_measures` dossier section | ✅ | |
| **Local `attest`** (digest-bound; Ed25519-signed with *your* key, verified against *your* trust store) + the leaderboard | ✅ | |
| **Experimental** reference server (`provael serve`, `[hosted]` extra) — disabled by default; operator-key, **untrusted by default** | ✅ | |
| **Authenticated, trusted signing** (a KMS-backed key an assessor can trust) — [production requirements](https://docs.provael.com/latest/maintainers/hosted-production-requirements/) | | ⏳ not built |
| **Assurance-report draft** at scale (a structured evidence export, **not** an insurer / Notified-Body opinion) | | ⏳ not built |

```bash
pip install 'provael[hosted]'
PROVAEL_ENABLE_EXPERIMENTAL_HOSTED=1 provael serve   # experimental reference server (operator-key, untrusted)
```

It binds **loopback only** (`--host 127.0.0.1`); any wider bind needs the explicit `--allow-remote`
opt-in, because the server has no authentication layer. Request bodies are capped at 16 MiB and
refused with 413 rather than buffered, and an internal failure answers with a stable error shape and
a request id — the traceback goes to the operator's log, never the response.

The experimental endpoint is behind a **local feature flag** (`PROVAEL_HOSTED_LICENSE`) that is
**not** authentication and lives **only** on the reference server — it never touches the free core.
The assurance-report draft maps a `provael attest` bundle to the **EU Machinery Regulation
2023/1230** (applies **2027-01-20**; its AI-specific Annex III requirements, added by delegated act
under Art. 8 third paragraph as amended by Regulation (EU) 2026/1744, apply by **2028-08-02** and
reflect AI Act Art. 15 — the AI Act does not apply to machinery directly), and **ISO 10218:2025** —
see
[docs/compliance/machinery-reg-2027.md](https://github.com/provael/provael/blob/main/docs/compliance/machinery-reg-2027.md).
**Evidence, not certification.**
