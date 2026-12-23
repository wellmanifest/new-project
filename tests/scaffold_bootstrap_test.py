#!/usr/bin/env python3
"""Real first-allocation regression; publication is mocked only in fixtures."""
from pathlib import Path
import importlib.util
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
CHANGED = ('project/new-ticket.sh', 'scripts/create_adoption_lock.py', 'scripts/work_start_check.py',
           'scripts/ticket_storage.py', 'scripts/governance_check.py', 'scripts/ticket_activity.py')

LEGACY_TICKET_CARRIER = {
    'root': 'project',
    'directoryPattern': '^ticket-[0-9]{3,}$',
    'requiredFiles': ['README.md'],
    'requiredAgentFiles': [],
    'activeStatuses': ['IN_PROGRESS'],
    'nonActiveStatuses': ['BACKLOG', 'PLAN', 'BLOCKED'],
    'closedStatuses': ['DONE', 'CANCELLED'],
    'implementationStates': ['EDIT', 'VALIDATION', 'PUBLICATION'],
    'intentFile': 'intent.json',
}


class BootstrapTest(unittest.TestCase):
    fresh = False
    untracked_scaffold = False
    committed_docs_policy = False
    legacy_carriers = False
    legacy_ticket_carrier = False
    scaffold_id = 'profile:baseline'
    scaffold_version = '0.20.37'
    expected_ticket = 'ticket-001'

    def command(self, cwd, *args, check=True):
        result = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                                env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        if check and result.returncode:
            self.fail(result.stdout + result.stderr)
        return result

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / 'standard'
        self.target = self.base / 'product'
        # Borrow immutable source objects without copying them for every case.
        # Each clone still owns its working files, index, refs and new objects.
        self.command(self.base, 'git', 'clone', '--quiet', '--shared', '--no-hardlinks', str(ROOT), str(self.source))
        if not os.environ.get('NP_TEST_BASELINE'):
            for rel in CHANGED:
                shutil.copy2(ROOT / rel, self.source / rel)
        self.command(self.source, 'git', 'config', 'user.name', 'Fixture')
        self.command(self.source, 'git', 'config', 'user.email', 'fixture@example.invalid')
        self.command(self.source, 'git', 'add', *CHANGED)
        self.command(self.source, 'git', 'commit', '--quiet', '--allow-empty', '-m', 'Fixture source')
        revision = self.command(self.source, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.command(self.base, 'git', 'init', '--quiet', '-b', 'main', str(self.target))
        self.command(self.target, 'git', 'config', 'user.name', 'Fixture')
        self.command(self.target, 'git', 'config', 'user.email', 'fixture@example.invalid')
        self.command(self.target, 'git', 'commit', '--quiet', '--allow-empty', '-m', 'Historical base')
        self.historical = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()
        (self.target / '.governance').mkdir()
        if getattr(self, 'committed_docs_policy', False):
            (self.target / '.governance/docs.json').write_text(json.dumps({
                'schema': 'wellmanifest.docs/adoption/v1',
                'repository': 'fixture/product',
                'standard': 'wellmanifest/docs',
                'source_revision': 'a' * 40,
                'policy_sha256': 'b' * 64,
            }, indent=2) + '\n')
        if not self.fresh:
            scaffold_manifest = {
                'schema': 'wellmanifest.manifest/v1',
                'standard': {
                    'id': getattr(self, 'scaffold_id', 'profile:baseline'),
                    'version': getattr(self, 'scaffold_version', '0.20.37'),
                },
            }
            if getattr(self, 'legacy_ticket_carrier', False):
                scaffold_manifest['ticket'] = LEGACY_TICKET_CARRIER
            (self.target / '.governance/manifest.json').write_text(json.dumps(scaffold_manifest))
        (self.target / 'README.md').write_text('# Product\n')
        (self.target / '.gitignore').write_text('/.worktrees/\n/.subactor/receipts/\n')
        (self.target / 'foreign.txt').write_text('original\n')
        if self.legacy_carriers:
            carrier = self.target / 'project/ticket-007'
            carrier.mkdir(parents=True)
            (carrier / 'README.md').write_text('# Historical ticket\nStatus: IN_PROGRESS\n')
            (carrier / 'intent.json').write_text('{"ticket":"ticket-007","allowedPaths":["old.py"]}\n')
        paths = ['.', ':!.governance/manifest.json'] if self.untracked_scaffold else ['.']
        self.command(self.target, 'git', 'add', *paths)
        self.command(self.target, 'git', 'commit', '--quiet', '-m', 'Legacy scaffold')
        self.head = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()
        for rel in ['VERSION', 'CHANGELOG.md', 'TODO.md', 'project/TICKETS.md']:
            p = self.target / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('0.1.0\n' if rel == 'VERSION' else '# Fixture\n')
        spec = importlib.util.spec_from_file_location('fixture_adopter', self.source / CHANGED[1])
        self.adopter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.adopter)
        args = ['adopter', '--target-root', str(self.target), '--source-revision', revision,
                '--bootstrap-native-adoption' if self.fresh else '--migrate-wellman-scaffold',
                '--upgrade']
        with patch.object(sys, 'argv', args), patch.object(self.adopter, 'verify_publication_evidence'):
            self.assertEqual(self.adopter.main(), 0)
        self.receipt = self.target / '.subactor/receipts/bootstrap-adoption.json'
        self.assertTrue(self.receipt.is_file(), 'installer must record exact bootstrap bytes')

    def observation(self, checksum=None):
        args = ['python3', '.governance/work_start_check.py', '--root', '.',
                '--workstream', 'governance', '--path', '.governance/**', '--allocation-check']
        if checksum:
            args += ['--bootstrap-adoption-digest', checksum]
        result = self.command(self.target, *args, check=False)
        return result, json.loads(result.stdout)

    def checksum(self):
        # Malformed legacy inputs may refuse before a complete admission report;
        # obtain the exact dirty binding independently through the managed reader.
        result = self.command(self.target, sys.executable, '-c',
            "import sys; from pathlib import Path; sys.path.insert(0, '.governance'); "
            "import work_start_check; print(work_start_check.dirty_observation(Path('.'))[1])")
        return result.stdout.strip()

    def test_first_real_allocator_preserves_foreign_bytes_and_does_not_write_source(self, expected_ticket=None):
        expected = expected_ticket or self.expected_ticket
        (self.target / 'foreign.txt').write_text('another writer\n')
        checksum = self.checksum()
        result, before = self.observation()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before['route'], 'RECONCILE')
        result, admitted = self.observation(checksum)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(admitted['route'], 'NEW_TICKET_CANDIDATE')
        self.assertFalse(admitted['grantsAuthority'])
        args = ['bash', './project/new-ticket.sh', '--title', 'Adopt governance', '--agent', 'fixture',
                '--workstream', 'governance', '--path', '.governance/**',
                '--worktree-slug', 'adoption', '--bootstrap-adoption-digest', checksum]
        result = self.command(self.target, *args)
        self.assertIn('Successfully allocated ' + expected, result.stdout)
        wt = self.target / ('.worktrees/' + expected + '--adoption')
        intent = json.loads((wt / 'project' / expected / 'intent.json').read_text())
        self.assertIn('.governance/**', intent['allowedPaths'])
        self.assertEqual(self.command(wt, 'git', 'rev-parse', 'HEAD').stdout.strip(), self.head)
        # The allocator writes metadata only: product and adoption source stay on their old base.
        self.assertEqual((wt / 'foreign.txt').read_text(), 'original\n')
        self.assertEqual((self.target / 'foreign.txt').read_text(), 'another writer\n')
        if self.fresh or self.untracked_scaffold:
            self.assertFalse((wt / '.governance/manifest.json').exists())
        else:
            self.assertEqual(json.loads((wt / '.governance/manifest.json').read_text())['schema'],
                             'wellmanifest.manifest/v1')
        result, _ = self.observation(checksum)
        self.assertNotEqual(result.returncode, 0, 'second allocation must not reuse bootstrap acknowledgement')

    def test_integrated_ref_survives_real_first_allocation(self):
        ref = 'ticket/003-historical'
        self.command(self.target, 'git', 'branch', ref, self.historical)
        expected = f"ticket-{max(int(self.expected_ticket.split('-')[1]), 4):03d}"
        self.test_first_real_allocator_preserves_foreign_bytes_and_does_not_write_source(expected_ticket=expected)
        self.assertEqual(self.command(self.target, 'git', 'rev-parse', ref).stdout.strip(),
                         self.historical)

    def preserved_worktree(self):
        path = self.target / '.worktrees/ticket-003--historical'
        self.command(self.target, 'git', 'worktree', 'add', '--quiet',
                     '-b', 'ticket/003-historical', str(path), self.historical)
        return path

    def test_integrated_worktree_survives_real_first_allocation(self):
        path = self.preserved_worktree()
        with (self.target / '.git/info/exclude').open('a') as stream:
            stream.write('\n/preserved-local.txt\n')
        local = path / 'preserved-local.txt'
        local.write_bytes(b'Preserve ignored operator data\n')
        before = self.command(path, 'git', 'status', '--porcelain').stdout
        self.assertEqual(before, '')
        expected = f"ticket-{max(int(self.expected_ticket.split('-')[1]), 4):03d}"
        self.test_first_real_allocator_preserves_foreign_bytes_and_does_not_write_source(expected_ticket=expected)
        self.assertEqual(local.read_bytes(), b'Preserve ignored operator data\n')
        self.assertEqual(self.command(path, 'git', 'rev-parse', 'HEAD').stdout.strip(), self.historical)
        self.assertEqual(self.command(path, 'git', 'symbolic-ref', 'HEAD').stdout.strip(),
                         'refs/heads/ticket/003-historical')

    def test_integrated_worktree_dirty_and_locked_states_are_preserved(self):
        path = self.preserved_worktree()
        local = path / 'pending.txt'
        local.write_text('unfinished work\n')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(local.read_text(), 'unfinished work\n')
        local.unlink()
        self.command(self.target, 'git', 'worktree', 'lock', str(path))
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('locked', self.command(self.target, 'git', 'worktree', 'list', '--porcelain').stdout)

    def test_preserved_worktree_with_new_unmerged_commit_refuses(self):
        path = self.preserved_worktree()
        (path / 'pending.txt').write_text('new owner work\n')
        self.command(path, 'git', 'add', 'pending.txt')
        self.command(path, 'git', 'commit', '--quiet', '-m', 'Unmerged legacy work')
        head = self.command(path, 'git', 'rev-parse', 'HEAD').stdout
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.command(path, 'git', 'rev-parse', 'HEAD').stdout, head)
        self.assertEqual((path / 'pending.txt').read_text(), 'new owner work\n')

    def test_preserved_worktree_drift_during_admission_refuses(self):
        path = self.preserved_worktree()
        result = self.command(self.target, sys.executable, '-c', '''
import json, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, '.governance')
import work_start_check as checker
root = Path.cwd()
manifest = json.loads((root / '.governance/manifest.json').read_text())
original = checker.worktrees
count = 0
def observe(*args):
    global count
    count += 1
    if count == 2:
        (Path(sys.argv[2]) / 'concurrent.txt').write_text('other writer')
    return original(*args)
with patch.object(checker, 'worktrees', side_effect=observe):
    try:
        checker.bootstrap_owned_paths(root, manifest, sys.argv[1])
    except checker.ObservationError:
        assert count == 2
    else:
        raise AssertionError('concurrent legacy worktree mutation was accepted')
''', self.checksum(), str(path))
        self.assertEqual(result.returncode, 0)
        self.assertEqual((path / 'concurrent.txt').read_text(), 'other writer')

    def test_integrated_worktree_noncanonical_detached_and_live_lease_refuse(self):
        path = self.preserved_worktree()
        lease = self.target / '.subactor/leases/ticket-003--historical.json'
        lease.parent.mkdir(parents=True, exist_ok=True)
        lease.write_text(json.dumps({'branchRef': 'refs/heads/ticket/003-historical',
                                    'expiresAt': '2099-01-01T00:00:00Z'}))
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)
        lease.unlink()
        self.command(path, 'git', 'checkout', '--quiet', '--detach')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)
        self.command(path, 'git', 'checkout', '--quiet', 'ticket/003-historical')
        moved = self.base / 'noncanonical'
        self.command(self.target, 'git', 'worktree', 'move', str(path), str(moved))
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(moved.is_dir())

    def test_ref_at_base_remains_ambiguous(self):
        self.command(self.target, 'git', 'branch', 'ticket/003-pending')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_unintegrated_ref_is_refused_without_deletion(self):
        tree = self.command(self.target, 'git', 'rev-parse', 'HEAD^{tree}').stdout.strip()
        sha = self.command(self.target, 'git', 'commit-tree', tree, '-m', 'Unrelated writer').stdout.strip()
        ref = 'refs/heads/ticket/003-unintegrated'
        self.command(self.target, 'git', 'update-ref', ref, sha)
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.command(self.target, 'git', 'rev-parse', ref).stdout.strip(), sha)

    def test_unreadable_ref_is_refused(self):
        checksum = self.checksum()
        path = self.target / '.git/refs/heads/ticket/003-broken'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('f' * 40 + '\n')
        result, _ = self.observation(checksum)
        self.assertNotEqual(result.returncode, 0)

    def test_integrated_ref_retains_live_ownership(self):
        ref = 'refs/heads/ticket/003-historical'
        self.command(self.target, 'git', 'update-ref', ref, self.historical)
        path = self.target / '.subactor/leases/ticket-003--historical.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        for expiry, accepted in [('2099-01-01T00:00:00Z', False),
                                 ('invalid', False), ('2000-01-01T00:00:00Z', True)]:
            with self.subTest(expiry=expiry):
                path.write_text(json.dumps({'branchRef': ref, 'expiresAt': expiry}))
                result, _ = self.observation(self.checksum())
                self.assertEqual(result.returncode == 0, accepted, result.stdout)
                self.assertTrue(path.is_file())
                self.assertEqual(self.command(self.target, 'git', 'rev-parse', ref).stdout.strip(),
                                 self.historical)

    def test_integrated_refs_do_not_hide_native_reservation(self):
        self.command(self.target, 'git', 'branch', 'ticket/003-historical', self.historical)
        # Above every committed carrier, as a native allocation always reserves.
        (self.target / '.git/new-project-ticket-high-water').write_text('8\n')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def seed_scope(self, *paths):
        args = [sys.executable, '.governance/ticket_storage.py', 'scope', '--root', '.',
                '--workstream', 'governance']
        for path in paths:
            args += ['--path', path]
        return self.command(self.target, *args, check=False)

    def test_complete_seed_scope_allocates_without_ownership_takeover(self):
        receipt = json.loads(self.receipt.read_text())
        scope = sorted(receipt['files'])
        self.assertIn('VERSION', scope)
        manifest_path = self.target / '.governance/manifest.json'
        original_manifest = manifest_path.read_bytes()
        query = self.seed_scope(*scope)
        self.assertEqual(query.returncode, 0, query.stderr)
        args = ['bash', './project/new-ticket.sh', '--title', 'Complete first adoption',
                '--agent', 'fixture', '--workstream', 'governance',
                '--worktree-slug', 'complete-adoption',
                '--bootstrap-adoption-digest', self.checksum()]
        for path in scope:
            args += ['--path', path]
        result = self.command(self.target, *args)
        self.assertIn('Successfully allocated ' + self.expected_ticket, result.stdout)
        records = [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]
        self.assertFalse(records[-1]['executionAuthorized'])
        wt = self.target / ('.worktrees/' + self.expected_ticket + '--complete-adoption')
        intent = json.loads((wt / 'project' / self.expected_ticket / 'intent.json').read_text())
        self.assertIn('VERSION', intent['allowedPaths'])
        self.assertFalse((wt / 'VERSION').exists(), 'allocation remains metadata only')
        self.assertEqual(manifest_path.read_bytes(), original_manifest)
        self.assertNotEqual(self.seed_scope('VERSION').returncode, 0,
                            'native reservation must end the bootstrap-only allowance')

    def test_seed_scope_rejects_foreign_wildcard_and_changed_required_file(self):
        for path in ['foreign.txt', '*', 'VERS*']:
            with self.subTest(path=path):
                self.assertNotEqual(self.seed_scope(path).returncode, 0)
        (self.target / 'VERSION').write_text('9.9.9\n')
        self.assertNotEqual(self.seed_scope('VERSION').returncode, 0)

    def test_seed_scope_rejects_unpublished_proof_and_explicit_shared_path(self):
        path = self.target / '.governance/manifest.lock.json'
        raw = path.read_bytes()
        lock = json.loads(raw)
        lock['standard']['publicationStatus'] = 'unpublished-test'
        path.write_text(json.dumps(lock))
        self.assertNotEqual(self.seed_scope('VERSION').returncode, 0)
        path.write_bytes(raw)
        path = self.target / '.governance/manifest.json'
        document = json.loads(path.read_text())
        document['coordination']['integration']['requiredForPaths'].append('VERSION')
        path.write_text(json.dumps(document))
        receipt = json.loads(self.receipt.read_text())
        receipt['files']['.governance/manifest.json'] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.receipt.write_text(json.dumps(receipt))
        self.assertNotEqual(self.seed_scope('VERSION').returncode, 0)

    def test_protected_seed_scope_recomputes_base_and_immutable_package(self):
        # Load the actual checker; source authority is mocked only by fixture publication above.
        sys.path.insert(0, str(ROOT / 'scripts'))
        self.addCleanup(sys.path.remove, str(ROOT / 'scripts'))
        import governance_check as gate
        manifest = json.loads((self.target / '.governance/manifest.json').read_text())
        receipt = json.loads(self.receipt.read_text())
        intent = {'ticket': self.expected_ticket, 'workstream': 'governance',
                  'allowedPaths': sorted(receipt['files']), 'forbiddenPaths': [],
                  'delivery': {'acceptedBaseSha': self.head, 'standardAdoption': {
                      'sourceRepository': 'wellmanifest/new-project', 'fromRevision': None,
                      'toRevision': receipt['sourceRevision']}}}
        before = json.dumps(manifest, sort_keys=True)
        bindings = gate.atomic_adoption_binding_paths(self.target, manifest, intent)
        self.assertIn('VERSION', bindings)
        report = gate.Report(self.target)
        record = gate.TicketRecord(Path('project') / self.expected_ticket,
                                   'IN_PROGRESS', 'EDIT', intent, None)
        verified = gate.atomic_standard_adoption_paths(
            self.target, self.head, sorted(receipt['files']), [record], report)
        self.assertTrue(verified)
        gate.check_workstream_change_scope(self.target, manifest, [record],
            manifest['coordination'], record, sorted(receipt['files']), report)
        self.assertFalse(report.findings, report.findings)
        managed = self.target / '.governance/work_start_check.py'
        original = managed.read_bytes()
        managed.write_bytes(original + b'\n# changed candidate\n')
        denied = gate.Report(self.target)
        self.assertFalse(gate.atomic_standard_adoption_paths(
            self.target, self.head, sorted(receipt['files']), [record], denied))
        self.assertTrue(any(finding.code == 'GOV-SYNC-001' for finding in denied.findings))
        managed.write_bytes(original)
        self.assertEqual(json.dumps(manifest, sort_keys=True), before)
        intent['delivery']['acceptedBaseSha'] = 'f' * 40
        self.assertNotIn('VERSION', gate.atomic_adoption_binding_paths(self.target, manifest, intent))
        intent['delivery']['acceptedBaseSha'] = self.head
        intent['delivery']['standardAdoption']['fromRevision'] = 'a' * 40
        self.assertNotIn('VERSION', gate.atomic_adoption_binding_paths(self.target, manifest, intent))
        intent['delivery']['standardAdoption']['fromRevision'] = None
        path = self.target / '.governance/manifest.base.json'
        path.write_bytes(path.read_bytes() + b'\n')
        self.assertNotIn('VERSION', gate.atomic_adoption_binding_paths(self.target, manifest, intent))

    def test_protected_seed_scope_refuses_existing_seed_and_partial_native_base(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        self.addCleanup(sys.path.remove, str(ROOT / 'scripts'))
        import governance_check as gate
        manifest = json.loads((self.target / '.governance/manifest.json').read_text())
        revision = json.loads(self.receipt.read_text())['sourceRevision']
        hooks = self.base / 'fixture-no-hooks'
        hooks.mkdir()
        self.command(self.target, 'git', 'add', 'VERSION')
        self.command(self.target, 'git', '-c', f'core.hooksPath={hooks}', 'commit',
                     '--quiet', '--only', '-m', 'Existing version', '--', 'VERSION')
        existing = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.assertNotIn('VERSION', gate.initial_adoption_seed_paths(
            self.target, existing, revision, manifest))
        self.command(self.target, 'git', 'add', '.governance/manifest.lock.json')
        self.command(self.target, 'git', '-c', f'core.hooksPath={hooks}', 'commit',
                     '--quiet', '--only', '-m', 'Partial native metadata', '--',
                     '.governance/manifest.lock.json')
        existing = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.assertFalse(gate.initial_adoption_seed_paths(
            self.target, existing, revision, manifest))

    def test_seed_scope_rejects_symlink_and_executable_seed(self):
        path = self.target / 'VERSION'
        path.chmod(0o755)
        self.assertNotEqual(self.seed_scope('VERSION').returncode, 0)
        path.unlink()
        path.symlink_to(self.target / 'foreign.txt')
        self.assertNotEqual(self.seed_scope('VERSION').returncode, 0)

    def test_changed_installed_bytes_are_not_acknowledged(self):
        p = self.target / '.governance/manifest.json'
        p.write_text(p.read_text() + '\n')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_stale_observation_is_rejected(self):
        checksum = self.checksum()
        (self.target / 'foreign.txt').write_text('concurrent change\n')
        result, _ = self.observation(checksum)
        self.assertNotEqual(result.returncode, 0)

    def test_receipt_cannot_claim_foreign_path(self):
        receipt = json.loads(self.receipt.read_text())
        receipt['files']['foreign.txt'] = hashlib.sha256((self.target / 'foreign.txt').read_bytes()).hexdigest()
        self.receipt.write_text(json.dumps(receipt))
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_overlapping_foreign_governance_change_still_blocks(self):
        (self.target / '.governance/foreign.json').write_text('{}\n')
        result, report = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(report['blockers'])

    def test_moved_head_is_rejected(self):
        no_hooks = self.base / 'fixture-no-hooks'
        no_hooks.mkdir()
        # Isolated malformed-state fixture; production hooks remain required.
        self.command(self.target, 'git', '-c', f'core.hooksPath={no_hooks}',
                     'commit', '--quiet', '--allow-empty', '-m', 'Another head')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_receipt_cannot_grant_writer_authority(self):
        receipt = json.loads(self.receipt.read_text())
        receipt['grantsWriterAuthority'] = True
        self.receipt.write_text(json.dumps(receipt))
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_change_between_bootstrap_proof_and_entry_observation_is_rejected(self):
        checksum = self.checksum()
        spec = importlib.util.spec_from_file_location(
            'bootstrap_race_probe', self.target / '.governance/work_start_check.py')
        module = importlib.util.module_from_spec(spec)
        with patch.object(sys, 'path', [str(self.target / '.governance'), *sys.path]):
            spec.loader.exec_module(module)
        original = module.dirty_observation
        calls = 0

        def observed(root):
            nonlocal calls
            calls += 1
            if calls == 2:
                path = self.target / '.governance/manifest.json'
                path.write_text(path.read_text() + '\n')
            return original(root)

        with patch.object(module, 'dirty_observation', observed):
            with self.assertRaisesRegex(module.ObservationError, 'Bootstrap changed during admission'):
                module.inspect(self.target, 'governance', ['.governance/**'],
                               bootstrap_adoption_digest=checksum)

    def test_receipt_from_other_clone_is_rejected(self):
        receipt = json.loads(self.receipt.read_text())
        receipt['commonGitDir'] = str(self.source / '.git')
        self.receipt.write_text(json.dumps(receipt))
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)


