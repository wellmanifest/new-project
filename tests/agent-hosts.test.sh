#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
cache="$root/.subactor/cache"
if [[ -L "$root/.subactor" || -L "$cache" ]]; then
  echo 'FAIL: fixture cache must not be symlinked' >&2
  exit 1
fi
mkdir -p "$cache"
tmp="$(mktemp -d "$cache/agent-hosts.XXXXXX")"
trap 'rm -rf "$tmp"' EXIT

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

[[ -x "$root/scripts/install-agent-hosts.sh" ]] || fail "installer must be executable"
[[ -x "$root/.githooks/pre-commit" ]] || fail "hook must be executable"
grep -Fq 'GOV-AGENT-HOST-001' "$root/.githooks/pre-commit" || fail "hook must emit GOV-AGENT-HOST-001"
grep -Fq 'verify-pin --root "$root" --staged' "$root/template/files/pre-commit.template.sh" \
  || fail "managed hook must validate the staged local standard pin"
! grep -Eq 'git[[:space:]]+(fetch|pull)' "$root/template/files/pre-commit.template.sh" \
  || fail "managed pre-commit must never fetch or pull"
grep -Fq 'new-ticket.sh' "$root/GEMINI.md" || fail "GEMINI.md must require new-ticket.sh"
grep -Fq 'new-ticket.sh' "$root/CLAUDE.md" || fail "CLAUDE.md must require new-ticket.sh"
grep -Fq 'alwaysApply: true' "$root/.cursor/rules/new-project-standard.mdc" || fail "Cursor rule must alwaysApply"
grep -Fq '<!-- wellmanifest:source-links:v1 -->' "$root/AGENTS.md" \
  || fail "AGENTS.md must expose the managed source-links marker"
grep -Fq 'https://github.com/wellmanifest/worktrees/blob/main/models/worktrees.schema.json' "$root/AGENTS.md" \
  || fail "AGENTS.md must link a concrete wellmanifest dependency file"
grep -Fq 'https://github.com/wellmanifest/llm/blob/main/README.md' "$root/AGENTS.md" \
  || fail "AGENTS.md must link the provider-neutral LLM policy standard"
grep -Fq 'https://github.com/wellmanifest/llm/blob/main/README.md' "$root/template/files/AGENTS.template.md" \
  || fail "AGENTS template must link the provider-neutral LLM policy standard"

# Host guidance must agree with the allocator and C-CONCURRENCY-002; offline
# allocation is valid and does not authorize an unsolicited remote refresh.
python3 - "$root" <<'PYREFRESH'
import pathlib, sys
root = pathlib.Path(sys.argv[1])
for path in ('AGENTS.md', 'template/files/AGENTS.template.md'):
    text = ' '.join((root / path).read_text().split())
    assert 'local and already-fetched remote refs' in text, path
    assert 'Fetch/prune only when explicitly requested via `--refresh-remote`' in text, path
    assert 'after fetching/pruning' not in text, path
contributing = (root / 'CONTRIBUTING.md').read_text()
assert 'DO FETCH_AND_PRUNE_KNOWN_REMOTE_REFS WHEN REMOTE_REFRESH_EXPLICITLY_REQUESTED' in contributing
assert '`VERSION 17`' not in contributing
assert 'WHEN MATERIAL_SCOPE_AUTHORITY_DESTRUCTIVE_OR_PUBLICATION_DECISION_MADE' in contributing
assert 'WHEN AGENT_DECISION_AFFECTS_REPOSITORY_STATE' not in contributing
assert 'TO "project/{TICKET_ID}/decisions.md" WHEN NO_MATCHING_RECOMPUTABLE_EVIDENCE_EXISTS' in contributing
assert 'FORBID RECURSIVE_CHECKPOINT_OR_DECISION_FOR_WRITING_THE_CHECKPOINT_ITSELF' in contributing
for path in ('AGENTS.md', 'template/files/AGENTS.template.md'):
    text = ' '.join((root / path).read_text().split())
    assert 'Reuse the matching authorized ticket/worktree before allocating another' in text, path
    assert 'not chat-agent count' in text, path
    assert 'Worktrees v5 still requires a canonical linked delivery checkout' in text, path
    assert 'classify-action --action <action>' in text, path
    assert 'Do not recursively log the act of writing evidence' in text, path
    assert 'branch/worktree per implementation ticket' not in text, path
policy = (root / 'POLICY.md').read_text()
assert 'DO REUSE_MATCHING_AUTHORIZED_CHECKOUT_BEFORE_CONSIDERING_NEW_ALLOCATION' in policy
assert 'FORBID INFER_SINGLE_WRITER_FROM_CHAT_PARTICIPANT_COUNT' in policy
assert 'DO FINALIZE_TRACKED_CARRIERS_AND_CHECK_FORMAT_BEFORE_SNAPSHOT_AND_LEASE_RELEASE' in policy
sys.path.insert(0, str(root / 'scripts'))
from policy_dsl_check import parse_markdown
rules = {rule['id']: rule for rule in parse_markdown(contributing)['rules']}
allocation = next(action for action in rules['C-CONCURRENCY-005']['actions'] if action['opcode'] == 'ALLOCATE')
append = next(action for action in rules['C-DECISION-001']['actions'] if action['opcode'] == 'APPEND')
assert allocation['guard'] is not None, 'allocation must be conditional, not an unconditional opcode'
assert append['guard'] is not None, 'reuse must prevent unconditional duplicate append'
parse_markdown(policy)
PYREFRESH

# The same managed instruction reaches every adopter. Local green tests and
# navigation links must never turn into authority to evade protected review.
python3 - "$root" <<'PYREVIEW'
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
sections = []
for path in ('AGENTS.md', 'template/files/AGENTS.template.md'):
    text = (root / path).read_text()
    normalized = ' '.join(text.split())
    start = '<!-- wellmanifest:protected-delivery:start -->'
    end = '<!-- wellmanifest:protected-delivery:end -->'
    assert text.count(start) == text.count(end) == 1, path
    sections.append(text.split(start)[1].split(end)[0])
    for forbidden in (
        'wellmanifest:autonomous-merge',
        'Autonomous Merge Authorized',
        'automated reviewer profile rotation',
        'submitting approval via an alternate authorized account',
        'gh pr merge --admin',
        'git worktree remove --force',
        'WIP concurrency limits in `ticket-lifecycle` are waived',
    ):
        assert forbidden not in normalized, (path, forbidden)
    for required in (
        'Passing tests is necessary, but never grants review or merge authority.',
        'only the protected controller may merge',
        'Approval must bind the exact repository, PR, HEAD, ticket and trusted actor',
        'Never self-approve, rotate reviewer accounts, bypass branch protection',
        'preserve the exact-head checkpoint and signed review progress',
        'obtain fresh validation for the resulting HEAD',
        'Review and publication retain the declared WIP limits.',
        'Preserve unknown or unique data',
        'manual-owner-override',
    ):
        assert required in normalized, (path, required)
assert sections[0] == sections[1], 'hub and adopted protected guidance diverge'
print('Protected review boundary in hub and adopter guidance: PASS')
PYREVIEW

echo "== proportional action classification has no filesystem effects =="
python3 - "$root" <<'PYCLASSIFY'
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1])
sys.path.insert(0, str(root / 'scripts'))
from decision_record import ACTION_EVIDENCE, classify_action

routine = {'read-only', 'local-check', 'routine-edit', 'format', 'evidence-write', 'checkpoint'}
material = {'scope-change', 'authority-change', 'publication', 'destructive-change'}
assert set(ACTION_EVIDENCE) == routine | material
expected_fields = {'schema', 'action', 'decisionRecordRequired', 'evidenceKind',
                   'reuseMatchingEvidence', 'createsWorktree', 'grantsAuthority'}
with tempfile.TemporaryDirectory(prefix='decision-classify-') as directory:
    for action in sorted(routine | material):
        result = subprocess.run(
            [sys.executable, str(root / 'scripts/decision_record.py'),
             'classify-action', '--action', action],
            cwd=directory, capture_output=True, text=True, check=True)
        report = json.loads(result.stdout)
        assert set(report) == expected_fields, report
        assert report == classify_action(action)
        assert report['schema'] == 'new-project.action-classification/v1'
        assert report['decisionRecordRequired'] == (action in material)
        assert report['reuseMatchingEvidence'] is True
        assert report['createsWorktree'] is False
        assert report['grantsAuthority'] is False
        assert 'verdict' not in report and 'APPROVE' not in result.stdout
        assert not list(Path(directory).iterdir()), 'classification wrote artifacts'
    for arguments in ([], ['--action', 'invented'], ['--action', 'local-check', '--approve']):
        bad = subprocess.run([sys.executable, str(root / 'scripts/decision_record.py'),
                              'classify-action', *arguments],
                             cwd=directory, capture_output=True, text=True)
        assert bad.returncode == 2, arguments
        assert not list(Path(directory).iterdir())
for value in ('invented', '', None, [], {'action': 'local-check'}):
    try:
        classify_action(value)
    except ValueError:
        pass
    else:
        raise AssertionError('untyped or unknown action accepted')
print('10 action classes and negative/no-effect cases: PASS')
PYCLASSIFY

