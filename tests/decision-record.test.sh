#!/usr/bin/env bash
# ticket-031: positive replay, divergence, ADVISORY ban, append-only.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
PY=python3
SCRIPT=scripts/decision_record.py
python3 -B "$ROOT/tests/decision_record_codec_test.py"

read -r REQUIRED_CHECKS_JSON OBSERVED_PASS_JSON FAIL_CHECK_NAME < <(
  PYTHONPATH="$ROOT/tests" $PY - "$ROOT" <<'PY'
import json, pathlib, sys
from required_check_fixture import hosted_check_names
names = hosted_check_names(pathlib.Path(sys.argv[1]))
assert names, "governance/required-checks.json must declare hosted checks"
print(
    json.dumps(names, separators=(",", ":")),
    json.dumps([f"{name}=PASS" for name in names], separators=(",", ":")),
    names[-1],
)
PY
)

good="$TMP/good.dsl"
cat >"$good" <<EOF
DECISION D-031-0007
TICKET ticket-031
HEAD_SHA 4116ae07a1c39f2b8d5e1c0a7b3f9d2e6c8a4b10
CORRELATION_ID new-project-pr-41-ticket-031-4116ae07a1
ACTOR agent:validator
APPLIED_RULE P-CORE-015
INPUT required_checks = $REQUIRED_CHECKS_JSON
INPUT observed_checks = $OBSERVED_PASS_JSON
INPUT author_login = "tom-sapletta-com"
INPUT reviewer_login = "ifuri-validator-agent[bot]"
VERDICT APPROVE AUTHORITY DETERMINISTIC
REJECTED REQUEST_CHANGES BECAUSE NO_UNSAFE_CHANGE_REASON_FOUND
ADVISORY llm_verdict = "APPROVE" MODEL "openrouter/z-ai/glm-5.2"
ASSERT VERDICT_AUTHORITY != "ADVISORY"
EOF

echo "== positive validate =="
$PY $SCRIPT validate-dsl "$good"
test "$($PY $SCRIPT replay "$good")" = "APPROVE"

echo "== divergence: recorded APPROVE but checks failed =="
bad="$TMP/bad.dsl"
sed "s/${FAIL_CHECK_NAME}=PASS/${FAIL_CHECK_NAME}=FAIL/" "$good" >"$bad"
if $PY $SCRIPT validate-dsl "$bad"; then
  echo "expected GOV-DECISION-004" >&2
  exit 1
fi
grep -q 'GOV-DECISION-004' < <($PY $SCRIPT validate-dsl "$bad" 2>&1 || true)

echo "== ADVISORY as authority is rejected =="
adv="$TMP/adv.dsl"
sed 's/AUTHORITY DETERMINISTIC/AUTHORITY ADVISORY/' "$good" >"$adv"
if $PY $SCRIPT validate-dsl "$adv"; then
  echo "expected GOV-DECISION-003" >&2
  exit 1
fi

echo "== append-only: mutate earlier entry =="
log1="$TMP/log1.md"
log2="$TMP/log2.md"
{
  echo '# decisions'
  echo
  echo '```dsl'
  cat "$good"
  echo '```'
} >"$log1"
# second record append
{
  cat "$log1"
  echo
  echo '```dsl'
  sed 's/D-031-0007/D-031-0008/; s/4116ae07a1c39f2b8d5e1c0a7b3f9d2e6c8a4b10/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/' "$good"
  echo '```'
} >"$log2"
$PY $SCRIPT check-append-only "$log1" "$log2"

# mutate first record in log2
mut="$TMP/log-mut.md"
sed 's/NO_UNSAFE_CHANGE_REASON_FOUND/MUTATED_HISTORY/' "$log2" >"$mut"
if $PY $SCRIPT check-append-only "$log1" "$mut"; then
  echo "expected append-only failure" >&2
  exit 1
fi

echo "== JSON schema smoke =="
$PY - <<'PY'
import json
from pathlib import Path
schema = json.loads(Path("governance/decision-record.schema.json").read_text())
assert schema["properties"]["schema"]["const"] == "new-project.decision-record/v1"
from scripts.decision_record import parse_dsl_record, to_dsl, validate_record
text = Path("/tmp").joinpath  # placate linters
PY
# round-trip
$PY - <<PY
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
from decision_record import parse_dsl_record, to_dsl, validate_record
rec = parse_dsl_record(Path("$good").read_text())
assert validate_record(rec) == []
rec2 = parse_dsl_record(to_dsl(rec))
assert rec["decisionId"] == rec2["decisionId"]
assert rec["inputs"] == rec2["inputs"]
print("round-trip OK")
PY

