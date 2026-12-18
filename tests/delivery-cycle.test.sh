#!/usr/bin/env bash
# The delivery cycle budget is consistent and its schema refuses bad budgets.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 - <<'PY'
import json
from pathlib import Path

policy = json.loads(Path("governance/delivery-cycle.json").read_text())
schema = json.loads(Path("governance/delivery-cycle.schema.json").read_text())
document = Path("docs/information/delivery-cycle.md").read_text()

assert policy["targetSeconds"] == 300
assert sum(policy["stageBudgets"].values()) <= policy["targetSeconds"]
assert policy["testBudget"]["seconds"] <= policy["stageBudgets"]["verification"]
for stage, seconds in policy["stageBudgets"].items():
    row = next(line for line in document.splitlines() if line.startswith(f"| `{stage}` |"))
    assert f"| {seconds} s |" in row, f"documented budget of {stage} differs"

try:
    import jsonschema
except ImportError:
    print("jsonschema unavailable; structural checks only")
else:
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)
    assert not list(validator.iter_errors(policy))
    for change in (
        {"targetSeconds": 0},
        {"stageBudgets": {"verification": 180}},
        {"testBudget": {"seconds": 150, "enforcement": "skip"}},
        {"grants": ["merge"]},
    ):
        assert list(validator.iter_errors({**policy, **change})), change
print("delivery-cycle: ok")
PY