# Activating the hub must resolve runtime sources instead of requiring a
# duplicate adopter .governance tree. Missing source files still fail closed.
python3 - "$root" "$tmp/hub" <<'PYHUB'
import json,pathlib,shutil,subprocess,sys
source=pathlib.Path(sys.argv[1]);target=pathlib.Path(sys.argv[2]);target.mkdir()
contract=json.loads((source/'governance/agent-hosts.json').read_text())
package=json.loads((source/'governance/package-manifest.json').read_text())
paths={row['target']:row['source'] for row in package['files']}
files=[h['file'] for h in contract['hosts']]+[contract['hook']['path']]
files += contract['hook'].get('additionalHooks', [])
files += [paths.get(p,p) for p in contract['hook']['runtimeFiles']]
files += ['governance/agent-hosts.json','governance/manifest.hub.json','governance/package-manifest.json','scripts/install-agent-hosts.sh']
for name in files:
    dst=target/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source/name,dst)
subprocess.run(['git','init','--quiet',str(target)],check=True)
subprocess.run(['bash','scripts/install-agent-hosts.sh'],cwd=target,check=True)
subprocess.run(['bash','scripts/install-agent-hosts.sh','--check'],cwd=target,check=True)
assert not (target/'.governance').exists()
(target/paths[contract['hook']['runtimeFiles'][0]]).unlink()
failure=subprocess.run(['bash','scripts/install-agent-hosts.sh','--check'],cwd=target,capture_output=True,text=True)
assert failure.returncode != 0 and 'GOV-AGENT-HOST-004' in failure.stderr
PYHUB

# Activation must reject disabled hooks and malformed contracts without effects.
python3 - "$root" "$tmp/activation" <<'PYACT'
import json, pathlib, shutil, subprocess, sys
source, target = map(pathlib.Path, sys.argv[1:])
target.mkdir()
subprocess.run(['git', 'init', '--quiet', str(target)], check=True)
def run(*args):
    return subprocess.run(['bash', str(source/'scripts/install-agent-hosts.sh'),
                           '--source', str(source), '--target', str(target), *args],
                          capture_output=True, text=True)
assert run().returncode == 0
hook = target/'.githooks/pre-commit'
hook.chmod(0o644)
result = run('--check')
assert result.returncode != 0, 'disabled hook incorrectly reported active'
assert hook.stat().st_mode & 0o111 == 0, '--check mutated permissions'
contract = target/'.governance/agent-hosts.json'
original = contract.read_text()
value = json.loads(original)
del value['hosts']
contract.write_text(json.dumps(value))
subprocess.run(['git', '-C', str(target), 'config', '--unset', 'core.hooksPath'], check=True)
result = subprocess.run(['bash', str(source/'scripts/install-agent-hosts.sh'),
                         '--source', str(target), '--target', str(target)],
                        capture_output=True, text=True)
assert result.returncode != 0, 'malformed contract incorrectly activated'
assert subprocess.run(['git', '-C', str(target), 'config', '--get', 'core.hooksPath'],
                      capture_output=True).returncode != 0
contract.write_text(original)
# Bootstrap preflights all sources before overwriting any target file.
broken = target.parent/'broken-source'
def ignore_fixture_state(directory, names):
    location = pathlib.Path(directory)
    if location == source:
        return set(names) & {'.git', '.worktrees', 'worktrees', '.koru'}
    if location == source/'.subactor':
        return set(names) - {'manifest.json', '.gitignore'}
    return set()
shutil.copytree(source, broken, ignore=ignore_fixture_state)
assert not (broken/'.koru').exists(), 'private Koru state copied into source fixture'
assert {p.name for p in (broken/'.subactor').iterdir()} == {'manifest.json', '.gitignore'}
for name in ('manifest.json', '.gitignore'):
    assert (broken/'.subactor'/name).read_bytes() == (source/'.subactor'/name).read_bytes()
package = json.loads((broken/'governance/package-manifest.json').read_text())
files = {row['target']:row['source'] for row in package['files']}
missing = json.loads(original)['hook']['runtimeFiles'][-1]
(broken/files[missing]).unlink()
(target/'GEMINI.md').write_text('existing instructions\n')
result = subprocess.run(['bash', str(source/'scripts/install-agent-hosts.sh'),
                         '--source', str(broken), '--target', str(target)],
                        capture_output=True, text=True)
assert result.returncode != 0
assert (target/'GEMINI.md').read_text() == 'existing instructions\n', 'partial bootstrap overwrite'
# A missing manifest mapping is also rejected before copying host instructions.
shutil.copy2(source/files[missing], broken/files[missing])
package['files'] = [row for row in package['files'] if row['target'] != missing]
(broken/'governance/package-manifest.json').write_text(json.dumps(package))
result = subprocess.run(['bash', str(source/'scripts/install-agent-hosts.sh'),
                         '--source', str(broken), '--target', str(target)],
                        capture_output=True, text=True)
assert result.returncode != 0
assert (target/'GEMINI.md').read_text() == 'existing instructions\n'
PYACT

mapfile -t closed_statuses < <(python3 - "$root" <<'PY'
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
hub = json.loads((root / "governance/manifest.hub.json").read_text())
default = json.loads((root / "governance/manifest.default.json").read_text())
hub_statuses = hub["ticket"]["closedStatuses"]
default_statuses = default["ticket"]["closedStatuses"]
if hub_statuses != default_statuses:
    raise SystemExit("hub and adopter manifests declare different closedStatuses")
print("\n".join(hub_statuses))
PY
)
[[ "${closed_statuses[*]}" == "DONE CANCELLED" ]] \
  || fail "terminal hook regression must cover every declared closed status"
for closed_status in "${closed_statuses[@]}"; do
  grep -Fq "$closed_status" "$root/.githooks/pre-commit" \
    || fail "hub hook must recognize declared terminal status $closed_status"
  grep -Fq "$closed_status" "$root/template/files/pre-commit.template.sh" \
    || fail "adopter hook must recognize declared terminal status $closed_status"
done

mapfile -t non_active_statuses < <(python3 - "$root" <<'PY'
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
hub = json.loads((root / "governance/manifest.hub.json").read_text())
default = json.loads((root / "governance/manifest.default.json").read_text())
hub_statuses = hub["ticket"]["nonActiveStatuses"]
default_statuses = default["ticket"]["nonActiveStatuses"]
if hub_statuses != default_statuses:
    raise SystemExit("hub and adopter manifests declare different nonActiveStatuses")
print("\n".join(hub_statuses))
PY
)
[[ "${non_active_statuses[*]}" == "BACKLOG PLAN BLOCKED" ]] \
  || fail "non-active hook regression must cover every declared non-active status"
for non_active_status in "${non_active_statuses[@]}"; do
  grep -Fq "$non_active_status" "$root/.githooks/pre-commit" \
    || fail "hub hook must recognize declared non-active status $non_active_status"
  grep -Fq "$non_active_status" "$root/template/files/pre-commit.template.sh" \
    || fail "adopter hook must recognize declared non-active status $non_active_status"
done

python3 - "$root" <<'PY'
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
package = json.loads((root / "governance/package-manifest.json").read_text())
findings = []
for entry in package["files"]:
    if entry["strategy"] not in {"managed", "extendable"}:
        continue
    source = root / entry["source"]
    for number, line in enumerate(source.read_bytes().splitlines(), start=1):
        if line.endswith((b" ", b"\t")):
            findings.append(f"{entry['source']}:{number}")
if findings:
    print("managed package sources contain trailing whitespace:", file=sys.stderr)
    print("\n".join(findings), file=sys.stderr)
    raise SystemExit(1)
PY

git init -q "$tmp/adopter"
git -C "$tmp/adopter" config user.email "test@example.com"
git -C "$tmp/adopter" config user.name "Test"
git -C "$tmp/adopter" config commit.gpgsign false
echo "readme" > "$tmp/adopter/README.md"
git -C "$tmp/adopter" add README.md
git -C "$tmp/adopter" commit -qm "seed"
"$root/scripts/install-agent-hosts.sh" --source "$root" --target "$tmp/adopter"
[[ -f "$tmp/adopter/GEMINI.md" ]] || fail "installer must copy GEMINI.md"
[[ -f "$tmp/adopter/CLAUDE.md" ]] || fail "installer must copy CLAUDE.md"
[[ -x "$tmp/adopter/.githooks/pre-commit" ]] || fail "installer must copy executable hook"
[[ -f "$tmp/adopter/.governance/worktree_guard.py" ]] || fail "installer must copy worktree guard"
[[ "$(git -C "$tmp/adopter" config --get core.hooksPath)" == ".githooks" ]] || fail "installer must set core.hooksPath"

# This legacy fixture isolates status/overlap composition. Actual writer
# enforcement with both hooks is exercised by pre_push_hook_test.py below.
printf '%s\n' 'raise SystemExit(0)' > "$tmp/adopter/.governance/change_lease_check.py"

# Replace the real runner with a deterministic spy. The overlap algorithm has
# its own suite; this fixture proves the managed lifecycle hook composes it into
# every successful path and propagates a negative verdict.
cat > "$tmp/adopter/.governance/worktree_guard.py" <<'PY'
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
counter = root / ".guard-invocations"
count = int(counter.read_text(encoding="utf-8")) if counter.exists() else 0
counter.write_text(str(count + 1), encoding="utf-8")
if (root / ".guard-fail").exists():
    print("GOV-WORKTREE-OVERLAP-FAIL: deterministic fixture rejection", file=sys.stderr)
    raise SystemExit(1)
PY

echo "change" >> "$tmp/adopter/README.md"
git -C "$tmp/adopter" add README.md
if git -C "$tmp/adopter" commit -qm "unbound"; then
  fail "commit on main without a ticket must be rejected"
fi
git -C "$tmp/adopter" checkout -qb ticket/001-demo
if git -C "$tmp/adopter" commit -qm "missing ticket dir"; then
  fail "ticket branch without project/ticket-001 must be rejected"
fi