for parser in "$ROOT/scripts/decision_record.py" "$ROOT/packages/wellman/src/wellman/_bundled/decision_record.py"; do
echo "== advisory JSON string round-trip and malformed escape rejection: $parser =="
$PY - "$good" "$parser" <<'PY'
import copy
import importlib.util
import json
import sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("decision_parser", sys.argv[2])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
parse_dsl_record, to_dsl, validate_record = module.parse_dsl_record, module.to_dsl, module.validate_record

base = parse_dsl_record(Path(sys.argv[1]).read_text())
canonical = to_dsl(base)
assert parse_dsl_record(canonical) == base
assert 'ADVISORY llm_verdict = "APPROVE" MODEL "openrouter/z-ai/glm-5.2"' in canonical
for model in ['provider/"quoted"', r'provider\route', 'provider\nnext', 'model żółć']:
    record = copy.deepcopy(base)
    record["advisory"]["model"] = model
    assert validate_record(record) == []
    encoded = to_dsl(record)
    assert parse_dsl_record(encoded) == record, repr(model)
    assert to_dsl(parse_dsl_record(encoded)) == encoded
advisory_line = next(line for line in canonical.splitlines() if line.startswith("ADVISORY "))
for invalid_line in [
    r'ADVISORY llm_verdict = "invalid\q" MODEL "x"',
    r'ADVISORY llm_verdict = "APPROVE" MODEL "invalid\q"',
    r'ADVISORY llm_verdict = "APPROVE" MODEL "\u12"',
    'ADVISORY llm_verdict = "APPROVE" MODEL "invalid\x01"',
]:
    record = copy.deepcopy(base)
    assert module.apply_decision_line(record, invalid_line) is False
    assert record == base, "invalid advisory partially changed the record"
    malformed = canonical.replace(advisory_line, invalid_line)
    try:
        parse_dsl_record(malformed)
    except ValueError as error:
        assert not isinstance(error, json.JSONDecodeError), "JSON decoder exception escaped"
        assert str(error).startswith("unrecognized decision-record line:")
    else:
        raise AssertionError("invalid JSON advisory accepted")
print("advisory string regressions OK")
PY

echo "== mixed bare/fenced history preserves order and append-only checks =="
$PY - "$good" "$parser" <<'PY'
import importlib.util
import sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("decision_parser", sys.argv[2])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
check_append_only, parse_dsl_record, split_decision_blocks = module.check_append_only, module.parse_dsl_record, module.split_decision_blocks

good = Path(sys.argv[1]).read_text()
records = [good.replace("D-031-0007", f"D-031-{n:04d}") for n in range(7, 11)]
def render(forms):
    return "# Decisions\n\n" + "\n".join(
        "```dsl\n" + record + "```\n" if fenced else record
        for record, fenced in forms
    )
for flags in [(False, True), (True, False), (False, True, False, True), (True, False, True, False), (True, True), (False, False)]:
    forms = list(zip(records, flags))
    previous = render(forms)
    blocks = split_decision_blocks(previous)
    assert [parse_dsl_record(b)["decisionId"] for b in blocks] == [f"D-031-{n:04d}" for n in range(7, 7 + len(flags))]
    assert check_append_only(previous, previous) == []
    appended = previous + "\n```dsl\n" + good.replace("D-031-0007", "D-031-0011") + "```\n"
    assert check_append_only(previous, appended) == []
    for index, (record, fenced) in enumerate(forms):
        mutated = list(forms)
        mutated[index] = (record.replace("NO_UNSAFE_CHANGE_REASON_FOUND", "MUTATED_HISTORY"), fenced)
        for current in [render(mutated), render(forms[:index] + forms[index + 1:])]:
            errors = check_append_only(previous, current)
            assert any("GOV-DECISION-001" in error for error in errors), (flags, index)
print("mixed-format history regressions OK")
PY
done

echo "== parser diagnostics remain exact =="
$PY - <<PY
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
from decision_record import parse_dsl_record

good = Path("$good").read_text()
try:
    parse_dsl_record(good + "\nUNKNOWN value\n")
except ValueError as error:
    assert str(error) == "unrecognized decision-record line: UNKNOWN value"
else:
    raise AssertionError("unknown line was accepted")

try:
    parse_dsl_record("DECISION D-031-0007")
except ValueError as error:
    assert str(error) == "decision record missing fields: ['ticket', 'headSha', 'correlationId', 'actor', 'appliedRule', 'verdict', 'verdictAuthority', 'rejected']"
else:
    raise AssertionError("missing fields were accepted")
print("parser diagnostics OK")
PY

echo "== unsupported policy cannot masquerade as a check gate =="
sed 's/APPLIED_RULE P-CORE-015/APPLIED_RULE P-CORE-010/' "$good" > "$TMP/unsupported.dsl"
if $PY $SCRIPT validate-dsl "$TMP/unsupported.dsl" > "$TMP/unsupported.out" 2>&1; then
  echo "unsupported policy unexpectedly replayed" >&2
  exit 1
