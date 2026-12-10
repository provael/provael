# Provael — one name for each gate that already exists.
#
# WHAT THIS IS. A thin wrapper over `scripts/` and the CI gate, so a contributor does not have to
# reconstruct an invocation from a workflow file. Every recipe below is the command CI actually
# runs; where CI and this file could drift, CI is the authority and this is the convenience.
#
# WHAT THIS IS NOT. New enforcement. Nothing here gates anything that was not already gated —
# `make check-doc-counts` is the same `--check` that `tests/test_counted_claims.py` already calls,
# and `make check` is the same three commands `.github/workflows/ci.yml` runs. Adding a Makefile
# that quietly introduced a NEW rule would be the worst version of this file, because the rule
# would live somewhere no reviewer looks.
#
# WHY doc-counts HAS ITS OWN TARGET AND ITS OWN CI STEP. It is already enforced inside pytest, and
# that is where the enforcement stays. What the dedicated step buys is the signal: a stale
# inventory line currently surfaces as one assertion inside a 1300-test, ~25 s run, and as a
# named 1 s step it says what is wrong in its own title. Same rule, legible failure.

PY := uv run python

.DEFAULT_GOAL := help
.PHONY: help install lint typecheck test check check-docs check-doc-counts fix-doc-counts \
	check-links check-leaderboard check-issue-labels check-audit-allowlist gen-registry gen-schemas \
	check-measurement-ledger gen-measurement-ledger check-release gen-release \
	check-campaign gen-campaign check-provenance check-delivery-pack gen-delivery-pack \
	check-cli-surface gen-cli-surface check-cli-reference gen-cli-reference check-vex gen-vex hooks check-dco check-report-json-reference gen-report-json-reference \
	check-reproducible-wheel

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "} {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

install: ## Sync the dev environment (CPU-only; never pulls torch)
	uv sync

# ── The pre-push gate — the three commands .github/workflows/ci.yml runs ──────
# `mypy src scripts/action` and not `mypy src`: scripts/action holds the five scripts that decide
# whether a release passes, and they spent their whole life as shell heredocs where no type-checker
# could see them. Narrowing this to `src` would silently stop checking them.

lint: ## ruff (lint + import order)
	uv run ruff check .

typecheck: ## mypy, strict, including scripts/action
	uv run mypy src scripts/action

test: ## pytest (GPU/LIBERO integration tests auto-skip)
	uv run pytest -q

check: lint typecheck test ## The full pre-push gate

check-reproducible-wheel: ## Build the wheel twice (SOURCE_DATE_EPOCH, two time zones); fail unless identical
	$(PY) scripts/check_reproducible_wheel.py

# ── Documentation integrity ──────────────────────────────────────────────────

check-docs: check-doc-counts check-measurement-ledger check-release check-publish-freshness check-campaign check-delivery-pack check-cli-reference check-report-json-reference check-vex check-links ## Every doc gate that runs offline

check-delivery-pack: ## Fail if either reference delivery pack would change when regenerated
	$(PY) scripts/gen_delivery_pack.py --check

gen-delivery-pack: ## Regenerate examples/delivery-pack (the calibrated run; 14 September as history)
	$(PY) scripts/gen_delivery_pack.py

check-report-json-reference: ## Fail if docs/report-json.md is stale against the report models
	$(PY) scripts/gen_report_json_reference.py --check

gen-report-json-reference: ## Rewrite docs/report-json.md from the report models
	$(PY) scripts/gen_report_json_reference.py

check-doc-counts: ## Fail if a generated inventory line is stale
	$(PY) scripts/gen_doc_counts.py --check

fix-doc-counts: ## Rewrite the generated inventory lines from the registries
	$(PY) scripts/gen_doc_counts.py

check-release: ## Fail if watch/release.json disagrees with provael.__version__
	$(PY) scripts/gen_release_artifact.py --check

check-publish-freshness: ## Fail if watch/publish-freshness.json is stale against the version or the ledger
	$(PY) scripts/gen_publish_freshness_artifact.py --check