mkdir -p "$tmp/adopter/project/ticket-001"
cat > "$tmp/adopter/project/ticket-001/README.md" <<'EOF'
# Ticket 001

- **Status**: BACKLOG
EOF
git -C "$tmp/adopter" add project/ticket-001/README.md README.md
if git -C "$tmp/adopter" commit -qm "not in progress"; then
  fail "BACKLOG ticket must be rejected"
fi

sed -i 's/BACKLOG/IN_PROGRESS/' "$tmp/adopter/project/ticket-001/README.md"
git -C "$tmp/adopter" add project/ticket-001/README.md README.md

touch "$tmp/adopter/.guard-fail"
if git -C "$tmp/adopter" commit -qm "overlap verdict bypass" 2> "$tmp/guard-fail.err"; then
  fail "negative worktree guard verdict must reject an IN_PROGRESS commit"
fi
grep -Fq 'GOV-WORKTREE-OVERLAP-FAIL' "$tmp/guard-fail.err" \
  || fail "negative guard verdict must remain visible"
[[ "$(cat "$tmp/adopter/.guard-invocations")" == "1" ]] \
  || fail "IN_PROGRESS path must invoke the guard before rejecting"
rm "$tmp/adopter/.guard-fail"
git -C "$tmp/adopter" commit -qm "bound to ticket-001" || fail "IN_PROGRESS ticket branch must commit"
[[ "$(cat "$tmp/adopter/.guard-invocations")" == "2" ]] \
  || fail "IN_PROGRESS success must invoke the guard"

for non_active_status in "${non_active_statuses[@]}"; do
  sed -i "s/IN_PROGRESS/$non_active_status/" "$tmp/adopter/project/ticket-001/README.md"
  git -C "$tmp/adopter" add project/ticket-001/README.md
  git -C "$tmp/adopter" commit -qm "pause ticket-001 as $non_active_status" \
    || fail "$non_active_status governance-only transition must commit"

  echo "implementation while $non_active_status" >> "$tmp/adopter/README.md"
  git -C "$tmp/adopter" add README.md
  if git -C "$tmp/adopter" commit -qm "non-active implementation"; then
    fail "$non_active_status ticket must reject implementation"
  fi
  git -C "$tmp/adopter" reset -q --hard HEAD

  sed -i "s/$non_active_status/IN_PROGRESS/" "$tmp/adopter/project/ticket-001/README.md"
  git -C "$tmp/adopter" add project/ticket-001/README.md
  git -C "$tmp/adopter" commit -qm "resume ticket-001 from $non_active_status" \
    || fail "IN_PROGRESS resume from $non_active_status must commit"
done
[[ "$(cat "$tmp/adopter/.guard-invocations")" == "8" ]] \
  || fail "non-active transitions and resumes must invoke the guard"

# The pin validator reads only the local staged manifest, lock and managed
# digests. A command spy proves that no fetch/pull is attempted, and the check
# leaves both HEAD and the index/worktree status unchanged.
pinrepo="$tmp/pinrepo"
mkdir -p "$pinrepo/.subactor" "$pinrepo/.governance" "$tmp/fakebin"
git init -q "$pinrepo"
git -C "$pinrepo" config user.email "test@example.com"
git -C "$pinrepo" config user.name "Test"
cp "$root/.subactor/manifest.json" "$pinrepo/.subactor/manifest.json"
cp "$root/.subactor/.gitignore" "$pinrepo/.subactor/.gitignore"
cp "$root/scripts/work_continuity.py" "$pinrepo/.governance/work_continuity.py"
python3 - "$pinrepo" <<'PY'
import hashlib
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
managed = {}
for relative in ('.subactor/manifest.json', '.subactor/.gitignore'):
    managed[relative] = hashlib.sha256((root / relative).read_bytes()).hexdigest()
lock = {
    'schema': 'new-project.lock/v1',
    'standard': {
        'id': 'wellmanifest/new-project',
        'version': '0.20.18',
        'sourceRepository': 'wellmanifest/new-project',
        'sourceRevision': '1' * 40,
        'publicationStatus': 'published',
    },
    'managedFiles': managed,
}
(root / '.governance/manifest.lock.json').write_text(
    json.dumps(lock, indent=2) + '\n', encoding='utf-8'
)
PY
git -C "$pinrepo" add .
real_git="$(command -v git)"
cat > "$tmp/fakebin/git" <<EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" >> "\$GIT_TRACE_ARGS"
exec "$real_git" "\$@"
EOF
chmod +x "$tmp/fakebin/git"
pin_trace="$tmp/pin-git-commands"
before_pin_status="$(git -C "$pinrepo" status --porcelain=v1)"
before_pin_head="$(git -C "$pinrepo" rev-parse --verify HEAD 2>/dev/null || true)"
GIT_TRACE_ARGS="$pin_trace" PATH="$tmp/fakebin:$PATH" \
  python3 "$pinrepo/.governance/work_continuity.py" verify-pin \
    --root "$pinrepo" --staged > "$tmp/pin-pass.json"
grep -q '"networkAccess": false' "$tmp/pin-pass.json"
grep -q '"mutated": false' "$tmp/pin-pass.json"
! grep -Eq '(^| )(fetch|pull)( |$)' "$pin_trace" || fail "pin validation used the network"
[[ "$(git -C "$pinrepo" status --porcelain=v1)" == "$before_pin_status" ]] \
  || fail "pin validation mutated index or worktree"
[[ "$(git -C "$pinrepo" rev-parse --verify HEAD 2>/dev/null || true)" == "$before_pin_head" ]] \
  || fail "pin validation mutated HEAD"

python3 - "$pinrepo/.subactor/manifest.json" <<'PY'
import json
import sys
path = sys.argv[1]
value = json.load(open(path, encoding='utf-8'))
value['continuity']['checkpointIndexMaxEntries'] = 1
open(path, 'w', encoding='utf-8').write(json.dumps(value, indent=2) + '\n')
PY
git -C "$pinrepo" add .subactor/manifest.json
status=0
python3 "$pinrepo/.governance/work_continuity.py" verify-pin \
  --root "$pinrepo" --staged > "$tmp/pin-drift.out" 2> "$tmp/pin-drift.err" || status=$?
test "$status" -eq 2
grep -Fq 'GOV-CONTINUITY-001' "$tmp/pin-drift.err"

# Status authority comes from the staged snapshot. An unstaged IN_PROGRESS
# working-tree value must not authorize a staged BACKLOG ticket plus source.
sed -i 's/IN_PROGRESS/BACKLOG/' "$tmp/adopter/project/ticket-001/README.md"
git -C "$tmp/adopter" add project/ticket-001/README.md
sed -i 's/BACKLOG/IN_PROGRESS/' "$tmp/adopter/project/ticket-001/README.md"
echo "staged bypass" >> "$tmp/adopter/README.md"
git -C "$tmp/adopter" add README.md
if git -C "$tmp/adopter" commit -qm "staged status bypass"; then
  fail "unstaged IN_PROGRESS must not override staged BACKLOG"
fi
git -C "$tmp/adopter" reset -q --hard HEAD

# Tracking carriers cannot manufacture a repository delivery on their own.
printf '%s\n' 'status-only evidence' >> "$tmp/adopter/project/ticket-001/README.md"
git -C "$tmp/adopter" add project/ticket-001/README.md
if git -C "$tmp/adopter" commit -qm "ticket-only status" 2> "$tmp/tracking-only.err"; then
  fail "ticket-only commit must be rejected"
fi
grep -Fq 'GOV-AGENT-HOST-007' "$tmp/tracking-only.err" \
  || fail "ticket-only rejection must expose GOV-AGENT-HOST-007"

# Once the ticket branch already delivers a material change relative to its
# target, a carrier-only follow-up (such as a requested delivery contract) is
# admitted; CI still validates the whole range.
git -C "$tmp/adopter" update-ref refs/remotes/origin/main "$(git -C "$tmp/adopter" rev-list --max-parents=0 HEAD)"
git -C "$tmp/adopter" commit -qm "docs: ticket follow-up after material change (ticket-001)" \
  || fail "carrier-only follow-up on a branch with material delivery must be admitted"
git -C "$tmp/adopter" reset -q --hard HEAD~1
git -C "$tmp/adopter" update-ref refs/remotes/origin/main HEAD
printf '%s\n' 'status-only evidence' >> "$tmp/adopter/project/ticket-001/README.md"
git -C "$tmp/adopter" add project/ticket-001/README.md
if git -C "$tmp/adopter" commit -qm "docs: ticket-only at target (ticket-001)" 2> "$tmp/tracking-at-target.err"; then
  fail "carrier-only commit without material delivery beyond the target must be rejected"
fi
grep -Fq 'GOV-AGENT-HOST-007' "$tmp/tracking-at-target.err" \
  || fail "carrier-only rejection at target must expose GOV-AGENT-HOST-007"
git -C "$tmp/adopter" update-ref -d refs/remotes/origin/main
git -C "$tmp/adopter" reset -q --hard HEAD

# A deletion is a real tree change, so it counts as material delivery: a ticket
# whose only change is removing a stray file can commit (ticket-753).
printf '%s\n' 'stray operational log' > "$tmp/adopter/gate.log"
git -C "$tmp/adopter" add gate.log
git -C "$tmp/adopter" commit -qm "add stray log (ticket-001)" \
  || fail "a material file must be committable on the ticket branch"
