#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python3 "$repo_root/tests/adoption_legacy_scaffold_test.py"

# Earlier revisions predate the controller. A partial introduction or removal
# must fail the same check as the legacy scaffold tests.
controller="$repo_root/scripts/bootstrap_primary_reconciliation.py"
suite="$repo_root/tests/bootstrap_primary_reconciliation_test.py"
if [[ -e "$controller" || -e "$suite" ]]; then
  if [[ ! -f "$controller" || ! -f "$suite" ]]; then
    echo "Bootstrap reconciliation requires both its controller and test suite." >&2
    exit 1
  fi
  python3 -B "$suite"
fi
