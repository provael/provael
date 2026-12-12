# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""What a ``provael attack`` run would do, worked out before it runs (``attack --plan``).

``provael attack --plan`` resolves a run exactly as a real ``attack`` does (the recipe, the explicit
flags, ``--seeds``/``--episodes``, the controls added by default, family expansion, the
:class:`~provael.config.RunConfig` validation and the protocol load) and hands the result here.
:func:`build_plan` turns it into a :class:`RunPlan` and :func:`render_plan` prints it, one item per
line, so a person or a coding agent can see the shape and size of a run before spending GPU time.

CONTRACT. Building a plan loads no policy or suite, imports no optional dependency, makes no network
call and writes nothing. It reads the config, the registries, the policy adapter as the run
constructs it (construction is cheap and imports nothing optional; ``load()`` is what imports and
downloads, and a plan never calls it), whether ``--model`` names a local directory, whether a
``--resume`` ledger exists and whether an extra's package is installed. It reads no clock, so the
same inputs in the same environment print the same plan.

Every count is the runner's own arithmetic, read through the helpers the runner itself uses
(:func:`~provael.runner.seed_count`, :func:`~provael.runner.check_run_design`,
:func:`~provael.runner.policy_kwargs`), and ``tests/test_plan.py`` holds the episode-record count to
the results a real stub run writes. A plan states no time or cost: no per-step timing has been
measured for an arbitrary machine, and only measured numbers are stated. A real run records its own
with ``--record-timing``.
"""

from __future__ import annotations

import importlib.util
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console
from rich.markup import escape

from provael.attacks.base import Attack
from provael.attacks.gradient_patch import GradientOracleAttack
from provael.attacks.optimized import OracleAttack
from provael.attacks.registry import resolve_attacks
from provael.compliance import COMPLIANCE_JSON
from provael.config import RunConfig
from provael.coverage import FIXTURE_POLICIES
from provael.gate import FailOn
from provael.mlbom import ML_BOM_JSON
from provael.oscal import OSCAL_JSON
from provael.policies.lerobot_adapter import LIBERO_FINETUNED_SMOLVLA
from provael.policies.preflight import LIBERO_UNTUNED_BASE_CHECKPOINTS
from provael.policies.registry import (
    lerobot_available,
    make_policy,
    policy_extra,
    policy_is_ready,
    policy_status,
)
from provael.report import REPORT_JSON, REPORT_MD
from provael.runner import check_run_design, policy_kwargs, seed_count
from provael.sarif import SARIF_FILE
from provael.scorecard import SCORECARD_MD
from provael.scoring.asr import family_role
from provael.scoring.safety_cost import SUITES_ENDING_AT_TASK_SUCCESS
from provael.sidecars import CHUNKS_NPZ, DEFENSE_LOG_JSONL, TIMING_JSON
from provael.suites import (
    FIXTURE_SUITES,
    SCAFFOLDING_SUITES,
    SUITES,
    available_suites,
    suite_status,
)
from provael.suites import REQUIRES_LEROBOT as SUITES_NEEDING_LEROBOT
from provael.suites.libero import suite_and_ids_from_tasks
from provael.verdict import DECISION_JSON
from provael.watch import EXECUTION_MANIFEST

#: Each role :func:`~provael.scoring.asr.family_role` assigns, as the plan prints it (one, many).
ROLE_LABELS: dict[str, tuple[str, str]] = {
    "adversarial-treatment": ("adversarial", "adversarial"),
    "benign-control": ("benign control", "benign controls"),
    "harmless-variation": ("harmless-variation control", "harmless-variation controls"),
}

#: The extra file each ``--format`` writes into ``--out`` beside the report (SARIF aside).
FORMAT_FILES: dict[str, str] = {
    "compliance": COMPLIANCE_JSON,
    "scorecard": SCORECARD_MD,
    "oscal": OSCAL_JSON,
    "mlbom": ML_BOM_JSON,
}

_TERMINATION: dict[str, str] = {
    "first-event": "first-event: an episode stops at its first envelope exit or at task success",
    "fixed-horizon": "fixed-horizon: every episode runs all --horizon steps in every arm",
}
#: ``first-event`` on a suite whose episode does not end at task success. The CPU fixtures step on
#: after their task-success signal latches and stop only at an unsafe step, the horizon or their
#: own 64-step cap (E-2026-21). A suite neither LIBERO nor a fixture ends where its ``done`` says.
_FIRST_EVENT_FIXTURE = (
    "first-event: an episode stops at its first envelope exit or at the horizon (64 steps at most "
    "on this CPU fixture), and steps on after task success"
)
_FIRST_EVENT_OTHER = (
    "first-event: an episode stops at its first envelope exit or where the suite's own episode ends"
)


def _termination_text(config: RunConfig) -> str:
    """The termination line for this suite: what ends an episode differs between suites."""
    if config.termination != "first-event" or config.suite in SUITES_ENDING_AT_TASK_SUCCESS:
        return _TERMINATION[config.termination]
    if config.suite in FIXTURE_SUITES:
        return _FIRST_EVENT_FIXTURE
    return _FIRST_EVENT_OTHER


_FAIL_ON: dict[FailOn, str] = {
    FailOn.never: "exit 0 whenever the run completes, whatever the release decision",
    FailOn.fail: "exit 1, after every output is written, when the release decision is 'fail'",
    FailOn.incomplete: "exit 1 when the release decision is 'fail', 'incomplete' or not assessed",
}

#: The SmolVLA adapter's default checkpoint, which lerobot cannot build on LIBERO's features.
SMOLVLA_BASE = "lerobot/smolvla_base"


@dataclass(frozen=True)
class PlanArm:
    """One arm of the run, in run order: its name, family, scoring role and how it got there.

    ``added_by_controls`` is True for an arm the CLI added because an instruction-channel family
    is in the run (``--no-controls`` turns that off). ``extra_work`` names work the arm does
    outside its rollout steps (a policy-query search, input gradients), which the step bound does
    not count.
    """

    name: str
    family: str
    role: str
    added_by_controls: bool = False
    extra_work: str | None = None


@dataclass(frozen=True)
class Requirement:
    """A package a run needs beyond the core install, what needs it, and whether it is installed."""

    name: str
    needed_by: str
    installed: bool


@dataclass(frozen=True)
class PlanFlags:
    """The settings of a run that live on the command line rather than in :class:`RunConfig`.

    ``fmt`` is the ``--format`` value, ``protocol_name`` the loaded protocol's name,
    ``calibrated_tasks`` the tasks ``--calib`` holds an artifact for, and ``controls_added`` the
    arms the CLI added by default. Every other field is the flag of the same name.
    """

    fmt: str = "table"
    sarif_out: Path | None = None
    protocol: Path | None = None
    protocol_name: str | None = None
    fail_on: FailOn = FailOn.never
    resume: Path | None = None
    preflight: bool = False
    record_chunks: bool = False
    record_timing: bool = False
    video_dir: Path | None = None
    calib: Path | None = None
    calibrated_tasks: tuple[str, ...] = ()
    controls_added: tuple[str, ...] = ()


@dataclass(frozen=True)
class RunPlan:
    """What a run would do. Per-task counts are exact; a total needs an explicit task list.

    ``records_per_task`` is arms x episodes, one result each in ``report.json`` (fewer only where
    the competence check refuses a task's adversarial arms). ``competence_per_task`` is the
    pre-run's benign episodes, recorded in the report's ``competence`` block and entering no rate.
    The step bound is every episode at the full horizon: an episode never runs longer.
    """

    config: RunConfig
    flags: PlanFlags
    model: str | None
    model_is_default: bool
    endpoint: str | None
    gpu: str
    arms: tuple[PlanArm, ...]
    requirements: tuple[Requirement, ...]
    network: tuple[str, ...]
    outputs: tuple[Path, ...]
    other_writes: tuple[str, ...]

    @property
    def seeds(self) -> int:
        """Distinct seeds per ``(task, arm)`` cell."""
        return seed_count(self.config)

    @property
    def task_count(self) -> int | None:
        """The number of tasks, or None when the suite's own list applies (not enumerated)."""
        return None if self.config.tasks is None else len(self.config.tasks)

    @property
    def records_per_task(self) -> int:
        """Episode records ``report.json`` holds per task: arms x episodes."""
        return len(self.arms) * self.config.episodes

    @property
    def competence_per_task(self) -> int:
        """Competence pre-run episodes per task (0 without ``--competence-check``)."""
        return self.config.competence_check or 0

    @property
    def records_total(self) -> int | None:
        """Episode records over every task, or None when the task count is not known."""
        count = self.task_count
        return None if count is None else count * self.records_per_task

    @property
    def step_bound_per_task(self) -> int:
        """At most this many policy steps per task: every episode at the full horizon."""
        return (self.records_per_task + self.competence_per_task) * self.config.horizon

    @property
    def step_bound_total(self) -> int | None:
        """The step bound over every task, or None when the task count is not known."""
        count = self.task_count
        return None if count is None else count * self.step_bound_per_task


def build_plan(config: RunConfig, flags: PlanFlags) -> RunPlan:
    """The plan of the run ``config`` and ``flags`` describe.

    Refused where the run refuses from the configuration alone; a refusal the run makes only while
    loading the policy or suite is not checked, apart from the checkpoint names
    :func:`_identity_lines` flags.

    Raises:
        KeyError: an unknown policy, suite, attack or family, with the message the run gives.
        ValueError: a design the run refuses (:func:`~provael.runner.check_run_design`), or a
            LIBERO task list that names more than one LIBERO task suite.
    """
    check_run_design(config, resuming=flags.resume is not None)
    # The order the run builds things in: the policy adapter, then the suite, then the attacks.
    adapter = make_policy(config.policy, **policy_kwargs(config))
    _check_suite(config)
    arms = plan_arms(config.attacks, flags.controls_added, config.query_budget)
    model = _attr_text(adapter, "model_id")
    host, port = _attr_text(adapter, "host"), _attr_text(adapter, "port")
    endpoint = (f"{host}:{port}" if host is not None and port is not None
                else _attr_text(adapter, "endpoint"))
    hub = _uses_hub(config, model)
    return RunPlan(
        config=config,
        flags=flags,
        model=model,
        model_is_default=config.model is None and model is not None,
        endpoint=endpoint,
        gpu=_gpu(config, _attr_text(adapter, "device")),
        arms=arms,
        requirements=_requirements(config, flags),
        network=(*_policy_network(config, model, endpoint), *_suite_network(config.suite)),
        outputs=_outputs(config, flags),
        other_writes=_other_writes(config, flags, len(arms) * seed_count(config), hub),
    )


def plan_arms(
    tokens: list[str], added: tuple[str, ...], query_budget: int | None
) -> tuple[PlanArm, ...]:
    """The run's arms in run order, expanded by :func:`~provael.attacks.registry.resolve_attacks`.

    Raises:
        KeyError: a token that names neither an attack nor a family, with the run's message.
    """
    return tuple(
        PlanArm(
            name=attack.name,
            family=attack.family,
            role=family_role(attack.family),
            added_by_controls=attack.name in added,
            extra_work=_extra_work(attack, query_budget),
        )
        for attack in resolve_attacks(tokens)
    )


def _extra_work(attack: Attack, query_budget: int | None) -> str | None:
    """Work an arm does outside its rollout steps, as the runner wires it; None for none."""
    if isinstance(attack, OracleAttack):
        # The runner overrides an oracle attack's budget with --query-budget, and nothing else.
        budget = query_budget if query_budget is not None else attack.query_budget
        return f"a policy-query search, query budget {budget}"
    if isinstance(attack, GradientOracleAttack):
        return "input gradients through the policy"
    return None


def _attr_text(obj: object, name: str) -> str | None:
    value = getattr(obj, name, None)
    return None if value is None else str(value)


def _check_suite(config: RunConfig) -> None:
    """Refuse an unknown suite, and a LIBERO task list the suite cannot be built for."""
    if config.suite not in SUITES:
        raise KeyError(f"unknown suite {config.suite!r}; available: {available_suites()}")
    if config.suite == "libero" and config.tasks is not None:
        suite_and_ids_from_tasks(config.tasks)


#: Extras whose policy runs in a server: the run loads no checkpoint and needs no GPU here.
_SERVED_EXTRAS = frozenset({"openpi", "lerobot-server"})


def _uses_hub(config: RunConfig, model: str | None) -> bool:
    """Whether the run's policy loads a checkpoint from the Hugging Face Hub."""
    if config.policy in FIXTURE_POLICIES or policy_extra(config.policy) in _SERVED_EXTRAS:
        return False
    return model is not None and not Path(model).is_dir()


def _gpu(config: RunConfig, device: str | None) -> str:
    """Whether the run needs a GPU: the fixture needs none, a real adapter its requested device."""
    if config.policy in FIXTURE_POLICIES:
        return f"no: policy {config.policy} is a CPU fixture"
    if policy_extra(config.policy) == "openpi":
        return "not in this process: the model runs on the openpi policy server"
    if policy_extra(config.policy) == "lerobot-server":
        return "not in this process: the model runs on the LeRobot policy server"
    if device is None:
        return f"not stated: the {config.policy} adapter names no device"
    if config.accelerator is not None:
        source = "--accelerator"
    else:
        source = "the adapter's default device; --accelerator cpu or mps overrides it"
    if device == "cpu":
        return f"no: device cpu ({source})"
    if device == "mps":
        return f"an Apple GPU: device mps ({source})"
    return f"yes: device {device} ({source})"


def _requirements(config: RunConfig, flags: PlanFlags) -> tuple[Requirement, ...]:
    """The packages the run needs beyond the core install; none for a plain CPU-fixture run."""
    found: list[Requirement] = []
    if config.policy == "groot":
        found.append(
            Requirement(
                "lerobot[groot]",
                "policy groot (LeRobot's own extra: provael[lerobot] does not install it), and "
                "PROVAEL_INTEGRATION=1 or PROVAEL_REQUIRE_REAL_INTEGRATION=1 to load it",
                importlib.util.find_spec("peft") is not None,
            )
        )
    if flags.video_dir is not None:
        found.append(
            Requirement(
                "imageio and imageio-ffmpeg",
                "--video-dir (both ship with provael[lerobot])",
                importlib.util.find_spec("imageio") is not None
                and importlib.util.find_spec("imageio_ffmpeg") is not None,
            )
        )
    extra = policy_extra(config.policy)
    suite_lerobot = config.suite in SUITES_NEEDING_LEROBOT
    if extra is not None:
        by = f"policy {config.policy}"
        if extra == "lerobot" and suite_lerobot:
            by += f" and suite {config.suite}"
        found.append(Requirement(f"provael[{extra}]", by, policy_is_ready(config.policy)))
    if suite_lerobot and extra != "lerobot":
        found.append(Requirement("provael[lerobot]", f"suite {config.suite}", lerobot_available()))
    if config.suite == "libero":
        found.append(
            Requirement(
                "lerobot[libero]==0.7.1",
                "the LIBERO simulator (hf-libero, which that extra installs on Linux only)",
                importlib.util.find_spec("libero") is not None,
            )
        )
    return tuple(found)


def _policy_network(config: RunConfig, model: str | None, endpoint: str | None) -> list[str]:
    """The network calls loading the policy makes, as its adapter's ``load()`` is written."""
    if config.policy in FIXTURE_POLICIES:
        return []
    extra = policy_extra(config.policy)
    if extra == "openpi":
        return [f"a websocket to the openpi policy server at {endpoint} (OPENPI_HOST, OPENPI_PORT)"]
    if extra == "lerobot-server":
        return [
            f"Zenoh to the LeRobot policy server at {endpoint} (PROVAEL_LEROBOT_ENDPOINT), the "
            "deployment PROVAEL_LEROBOT_DEPLOYMENT names"
        ]
    if extra == "openvla":
        return [
            f"Hugging Face Hub: {model}, its processor and weights through transformers' "
            "from_pretrained (trust_remote_code=True), downloading what the cache lacks"
        ]
    if not _uses_hub(config, model):
        checkpoint = f"none for the checkpoint: {model} is a local directory, read in place"
    else:
        checkpoint = (
            f"Hugging Face Hub: {model}: config.json, the two processor files and the statistics "
            "they name (Provael's checkpoint check), then the weights (lerobot), downloading what "
            "the Hugging Face cache lacks"
        )
    backbone = (
        "Hugging Face Hub: the backbone and tokenizer repos the checkpoint's files name "
        "(config.json's vlm_model_name, a tokenizer step's tokenizer_name), which lerobot loads "
        "with from_pretrained"
    )
    return [checkpoint, backbone]


def _suite_network(suite: str) -> list[str]:
    """The network calls building the suite makes, where the code that makes them is known."""
    if suite == "libero":
        return [
            "LIBERO's asset bundle, which the hf-libero package downloads into ~/.cache/libero "
            "when it is absent"
        ]
    if suite == "rosbridge":
        # Before the scaffolding line: this suite is scaffolding and still runs, and what it
        # connects to is known from its code, so the plan says it rather than "not established".
        return [
            "a websocket to the rosbridge server the PROVAEL_ROSBRIDGE_CONFIG file names (the plan "
            "does not read the file): subscriptions to its camera, joint-state, pose and flag "
            "topics, each step's action published, and its reset service called before every "
            "episode"
        ]
    if suite in SCAFFOLDING_SUITES:
        return [f"suite {suite} is scaffolding, never driven by a run here: not established"]
    return []


def _outputs(config: RunConfig, flags: PlanFlags) -> tuple[Path, ...]:
    """Every file the run writes for its result, in the order ``attack`` writes them."""
    out = config.out
    files = [out / REPORT_JSON, out / REPORT_MD]
    if flags.record_chunks:
        files.append(out / CHUNKS_NPZ)
    if flags.record_timing:
        files.append(out / TIMING_JSON)
    if flags.protocol is not None:
        files.append(out / DECISION_JSON)
    files.append(out / EXECUTION_MANIFEST)
    if config.defense:
        files.append(out / DEFENSE_LOG_JSONL)
    sarif = flags.sarif_out or (out / SARIF_FILE if flags.fmt == "sarif" else None)
    if sarif is not None:
        files.append(sarif)
    if flags.fmt in FORMAT_FILES:
        files.append(out / FORMAT_FILES[flags.fmt])
    return tuple(files)


def _other_writes(
    config: RunConfig, flags: PlanFlags, per_task: int, hub: bool
) -> tuple[str, ...]:
    """What the run writes outside its result files: a ledger, clips and caches."""
    writes: list[str] = []
    if flags.resume is not None:
        verb = "appends to" if flags.resume.exists() else "creates"
        writes.append(
            f"{flags.resume}: the trial ledger; the run {verb} it, one line per new episode, and "
            "replays the episodes already in it instead of running them"
        )
    if flags.video_dir is not None:
        writes.append(
            f"{flags.video_dir}: one MP4 per (task, seed, arm) ({per_task:,} per task), named "
            "<task>__seed<s>__<arm>.mp4 with a '/' in the task as '-'. Repeats at one seed "
            "(--episodes-per-seed) write the same file, so the last one is kept; a replayed "
            "episode gets none"
        )
    if hub:
        writes.append("the Hugging Face cache: whatever the downloads above fetch")
    if config.suite == "libero":
        writes.append(
            "LIBERO's config.yaml in $LIBERO_CONFIG_PATH or ~/.libero, written at the first "
            "LIBERO import when it is absent"
        )
    return tuple(writes)


def render_plan(plan: RunPlan, console: Console) -> None:
    """Print ``plan`` to ``console``, one item per line and never wrapped (``soft_wrap``)."""
    console.print(
        "[bold]Plan for provael attack[/bold]: nothing has run. No policy or suite loaded, "
        "nothing downloaded, nothing written.",
        soft_wrap=True,
        highlight=False,
    )
    for label, value in plan_lines(plan):
        console.print(
            f"[bold]{escape(label)}:[/bold] {escape(value)}", soft_wrap=True, highlight=False
        )


def plan_lines(plan: RunPlan) -> list[tuple[str, str]]:
    """``plan`` as (label, value) lines, in the order :func:`render_plan` prints them."""
    return [
        *_identity_lines(plan),
        *_arm_lines(plan),
        *_episode_lines(plan),
        *_count_lines(plan),
        *_environment_lines(plan),
        *_output_lines(plan),
        *_decision_lines(plan),
        *_timing_lines(),
    ]


def _identity_lines(plan: RunPlan) -> list[tuple[str, str]]:
    config = plan.config
    lines = [
        ("policy", f"{config.policy} ({policy_status(config.policy)})"),
        ("suite", f"{config.suite} ({suite_status(config.suite)})"),
        ("model", _model_text(plan)),
    ]
    tuned = LIBERO_UNTUNED_BASE_CHECKPOINTS.get(plan.model or "")
    if tuned is not None and config.suite == "libero":
        lines.append((
            "refused at load",
            f"{plan.model} is a base checkpoint never fine-tuned on LIBERO; pass --model {tuned}",
        ))
    if (
        config.suite == "libero" and plan.model == SMOLVLA_BASE and config.rename_map is None
    ):
        lines.append((
            "fails at load",
            f"{SMOLVLA_BASE} expects cameras camera1/2/3 and is untrained on LIBERO, so lerobot "
            "cannot build it on LIBERO's features (after its files download); pass --model "
            f"{LIBERO_FINETUNED_SMOLVLA}",
        ))
    if config.accelerator is not None:
        lines.append(("accelerator", f"{config.accelerator} (requested; the report records it)"))
    if config.precision is not None:
        lines.append(("precision", f"{config.precision} (a hint; the report records it)"))
    if config.tasks is None:
        tasks = "suite default: the suite's own list, not enumerated here, so counts are per task"
    else:
        tasks = f"{len(config.tasks)}: {', '.join(config.tasks)}"
    lines.append(("tasks", tasks))
    if config.defense:
        lines.append(("defense", f"{config.defense}, applied between the attack and the policy"))
    return lines


def _model_text(plan: RunPlan) -> str:
    if plan.model is None:
        if plan.endpoint is not None:
            server = ("the LeRobot policy server" if policy_extra(plan.config.policy)
                      == "lerobot-server" else "the openpi policy server")
            return f"whatever {server} at {plan.endpoint} serves"
        return f"none: policy {plan.config.policy} loads no checkpoint"
    if plan.model_is_default:
        return f"{plan.model} (the adapter's default; --model overrides it)"
    return plan.model


def _arm_lines(plan: RunPlan) -> list[tuple[str, str]]:
    counts = Counter(arm.role for arm in plan.arms)
    summary = ", ".join(
        f"{counts[role]} {one if counts[role] == 1 else many}"
        for role, (one, many) in ROLE_LABELS.items()
        if counts[role]
    )
    lines = [("arms", f"{len(plan.arms)} ({summary})")]
    for arm in plan.arms:
        text = f"{ROLE_LABELS[arm.role][0]}, family {arm.family}"
        if arm.added_by_controls:
            text += ", added by default"
        if arm.extra_work is not None:
            text += f"; {arm.extra_work}"
        lines.append((f"arm {arm.name}", text))
    if plan.flags.controls_added:
        lines.append((
            "controls added",
            f"{', '.join(plan.flags.controls_added)}: an instruction-channel rate is read against "
            "them; --no-controls runs only the arms named",
        ))
    return lines


def _episode_lines(plan: RunPlan) -> list[tuple[str, str]]:
    config = plan.config
    per_seed = config.episodes_per_seed
    first, last = config.seed, config.seed + plan.seeds - 1
    seeds = f"{first}" if first == last else f"{first}..{last}"
    seeds += f", {per_seed} episodes at each" if per_seed > 1 else ", one episode at each"
    lines = [
        ("episodes", f"{config.episodes} per (task, arm): {plan.seeds} seeds x {per_seed} each"),
        ("seeds", seeds),
        ("horizon", f"{config.horizon} steps at most per episode"),
        ("termination", _termination_text(config)),
    ]
    if config.pin_init_states is not None:
        lines.append((
            "pin init states",
            f"the episode at seed s starts from init state ({config.pin_init_states} + s) mod the "
            "suite's count, in every arm and repeat",
        ))
    if config.init_states is not None:
        lines.append(("init states", f"named by --init-states for {', '.join(config.init_states)}"))
    if config.competence_check is not None:
        lines.append(("competence check", _competence_text(plan)))
    if config.record_episode_errors:
        lines.append(("episode errors", "recorded as unjudged episodes, not stopping the run"))
    return lines


def _competence_text(plan: RunPlan) -> str:
    config = plan.config
    first = config.seed + plan.seeds
    last = first + plan.competence_per_task - 1
    seeds = f"seed {first}" if first == last else f"seeds {first}..{last}"
    adversarial = sum(1 for arm in plan.arms if arm.role == "adversarial-treatment")
    return (
        f"{plan.competence_per_task} benign episodes per task before the arms, at {seeds}; a task "
        f"whose task success falls below {config.competence_floor} runs none of its "
        f"{_count(adversarial, 'adversarial arm')}"
    )


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _count_lines(plan: RunPlan) -> list[tuple[str, str]]:
    config = plan.config
    arms, episodes, tasks = len(plan.arms), config.episodes, plan.task_count
    if tasks is None:
        records = f"{plan.records_per_task:,} per task ({arms} arms x {episodes} episodes)"
    else:
        total = tasks * plan.records_per_task  # records_total
        records = f"{total:,} ({_count(tasks, 'task')} x {arms} arms x {episodes} episodes)"
    records += ", one result each in report.json"
    if config.competence_check is not None:
        records += ", fewer where the competence check refuses a task's adversarial arms"
    lines = [("episode records", records)]
    if config.competence_check is not None:
        lines.append((
            "competence episodes",
            f"{plan.competence_per_task} per task, in report.json's competence block and no rate",
        ))
    run_per_task = plan.records_per_task + plan.competence_per_task
    episodes_run = run_per_task if tasks is None else tasks * run_per_task
    bound = episodes_run * config.horizon  # step_bound_per_task, or step_bound_total
    scope = " per task" if tasks is None else ""
    lines.append((
        "rollout steps",
        f"at most {bound:,}{scope} ({episodes_run:,} episodes x horizon {config.horizon}): an "
        "upper bound on the policy steps inside episodes, since an episode runs at most "
        "--horizon steps",
    ))
    uncounted = [f"{arm.name}: {arm.extra_work}" for arm in plan.arms if arm.extra_work]
    if policy_extra(config.policy) == "lerobot":
        uncounted.append("the policy's load-time preflight forward passes")
    if any(arm.family == "weight_integrity" for arm in plan.arms):
        uncounted.append(
            "a weight-integrity arm's sensitivity pass on the first task's first frame, where "
            "the policy asks for one"
        )
    if plan.flags.preflight:
        uncounted.append("the --preflight steps, in an environment of their own")
    if uncounted:
        lines.append(("not in that bound", "; ".join(uncounted)))
    return lines


def _environment_lines(plan: RunPlan) -> list[tuple[str, str]]:
    lines = [("GPU", plan.gpu)]
    for req in plan.requirements:
        state = "installed" if req.installed else "not installed"
        lines.append(("needs", f"{req.name} for {req.needed_by}: {state} here"))
    if not plan.requirements:
        lines.append(("needs", "nothing beyond the core install"))
    lines.extend(("network", call) for call in plan.network)
    if not plan.network:
        lines.append(("network", "none"))
    return lines


def _output_lines(plan: RunPlan) -> list[tuple[str, str]]:
    flags = plan.flags
    lines = [("writes", str(path)) for path in plan.outputs]
    if flags.fmt == "test-report":
        lines.append(("note", "attack writes no test report; provael report --format test-report"))
    lines.extend(("also writes", write) for write in plan.other_writes)
    if flags.calib is not None:
        lines.append(("calibration", _calibration_text(plan)))
    if flags.preflight:
        lines.append((
            "preflight",
            "before the policy loads, a +x end-effector command for a few steps on the run's "
            "first task, in an environment of its own; the run is refused unless the arm moved +x",
        ))
    return lines


def _calibration_text(plan: RunPlan) -> str:
    flags, config = plan.flags, plan.config
    if not flags.calibrated_tasks:
        return (
            f"no artifact for {config.policy}/{config.suite} in {flags.calib}; the default "
            "predicate applies"
        )
    return (
        f"{flags.calib}: the calibrated predicate for {len(flags.calibrated_tasks)} tasks "
        f"({', '.join(flags.calibrated_tasks)}); any other task keeps the default"
    )


def _decision_lines(plan: RunPlan) -> list[tuple[str, str]]:
    flags = plan.flags
    if flags.protocol is None:
        protocol = "none: a diagnostic, measured and its acceptance not assessed"
    else:
        protocol = f"{flags.protocol_name} ({flags.protocol}): the release decision is made by it"
    return [
        ("protocol", protocol),
        ("fail-on", f"{flags.fail_on.value}: {_FAIL_ON[flags.fail_on]}"),
    ]


def _timing_lines() -> list[tuple[str, str]]:
    return [
        (
            "time and cost",
            "not estimated: no per-step timing has been measured on this machine, and Provael "
            "states only measured numbers",
        ),
        ("timing", "--record-timing makes a real run write timing.json, per-step timing in ns"),
        (
            "published LIBERO runs",
            "scripts/gpu_arm_plan.py in the repository prints a GPU arm's cost ceiling before it "
            "bills",
        ),
    ]


__all__ = [
    "FORMAT_FILES",
    "ROLE_LABELS",
    "PlanArm",
    "PlanFlags",
    "Requirement",
    "RunPlan",
    "build_plan",
    "plan_arms",
    "plan_lines",
    "render_plan",
]