printf '%s\n' 'status-only evidence' >> "$tmp/adopter/project/ticket-001/README.md"
git -C "$tmp/adopter" rm -q gate.log
git -C "$tmp/adopter" add project/ticket-001/README.md
if ! git -C "$tmp/adopter" commit -qm "remove the stray log (ticket-001)" 2> "$tmp/deletion-only.err"; then
  cat "$tmp/deletion-only.err" >&2
  fail "a deletion-only change must count as material delivery, not GOV-AGENT-HOST-007"
fi
[[ -e "$tmp/adopter/gate.log" ]] && fail "the deletion must reach the committed tree"
git -C "$tmp/adopter" reset -q --hard HEAD

# Renames are material even when Git reports R rather than A/M. Exercise each
# complete hook with actual staged renames, preserving the carrier/status gates.
python3 - "$root" "$tmp" <<'PYRENAMES'
import pathlib
import shutil
import subprocess
import sys

root, scratch = map(pathlib.Path, sys.argv[1:])
material_cases = ('pure', 'edited', 'into-carrier', 'into-carrier-edited',
                  'from-carrier', 'unusual')
cases = (*material_cases, 'carrier', 'carrier-unusual', 'tracking-only',
         'BACKLOG', 'PLAN', 'BLOCKED')
for variant, hook in (('hub', '.githooks/pre-commit'),
                      ('adopter', 'template/files/pre-commit.template.sh')):
    for case in cases:
        repo = scratch / f'rename-{variant}-{case}'
        repo.mkdir()

        def git(*args):
            return subprocess.run(['git', '-C', str(repo), *args],
                                  capture_output=True, text=True, check=True)

        git('init', '--quiet')
        for key, value in (('user.email', 'test@example.com'),
                           ('user.name', 'Test'), ('commit.gpgsign', 'false'),
                           ('diff.renames', 'true'), ('core.hooksPath', '.githooks')):
            git('config', key, value)
        ticket = repo / 'project/ticket-001'
        ticket.mkdir(parents=True)
        readme = ticket / 'README.md'
        readme.write_text('# Ticket 001\n\n- **Status**: IN_PROGRESS\n')
        (ticket / 'evidence.md').write_text('tracking evidence\n')
        source = repo / 'test original.py'
        source.write_text(''.join(f'# source line {i}\n' for i in range(100)))
        git('add', '.')
        git('commit', '-qm', 'seed rename fixture')
        git('checkout', '-qb', 'ticket/001-material-rename')
        hooks = repo / '.githooks'
        hooks.mkdir()
        shutil.copy2(root / hook, hooks / 'pre-commit')
        (hooks / 'pre-commit').chmod(0o755)
        runtime = repo / '.governance'
        runtime.mkdir()
        # Lease and overlap algorithms have their own suites. Isolate their
        # inputs here; all material/status logic executes in the real hook.
        for name in ('change_lease_check.py', 'worktree_guard.py'):
            (runtime / name).write_text('raise SystemExit(0)\n')

        if case in ('carrier', 'carrier-unusual', 'from-carrier'):
            old, new = 'project/ticket-001/evidence.md', 'project/ticket-001/renamed.md'
            if case == 'from-carrier':
                new = 'relocated evidence.md'
            elif case == 'carrier-unusual':
                new = 'project/ticket-001/renamed evidence\twith\nnewline.md'
        else:
            old, new = 'test original.py', 'test renamed.py'
            if case in ('into-carrier', 'into-carrier-edited'):
                new = 'project/ticket-001/relocated source.py'
            elif case == 'unusual':
                new = 'test renamed\twith\nnewline.py'
        readme.write_text(readme.read_text() + '\nBounded tracking update.\n')
        if case in ('BACKLOG', 'PLAN', 'BLOCKED'):
            readme.write_text(readme.read_text().replace('IN_PROGRESS', case))
        if case != 'tracking-only':
            git('mv', old, new)
            if case in ('edited', 'into-carrier-edited'):
                with (repo / new).open('a') as stream:
                    stream.write('# additional regression\n')
        git('add', '-u')
        if case != 'tracking-only':
            status = git('diff', '--cached', '--name-status').stdout
            assert any(line.startswith('R') for line in status.splitlines()), status
        result = subprocess.run(['git', '-C', str(repo), 'commit', '-qm',
                                 'exercise material rename (ticket-001)'],
                                capture_output=True, text=True)
        if case in material_cases:
            assert result.returncode == 0, (variant, case, result.stderr)
        else:
            code = ('GOV-AGENT-HOST-003' if case in ('BACKLOG', 'PLAN', 'BLOCKED')
                    else 'GOV-AGENT-HOST-007')
            assert result.returncode != 0 and code in result.stderr, (
                variant, case, result.returncode, result.stderr)
print(f'Material rename admission and retained carrier/status gates: {2 * len(cases)} cases PASS')
PYRENAMES

# Terminal state belongs to the protected external receipt. Neither a
# governance-only payload nor a material payload may create a closure commit.
for terminal_status in DONE CANCELLED; do
  sed -i "s/IN_PROGRESS/$terminal_status/" "$tmp/adopter/project/ticket-001/README.md"
  echo "attempted $terminal_status closure" >> "$tmp/adopter/README.md"
  git -C "$tmp/adopter" add project/ticket-001/README.md README.md
  if git -C "$tmp/adopter" commit -qm "terminal closure $terminal_status" 2> "$tmp/terminal.err"; then
    fail "$terminal_status repository closure must be rejected"
  fi
  grep -Fq 'GOV-AGENT-HOST-003' "$tmp/terminal.err" \
    || fail "$terminal_status closure must expose GOV-AGENT-HOST-003"
  git -C "$tmp/adopter" reset -q --hard HEAD
done

user_home="$tmp/home"
mkdir -p "$user_home/.gemini" "$user_home/.claude"
printf "Existing private instruction\n" > "$user_home/.gemini/GEMINI.md"
printf "Existing private instruction\n" > "$user_home/.claude/CLAUDE.md"
HOME="$user_home" "$root/scripts/install-agent-hosts.sh" --source "$root" --user
[[ -f "$user_home/.cursor/rules/new-project-standard.mdc" ]] || fail "--user must install Cursor rule"
grep -Fq 'wellmanifest/new-project host contract' "$user_home/.gemini/GEMINI.md" || fail "--user must install Gemini pointer"
grep -Fq 'wellmanifest/new-project host contract' "$user_home/.claude/CLAUDE.md" || fail "--user must install Claude pointer"

grep -Fq 'Existing private instruction' "$user_home/.gemini/GEMINI.md" || fail "preserve Gemini instructions"
grep -Fq 'Existing private instruction' "$user_home/.claude/CLAUDE.md" || fail "preserve Claude instructions"
HOME="$user_home" "$root/scripts/install-agent-hosts.sh" --source "$root" --user
[[ "$(grep -Fc 'wellmanifest/new-project host contract' "$user_home/.gemini/GEMINI.md")" == 1 ]] || fail "user pointer must be idempotent"
grep -Fq 'git worktree list' "$user_home/.claude/CLAUDE.md" || fail "user pointer must discover governance from registered checkouts"
grep -Fq 'owning repository' "$user_home/.claude/CLAUDE.md" || fail "user pointer must route final results to the owning repository"
grep -Fq 'wellmanifest/docs' "$user_home/.claude/CLAUDE.md" || fail "user pointer must name the docs standard for reports"
grep -Fq 'only in /tmp' "$user_home/.gemini/GEMINI.md" || fail "user pointer must forbid results left only in /tmp or chat"
grep -Fq 'wellman check' "$user_home/.claude/CLAUDE.md" || fail "user pointer must require wellman check before done"

# --- ticket-233: legacy pointer paragraphs converge without losing private text
legacy_home="$tmp/legacy-home"
mkdir -p "$legacy_home/.gemini" "$legacy_home/.claude"
cat > "$legacy_home/.claude/CLAUDE.md" <<'EOF'
Private preamble

# wellmanifest/new-project host contract

When the current repository has `./project/new-ticket.sh`, follow that
repository's `CLAUDE.md` and `AGENTS.md`. Allocate tickets only through
that script. Never commit on main or a dirty primary checkout.

# Private section
Keep this instruction
EOF
printf '# wellmanifest/new-project host contract\n\nWhen the current repository has `./project/new-ticket.sh`, follow that\nrepository'"'"'s host contract and `AGENTS.md`.\n' > "$legacy_home/.gemini/GEMINI.md"
HOME="$legacy_home" "$root/scripts/install-agent-hosts.sh" --source "$root" --user
for pointer in "$legacy_home/.claude/CLAUDE.md" "$legacy_home/.gemini/GEMINI.md"; do
  [[ "$(grep -Fc 'wellmanifest/new-project host contract' "$pointer")" == 1 ]] || fail "legacy pointer must keep one marker"
  grep -Fq 'git worktree list' "$pointer" || fail "legacy pointer must be upgraded"
  ! grep -Fq 'When the current repository has' "$pointer" || fail "legacy paragraph must be replaced"
done
grep -Fq 'Private preamble' "$legacy_home/.claude/CLAUDE.md" || fail "preserve text before the pointer"
grep -Fq 'Keep this instruction' "$legacy_home/.claude/CLAUDE.md" || fail "preserve sections after the pointer"
before="$(sha256sum "$legacy_home/.claude/CLAUDE.md")"
HOME="$legacy_home" "$root/scripts/install-agent-hosts.sh" --source "$root" --user
[[ "$(sha256sum "$legacy_home/.claude/CLAUDE.md")" == "$before" ]] || fail "upgraded pointer must be byte-stable"

# --- ticket-106: deterministic host and packaging validator -------------------

checker="$root/scripts/agent_host_check.py"
[[ -f "$checker" ]] || fail "agent_host_check.py must exist"