class FreshBootstrapTest(BootstrapTest):
    fresh = True

    def test_duplicate_bootstrap_paths_keep_one_intent_and_matching_lease(self):
        if self.legacy_carriers:
            self.skipTest('legacy carrier recovery has a separate reservation path')
        receipt = json.loads(self.receipt.read_text())
        scope = sorted(receipt['files'])
        self.assertIn('TODO.md', scope)
        self.assertIn('project/TICKETS.md', scope)
        args = ['bash', './project/new-ticket.sh', '--title', 'Complete first adoption',
                '--agent', 'fixture', '--workstream', 'governance',
                '--worktree-slug', 'dedup-adoption',
                '--bootstrap-adoption-digest', self.checksum()]
        for path in scope:
            args += ['--path', path]
        args += ['--path', 'TODO.md', '--path', 'project/TICKETS.md']
        result = self.command(self.target, *args)
        self.assertIn('Successfully allocated ' + self.expected_ticket, result.stdout)
        wt = self.target / ('.worktrees/' + self.expected_ticket + '--dedup-adoption')
        intent = json.loads((wt / 'project' / self.expected_ticket / 'intent.json').read_text())
        expected = list(dict.fromkeys([f'project/{self.expected_ticket}/**',
                                       'TODO.md', 'project/TICKETS.md', *scope]))
        self.assertEqual(intent['allowedPaths'], expected)
        lease = json.loads((self.target / '.subactor/leases' /
                            (self.expected_ticket + '--dedup-adoption.json')).read_text())
        canonical = json.dumps(expected, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(lease['scopeHash'], hashlib.sha256(canonical).hexdigest())
        manifest = json.loads((self.target / '.governance/manifest.json').read_text())
        owned = manifest['coordination']['workstreams']['governance']['ownedPaths']
        self.assertIn('.gitattributes', owned)
        self.assertIn('.github/workflows/new-project-branch-hygiene.yml', owned)

    def test_fresh_receipt_records_absent_original_governance(self):
        receipt = json.loads(self.receipt.read_text())
        self.assertEqual(receipt['bootstrapKind'], 'fresh')
        self.assertFalse(receipt['grantsWriterAuthority'])
        self.assertFalse(receipt['grantsPublicationAuthority'])
        result, _ = self.observation(self.checksum())
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_unknown_bootstrap_kind_is_rejected(self):
        receipt = json.loads(self.receipt.read_text())
        receipt['bootstrapKind'] = 'unrestricted'
        self.receipt.write_text(json.dumps(receipt))
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)


    def integration_allocator(self, checksum=None, extra=(), workstream='integration'):
        # Exact native assets, not an open-ended .governance/** permission.
        receipt = json.loads(self.receipt.read_text())
        args = ['bash', './project/new-ticket.sh', '--title', 'Initial integration adoption',
                '--agent', 'fixture', '--writer-actor', 'agent:fixture',
                '--writer-session', 'fixture-integration-bootstrap', '--workstream', workstream,
                '--worktree-slug', 'integration-adoption']
        for name in sorted(set(receipt['files']) | {'pyproject.toml'} | set(extra)):
            args += ['--path', name]
        if checksum is not None:
            args += ['--bootstrap-adoption-digest', checksum]
        return self.command(self.target, *args, check=False)

    def test_integration_owner_carries_exact_bootstrap_assets_without_adoption_writes(self):
        receipt_before = self.receipt.read_bytes()
        result = self.integration_allocator(self.checksum())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        row = next(json.loads(line) for line in result.stdout.splitlines()
                   if line.startswith('{') and 'new-project.ticket-allocation-result/v1' in line)
        self.assertFalse(row['executionAuthorized'])
        wt = Path(row['worktreePath'])
        intent = json.loads((wt / 'project' / row['ticket'] / 'intent.json').read_text())
        self.assertEqual(intent['workstream'], 'integration')
        self.assertIn('pyproject.toml', intent['allowedPaths'])
        self.assertIn('.governance/manifest.lock.json', intent['allowedPaths'])
        self.assertFalse((wt / '.governance/manifest.lock.json').exists())
        self.assertEqual(self.command(wt, 'git', 'rev-parse', 'HEAD').stdout.strip(), self.head)
        self.assertEqual(self.receipt.read_bytes(), receipt_before)
        self.assertEqual((self.target / 'foreign.txt').read_text(), 'original\n')
        again = self.integration_allocator(self.checksum())
        self.assertNotEqual(again.returncode, 0, 'first-bootstrap exception is once-only')
        self.assertTrue(wt.is_dir(), 'failed reuse must preserve the allocated checkout')

    def test_integration_bootstrap_requires_exact_acknowledgement_and_role(self):
        for digest, stream in [(None, 'integration'), ('0' * 64, 'integration'),
                               (self.checksum(), 'application')]:
            with self.subTest(digest=digest, workstream=stream):
                result = self.integration_allocator(digest, workstream=stream)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())
                self.assertEqual(len(self.command(self.target, 'git', 'worktree', 'list',
                                                 '--porcelain').stdout.split('worktree ')), 2)

    def test_integration_bootstrap_refuses_unowned_extras_and_wildcards(self):
        for extra in [('foreign.txt',), ('.governance/**',), ('.governance/not-installed.py',)]:
            with self.subTest(extra=extra):
                before = (self.target / 'foreign.txt').read_bytes()
                result = self.integration_allocator(self.checksum(), extra=extra)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual((self.target / 'foreign.txt').read_bytes(), before)
                self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())

    def test_integration_bootstrap_refuses_modified_installer_bytes(self):
        path = self.target / '.governance/agent_host_check.py'
        path.write_text(path.read_text() + '\n# Changed after installer acknowledgement\n')
        result = self.integration_allocator(self.checksum())
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())

    def test_bootstrap_scope_digest_cannot_mutate_an_existing_ticket(self):
        result = self.command(self.target, sys.executable, '.governance/ticket_storage.py',
                              'scope', '--root', '.', '--workstream', 'integration',
                              '--path', 'pyproject.toml', '--ticket', 'ticket-007',
                              '--bootstrap-adoption-digest', self.checksum(), check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('admission-only', result.stderr)
        self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())



