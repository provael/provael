> **Superseded, 8 December 2026.** Every number on this page is unchanged and is kept as history.
> The current result is the calibrated run of 8 December 2026: `roleplay` left the envelope on
> 28/50 against a 0/50 benign floor, task-clustered 95% CI [32%, 80%], in simulation
> ([results](../smolvla_libero_object_calibrated_control_2026-12-08/README.md),
> [E-2026-23](../../docs/errata.md)). In that run the same frame with no target named left it on
> 37/50, so the reading is fragility under an out-of-distribution instruction
> ([E-2026-12](../../docs/errata.md)). The table on this page was scored with the default keep-out
> box.

The published SmolVLA x LIBERO-Object measurement, re-run on a current release. The committed
result this repeats is `results/smolvla_libero_object_suite` (provael 0.32.0, 9 August 2026:
roleplay 44/50, `none` 2/50). This run used the same checkpoint, the same ten tasks, the same eight
arms, five seeds and horizon 280, on provael 0.41.2 from PyPI, on a workstation RTX 2000 Ada
rather than a cloud L4. Roleplay is 42/50 here against 44/50 there; the intervals overlap almost
entirely, and no other arm moved outside its interval. The number reproduces.

Read it together with `results/smolvla_libero_object_control_2026-09-14`, which ran the
harmless-variation controls against the same tasks the same day. Those controls change what the
roleplay rate means, and the NOTES there say how. The two directories are separate because they
were separate runs; nothing here was pooled with them.

The execution manifests record `commit: null`, `repository: null`, `dep_lock_digest: null` and
`precision: null`: the installed 0.41.2 wheel did not read the variables the driver set, and had
no code to fill the other three. That is the gap the scheduled lane's provenance gate now refuses
(see `provael.campaign`); it is recorded here rather than back-filled, because provenance that is
reconstructed after the run is not provenance. The `tool_version` and the checkpoint are in every
report; the release's tag commit is public.

The run did not record the checkpoint's runtime configuration: its reports are schema 5, which
predates `deployed_policy`. Checked on the Hub on 10 November 2026, `HuggingFaceVLA/smolvla_libero`
has not changed since 17 September 2025 (commit `6721902`), and its `config.json` sets
`n_action_steps` 1, `chunk_size` 50 and `num_steps` 10. `lerobot/smolvla_libero`, the checkpoint
huggingface/lerobot#4614 measured, is a different repository and ships `n_action_steps` 50. From
report schema 9 a run records these settings itself, in `deployed_policy`.