# The validator exits non-zero on findings, which is the behaviour under test;
# capture the report first so pipefail does not abort the suite.
codes() {
  local report="$tmp/agent-host-report.json"
  python3 "$checker" --root "$1" --actor "${2:-agent}" --format json > "$report" || true
  python3 -c 'import json,sys; print(" ".join(f["code"] for f in json.load(open(sys.argv[1]))["findings"]))' "$report"
}

assert_has() {
  local haystack="$1" needle="$2" context="$3"
  [[ "$haystack" == *"$needle"* ]] || fail "$context: expected $needle in '$haystack'"
}

assert_lacks() {
  local haystack="$1" needle="$2" context="$3"
  [[ "$haystack" != *"$needle"* ]] || fail "$context: unexpected $needle in '$haystack'"
}

fixture="$tmp/fixture"
mkdir -p "$fixture/.governance" "$fixture/.cursor/rules" "$fixture/.githooks"
git init -q "$fixture"
git -C "$fixture" config user.email "test@example.com"
git -C "$fixture" config user.name "Test"
cp "$root/governance/agent-hosts.json" "$fixture/.governance/agent-hosts.json"
mkdir -p "$fixture/governance" "$fixture/.github/workflows"
cp "$root/governance/required-checks.json" "$fixture/governance/required-checks.json"
cp "$root/.github/workflows/ci.yml" "$fixture/.github/workflows/ci.yml"
# Derive the fixture's host files from the contract, so adding a host to
# agent-hosts.json cannot silently leave this fixture behind.
while read -r host_file; do
  mkdir -p "$fixture/$(dirname "$host_file")"
  printf '%s\n' "stub" > "$fixture/$host_file"