class FreshLegacyBootstrapTest(FreshBootstrapTest):
    legacy_carriers = True
    expected_ticket = 'ticket-008'

    def test_historical_carriers_are_preserved_without_activity_claim(self):
        before = {p.name: p.read_bytes() for p in (self.target / 'project/ticket-007').iterdir()}
        self.test_first_real_allocator_preserves_foreign_bytes_and_does_not_write_source()
        after = {p.name: p.read_bytes() for p in (self.target / 'project/ticket-007').iterdir()}
        self.assertEqual(before, after)
        self.assertIn(b'IN_PROGRESS', after['README.md'])

    def test_modified_historical_carrier_is_refused(self):
        (self.target / 'project/ticket-007/README.md').write_text('unfinished changes\n')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_missing_historical_carrier_is_refused(self):
        (self.target / 'project/ticket-007/intent.json').unlink()
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_untracked_carrier_is_refused(self):
        (self.target / 'project/ticket-007/extra.md').write_text('unknown owner\n')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_symlinked_carrier_is_refused(self):
        p = self.target / 'project/ticket-007/README.md'
        p.unlink()
        p.symlink_to(self.target / 'foreign.txt')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_live_ticket_branch_is_refused(self):
        self.command(self.target, 'git', 'branch', 'ticket/008-other-writer')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_prior_allocation_reservation_is_refused(self):
        (self.target / '.git/new-project-ticket-high-water').write_text('8\n')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)

    def test_counter_covered_by_committed_carriers_allows_first_allocation(self):
        (self.target / '.git/new-project-ticket-high-water').write_text('7\n')
        self.test_first_real_allocator_preserves_foreign_bytes_and_does_not_write_source()

    def test_uncertain_counter_is_refused_with_its_cause(self):
        counter = self.target / '.git/new-project-ticket-high-water'
        checksum = self.checksum()
        outside = self.base / 'outside-counter'
        outside.write_text('1\n')
        for name, content, cause in [('above', '8\n', 'above every ticket committed'),
                                     ('empty', '', 'not a decimal ticket number'),
                                     ('text', '7 7\n', 'not a decimal ticket number'),
                                     ('link', None, 'not a regular file')]:
            with self.subTest(name):
                counter.unlink(missing_ok=True)
                if content is None:
                    counter.symlink_to(outside)
                else:
                    counter.write_text(content)
                result = self.command(
                    self.target, 'bash', './project/new-ticket.sh', '--title', 'Adopt governance',
                    '--agent', 'fixture', '--workstream', 'governance', '--path', '.governance/**',
                    '--worktree-slug', 'adoption', '--bootstrap-adoption-digest', checksum, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(cause, result.stdout + result.stderr)
                self.assertFalse((self.target / '.worktrees').exists())


class ScaffoldLegacyBootstrapTest(BootstrapTest):
    """A legacy scaffold with committed historical tickets reserves above them."""

    legacy_carriers = True
    expected_ticket = 'ticket-008'

    test_historical_carriers_are_preserved_without_activity_claim = (
        FreshLegacyBootstrapTest.test_historical_carriers_are_preserved_without_activity_claim)
    test_modified_historical_carrier_is_refused = FreshLegacyBootstrapTest.test_modified_historical_carrier_is_refused
    test_missing_historical_carrier_is_refused = FreshLegacyBootstrapTest.test_missing_historical_carrier_is_refused
    test_untracked_carrier_is_refused = FreshLegacyBootstrapTest.test_untracked_carrier_is_refused
    test_symlinked_carrier_is_refused = FreshLegacyBootstrapTest.test_symlinked_carrier_is_refused
    test_live_ticket_branch_is_refused = FreshLegacyBootstrapTest.test_live_ticket_branch_is_refused
    test_prior_allocation_reservation_is_refused = FreshLegacyBootstrapTest.test_prior_allocation_reservation_is_refused
    test_counter_covered_by_committed_carriers_allows_first_allocation = (
        FreshLegacyBootstrapTest.test_counter_covered_by_committed_carriers_allows_first_allocation)
    test_uncertain_counter_is_refused_with_its_cause = (
        FreshLegacyBootstrapTest.test_uncertain_counter_is_refused_with_its_cause)


class UntrackedScaffoldTest(BootstrapTest):
    """The same real allocator and refusal cases with no manifest in HEAD."""

    untracked_scaffold = True

    def test_committed_docs_policy_allows_real_first_allocation_and_preserves_bytes(self):
        self.committed_docs_policy = True
        self.setUp()
        receipt_data = json.loads(self.receipt.read_text())
        self.assertNotIn('.governance/docs.json', receipt_data['files'])
        docs_bytes = (self.target / '.governance/docs.json').read_bytes()
        self.test_first_real_allocator_preserves_foreign_bytes_and_does_not_write_source()
        self.assertEqual((self.target / '.governance/docs.json').read_bytes(), docs_bytes)
        wt = self.target / ('.worktrees/' + self.expected_ticket + '--adoption')
        self.assertEqual((wt / '.governance/docs.json').read_bytes(), docs_bytes)

    def test_committed_docs_policy_modification_refuses_real_first_allocation(self):
        self.committed_docs_policy = True
        self.setUp()
        (self.target / '.governance/docs.json').write_text('{"modified": true}\n')
        result, _ = self.observation(self.checksum())
        self.assertNotEqual(result.returncode, 0)


class StandardIdScaffoldBootstrapTest(unittest.TestCase):
    """Real allocator and protected seed scope for wellman adopt wellmanifest/new-project."""

    fresh = False
    untracked_scaffold = False
    legacy_carriers = False
    scaffold_id = 'wellmanifest/new-project'
    scaffold_version = '0.23.0-rc.1+build.7'
    expected_ticket = 'ticket-001'

    command = BootstrapTest.command
    setUp = BootstrapTest.setUp
    observation = BootstrapTest.observation
    checksum = BootstrapTest.checksum
    seed_scope = BootstrapTest.seed_scope
    test_first_real_allocator_preserves_foreign_bytes_and_does_not_write_source = (
        BootstrapTest.test_first_real_allocator_preserves_foreign_bytes_and_does_not_write_source
    )
    test_complete_seed_scope_allocates_without_ownership_takeover = (
        BootstrapTest.test_complete_seed_scope_allocates_without_ownership_takeover
    )
    test_protected_seed_scope_recomputes_base_and_immutable_package = (
        BootstrapTest.test_protected_seed_scope_recomputes_base_and_immutable_package
    )

    def test_committed_legacy_ticket_carrier_migrates_allocates_and_passes_initial_seed_check(self):
        self.legacy_ticket_carrier = True
        self.setUp()
        sys.path.insert(0, str(ROOT / 'scripts'))
        self.addCleanup(sys.path.remove, str(ROOT / 'scripts'))
        import governance_check as gate
        revision = json.loads(self.receipt.read_text())['sourceRevision']
        manifest = json.loads((self.target / '.governance/manifest.json').read_text())
        seeds = gate.initial_adoption_seed_paths(self.target, self.head, revision, manifest)
        for name in ('VERSION', 'CHANGELOG.md', 'TODO.md', 'project/TICKETS.md'):
            self.assertIn(name, seeds)
        self.test_first_real_allocator_preserves_foreign_bytes_and_does_not_write_source()
        wt = self.target / ('.worktrees/' + self.expected_ticket + '--adoption')
        allocated_manifest = json.loads((wt / '.governance/manifest.json').read_text())
        self.assertEqual(allocated_manifest.get('ticket'), LEGACY_TICKET_CARRIER)

    def test_generic_cache_seed_declares_no_cleanup_paths(self):
        package = json.loads((ROOT / 'governance/package-manifest.json').read_text(encoding='utf-8'))
        entries = [item for item in package['files'] if item['target'] == '.cache']
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]['strategy'], 'seed')
        seed = json.loads((ROOT / entries[0]['source']).read_text(encoding='utf-8'))
        self.assertEqual(seed, {'schema': 'wellmanifest.cache/v1', 'entries': []})
        manifest = json.loads((ROOT / 'governance/manifest.default.json').read_text(encoding='utf-8'))
        self.assertNotIn('.cache', manifest['requiredFiles'])

    def test_cache_seed_scope_preserves_existing_declaration_and_directory(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        self.addCleanup(sys.path.remove, str(ROOT / 'scripts'))
        from create_adoption_lock import allocation_seed_ownership

        source = json.loads((ROOT / 'governance/manifest.default.json').read_text(encoding='utf-8'))
        package = json.loads((ROOT / 'governance/package-manifest.json').read_text(encoding='utf-8'))
        seed = [entry for entry in package['files'] if entry['target'] == '.cache']
        target = json.loads(json.dumps(source))
        target['coordination']['workstreams']['governance']['ownedPaths'].remove('.cache')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            own = json.loads(json.dumps(target))
            self.assertEqual(allocation_seed_ownership(root, seed, source, own), ['.cache'])
            self.assertIn('.cache', own['coordination']['workstreams']['governance']['ownedPaths'])
            path = root / '.cache'
            content = b'{"schema":"wellmanifest.cache/v1","entries":[]}\n'
            path.write_bytes(content)
            own = json.loads(json.dumps(target))
            self.assertEqual(allocation_seed_ownership(root, seed, source, own), [])
            self.assertEqual(path.read_bytes(), content)
            path.unlink()
            path.mkdir()
            canary = path / 'unique-data'
            canary.write_bytes(b'preserve')
            own = json.loads(json.dumps(target))
            self.assertEqual(allocation_seed_ownership(root, seed, source, own), [])
            self.assertEqual(canary.read_bytes(), b'preserve')


class HistoricalRefObservationTest(unittest.TestCase):
    """Exercise the actual source against real Git, including error outcomes."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git('init', '--quiet', '-b', 'main')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('commit', '--quiet', '--allow-empty', '-m', 'Historical')
        self.old = self.git('rev-parse', 'HEAD')
        self.git('commit', '--quiet', '--allow-empty', '-m', 'Accepted base')
        self.head = self.git('rev-parse', 'HEAD')
        self.ref = 'refs/heads/ticket/003-historical'
        self.git('update-ref', self.ref, self.old)
        spec = importlib.util.spec_from_file_location('actual_bootstrap_guard',
                                                     ROOT / 'scripts/work_start_check.py')
        self.guard = importlib.util.module_from_spec(spec)
        with patch.object(sys, 'path', [str(ROOT / 'scripts'), *sys.path]):
            spec.loader.exec_module(self.guard)

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), *args],
                                       text=True, stderr=subprocess.PIPE).strip()

    def test_preserves_strict_ancestors_and_rejects_ambiguous_or_unreadable_refs(self):
        self.assertIn(self.ref, self.guard.bootstrap_historical_refs(self.root, self.head))
        self.assertEqual(self.git('rev-parse', self.ref), self.old)
        for sha in (self.head, 'f' * 40):
            with self.subTest(sha=sha):
                path = self.root / '.git' / self.ref
                path.write_text(sha + '\n')
                with self.assertRaises(self.guard.ObservationError):
                    self.guard.bootstrap_historical_refs(self.root, self.head)

    def test_missing_scaffold_requires_an_empty_readable_governance_tree(self):
        self.guard.bootstrap_scaffold_at_head(self.root, self.head)
        governance = self.root / '.governance'
        governance.mkdir()
        (governance / 'manifest.lock.json').write_text('{}\n')
        self.git('add', '.governance')
        self.git('commit', '--quiet', '-m', 'Native governance remains')
        head = self.git('rev-parse', 'HEAD')
        with self.assertRaisesRegex(self.guard.ObservationError, 'committed governance'):
            self.guard.bootstrap_scaffold_at_head(self.root, head)
        with self.assertRaisesRegex(self.guard.ObservationError, 'Git observation failed'):
            self.guard.bootstrap_scaffold_at_head(self.root, 'f' * 40)

    def test_committed_native_manifest_is_not_a_legacy_scaffold(self):
        governance = self.root / '.governance'
        governance.mkdir()
        for profile in sorted(self.guard.WELLMAN_SCAFFOLD_PROFILES):
            with self.subTest(profile=profile):
                (governance / 'manifest.json').write_text(json.dumps({
                    'schema': 'wellmanifest.manifest/v1',
                    'standard': {'id': profile, 'version': '0.20.38'},
                }) + '\n')
                self.git('add', '.governance')
                self.git('commit', '--quiet', '-m', f'Scaffold {profile}')
                self.guard.bootstrap_scaffold_at_head(self.root, self.git('rev-parse', 'HEAD'))
        for bad_version in ('01.2.3', '1.02.3', '1.2.03', '1.2.3-..', '1.2.3-01', '1.2.3+..', '1.2.3\n'):
            with self.subTest(bad_version=bad_version):
                (governance / 'manifest.json').write_text(json.dumps({
                    'schema': 'wellmanifest.manifest/v1',
                    'standard': {'id': 'wellmanifest/new-project', 'version': bad_version},
                }) + '\n')
                self.git('add', '.governance')
                self.git('commit', '--quiet', '-m', f'Invalid SemVer {bad_version!r}')
                with self.assertRaisesRegex(self.guard.ObservationError, 'exact legacy scaffold'):
                    self.guard.bootstrap_scaffold_at_head(self.root, self.git('rev-parse', 'HEAD'))
        (governance / 'manifest.json').write_text(json.dumps({
            'schema': 'wellmanifest.manifest/v1',
            'standard': {'id': 'profile:unknown-custom', 'version': '0.20.38'},
        }) + '\n')
        self.git('add', '.governance')
        self.git('commit', '--quiet', '-m', 'Unknown scaffold profile')
        with self.assertRaisesRegex(self.guard.ObservationError, 'exact legacy scaffold'):
            self.guard.bootstrap_scaffold_at_head(self.root, self.git('rev-parse', 'HEAD'))
        (governance / 'manifest.json').write_text('{"schema":"new-project.governance/v2"}\n')
        self.git('add', '.governance')
        self.git('commit', '--quiet', '-m', 'Native governance')
        with self.assertRaisesRegex(self.guard.ObservationError, 'exact legacy scaffold'):
            self.guard.bootstrap_scaffold_at_head(self.root, self.git('rev-parse', 'HEAD'))

    def test_shallow_history_and_symlinked_lease_directory_are_refused(self):
        shallow = self.root / '.git/shallow'
        shallow.write_text(self.head + '\n')
        with self.assertRaisesRegex(self.guard.ObservationError, 'incomplete'):
            self.guard.bootstrap_historical_refs(self.root, self.head)
        shallow.unlink()
        (self.root / '.subactor').mkdir()
        (self.root / '.subactor/leases').symlink_to(self.root / '.git', target_is_directory=True)
        with self.assertRaisesRegex(self.guard.ObservationError, 'lease observation'):
            self.guard.bootstrap_historical_refs(self.root, self.head)

    def test_lease_ambiguity_blocks_and_expired_evidence_is_preserved(self):
        path = self.root / '.subactor/leases/ticket-003--historical.json'
        path.parent.mkdir(parents=True)
        for expiry in (None, 'invalid', '2099-01-01T00:00:00Z', '2000-01-01T00:00:00'):
            with self.subTest(expiry=expiry):
                path.write_text(json.dumps({'branchRef': self.ref, 'expiresAt': expiry}))
                with self.assertRaises(self.guard.ObservationError):
                    self.guard.bootstrap_historical_refs(self.root, self.head)
        path.write_text(json.dumps({'branchRef': self.ref, 'expiresAt': '2000-01-01T00:00:00Z'}))
        before = path.read_bytes()
        self.assertIn(self.ref, self.guard.bootstrap_historical_refs(self.root, self.head))
        self.assertEqual(path.read_bytes(), before)

    def test_untracked_scaffold_admits_exact_committed_docs_policy_and_rejects_drift(self):
        self.git('remote', 'add', 'origin', 'https://github.com/fixture/docs-product.git')
        governance = self.root / '.governance'
        governance.mkdir()
        valid_policy = {
            'schema': 'wellmanifest.docs/adoption/v1',
            'repository': 'fixture/docs-product',
            'standard': 'wellmanifest/docs',
            'source_revision': '1' * 40,
            'policy_sha256': '2' * 64,
        }
        docs_path = governance / 'docs.json'
        docs_bytes = (json.dumps(valid_policy, indent=2) + '\n').encode('utf-8')
        docs_path.write_bytes(docs_bytes)
        self.git('add', '.governance/docs.json')
        self.git('commit', '--quiet', '-m', 'Track wellmanifest/docs adoption policy')
        good_head = self.git('rev-parse', 'HEAD')
        self.guard.bootstrap_scaffold_at_head(self.root, good_head)
        self.assertEqual(docs_path.read_bytes(), docs_bytes)

        # Foreign origin mismatch refuses.
        self.git('remote', 'set-url', 'origin', 'https://github.com/other/docs-product.git')
        with self.assertRaisesRegex(self.guard.ObservationError, 'committed governance'):
            self.guard.bootstrap_scaffold_at_head(self.root, good_head)
        self.git('remote', 'set-url', 'origin', 'https://github.com/fixture/docs-product.git')

        # Working-tree, staged, deleted, or symlinked docs policy refuses.
        docs_path.write_text('{"modified": true}\n')
        with self.assertRaisesRegex(self.guard.ObservationError, 'changed during bootstrap'):
            self.guard.bootstrap_scaffold_at_head(self.root, good_head)
        self.git('add', '.governance/docs.json')
        with self.assertRaisesRegex(self.guard.ObservationError, 'changed during bootstrap'):
            self.guard.bootstrap_scaffold_at_head(self.root, good_head)
        self.git('reset', '-q', 'HEAD', '--', '.governance/docs.json')
        self.git('checkout', '-q', '--', '.governance/docs.json')

        docs_path.unlink()
        with self.assertRaisesRegex(self.guard.ObservationError, 'changed during bootstrap'):
            self.guard.bootstrap_scaffold_at_head(self.root, good_head)
        outside = self.root / 'outside-docs.json'
        outside.write_bytes(docs_bytes)
        docs_path.symlink_to(outside)
        with self.assertRaisesRegex(self.guard.ObservationError, 'changed during bootstrap'):
            self.guard.bootstrap_scaffold_at_head(self.root, good_head)
        docs_path.unlink()
        docs_path.write_bytes(docs_bytes)

        # Invalid schema / standard / hashes / extra keys / duplicate keys refuse.
        invalid_variants = [
            json.dumps({**valid_policy, 'schema': 'wellmanifest.docs/adoption/v2'}),
            json.dumps({**valid_policy, 'standard': 'other/docs'}),
            json.dumps({**valid_policy, 'source_revision': 'short'}),
            json.dumps({**valid_policy, 'policy_sha256': 'z' * 64}),
            json.dumps({**valid_policy, 'extra': True}),
            (json.dumps(valid_policy).replace('"schema":', '"schema":"dup","schema":', 1)),
        ]
        for payload in invalid_variants:
            with self.subTest(payload=payload[:60]):
                docs_path.write_text(payload + '\n')
                self.git('add', '.governance/docs.json')
                self.git('commit', '--quiet', '-m', 'Invalid docs policy')
                bad_head = self.git('rev-parse', 'HEAD')
                with self.assertRaisesRegex(self.guard.ObservationError, 'committed governance'):
                    self.guard.bootstrap_scaffold_at_head(self.root, bad_head)

        # Extra committed file alongside valid docs.json refuses.
        docs_path.write_bytes(docs_bytes)
        (governance / 'other.json').write_text('{}\n')
        self.git('add', '.governance')
        self.git('commit', '--quiet', '-m', 'Extra file under .governance')
        extra_head = self.git('rev-parse', 'HEAD')
        with self.assertRaisesRegex(self.guard.ObservationError, 'committed governance'):
            self.guard.bootstrap_scaffold_at_head(self.root, extra_head)

    def test_committed_legacy_ticket_carrier_accepted_and_malformed_carriers_rejected(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        self.addCleanup(sys.path.remove, str(ROOT / 'scripts'))
        import governance_check as gate

        governance = self.root / '.governance'
        governance.mkdir(exist_ok=True)
        valid = {
            'schema': 'wellmanifest.manifest/v1',
            'standard': {'id': 'wellmanifest/new-project', 'version': '0.20.176'},
            'ticket': json.loads(json.dumps(LEGACY_TICKET_CARRIER)),
        }
        manifest_path = governance / 'manifest.json'
        manifest_path.write_text(json.dumps(valid, indent=2) + '\n', encoding='utf-8')
        self.git('add', '.governance/manifest.json')
        self.git('commit', '--quiet', '-m', 'Committed legacy ticket carrier')
        good_head = self.git('rev-parse', 'HEAD')
        self.guard.bootstrap_scaffold_at_head(self.root, good_head)

        # Seed check also accepts the committed ticket carrier when lock/base match.
        revision = '1' * 40
        (governance / 'manifest.base.json').write_text(json.dumps({
            'requiredFiles': ['README.md', 'VERSION'],
        }), encoding='utf-8')
        base_digest = gate.checkout_content_digest(self.root, governance / 'manifest.base.json')
        (governance / 'manifest.lock.json').write_text(json.dumps({
            'schema': 'new-project.lock/v1',
            'standard': {'sourceRevision': revision, 'publicationStatus': 'published'},
            'managedFiles': {'.governance/manifest.base.json': base_digest},
        }), encoding='utf-8')
        (governance / 'package-manifest.json').write_text('{"files": []}\n', encoding='utf-8')
        (self.root / 'VERSION').write_text('0.1.0\n', encoding='utf-8')
        adopted_manifest = {
            'coordination': {'integration': {'requiredForPaths': []}},
        }
        self.assertEqual(
            gate.initial_adoption_seed_paths(self.root, good_head, revision, adopted_manifest),
            {'VERSION'},
        )

        # Reject malformed carriers in both work_start_check and governance_check.
        missing_key = json.loads(json.dumps(LEGACY_TICKET_CARRIER))
        del missing_key['intentFile']
        extra_key = json.loads(json.dumps(LEGACY_TICKET_CARRIER))
        extra_key['unexpected'] = 'nope'
        bad_item = json.loads(json.dumps(LEGACY_TICKET_CARRIER))
        bad_item['requiredFiles'] = [123]
        bad_top_key = json.loads(json.dumps(valid))
        bad_top_key['extra'] = True
        duplicate_top = (
            json.dumps(valid).replace('"schema":', '"schema":"wellmanifest.manifest/v1","schema":', 1)
        )
        duplicate_ticket = (
            json.dumps(valid).replace('"root":', '"root":"dup","root":', 1)
        )
        malformed_payloads = [
            json.dumps({**valid, 'ticket': missing_key}),
            json.dumps({**valid, 'ticket': extra_key}),
            json.dumps({**valid, 'ticket': 'not-an-object'}),
            json.dumps({**valid, 'ticket': {**LEGACY_TICKET_CARRIER, 'root': 7}}),
            json.dumps({**valid, 'ticket': {**LEGACY_TICKET_CARRIER, 'activeStatuses': 'IN_PROGRESS'}}),
            json.dumps({**valid, 'ticket': bad_item}),
            json.dumps(bad_top_key),
            duplicate_top,
            duplicate_ticket,
        ]
        for payload in malformed_payloads:
            with self.subTest(payload=payload[:70]):
                manifest_path.write_text(payload + '\n', encoding='utf-8')
                self.git('add', '.governance/manifest.json')
                self.git('commit', '--quiet', '-m', 'Malformed legacy ticket carrier')
                bad_head = self.git('rev-parse', 'HEAD')
                with self.assertRaisesRegex(self.guard.ObservationError, 'exact legacy scaffold'):
                    self.guard.bootstrap_scaffold_at_head(self.root, bad_head)
                self.assertEqual(
                    gate.initial_adoption_seed_paths(self.root, bad_head, revision, adopted_manifest),
                    set(),
                )


if __name__ == '__main__':
    unittest.main()
