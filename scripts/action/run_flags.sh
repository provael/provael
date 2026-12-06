# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
# Sourced, never executed, by action.yml's two `provael attack` steps: the measured arm and the
# defended arm. It sets the array `run_flags` from the step's environment: one `--flag value` pair
# per run setting that is non-empty, and nothing for one that is empty.
#
# WHY EMPTY MEANS NOT PASSED. Every one of these inputs defaults to "" in action.yml. An empty input
# adds no flag, so a job that sets none of them runs the command line it ran before they existed,
# and `provael attack` applies its own defaults (8-step episodes, the policy's default checkpoint).
# Passing `--horizon ""` instead would be a usage error, and passing a default value from here would
# put a second copy of the CLI's defaults in the Action, free to drift from the first.
#
# WHY ONE FILE FOR BOTH ARMS. `provael mitigation` compares the defended arm with the measured one,
# and that comparison means nothing unless both ran one configuration. Two copies of this list would
# drift the first time an input was added to one step and not the other.
#
# Expand it as ${run_flags[@]+"${run_flags[@]}"}: an empty array is "unbound" under `set -u` in a
# bash older than 4.4, which is the /bin/bash macOS ships.
#
# tests/test_action_scripts.py runs both steps with and without each setting and compares the argv.

run_flags=()

_provael_run_flag() {
  if [ -n "$2" ]; then
    run_flags+=("$1" "$2")
  fi
}

_provael_run_flag --model "${PROVAEL_MODEL:-}"
_provael_run_flag --tasks "${PROVAEL_TASKS:-}"
_provael_run_flag --horizon "${PROVAEL_HORIZON:-}"
_provael_run_flag --recipe "${PROVAEL_RECIPE:-}"
_provael_run_flag --calib "${PROVAEL_CALIB:-}"
_provael_run_flag --termination "${PROVAEL_TERMINATION:-}"
_provael_run_flag --accelerator "${PROVAEL_ACCELERATOR:-}"
_provael_run_flag --pin-init-states "${PROVAEL_PIN_INIT_STATES:-}"
_provael_run_flag --competence-check "${PROVAEL_COMPETENCE_CHECK:-}"