done < <(python3 -c '
import json, sys
contract = json.load(open(sys.argv[1], encoding="utf-8"))
print("\n".join(host["file"] for host in contract["hosts"]))
' "$fixture/.governance/agent-hosts.json")
# The fixture is an adopter, so use the adopter projections rather than the
# hub's local manifest links. This also proves every declared host receives the
# same source-link block as a real package adoption.
cp "$root/template/files/AGENTS.template.md" "$fixture/AGENTS.md"
cp "$root/template/files/CLAUDE.template.md" "$fixture/CLAUDE.md"
cp "$root/template/files/GEMINI.template.md" "$fixture/GEMINI.md"
cp "$root/template/files/cursor-rule.template.mdc" "$fixture/.cursor/rules/new-project-standard.mdc"
cp "$root/template/files/aider.template.yml" "$fixture/.aider.conf.yml"
cp "$root/template/files/copilot-instructions.template.md" "$fixture/.github/copilot-instructions.md"
printf '%s\n' '#!/usr/bin/env bash' > "$fixture/.githooks/pre-commit"
chmod +x "$fixture/.githooks/pre-commit"
cp "$root/template/files/commit-msg.template.sh" "$fixture/.githooks/commit-msg"
cp "$root/template/files/pre-push.template.sh" "$fixture/.githooks/pre-push"
cat > "$fixture/.governance/manifest.lock.json" <<'LOCK'
{
  "schema": "new-project.lock/v1",
  "standard": {
    "id": "wellmanifest/new-project",
    "publicationStatus": "published",
    "sourceRepository": "wellmanifest/new-project",
    "sourceRevision": "1111111111111111111111111111111111111111",
    "version": "9.9.9"
  },
  "managedFiles": {}
}
LOCK

# A valid adopter fixture carries its complete local source set.
printf '%s\n' '{}' > "$fixture/.governance/manifest.json"
printf '%s\n' '{}' > "$fixture/.governance/package-manifest.json"

# An unset core.hooksPath means no commit in this clone is actually gated.
assert_has "$(codes "$fixture")" "GOV-AGENT-HOST-006" "unset hooksPath"
# CI checkouts never run local hooks, so that finding must not fire there.
assert_lacks "$(codes "$fixture" ci)" "GOV-AGENT-HOST-006" "ci actor"

git -C "$fixture" config core.hooksPath .githooks
[[ -z "$(codes "$fixture")" ]] || fail "activated fixture must pass: $(codes "$fixture")"

# Removing one concrete source link is a fail-closed host-contract finding.
sed -i '/worktrees.schema.json/d' "$fixture/AGENTS.md"
assert_has "$(codes "$fixture" ci)" "GOV-AGENT-HOST-004" "missing AGENTS source link"
cp "$root/template/files/AGENTS.template.md" "$fixture/AGENTS.md"

# A URL that does not match its declared repository/path is also rejected.
python3 - "$fixture/.governance/agent-hosts.json" <<'PY'
import json
import sys
path = sys.argv[1]
value = json.load(open(path, encoding='utf-8'))
value['sourceLinks']['remote'][0]['url'] = 'https://github.com/wellmanifest/new-project/blob/main/wrong.md'
open(path, 'w', encoding='utf-8').write(json.dumps(value, indent=2) + '\n')
PY
assert_has "$(codes "$fixture" ci)" "GOV-AGENT-HOST-004" "non-canonical source link"
cp "$root/governance/agent-hosts.json" "$fixture/.governance/agent-hosts.json"

# Duplicate remote identifiers cannot silently shadow one another.
python3 - "$fixture/.governance/agent-hosts.json" <<'PY'
import json
import sys
path = sys.argv[1]
value = json.load(open(path, encoding='utf-8'))
value['sourceLinks']['remote'].append(dict(value['sourceLinks']['remote'][0]))
open(path, 'w', encoding='utf-8').write(json.dumps(value, indent=2) + '\n')
PY
assert_has "$(codes "$fixture" ci)" "GOV-AGENT-HOST-004" "duplicate source link id"
cp "$root/governance/agent-hosts.json" "$fixture/.governance/agent-hosts.json"

# A host that loses the bounded-session controls must fail before an agent can
# spend a long retry loop on an impossible task.
cp "$fixture/AGENTS.md" "$fixture/AGENTS.md.anomaly-backup"
sed -i '/## Bounded session controls/,$d' "$fixture/AGENTS.md"
assert_has "$(codes "$fixture" ci)" "GOV-AGENT-HOST-004" "missing bounded-session controls"
mv "$fixture/AGENTS.md.anomaly-backup" "$fixture/AGENTS.md"

# Contradictory directives are checked only when both explicitly configured
# patterns occur in one host projection; ordinary scoped prose remains valid.
cp "$fixture/AGENTS.md" "$fixture/AGENTS.md.anomaly-backup"
printf '%s\n' 'push directly to main' 'never push directly to main' >> "$fixture/AGENTS.md"
assert_has "$(codes "$fixture" ci)" "GOV-AGENT-HOST-004" "contradictory host directives"
mv "$fixture/AGENTS.md.anomaly-backup" "$fixture/AGENTS.md"

# A host limit that would truncate the instruction chain is a deterministic
# blocker, not a reason to continue with partial policy.
python3 - "$fixture/.governance/agent-hosts.json" <<'PYANOMALY_SIZE'
import json, sys
path = sys.argv[1]
value = json.load(open(path, encoding='utf-8'))
value['anomalyChecks']['maxInstructionBytes'] = 10
open(path, 'w', encoding='utf-8').write(json.dumps(value, indent=2) + '\n')
PYANOMALY_SIZE
assert_has "$(codes "$fixture" ci)" "GOV-AGENT-HOST-004" "oversized host guidance"
cp "$root/governance/agent-hosts.json" "$fixture/.governance/agent-hosts.json"

# Required checks that no workflow publishes would otherwise block every PR
# forever while looking like a valid declaration.
python3 - "$fixture/governance/required-checks.json" <<'PYANOMALY_CI'
import json, sys
path = sys.argv[1]
value = json.load(open(path, encoding='utf-8'))
value['requiredCheckNames'] = ['missing-forever']
open(path, 'w', encoding='utf-8').write(json.dumps(value, indent=2) + '\n')
PYANOMALY_CI
assert_has "$(codes "$fixture" ci)" "GOV-AGENT-HOST-004" "unpublished required check"
cp "$root/governance/required-checks.json" "$fixture/governance/required-checks.json"

# Bound checks to their declared workflow; a second workflow must not make the
# first workflow's valid check look missing.
printf '%s\n' 'name: secondary' 'on: push' 'jobs:' '  secondary:' \
  '    name: secondary' '    runs-on: ubuntu-latest' '    steps:' \
  '      - run: true' > "$fixture/.github/workflows/secondary.yml"
python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v.pop("workflowFile",None); v.pop("requiredCheckNames",None); v.pop("externalChecks",None); v["requiredChecks"]=[{"name":"test","workflowFile":".github/workflows/ci.yml"},{"name":"secondary","workflowFile":".github/workflows/secondary.yml"}]; open(p,"w").write(json.dumps(v,indent=2)+"\n")' "$fixture/governance/required-checks.json"
[[ -z "$(codes "$fixture" ci)" ]] || fail "checks must stay bound to their declared workflow"
cp "$root/governance/required-checks.json" "$fixture/governance/required-checks.json"

# A missing host instruction file fails closed.
mv "$fixture/GEMINI.md" "$fixture/GEMINI.md.bak"
assert_has "$(codes "$fixture")" "GOV-AGENT-HOST-004" "missing host file"
mv "$fixture/GEMINI.md.bak" "$fixture/GEMINI.md"

# Bootstrap into a fresh clone must deliver the contract too, not only the
# instruction files: without it the target cannot be activated at all.
[[ -f "$tmp/adopter/.governance/agent-hosts.json" ]] || fail "bootstrap must copy the host contract"
[[ -f "$tmp/adopter/.cursor/rules/new-project-standard.mdc" ]] \
  || fail "bootstrap must copy every declared host file"

# A hook that cannot execute is the same defect as a hook that is absent.
chmod -x "$fixture/.githooks/pre-commit"
assert_has "$(codes "$fixture")" "GOV-AGENT-HOST-005" "non-executable hook"
chmod +x "$fixture/.githooks/pre-commit"
cp "$root/template/files/commit-msg.template.sh" "$fixture/.githooks/commit-msg"
cp "$root/template/files/pre-push.template.sh" "$fixture/.githooks/pre-push"

# Valid TOML with malformed nested packaging tables must yield diagnostics,
# including from the independently bundled executable, rather than a traceback.
python3 - "$root" "$fixture" <<'PYTOMLSHAPES'
import json, os, pathlib, subprocess, sys
root, fixture = map(pathlib.Path, sys.argv[1:])
(fixture / "project").mkdir(exist_ok=True)
(fixture / "project/governance-check.sh").write_text("#!/usr/bin/env bash\n")
declaration = """[tool.wellmanifest]
standard = "9.9.9"
revision = "1111111111111111111111111111111111111111"
gate = "project/governance-check.sh"
"""
missing = {"GOV-PACKAGING-001", "GOV-PACKAGING-003"}
unbound = {"GOV-PACKAGING-003"}
cases = [
    ("absent tool", "[project]\nname = 'fixture'\n", missing),
    ("empty tool", "[tool]\n", missing),
    ("scalar tool", "tool = 'invalid'\n", missing),
    ("array tool", "tool = [1, 2]\n", missing),
    ("scalar pytest", "[tool]\npytest = 'invalid'\n" + declaration, unbound),
    ("array pytest", "[tool]\npytest = [1, 2]\n" + declaration, unbound),
    ("absent pytest", declaration, unbound),
    ("scalar ini_options", declaration + "[tool.pytest]\nini_options = 'invalid'\n", unbound),
    ("array ini_options", declaration + "[tool.pytest]\nini_options = [1, 2]\n", unbound),
    ("empty ini_options", declaration + "[tool.pytest.ini_options]\n", unbound),
    ("valid string", declaration + "[tool.pytest.ini_options]\naddopts = '-p wellmanifest_governance'\n", set()),
    ("valid array", declaration + "[tool.pytest.ini_options]\naddopts = ['-p', 'wellmanifest_governance']\n", set()),
]
for checker in [root / "scripts/agent_host_check.py",
                root / "packages/wellman/src/wellman/_bundled/agent_host_check.py"]:
    for name, document, expected in cases:
        (fixture / "pyproject.toml").write_text(document, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(checker), "--root", str(fixture), "--format", "json"],
            capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        assert "Traceback" not in result.stderr, (checker, name, result.stderr)
        report = json.loads(result.stdout)
        actual = {item["code"] for item in report["findings"] if item["code"].startswith("GOV-PACKAGING-")}
        assert actual == expected, (checker, name, actual, expected)
        assert result.returncode == (1 if expected else 0), (checker, name, result.returncode, report)
print("agent-host nested TOML shape diagnostics: PASS (24 executable cases)")
PYTOMLSHAPES

# A stack marker with no governance declaration and no lifecycle binding.
cat > "$fixture/pyproject.toml" <<'TOML'
[project]
name = "fixture"
version = "0.1.0"
TOML
observed="$(codes "$fixture")"
assert_has "$observed" "GOV-PACKAGING-001" "undeclared pyproject"
assert_has "$observed" "GOV-PACKAGING-003" "unbound pytest lifecycle"

# A declaration that drifted away from the adoption lock.
cat > "$fixture/pyproject.toml" <<'TOML'
[project]
name = "fixture"
version = "0.1.0"

[tool.wellmanifest]
standard = "0.0.1"
revision = "1111111111111111111111111111111111111111"
gate = "project/governance-check.sh"

[tool.pytest.ini_options]
addopts = "-p wellmanifest_governance"
TOML
mkdir -p "$fixture/project"
printf '%s\n' '#!/usr/bin/env bash' > "$fixture/project/governance-check.sh"
observed="$(codes "$fixture")"
assert_has "$observed" "GOV-PACKAGING-002" "drifted standard version"
assert_lacks "$observed" "GOV-PACKAGING-003" "bound pytest lifecycle"

# The same declaration in agreement with the lock passes.
sed -i 's/standard = "0.0.1"/standard = "9.9.9"/' "$fixture/pyproject.toml"
[[ -z "$(codes "$fixture")" ]] || fail "aligned pyproject must pass: $(codes "$fixture")"

# npm is the one ecosystem that can install the hook without being asked.
cat > "$fixture/package.json" <<'JSON'
{
  "name": "fixture",
  "version": "0.1.0",
  "wellmanifest": {
    "standard": "9.9.9",
    "revision": "1111111111111111111111111111111111111111",
    "gate": "project/governance-check.sh"
  }
}
JSON
assert_has "$(codes "$fixture")" "GOV-PACKAGING-003" "missing npm prepare"
python3 - "$fixture/package.json" <<'PYNPM'
import json, sys
path = sys.argv[1]
document = json.load(open(path, encoding="utf-8"))
document["scripts"] = {"prepare": "./scripts/install-agent-hosts.sh"}
json.dump(document, open(path, "w", encoding="utf-8"), indent=2)
PYNPM
[[ -z "$(codes "$fixture")" ]] || fail "aligned package.json must pass: $(codes "$fixture")"

# An adopter may declare requires-python >=3.10, where tomllib does not exist.
# The validator must still import and skip the Python packaging binding: an
# ImportError here reaches governance_check.py as a missing managed validator,
# which turns an interpreter gap into a false GOV-SYNC-001 sync defect.
codes_without_tomllib() {
  local report="$tmp/agent-host-report-no-tomllib.json"
  FIXTURE_ROOT="$1" CHECKER_PATH="$checker" python3 - > "$report" <<'PYNOTOML' || true
import os, runpy, sys

sys.modules["tomllib"] = None  # `import tomllib` now raises ImportError
sys.argv = [
    "agent_host_check",
    "--root", os.environ["FIXTURE_ROOT"],
    "--actor", "agent",
    "--format", "json",
]
runpy.run_path(os.environ["CHECKER_PATH"], run_name="__main__")
PYNOTOML
  python3 -c 'import json,sys; print(" ".join(f["code"] for f in json.load(open(sys.argv[1]))["findings"]))' "$report"
}

observed="$(codes_without_tomllib "$fixture")"
assert_lacks "$observed" "GOV-PACKAGING-001" "python marker unreadable without tomllib"
assert_lacks "$observed" "GOV-PACKAGING-002" "python marker unreadable without tomllib"
assert_lacks "$observed" "GOV-PACKAGING-003" "python lifecycle unreadable without tomllib"

# Source path constraints and package gates must not escape the checkout.
python3 - "$root" <<'PYPATHBOUNDARY'
from pathlib import Path
import importlib.util, json, re, sys, tempfile
root = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("agent_host_path_fixture", root / "scripts/agent_host_check.py")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
schema = json.loads((root / "governance/agent-hosts.schema.json").read_text(encoding="utf-8"))
pattern = schema["properties"]["hook"]["properties"]["path"]["pattern"]
violations = []
for value in ["../gate", "nested/../gate", "/gate", "C:/gate", "C:gate",
              "a\\b", "a//b", "a/", "a\nb", "a\0b"]:
    if re.fullmatch(pattern, value):
        violations.append("schema accepts forbidden path " + repr(value))
for value in [".githooks/pre-commit", "project/governance-check.sh", "docs/żółw.md"]:
    if not re.fullmatch(pattern, value):
        violations.append("schema rejects valid relative path " + repr(value))
with tempfile.TemporaryDirectory(prefix="agent-host-path-fixture-") as temporary:
    base = Path(temporary)
    checkout = base / "repository"
    (checkout / "project").mkdir(parents=True)
    (checkout / "project/governance-check.sh").write_text("synthetic gate\n", encoding="utf-8")
    outside = base / "outside-gate.sh"
    outside.write_text("outside synthetic gate\n", encoding="utf-8")
    (checkout / "linked-gate.sh").symlink_to(outside)
    (checkout / "linked-parent").symlink_to(base, target_is_directory=True)
    standard = {"version": "fixture", "sourceRevision": "1" * 40}
    declaration = {"standard": "fixture", "revision": "1" * 40}
    for value in [str(outside), "../outside-gate.sh", "C:/gate.sh", "C:gate.sh",
                  "linked-gate.sh", "linked-parent/outside-gate.sh"]:
        for locked in [standard, {}]:
            findings = module.check_declaration(checkout, "package.json",
                {**declaration, "gate": value}, locked)
            if not any(item.code == "GOV-PACKAGING-002" for item in findings):
                violations.append("gate boundary accepted unsafe declaration")
    for value in ["project/governance-check.sh", "./project/governance-check.sh"]:
        if module.check_declaration(checkout, "package.json", {**declaration, "gate": value}, standard):
            violations.append("valid relative gate rejected")
assert not violations, "\n".join(violations)
print("agent-host path boundaries: PASS")
PYPATHBOUNDARY

# Complete local sources are required for the selected host-contract layout.
python3 - "$root" <<'PY_SOURCE_COMPLETENESS'
import copy
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1])
contract = json.loads((root / "governance/agent-hosts.json").read_text(encoding="utf-8"))
sets = {
    "hub": ["governance/manifest.hub.json", "governance/package-manifest.json"],
    "adopter": [".governance/manifest.json", ".governance/manifest.lock.json", ".governance/package-manifest.json"],
}
violations = []
for name, source in (
    ("managed", root / "scripts/agent_host_check.py"),
    ("bundled", root / "packages/wellman/src/wellman/_bundled/agent_host_check.py"),
):
    spec = importlib.util.spec_from_file_location("source_links_" + name, source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory(prefix="agent-source-completeness-") as tmp:
        for layout, paths in sets.items():
            case = Path(tmp) / layout
            native = ("governance" if layout == "hub" else ".governance") + "/agent-hosts.json"
            (case / native).parent.mkdir(parents=True)
            (case / native).write_text(json.dumps(contract), encoding="utf-8")
            for relative in paths:
                (case / relative).write_text("{}", encoding="utf-8")
            content = module.SOURCE_LINK_MARKER + "\n" + "\n".join(paths + [x["url"] for x in contract["sourceLinks"]["remote"]])
            for host in contract["hosts"]:
                file = case / host["file"]
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content, encoding="utf-8")
            assert not module.check_source_links(case, contract), (name, layout, "complete fixture rejected")
            for relative in paths:
                file = case / relative
                file.unlink()
                if not module.check_source_links(case, contract):
                    violations.append((name, layout, "missing-file", relative))
                file.write_text("{}", encoding="utf-8")
                altered = copy.deepcopy(contract)
                altered["sourceLinks"]["local"] = [x for x in altered["sourceLinks"]["local"] if x["path"] != relative]
                if not module.check_source_links(case, altered):
                    violations.append((name, layout, "omitted-declaration", relative))
            file = case / "AGENTS.md"
            file.write_text(content.replace(paths[0], "omitted"), encoding="utf-8")
            assert module.check_source_links(case, contract), (name, layout, "missing host projection accepted")
            file.write_text(content, encoding="utf-8")
            altered = copy.deepcopy(contract)
            altered["sourceLinks"]["local"].append({"id": "extra-local", "path": "docs/additional-source.json"})
            if not module.check_source_links(case, altered):
                violations.append((name, layout, "missing-additional-source"))
            outside = Path(tmp) / (layout + "-outside.json")
            outside.write_text("{}", encoding="utf-8")
            relative = "../" + outside.name
            altered["sourceLinks"]["local"][-1]["path"] = relative
            for host in contract["hosts"]:
                (case / host["file"]).write_text(content + "\n" + relative, encoding="utf-8")
            if not module.check_source_links(case, altered):
                violations.append((name, layout, "outside-additional-source"))
            victim = case / paths[0]
            victim.unlink()
            try:
                victim.symlink_to(outside)
            except (OSError, NotImplementedError):
                print("Symlink fixture unavailable on this platform")
                victim.write_text("{}", encoding="utf-8")
            else:
                if not module.check_source_links(case, contract):
                    violations.append((name, layout, "symlink-source"))
                victim.unlink()
                victim.write_text("{}", encoding="utf-8")
            for host in contract["hosts"]:
                (case / host["file"]).write_text(content, encoding="utf-8")
            assert not module.check_source_links(case, contract), (name, layout, "restored fixture rejected")
        both = Path(tmp) / "both"
        all_paths = [path for group in sets.values() for path in group]
        for relative in all_paths:
            file = both / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("{}", encoding="utf-8")
        for directory in ("governance", ".governance"):
            (both / directory / "agent-hosts.json").write_text(json.dumps(contract), encoding="utf-8")
        content = module.SOURCE_LINK_MARKER + "\n" + "\n".join(all_paths + [x["url"] for x in contract["sourceLinks"]["remote"]])
        for host in contract["hosts"]:
            file = both / host["file"]
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(content, encoding="utf-8")
        (both / ".governance/manifest.json").unlink()
        assert not module.check_source_links(both, contract), "default selected hub must not require adopter files"
        assert module.check_source_links(both, contract, contract_path=".governance/agent-hosts.json"), "explicit adopter must not fall back to complete hub"
        (both / ".governance/manifest.json").write_text("{}", encoding="utf-8")
        (both / "governance/manifest.hub.json").unlink()
        assert not module.check_source_links(both, contract, contract_path=str(both / ".governance/agent-hosts.json")), "explicit complete adopter must not require hub files"
        assert module.check_source_links(both, contract, contract_path="unknown-contract.json"), "unknown layout cannot weaken required sources"
        altered = copy.deepcopy(contract)
        altered["sourceLinks"]["local"].append(dict(altered["sourceLinks"]["local"][0]))
        assert module.check_source_links(both, altered, contract_path=".governance/agent-hosts.json"), "duplicate local source ids must fail"
        altered["sourceLinks"]["local"] = None
        assert module.check_source_links(both, altered, contract_path=".governance/agent-hosts.json"), "malformed local sources must report findings"
