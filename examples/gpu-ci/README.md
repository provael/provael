# GPU runs on Modal

[`modal_provael_gpu.py`](modal_provael_gpu.py) is the driver behind this repository's scheduled GPU
lane ([`gpu-scheduled.yml`](../../.github/workflows/gpu-scheduled.yml), paused). Each run measures
the next 5 shards of [the declared campaign](../../studies/scheduled_campaign/README.md): SmolVLA on
LIBERO-Object, 7 episodes a shard, one L4 container each. The lane's own cost functions put a run at
$1.23 expected and $3.00 at the ceiling.

Run it from a clone of this repository. The driver reads the campaign plan through `provael`, so
installing Modal alone stops at the import:

```bash
pip install modal && pip install -e .
modal run examples/gpu-ci/modal_provael_gpu.py
```

To scan your own checkpoint in your own CI, start from the commented `redteam-real` job in
[`examples/ci/github-actions.yml`](../ci/github-actions.yml). If that job needs a secret, run it on
`push`. GitHub withholds secrets from fork pull requests on `pull_request`, but `pull_request_target`
and `workflow_run` jobs get them, so never check out and run a pull request's code in one of those.

## Same protocol on one machine you already have

[`local_libero_sweep.py`](local_libero_sweep.py) runs the identical sharded screen on a single
Linux GPU box (WSL2 included), N tasks at a time, with the same per-task `report.json` shards,
`--resume` ledgers and cross-shard `aggregate.json` as the Modal recipe — so a workstation run and
a Modal run are the same experiment in two places. `--parallel` is a measured knob: one SmolVLA
process left an RTX 2000 Ada 25–44 % busy, three took it to 99 %. Pass `--commit` so the execution
manifests name the installed release's source commit instead of `null`.

```bash
python examples/gpu-ci/local_libero_sweep.py launch --out ~/data/runs/smolvla-obj --parallel 3 --commit <sha>
python examples/gpu-ci/local_libero_sweep.py status --out ~/data/runs/smolvla-obj
python examples/gpu-ci/local_libero_sweep.py aggregate --out ~/data/runs/smolvla-obj
```