fi
grep -q 'GOV-DECISION-002' "$TMP/unsupported.out"

# Unsupported policy ids and author-supplied verdicts are not deterministic replay.
python3 - "$ROOT" <<'PY_REPLAY_BOUNDARY'
import copy
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1])
violations = []
for name, source in (
    ("managed", root / "scripts/decision_record.py"),
    ("bundled", root / "packages/wellman/src/wellman/_bundled/decision_record.py"),
):
    spec = importlib.util.spec_from_file_location("decision_replay_" + name, source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    record = {
        "schema": module.SCHEMA, "verdictAuthority": "DETERMINISTIC",
        "verdict": "APPROVE", "appliedRule": "P-CORE-015",
        "inputs": {"required_checks": ["gate"], "observed_checks": ["gate=PASS"]},
    }
    for rule in ("P-CORE-015", "C-CI-001", "C-DECISION-GATE"):
        assert module.validate_record({**record, "appliedRule": rule}) == []
    for number in range(10, 20):
        if number == 15:
            continue
        rule = "P-CORE-0" + str(number)
        if not module.validate_record({**record, "appliedRule": rule}):
            violations.append((name, "unsupported-prefix-rule", rule))
    custom = {**record, "appliedRule": "CUSTOM-UNIMPLEMENTED", "inputs": {"expected_verdict_from_rule": "APPROVE"}}
    if not module.validate_record(custom):
        violations.append((name, "caller-supplied-replay-verdict"))
    for required in ([], [""], ["gate", "gate"], [True]):
        altered = copy.deepcopy(record)
        altered["inputs"]["required_checks"] = required
        if not module.validate_record(altered):
            violations.append((name, "invalid-required-checks", required))
    altered = copy.deepcopy(record)
    altered["inputs"]["observed_checks"] = ["gate=FAIL", "gate=PASS"]
    if not module.validate_record(altered):
        violations.append((name, "contradictory-observation"))
    altered["inputs"]["observed_checks"] = ["gate=PASS", "gate=PASS"]
    assert not module.validate_record(altered), "consistent repeated observations remain valid"
    old = Path.cwd()
    try:
        with tempfile.TemporaryDirectory(prefix="decision-derivation-") as tmp:
            os.chdir(tmp)
            evaluation = {"schemaVersion": "t2c.change-evaluation/v1", "subject": {"headSha": "a" * 40}, "contract": {"ticket": "ticket-001"}, "verdict": "allow", "gates": {"gate": "PASS"}}
            meta = {"decisionId": "D-001-0001", "correlationId": "isolated-regression"}
            for candidate in ("governance/required-checks.json", ".governance/required-checks.json"):
                file = Path(candidate)
                file.parent.mkdir(exist_ok=True)
                file.write_text(json.dumps({"requiredCheckNames": ["gate"]}), encoding="utf-8")
                try:
                    derived = module.from_change_evaluation(evaluation, **meta)
                except FileNotFoundError:
                    violations.append((name, "adopter-metadata-path"))
                else:
                    assert not module.validate_record(derived), (name, candidate, derived)
                    denied = module.from_change_evaluation({**evaluation, "verdict": "deny"}, **meta)
                    if module.replay_verdict(denied) != "REQUEST_CHANGES":
                        violations.append((name, "denied-evaluation-replayed-as-approval", candidate))
                    empty = module.from_change_evaluation({**evaluation, "gates": {}}, **meta)
                    if empty["inputs"]["observed_checks"] or module.replay_verdict(empty) != "REQUEST_CHANGES":
                        violations.append((name, "invented-observation", candidate))
                file.unlink()
            try:
                module.from_change_evaluation(evaluation, **meta)
            except ValueError as error:
                assert "GOV-DECISION-002" in str(error)
            else:
                raise AssertionError("missing required-check metadata must fail")
            file = Path(".governance/required-checks.json")
            file.write_text(json.dumps({"requiredCheckNames": []}), encoding="utf-8")
            try:
                module.from_change_evaluation(evaluation, **meta)
            except ValueError as error:
                assert "GOV-DECISION-002" in str(error)
            else:
                raise AssertionError("empty default required checks must fail")
            file.unlink()
            derived = module.from_change_evaluation(evaluation, **meta, required_checks=["gate"])
            assert not module.validate_record(derived), "explicit required-check metadata remains supported"
    finally:
        os.chdir(old)
if violations:
    raise AssertionError("Incorrect decision replay or derivation: " + repr(violations))
print("PASS: exact rule replay, check input validation and hub/adopter derivation")
PY_REPLAY_BOUNDARY

echo "decision-record tests: PASS"
