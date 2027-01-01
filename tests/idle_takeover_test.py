#!/usr/bin/env python3
"""Idle takeover: manifest policy, lease layout roots, activity, refusal states, CAS, snapshot and board."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


runtime = load("idle_takeover_runtime", ROOT / "scripts/idle_takeover.py")
BRANCH = "ticket/001-fixture"
WORKTREE_ID = "ticket-001--fixture"


def git(cwd, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return subprocess.run(["git", "-C", str(cwd), *args], env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class IdleTakeoverTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.primary = Path(self.temporary.name).resolve() / "repo"
        self.primary.mkdir()
        git(self.primary, "init", "-q", "-b", "main")
        git(self.primary, "remote", "add", "origin", "git@github.com:example/fixture.git")
        (self.primary / "README.md").write_text("fixture\n")
        git(self.primary, "add", "README.md")
        git(self.primary, "commit", "-q", "-m", "base")
        self.worktree = self.primary / ".worktrees" / WORKTREE_ID
        git(self.primary, "worktree", "add", "-q", "-b", BRANCH, str(self.worktree))
        (self.worktree / "work.txt").write_text("work\n")
        git(self.worktree, "add", "work.txt")
        git(self.worktree, "commit", "-q", "-m", "ticket work")
        self.now = datetime.now(timezone.utc) + timedelta(minutes=20)
        self.lease_path = self.primary / ".subactor/leases" / f"{WORKTREE_ID}.json"
        self.write_lease()
        self.write_policy(enabled=True, idleMinutes=15, leaseMinutes=120)

    def tearDown(self):
        self.temporary.cleanup()

    def write_lease(self, **changes):
        issued = datetime.now(timezone.utc) - timedelta(hours=1)
        lease = {"schema": "wellmanifest.change-lease/v1", "leaseId": "allocation-ticket-001-fixture",
                 "repositoryRef": "example/fixture", "targetBranch": "main", "ticketId": "ticket-001",
                 "workstream": "governance", "scopeHash": "1" * 64, "branchRef": f"refs/heads/{BRANCH}",
                 "worktreeId": WORKTREE_ID, "ownerActor": "agent:previous", "ownerSession": "session-previous",
                 "phase": "claimed", "leaseRevision": 1, "fencingToken": 1, "issuedAt": stamp(issued),
                 "expiresAt": stamp(self.now - timedelta(minutes=1)), "heartbeatAt": stamp(issued),
                 "headSha": None, "pullRequest": None, "validatorRunId": None, "publicationFrozen": False,
                 "planHash": "2" * 64, "previousReceiptRef": None, "eventSequence": 1}
        lease.update(changes)
        self.lease_path.parent.mkdir(parents=True, exist_ok=True)
        self.lease_path.write_text(json.dumps(lease))

    def write_policy(self, **policy):
        manifest = self.primary / ".governance/manifest.json"
        manifest.parent.mkdir(exist_ok=True)
        manifest.write_text(json.dumps({"coordination": {"idleTakeover": policy}}))

    def entry(self, now=None):
        board = runtime.observe(self.primary, now or self.now)
        return next(item for item in board["tickets"] if item["ticket"] == "ticket-001")

    def test_recent_activity_is_active_and_refused(self):
        self.assertEqual(self.entry(datetime.now(timezone.utc))["state"], "ACTIVE")
        with self.assertRaises(PermissionError):
            runtime.takeover(self.primary, "ticket-001", "agent:next", "session-next", datetime.now(timezone.utc))

    def test_recent_dirty_edit_counts_as_activity(self):
        (self.worktree / "work.txt").write_text("edited\n")
        future = datetime.fromtimestamp((self.worktree / "work.txt").stat().st_mtime, timezone.utc) + timedelta(minutes=5)
        entry = self.entry(future)
        self.assertEqual((entry["state"], entry["lastActivitySource"]), ("ACTIVE", "dirtyFile"))

    def test_live_process_in_worktree_is_active(self):
        process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], cwd=self.worktree)
        try:
            entry = self.entry()
            self.assertEqual(entry["state"], "ACTIVE")
            self.assertIn(process.pid, entry["livePids"])
        finally:
            process.kill()
            process.wait()

    def test_idle_live_lease_refuses_takeover_without_changing_the_owner(self):
        expiry = stamp(self.now + timedelta(minutes=30))
        head = git(self.worktree, "rev-parse", "HEAD")
        for phase in ("claimed", "editing", "validating"):
            with self.subTest(phase=phase):
                self.write_lease(phase=phase, expiresAt=expiry, headSha=head)
                original = self.lease_path.read_bytes()
                self.assertEqual(self.entry()["state"], "IDLE_LEASE_LIVE")
                with self.assertRaisesRegex(PermissionError, "IDLE_LEASE_LIVE"):
                    runtime.takeover(self.primary, "ticket-001", "agent:next", "session-next", self.now)
                self.assertEqual(self.lease_path.read_bytes(), original)
        trace = self.primary / ".subactor/receipts/idle-takeover/ticket-001.jsonl"
        self.assertFalse(trace.exists())

    def test_idle_takeover_moves_lease_through_cas_and_writes_board(self):
        self.assertEqual(self.entry()["state"], "IDLE_TAKEOVER_ELIGIBLE")
        record = runtime.takeover(self.primary, "ticket-001", "agent:next", "session-next", self.now)
        lease = json.loads(self.lease_path.read_text())
        self.assertEqual((lease["ownerActor"], lease["ownerSession"], lease["phase"]), ("agent:next", "session-next", "claimed"))
        self.assertEqual((lease["leaseRevision"], lease["fencingToken"]), (4, 4))
        self.assertEqual([receipt["action"] for receipt in record["receipts"]], ["expire", "release"])
        self.assertEqual(lease["previousReceiptRef"], record["receipts"][-1]["receiptRef"])
        self.assertEqual(lease["headSha"], git(self.worktree, "rev-parse", "HEAD"))
        self.assertIn("policy:new-project.idle-takeover/v1", record["authorityRef"])
        self.assertEqual((record["branch"], record["worktreePath"], record["leasePath"]),
                         (BRANCH, str(self.worktree), str(self.lease_path)))
        self.assertEqual(record["writerEnvironment"]["NEW_PROJECT_FENCING_TOKEN"], "4")
        trace = self.primary / ".subactor/receipts/idle-takeover/ticket-001.jsonl"
        self.assertEqual(json.loads(trace.read_text())["previousOwner"]["actor"], "agent:previous")
        board = (self.primary / ".subactor/cache/autonomy-board.md").read_text()
        self.assertIn(f"`.worktrees/{WORKTREE_ID}`", board)
        self.assertIn("https://github.com/example/fixture/issues", board)
        self.assertIn("https://github.com/example/fixture/tree/ticket/001-fixture", board)
        self.assertIn("agent:next", board)
        self.assertEqual(self.entry(self.now)["state"], "ACTIVE")

    def test_dirty_work_is_snapshotted_and_left_in_place(self):
        (self.worktree / "work.txt").write_text("unsaved\n")
        (self.worktree / "new.txt").write_text("untracked\n")
        later = self.now + timedelta(minutes=30)
        record = runtime.takeover(self.primary, "ticket-001", "agent:next", "session-next", later)
        snapshot = Path(record["snapshot"]["path"])
        self.assertTrue(snapshot.is_file())
        self.assertEqual(snapshot.stem, record["snapshot"]["sha256"])
        self.assertEqual(sorted(record["snapshot"]["paths"]), ["new.txt", "work.txt"])
        self.assertEqual((self.worktree / "work.txt").read_text(), "unsaved\n")

    def test_frozen_publication_is_reported_not_taken_over(self):
        self.write_lease(phase="publication_frozen", publicationFrozen=True, headSha=git(self.worktree, "rev-parse", "HEAD"))
        self.assertEqual(self.entry()["state"], "IDLE_FROZEN")
        with self.assertRaises(PermissionError):
            runtime.takeover(self.primary, "ticket-001", "agent:next", "session-next", self.now)

    def test_integrated_clean_ticket_needs_release_not_takeover(self):
        git(self.primary, "merge", "-q", "--ff-only", BRANCH)
        self.assertEqual(self.entry()["state"], "IDLE_INTEGRATED")

    def test_disabled_policy_blocks_takeover(self):
        self.write_policy(enabled=False, idleMinutes=15, leaseMinutes=120)
        self.assertEqual(self.entry()["state"], "POLICY_DISABLED")

    def write_hub_policy(self, **policy):
        hub = self.primary / "governance/manifest.hub.json"
        hub.parent.mkdir(exist_ok=True)
        hub.write_text(json.dumps({"coordination": {"idleTakeover": policy}}))

    def test_baseline_manifest_without_coordination_does_not_hide_the_hub_policy(self):
        baseline = self.primary / ".governance/manifest.json"
        baseline.write_text(json.dumps({"schema": "wellmanifest.manifest/v1"}))
        self.assertEqual(runtime.manifest_policy(self.primary)["source"], ".governance/manifest.json")
        self.assertEqual(self.entry()["state"], "POLICY_DISABLED")
        self.write_hub_policy(enabled=True, idleMinutes=15, leaseMinutes=120)
        self.assertEqual(runtime.manifest_policy(self.primary)["source"], "governance/manifest.hub.json")
        self.assertEqual(self.entry()["state"], "IDLE_TAKEOVER_ELIGIBLE")
        self.write_hub_policy(enabled=False, idleMinutes=15, leaseMinutes=120)
        self.assertEqual(self.entry()["state"], "POLICY_DISABLED")

    def test_hub_policy_never_overrides_a_declared_coordination(self):
        self.write_hub_policy(enabled=True, idleMinutes=15, leaseMinutes=120)
        declared = self.primary / ".governance/manifest.json"
        for value in ({"coordination": {}}, {"coordination": {"idleTakeover": {"enabled": False, "idleMinutes": 15, "leaseMinutes": 120}}}):
            with self.subTest(value=value):
                declared.write_text(json.dumps(value))
                self.assertEqual(runtime.manifest_policy(self.primary)["source"], ".governance/manifest.json")
                self.assertEqual(self.entry()["state"], "POLICY_DISABLED")

    def test_missing_policy_disables_takeover(self):
        (self.primary / ".governance/manifest.json").write_text(json.dumps({"coordination": {}}))
        self.assertEqual(self.entry()["state"], "POLICY_DISABLED")

    def test_configured_idle_minutes_are_respected(self):
        self.write_policy(enabled=True, idleMinutes=60, leaseMinutes=120)
        self.assertEqual(self.entry()["state"], "ACTIVE")

    def test_noncanonical_worktree_is_never_taken_over(self):
        outside = Path(self.temporary.name) / "elsewhere"
        git(self.primary, "worktree", "move", str(self.worktree), str(outside))
        entry = self.entry()
        self.assertEqual((entry["state"], entry["layoutProblems"]), ("NONCANONICAL_LAYOUT", ["worktreePath"]))
        with self.assertRaises(PermissionError):
            runtime.takeover(self.primary, "ticket-001", "agent:next", "session-next", self.now)

    def test_lease_binding_must_match_its_worktree(self):
        self.write_lease(branchRef="refs/heads/ticket/001-other")
        self.assertIn("branch", self.entry()["layoutProblems"])

    def test_observe_from_linked_worktree_uses_primary(self):
        board = runtime.observe(self.worktree, self.now)
        self.assertEqual(board["primaryCheckout"], str(self.primary))
        self.assertEqual(board["worktreesRoot"], str(self.primary / ".worktrees"))

    def test_concurrent_lease_change_loses_cas(self):
        original = runtime.snapshot

        def racing_snapshot(primary, entry):
            self.write_lease(heartbeatAt=stamp(datetime.now(timezone.utc)), leaseRevision=2, fencingToken=2)
            return original(primary, entry)

        runtime.snapshot = racing_snapshot
        try:
            with self.assertRaises(PermissionError):
                runtime.takeover(self.primary, "ticket-001", "agent:next", "session-next", self.now)
        finally:
            runtime.snapshot = original
        self.assertEqual(json.loads(self.lease_path.read_text())["ownerActor"], "agent:previous")

    def test_cli_observe_writes_board(self):
        result = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/idle_takeover.py"), "--root", str(self.primary),
                                 "observe", "--format", "json"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["schema"], "new-project.autonomy-board/v1")
        self.assertTrue((self.primary / ".subactor/cache/autonomy-board.json").is_file())

    def test_work_start_refreshes_board(self):
        spec = importlib.util.spec_from_file_location("idle_work_start", ROOT / "scripts/work_start_check.py")
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.refresh_autonomy_board(self.primary)
        finally:
            sys.path.remove(str(ROOT / "scripts"))
        board = json.loads((self.primary / ".subactor/cache/autonomy-board.json").read_text())
        self.assertEqual([(item["ticket"], item["state"]) for item in board["tickets"]], [("ticket-001", "ACTIVE")])

    def test_malformed_policy_values_disable_takeover(self):
        for policy in ({"enabled": "false", "idleMinutes": 15, "leaseMinutes": 120},
                       {"enabled": True, "idleMinutes": -1, "leaseMinutes": 120},
                       {"enabled": True, "idleMinutes": 0, "leaseMinutes": 120},
                       {"enabled": True, "idleMinutes": True, "leaseMinutes": 120},
                       {"enabled": True, "idleMinutes": 15, "leaseMinutes": False},
                       {"enabled": True, "idleMinutes": 60, "leaseMinutes": 30}):
            with self.subTest(policy=policy):
                self.write_policy(**policy)
                self.assertEqual(self.entry()["state"], "POLICY_DISABLED")

    def test_local_target_merge_counts_despite_stale_remote_ref(self):
        git(self.primary, "update-ref", "refs/remotes/origin/main", git(self.primary, "rev-parse", "main"))
        git(self.primary, "merge", "-q", "--ff-only", BRANCH)
        self.assertEqual(self.entry()["state"], "IDLE_INTEGRATED")

    def test_staged_rename_reports_both_paths(self):
        git(self.worktree, "mv", "work.txt", "moved.txt")
        self.assertEqual(runtime.dirty_paths(self.worktree), ["moved.txt", "work.txt"])

    def test_held_lease_lock_refuses_takeover(self):
        with runtime.lease_lock(self.lease_path):
            with self.assertRaises(PermissionError):
                runtime.takeover(self.primary, "ticket-001", "agent:next", "session-next", self.now)
        self.assertEqual(json.loads(self.lease_path.read_text())["ownerActor"], "agent:previous")
        runtime.takeover(self.primary, "ticket-001", "agent:next", "session-next", self.now)
        self.assertEqual(json.loads(self.lease_path.read_text())["ownerActor"], "agent:next")


    def test_snapshot_counts_tracked_diff_before_writing(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        entry = {'dirtyCount': 1, 'worktree': str(self.worktree), 'ticket': 'ticket-001', 'dirtyPaths': []}
        with patch.object(runtime, 'MAX_SNAPSHOT_BYTES', 32), \
                patch.object(runtime.subprocess, 'run', return_value=SimpleNamespace(stdout=b'x' * 64)), \
                patch.object(runtime, 'dirty_paths', return_value=[]), patch.object(runtime, 'git', return_value='a' * 40):
            with self.assertRaises(ValueError): runtime.snapshot(self.primary, entry)
        self.assertFalse(list((self.primary / runtime.SNAPSHOT_DIR).rglob('*.tar')))

    def test_snapshot_total_payload_and_tar_framing_obey_existing_limit(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        entry = {'dirtyCount': 1, 'worktree': str(self.worktree), 'ticket': 'ticket-001', 'dirtyPaths': ['payload.txt']}
        for diff_size, file_size, limit in ((6000, 6000, 10000), (1, 1, 512)):
            with self.subTest(diff=diff_size, file=file_size, limit=limit):
                (self.worktree / 'payload.txt').write_bytes(b'f' * file_size)
                with patch.object(runtime, 'MAX_SNAPSHOT_BYTES', limit), \
                        patch.object(runtime.subprocess, 'run', return_value=SimpleNamespace(stdout=b'd' * diff_size)), \
                        patch.object(runtime, 'dirty_paths', return_value=['payload.txt']), patch.object(runtime, 'git', return_value='a' * 40):
                    with self.assertRaises(ValueError): runtime.snapshot(self.primary, entry)
        self.assertFalse(list((self.primary / runtime.SNAPSHOT_DIR).rglob('*.tar')))

    def test_valid_snapshot_binds_complete_archive_and_both_payloads(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        import hashlib, tarfile
        (self.worktree / 'payload.txt').write_bytes(b'f' * 16)
        entry = {'dirtyCount': 1, 'worktree': str(self.worktree), 'ticket': 'ticket-001', 'dirtyPaths': ['payload.txt']}
        with patch.object(runtime, 'MAX_SNAPSHOT_BYTES', 10240), \
                patch.object(runtime.subprocess, 'run', return_value=SimpleNamespace(stdout=b'd' * 16)), \
                patch.object(runtime, 'dirty_paths', return_value=['payload.txt']), patch.object(runtime, 'git', return_value='a' * 40):
            result = runtime.snapshot(self.primary, entry)
        path = Path(result['path']); self.assertLessEqual(path.stat().st_size, 10240)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), result['sha256'])
        with tarfile.open(path) as archive:
            self.assertEqual(archive.extractfile('tracked.diff').read(), b'd' * 16)
            self.assertEqual(archive.extractfile('files/payload.txt').read(), b'f' * 16)

    def test_lease_replace_fault_never_publishes_success(self):
        from unittest.mock import patch
        import hashlib
        before = self.lease_path.read_bytes(); original = runtime.os.replace
        def fault(source, destination):
            if Path(destination) == self.lease_path: raise OSError('synthetic lease replace fault')
            return original(source, destination)
        with patch.object(runtime.os, 'replace', side_effect=fault):
            with self.assertRaises(OSError): runtime.takeover(self.primary, 'ticket-001', 'agent:next', 'session-next', self.now)
        self.assertEqual(self.lease_path.read_bytes(), before)
        directory = self.primary / runtime.RECEIPT_DIR
        self.assertFalse((directory / 'ticket-001.jsonl').exists())
        prepared = list(directory.glob('*.prepared.json')); self.assertEqual(len(prepared), 1)
        proposal = json.loads(prepared[0].read_text()); self.assertEqual(proposal['state'], 'prepared')
        self.assertEqual(proposal['beforeSha256'], hashlib.sha256(before).hexdigest())
        self.assertFalse(list(self.lease_path.parent.glob('*.tmp')))
        runtime.takeover(self.primary, 'ticket-001', 'agent:next', 'session-next', self.now)
        self.assertEqual(json.loads(self.lease_path.read_text())['ownerActor'], 'agent:next')
        self.assertFalse(prepared[0].exists())
        self.assertEqual(len((directory / 'ticket-001.jsonl').read_text().splitlines()), 1)

    def test_atomic_write_faults_preserve_destination_and_allow_same_process_retry(self):
        from contextlib import ExitStack
        from unittest.mock import patch
        original_open = Path.open
        for stage in ('write', 'flush', 'file-fsync', 'replace', 'directory-fsync'):
            with self.subTest(stage=stage):
                target = self.primary / (stage + '.json'); target.write_bytes(b'old')
                temporary = target.with_name(f'.{target.name}.{os.getpid()}.tmp')
                class FaultHandle:
                    def __init__(self, handle): self.handle = handle
                    def __enter__(self): self.handle.__enter__(); return self
                    def __exit__(self, *args): return self.handle.__exit__(*args)
                    def write(self, data):
                        if stage == 'write': raise OSError('synthetic write fault')
                        return self.handle.write(data)
                    def flush(self):
                        if stage == 'flush': raise OSError('synthetic flush fault')
                        return self.handle.flush()
                    def fileno(self): return self.handle.fileno()
                def opened(path, mode='r', *args, **kwargs):
                    handle = original_open(path, mode, *args, **kwargs)
                    return FaultHandle(handle) if path == temporary and mode == 'xb' else handle
                with ExitStack() as stack:
                    if stage in ('write', 'flush'): stack.enter_context(patch.object(Path, 'open', new=opened))
                    elif stage == 'file-fsync': stack.enter_context(patch.object(runtime.os, 'fsync', side_effect=OSError('synthetic file fsync fault')))
                    elif stage == 'replace': stack.enter_context(patch.object(runtime.os, 'replace', side_effect=OSError('synthetic replace fault')))
                    else: stack.enter_context(patch.object(runtime, 'sync_directory', side_effect=OSError('synthetic directory fsync fault')))
                    with self.assertRaises(OSError): runtime.write_atomic(target, b'new')
                self.assertEqual(target.read_bytes(), b'new' if stage == 'directory-fsync' else b'old')
                self.assertFalse(temporary.exists())
                runtime.write_atomic(target, b'retry')
                self.assertEqual(target.read_bytes(), b'retry')

    def test_failed_exclusive_open_preserves_existing_temporary_file(self):
        target = self.primary / 'collision.json'; target.write_bytes(b'old')
        temporary = target.with_name(f'.{target.name}.{os.getpid()}.tmp')
        temporary.write_bytes(b'preserve existing attempt')
        with self.assertRaises(FileExistsError): runtime.write_atomic(target, b'new')
        self.assertEqual(target.read_bytes(), b'old')
        self.assertEqual(temporary.read_bytes(), b'preserve existing attempt')

    def test_journal_fault_preserves_recoverable_prepare_after_applied_lease(self):
        from unittest.mock import patch
        import hashlib
        before = self.lease_path.read_bytes(); trace = self.primary / runtime.RECEIPT_DIR / 'ticket-001.jsonl'
        original_open = Path.open
        def fault(path, mode='r', *args, **kwargs):
            if path == trace and mode == 'a': raise OSError('synthetic journal append fault')
            return original_open(path, mode, *args, **kwargs)
        with patch.object(Path, 'open', new=fault):
            with self.assertRaises(OSError): runtime.takeover(self.primary, 'ticket-001', 'agent:next', 'session-next', self.now)
        applied = self.lease_path.read_bytes(); self.assertNotEqual(applied, before)
        self.assertEqual(json.loads(applied)['ownerActor'], 'agent:next')
        self.assertFalse(trace.exists())
        prepared = list(trace.parent.glob('*.prepared.json')); self.assertEqual(len(prepared), 1)
        proposal = json.loads(prepared[0].read_text()); self.assertEqual(proposal['state'], 'prepared')
        self.assertEqual(proposal['beforeSha256'], hashlib.sha256(before).hexdigest())
        self.assertEqual(proposal['afterSha256'], hashlib.sha256(applied).hexdigest())
        self.assertEqual(proposal['lease'], json.loads(applied))

    def test_prepare_fault_refuses_before_lease_or_success_trace(self):
        from unittest.mock import patch
        original = runtime.write_atomic; before = self.lease_path.read_bytes()
        def fault(path, data):
            if path.name.endswith('.prepared.json'): raise OSError('synthetic prepare fault')
            return original(path, data)
        with patch.object(runtime, 'write_atomic', side_effect=fault):
            with self.assertRaises(OSError): runtime.takeover(self.primary, 'ticket-001', 'agent:next', 'session-next', self.now)
        self.assertEqual(self.lease_path.read_bytes(), before)
        self.assertFalse((self.primary / runtime.RECEIPT_DIR / 'ticket-001.jsonl').exists())

    def test_prepare_io_boundary_rechecks_lease_cas(self):
        from unittest.mock import patch
        original = runtime.write_atomic
        def racing(path, data):
            result = original(path, data)
            if path.name.endswith('.prepared.json'):
                self.write_lease(leaseRevision=2, fencingToken=2, heartbeatAt=stamp(self.now))
            return result
        with patch.object(runtime, 'write_atomic', side_effect=racing):
            with self.assertRaises(PermissionError): runtime.takeover(self.primary, 'ticket-001', 'agent:next', 'session-next', self.now)
        lease = json.loads(self.lease_path.read_text()); self.assertEqual(lease['ownerActor'], 'agent:previous')
        self.assertEqual(lease['leaseRevision'], 2)
        self.assertFalse((self.primary / runtime.RECEIPT_DIR / 'ticket-001.jsonl').exists())




governance = load("idle_policy_governance", ROOT / "scripts/governance_check.py")
lease = load("idle_policy_lease", ROOT / "scripts/change_lease_check.py")


class IdleTakeoverPolicyTest(unittest.TestCase):
    def coordination(self, name):
        return json.loads((ROOT / "governance" / name).read_text())["coordination"]

    def test_shipped_manifests_enable_ten_minutes(self):
        for name in ("manifest.default.json", "manifest.hub.json"):
            coordination = self.coordination(name)
            self.assertEqual(coordination["idleTakeover"], {"enabled": True, "idleMinutes": 10, "leaseMinutes": 120})
            self.assertTrue(governance.coordination_policy_valid(coordination), name)
        self.assertEqual(self.coordination("manifest.hub.json")["maxActiveTicketsPerWorkstream"], 2)

    def test_policy_is_optional(self):
        coordination = self.coordination("manifest.default.json")
        del coordination["idleTakeover"]
        self.assertTrue(governance.coordination_policy_valid(coordination))

    def test_invalid_policies_are_rejected(self):
        base = self.coordination("manifest.default.json")
        for policy in ({"enabled": True, "idleMinutes": 4, "leaseMinutes": 120},
                       {"enabled": True, "idleMinutes": 241, "leaseMinutes": 480},
                       {"enabled": True, "idleMinutes": 60, "leaseMinutes": 60},
                       {"enabled": "yes", "idleMinutes": 15, "leaseMinutes": 120},
                       {"enabled": True, "idleMinutes": True, "leaseMinutes": 120},
                       {"enabled": True, "idleMinutes": 15},
                       {"enabled": True, "idleMinutes": 15, "leaseMinutes": 120, "extra": 1}):
            coordination = deepcopy(base)
            coordination["idleTakeover"] = policy
            self.assertFalse(governance.coordination_policy_valid(coordination), policy)
        coordination = deepcopy(base)
        coordination["unknown"] = True
        self.assertFalse(governance.coordination_policy_valid(coordination))

    def test_schema_declares_the_same_closed_policy(self):
        schema = json.loads((ROOT / "governance/manifest.schema.json").read_text())
        policy = schema["properties"]["coordination"]["properties"]["idleTakeover"]
        self.assertFalse(policy["additionalProperties"])
        self.assertEqual(sorted(policy["required"]), ["enabled", "idleMinutes", "leaseMinutes"])
        self.assertEqual((policy["properties"]["idleMinutes"]["minimum"], policy["properties"]["idleMinutes"]["maximum"]), (5, 240))

    def test_lease_contract_exports_worktree_layout(self):
        self.assertEqual((lease.WORKTREES_ROOT, lease.LEASE_ROOT, lease.MAX_LEASE_BYTES),
                         (".worktrees", ".subactor/leases", 65536))
        source = (ROOT / "scripts/change_lease_check.py").read_text()
        self.assertNotIn('primary / ".worktrees"', source)
        self.assertNotIn('".subactor/leases" /', source)
        bundled = ROOT / "packages/wellman/src/wellman/_bundled/change_lease_check.py"
        self.assertEqual(bundled.read_text(), source)


@unittest.skipUnless(sys.platform.startswith("linux"), "explicit recovery requires observable Linux processes")
class LocalContinuationTest(unittest.TestCase):
    def setUp(self):
        helpers = load("continuation_restoration_fixtures", ROOT / "tests/ticket-restoration.test.py")
        self.local = helpers.LocalRestorationTest()
        self.restoration_error = helpers.restoration.recovery.RecoveryError
        self.local.setUp()
        self.addCleanup(self.local.doCleanups)
        self.case = self.local.case
        self.primary = self.case.primary
        self.actor, self.session = "agent:next", "recovered-session"
        self.case.git(self.primary, "branch", "-D", "ticket/001-fixture")
        old = datetime.now(timezone.utc) - timedelta(hours=2)
        self.local.record.update(issuedAt=stamp(old), heartbeatAt=stamp(old),
                                 expiresAt=stamp(old + timedelta(minutes=30)))
        self.local.persist()
        policy = self.primary / ".governance/manifest.json"
        value = json.loads(policy.read_text())
        value["coordination"]["idleTakeover"] = {"enabled": True, "idleMinutes": 15, "leaseMinutes": 120}
        policy.write_text(json.dumps(value))
        self.request = {"schema": "new-project.expired-reservation-recovery/v1", "requestId": "recover-fixture",
                        "workstream": "api", "restoration": dict(self.case.request)}
        self.request_path = self.case.temp / "continuation.json"
        self.persist_request()

    def persist_request(self):
        self.request_path.write_text(json.dumps(self.request))

    def recover(self):
        return runtime.continue_local_lease(self.primary, self.request_path, self.actor, self.session, recover=True)

    def reject(self):
        original = self.case.record_path.read_bytes()
        with self.assertRaises((PermissionError, RuntimeError, ValueError, OSError)):
            self.recover()
        self.assertEqual(self.case.record_path.read_bytes(), original)
        self.assertFalse(self.case.checkout.exists())

    def restore_claimed(self):
        result = self.recover()
        self.case.request = result["restorationRequest"]
        self.case.request_path.write_text(json.dumps(self.case.request))
        self.local.owner = (self.actor, self.session, str(result["leaseRevision"]), str(result["fencingToken"]))
        self.local.restore()
        return result

    def test_expired_missing_reservation_requires_explicit_handoff_then_restores(self):
        with self.assertRaises(PermissionError):
            runtime.takeover(self.primary, "ticket-001", self.actor, self.session)
        with self.assertRaises((PermissionError, RuntimeError, self.restoration_error)):
            self.local.restore()
        result = self.restore_claimed()
        self.assertEqual((result["leaseRevision"], result["fencingToken"]), (5, 10))
        self.assertFalse(result["grantsEditAuthority"] or result["grantsMergeAuthority"])
        self.case.assert_metadata()
        self.assertEqual((self.primary / ".git/new-project-ticket-high-water").read_text(), "1\n")
        self.assertEqual(self.recover()["writerEnvironment"], result["writerEnvironment"])

    def test_stale_digest_and_wrong_scope_preserve_reservation(self):
        self.request["restoration"]["reservationSha256"] = "0" * 64
        self.persist_request()
        self.reject()
        self.local.record["scopeHash"] = "0" * 64
        self.local.persist()
        self.request["restoration"] = dict(self.case.request)
        self.persist_request()
        self.reject()

    def test_cli_recovery_returns_bound_machine_result(self):
        completed = subprocess.run([sys.executable, str(ROOT / "scripts/idle_takeover.py"),
                                    "--root", str(self.primary), "recover-reservation", "--request",
                                    str(self.request_path), "--actor", self.actor, "--session", self.session],
                                   capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result["restorationRequest"]["ownerSession"], self.session)
        self.assertEqual(result["fencingToken"], 10)
        self.assertFalse(self.case.checkout.exists())

    def test_already_expired_phase_uses_release_and_claim_once(self):
        self.local.record["phase"] = "expired"; self.local.persist()
        self.request["restoration"] = dict(self.case.request); self.persist_request()
        result = self.recover()
        self.assertEqual(result["fencingToken"], 9)
        self.assertEqual([r["action"] for r in result["receipts"]], ["release"])

    def test_links_and_tampered_metadata_are_refused(self):
        original = self.case.record_path.read_bytes()
        self.case.snapshot_path.write_text("{}")
        self.reject()
        self.local.persist(); self.request["restoration"] = dict(self.case.request); self.persist_request()
        other = self.case.temp / "lease-link"; os.link(self.case.record_path, other)
        self.reject(); other.unlink()
        self.assertEqual(self.case.record_path.read_bytes(), original)

    def test_duplicate_request_keys_are_refused_without_claim(self):
        text = self.request_path.read_text()
        self.request_path.write_text(text[:-1] + ', "requestId": "other"}')
        self.reject()

    def test_live_frozen_released_and_wrong_repository_are_refused(self):
        original = dict(self.local.record)
        for changes in ({"expiresAt": stamp(datetime.now(timezone.utc) + timedelta(minutes=10))},
                        {"phase": "released"}, {"publicationFrozen": True},
                        {"repositoryRef": "foreign/repository"}):
            with self.subTest(changes=changes):
                self.local.record = {**original, **changes}
                self.local.persist()
                self.request["restoration"] = dict(self.case.request)
                self.persist_request()
                self.reject()

    def test_policy_disabled_and_same_old_identity_are_refused(self):
        self.actor, self.session = "fixture", "fixture-session"
        self.reject()
        self.actor, self.session = "agent:next", "recovered-session"
        policy = self.primary / ".governance/manifest.json"
        value = json.loads(policy.read_text()); value["coordination"]["idleTakeover"]["enabled"] = False
        policy.write_text(json.dumps(value)); self.reject()

    def test_existing_branch_is_preserved(self):
        self.case.git(self.primary, "branch", "ticket/001-fixture", self.case.base)
        self.reject()
        self.assertEqual(self.case.git(self.primary, "rev-parse", "ticket/001-fixture"), self.case.base)

    @unittest.skipUnless(sys.platform.startswith("linux"), "deleted cwd is observed through Linux proc")
    def test_live_deleted_checkout_writer_blocks_recovery(self):
        self.case.git(self.primary, "worktree", "add", "--relative-paths", "-b", "ticket/001-fixture",
                      str(self.case.checkout), self.case.base)
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], cwd=self.case.checkout)
        try:
            self.case.lose()
            self.assertIn(child.pid, runtime.live_processes(self.case.checkout))
            self.reject()
        finally:
            child.terminate(); child.wait(timeout=5)

    def test_interrupted_receipt_replays_same_claim(self):
        original_loader = runtime.pinned_module
        def loader(primary, name):
            module = original_loader(primary, name)
            if name == "terminal_lease_release.py":
                original = module.atomic_at
                def interrupt(fd, name, raw, **kwargs):
                    if name == "recover-fixture.json":
                        raise OSError("interrupted final receipt")
                    return original(fd, name, raw, **kwargs)
                module.atomic_at = interrupt
            return module
        with patch.object(runtime, "pinned_module", side_effect=loader):
            with self.assertRaises(OSError):
                self.recover()
        claimed = self.case.record_path.read_bytes()
        self.assertEqual(self.recover()["fencingToken"], 10)
        self.assertEqual(self.case.record_path.read_bytes(), claimed)

    def test_request_identity_cannot_be_reused_for_a_different_owner(self):
        self.recover(); self.session = "other-session"; self.reject()

    def test_lease_change_after_preparation_is_not_overwritten(self):
        original_loader = runtime.pinned_module
        def loader(primary, name):
            module = original_loader(primary, name)
            if name == "terminal_lease_release.py":
                original = module.atomic_at
                def change(fd, name, raw, **kwargs):
                    result = original(fd, name, raw, **kwargs)
                    if name.endswith(".prepared"):
                        value = json.loads(self.case.record_path.read_text()); value["fencingToken"] += 1
                        self.case.record_path.write_text(json.dumps(value))
                    return result
                module.atomic_at = change
            return module
        with patch.object(runtime, "pinned_module", side_effect=loader):
            with self.assertRaises(PermissionError):
                self.recover()
        self.assertEqual(json.loads(self.case.record_path.read_text())["fencingToken"], 8)

    def test_live_owner_checkpoint_records_head_without_extending_expiry(self):
        first = self.restore_claimed()
        (self.case.checkout / "api/a.txt").write_text("fixture change\n")
        self.case.git(self.case.checkout, "add", "api/a.txt")
        self.case.git(self.case.checkout, "commit", "-m", "fixture work")
        before = json.loads(self.case.record_path.read_text())
        request = {"schema": "new-project.owner-lease-checkpoint/v1", "requestId": "checkpoint-fixture",
                   "ticket": "ticket-001", "reservationSha256": hashlib.sha256(self.case.record_path.read_bytes()).hexdigest(),
                   "leaseRevision": first["leaseRevision"], "fencingToken": first["fencingToken"]}
        self.request_path.write_text(json.dumps(request))
        with self.assertRaises(PermissionError):
            runtime.continue_local_lease(self.case.checkout, self.request_path, self.actor, "foreign", recover=False)
        result = runtime.continue_local_lease(self.case.checkout, self.request_path, self.actor, self.session, recover=False)
        after = json.loads(self.case.record_path.read_text())
        self.assertEqual(after["expiresAt"], before["expiresAt"])
        self.assertEqual(after["ownerSession"], before["ownerSession"])
        self.assertEqual(result["headSha"], self.case.git(self.case.checkout, "rev-parse", "HEAD"))
        self.assertEqual((result["leaseRevision"], result["fencingToken"]), (6, 11))
        self.assertEqual(runtime.continue_local_lease(self.case.checkout, self.request_path, self.actor,
                                                    self.session, recover=False), result)

    def test_checkpoint_preserves_fractional_clock_ordering(self):
        self.restore_claimed()
        now = datetime.now(timezone.utc).replace(microsecond=900000)
        value = json.loads(self.case.record_path.read_text())
        value.update(issuedAt=(now - timedelta(milliseconds=200)).isoformat(),
                     heartbeatAt=(now - timedelta(milliseconds=100)).isoformat())
        self.case.record_path.write_text(json.dumps(value))
        request = {"schema": "new-project.owner-lease-checkpoint/v1", "requestId": "fractional-checkpoint",
                   "ticket": "ticket-001", "reservationSha256": hashlib.sha256(self.case.record_path.read_bytes()).hexdigest(),
                   "leaseRevision": value["leaseRevision"], "fencingToken": value["fencingToken"]}
        self.request_path.write_text(json.dumps(request))
        runtime.continue_local_lease(self.case.checkout, self.request_path, self.actor, self.session,
                                     recover=False, now=now)
        after = json.loads(self.case.record_path.read_text())
        self.assertLessEqual(datetime.fromisoformat(after["issuedAt"]), datetime.fromisoformat(after["heartbeatAt"]))
        self.assertEqual(datetime.fromisoformat(after["heartbeatAt"]), now)


    def renewal_request(self, value, request_id="renew-fixture"):
        request = {"schema": "new-project.owner-lease-renewal/v1", "requestId": request_id,
                   "ticket": "ticket-001", "reservationSha256": hashlib.sha256(self.case.record_path.read_bytes()).hexdigest(),
                   "leaseRevision": value["leaseRevision"], "fencingToken": value["fencingToken"]}
        self.request_path.write_text(json.dumps(request))

    def expire_claimed(self):
        self.restore_claimed()
        value = json.loads(self.case.record_path.read_text())
        now = datetime.now(timezone.utc)
        value.update(issuedAt=(now - timedelta(minutes=130)).isoformat().replace("+00:00", "Z"),
                     heartbeatAt=(now - timedelta(minutes=125)).isoformat().replace("+00:00", "Z"),
                     expiresAt=(now - timedelta(minutes=10)).isoformat().replace("+00:00", "Z"))
        self.case.record_path.write_text(json.dumps(value))
        return value

    def test_same_owner_renews_its_expired_lease_and_advances_the_fence(self):
        before = self.expire_claimed()
        self.renewal_request(before)
        result = runtime.continue_local_lease(self.case.checkout, self.request_path, self.actor, self.session,
                                              recover=False, renew=True)
        after = json.loads(self.case.record_path.read_text())
        self.assertEqual((after["ownerActor"], after["ownerSession"]), (before["ownerActor"], before["ownerSession"]))
        self.assertGreater(datetime.fromisoformat(after["expiresAt"].replace("Z", "+00:00")), datetime.now(timezone.utc))
        self.assertGreater(after["fencingToken"], before["fencingToken"])
        self.assertEqual(result["writerEnvironment"]["NEW_PROJECT_FENCING_TOKEN"], str(after["fencingToken"]))
        self.assertEqual(runtime.continue_local_lease(self.case.checkout, self.request_path, self.actor,
                                                    self.session, recover=False, renew=True), result)

    def test_renewal_request_inside_repository_points_to_external_placement(self):
        before = self.expire_claimed()
        self.renewal_request(before)
        inside = self.case.checkout / ".subactor" / "renewal.json"
        inside.parent.mkdir(parents=True, exist_ok=True)
        inside.write_bytes(self.request_path.read_bytes())
        with self.assertRaises(PermissionError) as raised:
            runtime.continue_local_lease(
                self.case.checkout, inside, self.actor, self.session,
                recover=False, renew=True)
        message = str(raised.exception)
        self.assertIn("outside the repository", message)
        self.assertIn("idle-takeover-requests", message)

    def test_renewal_refuses_another_owner_a_live_lease_and_a_stale_cas(self):
        before = self.expire_claimed()
        self.renewal_request(before, "renew-foreign")
        with self.assertRaises(PermissionError):
            runtime.continue_local_lease(self.case.checkout, self.request_path, self.actor, "foreign",
                                         recover=False, renew=True)
        stale = dict(before, fencingToken=before["fencingToken"] - 1)
        self.renewal_request(stale, "renew-stale")
        with self.assertRaises(PermissionError):
            runtime.continue_local_lease(self.case.checkout, self.request_path, self.actor, self.session,
                                         recover=False, renew=True)
        live = json.loads(self.case.record_path.read_text())
        live["expiresAt"] = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat().replace("+00:00", "Z")
        self.case.record_path.write_text(json.dumps(live))
        self.renewal_request(live, "renew-live")
        with self.assertRaises(PermissionError):
            runtime.continue_local_lease(self.case.checkout, self.request_path, self.actor, self.session,
                                         recover=False, renew=True)


if __name__ == "__main__":
    unittest.main()