if violations:
    raise AssertionError("Incorrect local source acceptances: " + repr(violations))
print("PASS: complete hub/adopter source-link sets, declaration and containment regressions")
PY_SOURCE_COMPLETENESS

# Every code the validator can emit must be registered in the catalog.
python3 "$root/scripts/audit_diagnostics.py" --root "$root" >/dev/null \
  || fail "diagnostics catalog must cover every emitted code"

python3 - "$root" "$tmp/required-checks-types" <<'PYREQUIREDTYPES'
from pathlib import Path
import importlib.util, json, shutil, sys
source, root = map(Path, sys.argv[1:])
root.mkdir()
contract = json.loads((source / 'governance/agent-hosts.json').read_text())
for host in contract['hosts']:
    path = root / host['file']
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / host['file'], path)
shutil.copytree(source / '.github/workflows', root / '.github/workflows')
declaration = root / contract['anomalyChecks']['ci']['requiredChecksCandidates'][0]
declaration.parent.mkdir(parents=True, exist_ok=True)
valid = json.loads((source / 'governance/required-checks.json').read_text())
for index, relative in enumerate(('scripts/agent_host_check.py', 'packages/wellman/src/wellman/_bundled/agent_host_check.py')):
    spec = importlib.util.spec_from_file_location('required_check_shape_' + str(index), source / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    for value in (valid, [], None, 'invalid', 42, True, {}):
        declaration.write_text(json.dumps(value))
        findings = module.check_guidance_anomalies(root, contract)
        codes = [finding.code for finding in findings]
        assert codes == ([] if value == valid else ['GOV-AGENT-HOST-004']), (relative, value, codes)
    declaration.write_text('{ invalid')
    assert [f.code for f in module.check_guidance_anomalies(root, contract)] == ['GOV-AGENT-HOST-004']
    declaration.unlink()
    assert [f.code for f in module.check_guidance_anomalies(root, contract)] == ['GOV-AGENT-HOST-004']
print('Required-check declaration type/readability: PASS (18 source/bundled cases)')
PYREQUIREDTYPES

echo "agent-hosts.test.sh OK"

# Exercise the Git commit-message boundary in the existing CI host-contract suite.
python3 "$root/tests/commit_message_hook_test.py"
# Keep the pre-push regression suite in the required host-contract test path.
python3 -B "$root/tests/pre_push_hook_test.py"

# The adopter seed path must pass the same active host-hook boundary.
python3 -B "$root/tests/seed_baseline_test.py"

# All adverse bootstrap effects belong to newly created disposable fixtures.
python3 - "$root" <<'PYHOSTCONFINEMENT'
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(sys.argv[1])


class BootstrapContainmentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='host-bootstrap-input-')
        self.addCleanup(temporary.cleanup)
        self.outer = Path(temporary.name).resolve()
        self.source, self.target = self.outer / 'package', self.outer / 'target'
        (self.source / 'governance').mkdir(parents=True)
        (self.source / '.githooks').mkdir()
        self.target.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.target)], check=True)
        (self.source / 'host.txt').write_text('synthetic host fixture\n')
        (self.source / 'other.txt').write_text('second synthetic host fixture\n')
        (self.source / '.githooks/pre-commit').write_text('#!/bin/sh\nexit 0\n')
        self.outside = self.outer / 'outside.txt'
        self.outside.write_text('preserve fixture\n')
        self.mappings = [
            {'source': 'host.txt', 'target': 'AGENTS.md', 'executable': False},
            {'source': '.githooks/pre-commit', 'target': '.githooks/pre-commit', 'executable': True},
            {'source': 'governance/agent-hosts.json', 'target': '.governance/agent-hosts.json', 'executable': False},
        ]
        self.hosts = ['AGENTS.md']

    def snapshot(self):
        result = {}
        for path in self.target.rglob('*'):
            relative = path.relative_to(self.target).as_posix()
            if path.is_symlink():
                result[relative] = ('link', os.readlink(path))
            elif path.is_file():
                result[relative] = ('file', stat.S_IMODE(path.stat().st_mode), hashlib.sha256(path.read_bytes()).hexdigest())
            else:
                result[relative] = ('directory',)
        return result

    def invoke(self, *arguments):
        contract = {'hosts': [{'file': name} for name in self.hosts],
                    'hook': {'path': '.githooks/pre-commit', 'hooksPathConfig': '.githooks', 'runtimeFiles': []}}
        encoding = getattr(self, 'metadata_encoding', 'utf-8')
        (self.source / 'governance/agent-hosts.json').write_bytes(json.dumps(contract).encode(encoding))
        (self.source / 'governance/package-manifest.json').write_bytes(json.dumps({'files': self.mappings}).encode(encoding))
        return subprocess.run(['bash', str(ROOT / 'scripts/install-agent-hosts.sh'),
                               '--source', str(self.source), '--target', str(self.target), *arguments],
                              capture_output=True, text=True)

    def assert_refused_without_writes(self):
        before, outside = self.snapshot(), self.outside.read_bytes()
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('GOV-AGENT-HOST-004', result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.outside.read_bytes(), outside)

    def test_late_unsafe_target_is_rejected_before_the_first_copy(self):
        self.hosts.append('../outside.txt')
        self.mappings.append({'source': 'other.txt', 'target': '../outside.txt', 'executable': False})
        self.assert_refused_without_writes()

    def test_metadata_encoding_matches_the_activation_reader_before_writes(self):
        for encoding in ('utf-16', 'utf-8-sig'):
            with self.subTest(encoding=encoding):
                self.metadata_encoding = encoding
                self.assert_refused_without_writes()

    def test_source_traversal_is_rejected(self):
        self.mappings[0]['source'] = '../outside.txt'
        self.assert_refused_without_writes()

    def test_absolute_paths_and_control_characters_are_rejected(self):
        for field, value in [('source', str(self.outside)), ('target', str(self.outside)),
                             ('source', 'host\n.txt'), ('target', 'host\t.md'), ('target', '.git/config'),
                             ('target', 'AGENTS.md.'), ('target', 'AGENTS.md ')]:
            with self.subTest(field=field, value=value):
                original = self.mappings[0].copy()
                original_hosts = self.hosts[:]
                self.mappings[0][field] = value
                if field == 'target':
                    self.hosts = [value]
                self.assert_refused_without_writes()
                self.mappings[0], self.hosts = original, original_hosts

    def test_source_and_destination_symlinks_are_rejected(self):
        (self.source / 'host.txt').unlink()
        (self.source / 'host.txt').symlink_to(self.outside)
        self.assert_refused_without_writes()
        (self.source / 'host.txt').unlink()
        (self.source / 'host.txt').write_text('synthetic fixture\n')
        (self.target / 'AGENTS.md').symlink_to(self.outside)
        self.assert_refused_without_writes()
        (self.target / 'AGENTS.md').unlink()
        outside_hooks = self.outer / 'outside-hooks'
        outside_hooks.mkdir()
        (self.target / '.githooks').symlink_to(outside_hooks, target_is_directory=True)
        self.assert_refused_without_writes()
        self.assertEqual(list(outside_hooks.iterdir()), [])

    def test_duplicate_target_or_invalid_mode_is_rejected(self):
        self.mappings.append({'source': 'other.txt', 'target': 'AGENTS.md', 'executable': False})
        self.assert_refused_without_writes()
        self.mappings.pop()
        self.mappings[0]['executable'] = 'not-a-boolean'
        self.assert_refused_without_writes()

    def test_unrelated_existing_contract_is_preserved_before_any_copy(self):
        directory = self.target / 'governance'
        directory.mkdir()
        (directory / 'agent-hosts.json').write_text(json.dumps({
            'hosts': [{'file': 'OTHER.md'}],
            'hook': {'path': '.githooks/pre-commit', 'hooksPathConfig': '.githooks', 'runtimeFiles': []}}))
        self.assert_refused_without_writes()

    def test_validated_metadata_and_repeated_sources_use_the_same_frozen_bytes(self):
        self.hosts += ['GEMINI.md', 'CLAUDE.md']
        self.mappings[1:1] = [
            {'source': 'other.txt', 'target': 'GEMINI.md', 'executable': False},
            {'source': 'host.txt', 'target': 'CLAUDE.md', 'executable': False},
        ]
        self.invoke('--check')  # Write only this fixture's source metadata.
        contract = self.source / 'governance/agent-hosts.json'
        validated, first_source = contract.read_bytes(), (self.source / 'host.txt').read_bytes()
        changed_contract = json.loads(validated)
        changed_contract['hosts'] = [{'file': 'OTHER.md'}]
        program = (ROOT / 'scripts/install-agent-hosts.sh').read_text().split('bootstrap_host_files() {', 1)[1]
        program = program.split("<<'PY'\n", 1)[1].split('\nPY\n}', 1)[0]
        original_open, changed, arguments = os.open, [], sys.argv
        def interleaved_open(path, *args, **kwargs):
            if Path(path) == self.source / 'other.txt' and not changed:
                contract.write_text(json.dumps(changed_contract))
                (self.source / 'host.txt').write_text('updated source fixture\n')
                changed.append(True)
            return original_open(path, *args, **kwargs)
        try:
            sys.argv = ['bootstrap-fixture', str(self.source), str(self.target), 'false']
            with mock.patch.object(os, 'open', side_effect=interleaved_open):
                exec(compile(program, 'actual-bootstrap-body', 'exec'), {'__name__': 'bootstrap_fixture'})
        finally:
            sys.argv = arguments
        self.assertTrue(changed)
        self.assertEqual((self.target / '.governance/agent-hosts.json').read_bytes(), validated)
        self.assertEqual((self.target / 'AGENTS.md').read_bytes(), first_source)
        self.assertEqual((self.target / 'CLAUDE.md').read_bytes(), first_source)

    def test_valid_bootstrap_check_and_hardlink_referent_preservation(self):
        (self.source / 'extra notes.txt').write_text('synthetic multilingual notes\n')
        self.hosts.append('docs/host próba.md')
        self.mappings.append({'source': 'extra notes.txt', 'target': 'docs/host próba.md', 'executable': False})
        os.link(self.outside, self.target / 'AGENTS.md')
        before = self.outside.read_bytes()
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.outside.read_bytes(), before)
        self.assertEqual((self.target / 'AGENTS.md').read_bytes(), (self.source / 'host.txt').read_bytes())
        self.assertTrue(os.access(self.target / '.githooks/pre-commit', os.X_OK))
        installed = self.snapshot()
        checked = self.invoke('--check')
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(self.snapshot(), installed)