check-cli-surface: ## Fail if `provael --help` differs from the committed snapshot
	uv run python scripts/gen_cli_surface.py --check

gen-cli-surface: ## Rewrite the CLI surface snapshot (adopter-visible: say so in the commit)
	uv run python scripts/gen_cli_surface.py

# The same `--check` tests/test_cli_reference.py calls; docs/cli.md is rendered from the data
# gen-cli-surface snapshots, so a change to `provael --help` usually moves both.
check-cli-reference: ## Fail if docs/cli.md disagrees with `provael --help`
	$(PY) scripts/gen_cli_reference.py --check

gen-cli-reference: ## Rewrite docs/cli.md, the CLI reference, from `provael --help`
	$(PY) scripts/gen_cli_reference.py

gen-release: ## Rewrite watch/release.json from provael.__version__
	$(PY) scripts/gen_release_artifact.py

# The VEX check stays clock-free here, as tests/test_vex.py runs it. release.yml adds
# --refuse-lapsed-review, which reads today's date, so it lives there and not in check-docs.
check-vex: ## Fail if vex/provael.openvex.json disagrees with the allow-list or the version
	$(PY) scripts/gen_vex.py --check

gen-vex: ## Rewrite vex/provael.openvex.json from .github/pip-audit-extras-allowlist.toml
	$(PY) scripts/gen_vex.py

gen-publish-freshness: ## Rewrite watch/publish-freshness.json from the version and the ledger
	$(PY) scripts/gen_publish_freshness_artifact.py

check-campaign: ## Fail if a campaign.json or watch/campaign.json is stale against the committed shards
	$(PY) scripts/combine_campaign.py --check
	$(PY) scripts/gen_campaign_progress.py --check

gen-campaign: ## Rewrite every campaign.json and watch/campaign.json from the committed shards
	$(PY) scripts/combine_campaign.py
	$(PY) scripts/gen_campaign_progress.py

check-provenance: ## Fail if a shard under SHARDS=... lacks the provenance a published number needs
	$(PY) scripts/check_provenance.py $(SHARDS)

check-measurement-ledger: ## Fail if watch/measurements.json is stale
	$(PY) scripts/gen_measurement_ledger.py --check

gen-measurement-ledger: ## Rewrite watch/measurements.json from the committed execution manifests
	$(PY) scripts/gen_measurement_ledger.py

check-links: ## Fail if a relative markdown link does not resolve case-exactly
	$(PY) scripts/check_links.py

check-leaderboard: ## Refuse a published board whose rows aged out silently
	$(PY) scripts/check_leaderboard_staleness.py

check-issue-labels: ## Fail if an issue form declares a label that does not exist
	$(PY) scripts/check_issue_labels.py

# Deliberately not in check-docs. That target is every doc gate that runs offline on a fresh checkout.
# This one needs an audit report nobody commits, and it reads today's date, so adding it would turn
# check-docs red on a calendar day. CI runs it inside the audit job, right after pip-audit.
AUDIT_JSON ?= audit-extras.json

check-audit-allowlist: ## Check a saved pip-audit JSON (AUDIT_JSON=path) against the reviewed allow-list
	$(PY) scripts/check_audit_allowlist.py $(AUDIT_JSON)

# ── Generators (commit what they write) ──────────────────────────────────────

gen-registry: ## Regenerate the registry artifact the website mirrors
	$(PY) scripts/gen_registry_artifact.py

gen-schemas: ## Regenerate the published JSON schemas after a model change
	$(PY) scripts/gen_schemas.py

hooks: ## Install the local git hooks (prepare-commit-msg adds the DCO Signed-off-by trailer)
	install -m 0755 scripts/hooks/prepare-commit-msg .git/hooks/prepare-commit-msg
	@echo "installed .git/hooks/prepare-commit-msg — every commit now carries Signed-off-by"

check-dco: ## Fail if a commit on this branch (since origin/main) lacks a Signed-off-by trailer
	$(PY) scripts/check_dco.py --range origin/main..HEAD
