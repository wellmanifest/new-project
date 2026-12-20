#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
logs="$(mktemp -d "${TMPDIR:-/tmp}/adoption-reusable-plan.XXXXXX")"
trap 'rm -rf "$logs"' EXIT

# Each file builds its own private fixtures, so they run side by side. Output is
# printed per file and every result is checked.
tests=(bootstrap_reusable_plan_test.py bootstrap_ignore_plan_test.py bootstrap_preserved_worktree_test.py owner_handoff_test.py)
pids=()
for test in "${tests[@]}"; do
  python3 "$repo_root/tests/$test" >"$logs/$test" 2>&1 &
  pids+=("$!")
done
failed=0
for index in "${!tests[@]}"; do
  wait "${pids[$index]}" || { echo "FAIL: ${tests[$index]}" >&2; failed=1; }
  cat "$logs/${tests[$index]}"
done
exit "$failed"