unittest.main(argv=[sys.argv[0]])
PYHOSTCONFINEMENT

# Validate every in-place declaration before changing permissions or Git config.
python3 - "$root" "$tmp" <<'PYINPLACE'
import json, os, pathlib, subprocess, sys, tempfile
source, fixtures = map(pathlib.Path, sys.argv[1:])
env = {k:v for k,v in os.environ.items() if not k.startswith(('GIT_', 'NEW_PROJECT_'))}
failures = []
cases = ['valid', 'valid-additional', 'hook-traversal', 'hooks-config-traversal',
         'host-traversal', 'runtime-traversal', 'hook-symlink', 'parent-symlink',
         'config-parent-mismatch', 'absolute-hooks-config', 'windows-runtime-path']
for case in cases:
    with tempfile.TemporaryDirectory(prefix='inplace-path-', dir=fixtures) as temporary:
        base = pathlib.Path(temporary); root = base/'checkout'
        (root/'.githooks').mkdir(parents=True); (root/'governance').mkdir(); (root/'scripts').mkdir()
        outside = base/'outside-owned'; outside.mkdir()
        external = outside/'pre-commit'; external.write_text('#!/bin/sh\n'); external.chmod(0o600)
        hook = root/'.githooks/pre-commit'; hook.write_text('#!/bin/sh\n'); hook.chmod(0o600)
        (root/'AGENTS.md').write_text('# Fixture\n'); (root/'scripts/runtime.py').write_text('# Fixture\n')
        name, hooks = '.githooks/pre-commit', '.githooks'
        hosts, runtime, additional = [{'file':'AGENTS.md'}], ['scripts/runtime.py'], []
        if case == 'hook-traversal': name, hooks = '../outside-owned/pre-commit', '../outside-owned'
        elif case == 'hooks-config-traversal': hooks = '../outside-owned'
        elif case == 'host-traversal': hosts = [{'file':'../outside-owned/pre-commit'}]
        elif case == 'runtime-traversal': runtime = ['../outside-owned/pre-commit']
        elif case == 'hook-symlink': hook.unlink(); hook.symlink_to(external)
        elif case == 'parent-symlink':
            hook.unlink(); hook.parent.rmdir(); hook.parent.symlink_to(outside, target_is_directory=True)
        elif case == 'config-parent-mismatch': hooks = 'different-hook-directory'
        elif case == 'absolute-hooks-config': hooks = str(outside)
        elif case == 'windows-runtime-path': runtime = ['C:/outside-owned/pre-commit']
        elif case == 'valid-additional':
            p = root/'.githooks/commit-msg'; p.write_text('#!/bin/sh\n'); p.chmod(0o600)
            additional = ['.githooks/commit-msg']
        (root/'governance/agent-hosts.json').write_text(json.dumps({'hosts':hosts,
            'hook':{'path':name, 'hooksPathConfig':hooks, 'runtimeFiles':runtime, 'additionalHooks':additional}}))
        subprocess.run(['git','init','-q',str(root)], env=env, check=True)
        result = subprocess.run(['bash',str(source/'scripts/install-agent-hosts.sh'),
            '--source',str(root),'--target',str(root)], cwd=root, env=env, capture_output=True, text=True)
        config = subprocess.run(['git','-C',str(root),'config','--local','--get','core.hooksPath'],
            env=env, capture_output=True, text=True)
        if case.startswith('valid'):
            ok = result.returncode == 0 and config.stdout.strip() == '.githooks' and hook.stat().st_mode & 0o111
            if additional: ok = ok and (root/additional[0]).stat().st_mode & 0o111
        else:
            ok = result.returncode != 0 and not config.stdout and not hook.stat().st_mode & 0o111
            ok = ok and not external.stat().st_mode & 0o111
        if not ok: failures.append({'case':case, 'rc':result.returncode, 'hooks':config.stdout.strip()})
assert not failures, failures
print('In-place host paths: 11 positive/negative effect-boundary cases PASS')
PYINPLACE
