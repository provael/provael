# Maintainers

Runbooks and working drafts for operating this project. They are public because nothing in them is
secret and because most exist to prevent a misunderstanding — a document written for that purpose
has to be findable.

| Page | What it records |
| --- | --- |
| [GitHub security settings](github-security-settings.md) | Controls that live in GitHub's admin UI, not in the repo, and who verified each. An unverified checklist is worse than none — do not tick a box you have not confirmed. |
| [Hosted production requirements](hosted-production-requirements.md) | What a *real* operated signing service would require. `src/provael/hosted/` is an experimental reference surface, disabled by default, and must not be operated as one. |
| [Private assessment procedure](private-assessment-procedure.md) | The operating procedure for a paid assessment: who authorises what, where the customer's inputs may go, where the run executes, what leaves, and how it is deleted. |
| [Paid-run dependency licences](paid-run-dependency-licences.md) | The licence or permission status of every dependency the supported paid configuration redistributes, loads or executes, with unverified rows marked. Not legal advice. |
| [Real-policy validation trigger](real-policy-validation.md) | When a change to a path the CPU gate cannot exercise needs a small real-policy validation before it is described as working. |
| [OpenSSF Baseline Level 1](openssf-baseline.md) | A dated self-assessment against the OSPS Baseline's Level 1 requirements, with the evidence for each. A draft for the maintainer, not an attestation. |
| [Starter issues](starter-issues.md) | Small tasks for a first contribution, drafted from gaps in the code. Not posted; posting them is the maintainer's decision. |
| [Hugging Face benchmark dataset](hf-dataset-card.md) | Where the published benchmark dataset stands, and a draft card. Nothing on it is uploaded. |
| [OpenSSF Scorecard](scorecard.md) | Each Scorecard check below 10 on a dated public reading, why it is there, and which of them a change in this repository moves. No score is committed here; the badge is current. |

`context7.json` at the repository root is the configuration [Context7](https://context7.com) reads
when it indexes a repository (format read from its library-owner documentation on 6 December 2026,
and checked against its published schema). Provael is not listed on Context7 today; submitting it
is the maintainer's decision, and the file does nothing until then.

None of these is a statement that the thing described exists. They are written the other way
round: they record the gap, so the gap cannot be mistaken for a feature.
