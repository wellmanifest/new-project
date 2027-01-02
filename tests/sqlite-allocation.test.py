#!/usr/bin/env python3
"""Interop with the reviewed Registry writer, actual allocation and Git hooks."""
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE / 'scripts'))
import ticket_input
import ticket_storage
import work_continuity
import worktree_overlap_check

spec = importlib.util.spec_from_file_location('input_fixture', SOURCE / 'tests/ticket-input.test.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
REVISION = '408e90bb0a0554499fa4560cff9e2e0e83c2cd8d'
HASHES = {
    'storage-common.mjs': 'd27b0ef0e2423da206a5198932302cce149bde298a3531b920a32c5393a3c8a7',
    'ticket-store-cli.mjs': 'cd9a6aa665958689e975537e04eb4e274f0c760cec173330e54eb353eeca93f9',
    'ticket-store.mjs': '5d14b64b7abd40a5a38ee9cce8ad1eb5572ee37b5c512e792344cc2d714f81cd',
}
PIN = hashlib.sha256(json.dumps(HASHES, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


class AllocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = os.environ.get('TEST_REGISTRY_TICKET_RUNTIME')
        if not source:
            raise unittest.SkipTest('Real Registry interop requires explicit TEST_REGISTRY_TICKET_RUNTIME; private source is never fetched implicitly')
        fixture.TicketInputTests.setUpClass.__func__(cls)
        cls.runtime = cls.seed.parent / (cls.seed.name + '-registry')
        cls.runtime.mkdir()
        for name, pin in HASHES.items():
            data = (Path(source) / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != pin:
                raise AssertionError('Independent Registry source pin mismatch: ' + name)
            (cls.runtime / name).write_bytes(data)
        shutil.copy2(SOURCE / 'scripts/ticket_storage.py', cls.seed / 'scripts/ticket_storage.py')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.runtime)
        cls.seed_temp.cleanup()

    git = fixture.TicketInputTests.git
    run_gate = fixture.TicketInputTests.run_gate

    def setUp(self):
        # Reuse the full standard fixture and valid bounded delivery intent, but
        # replace its synthetic database with the actual published writer.
        fixture.TicketInputTests.setUp(self)
        self.database.unlink()
        self.primary = self.root
        # The controller in this private fixture never trusts the host writer.
        self.writer = {
            'NEW_PROJECT_WRITER_ACTOR': 'agent:fixture',
            'NEW_PROJECT_WRITER_SESSION': 'session-fixture',
            'NEW_PROJECT_LEASE_REVISION': '2',
            'NEW_PROJECT_FENCING_TOKEN': '3',
        }
        writer_env = patch.dict(os.environ, self.writer)
        writer_env.start()
        self.addCleanup(writer_env.stop)
        self.assertEqual(self.git('config', '--get', 'core.hooksPath').strip(), '.githooks')
        self.git('checkout', '-q', 'main')
        self.git('branch', '-D', 'ticket/001-database')
        # The synthetic hub has both baseline and hub manifests. Its local
        # identity selects the committed hub manifest. Never refresh a remote.
        self.git('config', '--local', 'remote.origin.url', 'https://github.com/wellmanifest/new-project.git')
        self.git('config', 'new-project.ticketStorage', 'sqlite')
        self.git('config', 'new-project.ticketStoreRoot', str(self.runtime))
        self.git('config', 'new-project.ticketStoreSha256', PIN)

    connection = fixture.TicketInputTests.connection
    save = fixture.TicketInputTests.save

    def allocate(self, root=None, *args):
        root = root or self.root
        return subprocess.run(['bash', str(root / 'project/new-ticket.sh'), '--workstream', 'governance',
            '--title', 'Actual SQLite allocation', '--agent', 'fixture',
            '--writer-actor', self.writer['NEW_PROJECT_WRITER_ACTOR'],
            '--writer-session', self.writer['NEW_PROJECT_WRITER_SESSION'], *args],
            cwd=root, text=True, capture_output=True,
            env={**os.environ, 'GIT_ALLOW_PROTOCOL': 'file', 'GIT_TERMINAL_PROMPT': '0'})

    def test_ambiguous_hub_requires_canonical_origin(self):
        self.git('config', '--local', '--unset', 'remote.origin.url')
        for url in (None, 'https://github.com/example/new-project.git'):
            with self.subTest(origin=url):
                if url:
                    self.git('config', '--local', 'remote.origin.url', url)
                result = self.allocate(None, '--path', 'src/feature.txt')
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('GOV-MANIFEST-001', result.stderr)
                self.assertFalse(self.database.exists())
                self.assertFalse((self.root / '.git/new-project-ticket-high-water').exists())

    def update(self, filename, data, revision):
        return ticket_storage.invoke(self.runtime, PIN, 'update', '--repository', str(self.primary),
            '--ticket', 'ticket-001', '--file', filename, '--expected-revision', str(revision), content=data)

    def create_ready_ticket(self):
        # SQLite allocates content only. Supply the test controller's actual
        # checkout and fresh, local-only writer projection for the commit hook.
        from change_lease_safety_test import lease
        import change_lease_check

        result = self.allocate(None, '--path', 'src/**')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.update('intent.json', json.dumps(self.intent), 1)
        linked = self.primary / '.worktrees/ticket-001--database'
        self.git('worktree', 'add', '--relative-paths', '-qb', 'ticket/001-database', str(linked), self.base)
        self.root = linked
        self.assertEqual(self.git('branch', '--show-current').strip(), 'ticket/001-database')
        self.assertEqual(Path(self.git('rev-parse', '--show-toplevel').strip()), linked)
        self.assertEqual(self.git('config', '--get', 'core.hooksPath').strip(), '.githooks')
        self.assertFalse((linked / 'project.sqlite').exists())
        self.assertEqual(ticket_input.primary_database(linked), self.database)
        self.lease_path = self.primary / '.subactor/leases' / (linked.name + '.json')
        self.lease_path.parent.mkdir(parents=True, exist_ok=True)
        now = datetime.now(timezone.utc).replace(microsecond=0)

        def digest(data):
            return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

        record = lease()
        record.update(repositoryRef='wellmanifest/new-project', branchRef='refs/heads/ticket/001-database',
            worktreeId=linked.name, headSha=self.base, scopeHash=digest(self.intent['allowedPaths']),
            planHash=digest(self.intent), ownerActor=self.writer['NEW_PROJECT_WRITER_ACTOR'],
            ownerSession=self.writer['NEW_PROJECT_WRITER_SESSION'],
            leaseRevision=int(self.writer['NEW_PROJECT_LEASE_REVISION']),
            fencingToken=int(self.writer['NEW_PROJECT_FENCING_TOKEN']),
            issuedAt=now.isoformat(), heartbeatAt=now.isoformat(), expiresAt=(now + timedelta(minutes=10)).isoformat())
        self.assertEqual(change_lease_check.validate_lease(record), [])
        with self.lease_path.open('x') as stream:
            json.dump(record, stream)

    def test_missing_and_stale_writer_proofs_block_the_real_commit(self):
        self.create_ready_ticket()
        (self.root / 'src').mkdir(exist_ok=True)
        (self.root / 'src/feature.txt').write_text('Material implementation\n')
        self.git('add', 'src/feature.txt')
        for change, code in (
            ({'NEW_PROJECT_FENCING_TOKEN': '2'}, 'GOV-CHANGE-LEASE-002'),
            ({'NEW_PROJECT_LEASE_REVISION': '1'}, 'GOV-CHANGE-LEASE-002'),
            ({'NEW_PROJECT_WRITER_SESSION': 'other'}, 'GOV-CHANGE-LEASE-002'),
            ({'NEW_PROJECT_WRITER_ACTOR': ''}, 'GOV-CHANGE-LEASE-001'),
            (None, 'GOV-CHANGE-LEASE-001'),
        ):
            with self.subTest(change=change):
                if change is None:
                    self.lease_path.unlink()
                result = subprocess.run(['git', 'commit', '-qm', 'must reject'], cwd=self.root,
                    env={**os.environ, **(change or {})}, text=True, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(code, result.stderr)
                self.assertEqual(self.git('rev-parse', 'HEAD').strip(), self.base)

    def test_allocate_commit_and_full_gate_without_ticket_carriers(self):
        before = self.git('status', '--porcelain')
        index = (self.root / '.git/index').read_bytes()
        self.create_ready_ticket()
        self.assertEqual(self.git('status', '--porcelain'), before)
        self.assertEqual((self.primary / '.git/index').read_bytes(), index)
        self.assertFalse((self.primary / 'project/ticket-001').exists())
        self.assertFalse((self.root / 'project/ticket-001').exists())
        (self.root / 'src').mkdir(exist_ok=True)
        (self.root / 'src/feature.txt').write_text('Material implementation\n')
        self.git('add', 'src/feature.txt')
        # A current writer still cannot publish a subject unrelated to the ticket.
        rejected = subprocess.run(['git', 'commit', '-qm', 'Implement source with SQLite intent'],
                                  cwd=self.root, text=True, capture_output=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn('GOV-AGENT-HOST-001', rejected.stderr)
        self.assertEqual(self.git('rev-parse', 'HEAD').strip(), self.base)
        committed = subprocess.run(['git', 'commit', '-qm', 'Implement source with SQLite intent (ticket-001)'],
                                   cwd=self.root, text=True, capture_output=True)
        self.assertEqual(committed.returncode, 0, committed.stderr)
        self.head = self.git('rev-parse', 'HEAD').strip()
        code, report = self.run_gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(self.git('diff', '--name-only', self.base, self.head).strip(), 'src/feature.txt')
        self.assertEqual(self.git('status', '--porcelain'), '')
        code, report = self.run_gate('--actor', 'ci')
        self.assertEqual(code, 1, report)
        self.assertTrue(any(finding['code'] == 'GOV-INTENT-002' and 'untrusted' in finding['message']
                            for finding in report['findings']), report)
        scopes, errors = worktree_overlap_check.ticket_scopes(self.root)
        self.assertEqual(errors, ())
        self.assertEqual(scopes[0].allowed_paths, ('src/**',))
        intent, _, _, target = work_continuity.intent_state(self.root, 'ticket-001')
        self.assertEqual(intent['allowedPaths'], ['src/**'])
        self.assertEqual(target, 'main')

    def test_inactive_database_ticket_rejects_source_commit(self):
        self.create_ready_ticket()
        (self.root / 'src').mkdir(exist_ok=True)
        (self.root / 'src/feature.txt').write_text('Material implementation\n')
        self.git('add', 'src/feature.txt')
        for revision, state in enumerate(('BLOCKED', 'DONE'), start=2):
            self.update('README.md', f'# Ticket\n\n- **Status**: {state}\n', revision)
            result = subprocess.run(['git', 'commit', '-qm', 'must reject'], cwd=self.root, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('GOV-AGENT-HOST-003', result.stderr)
        # A staged legacy README cannot replace the selected database state,
        # including the former governance-only transition exception.
        legacy = self.root / 'project/ticket-001/README.md'
        legacy.parent.mkdir(parents=True)
        legacy.write_text('# Forged fallback\n\n- **Status**: IN_PROGRESS\n')
        self.git('reset', '-q', 'HEAD', 'src/feature.txt')
        self.git('add', 'project/ticket-001/README.md')
        self.update('README.md', '# Ticket\n\n- **Status**: BLOCKED\n', 4)
        for hook in ('.githooks/pre-commit', 'template/files/pre-commit.template.sh'):
            result = subprocess.run(['bash', str(self.root / hook)], cwd=self.root, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('GOV-AGENT-HOST-003', result.stderr)
        self.assertEqual(self.git('rev-parse', 'HEAD').strip(), self.base)

    def test_runtime_tampering_and_missing_pin_fail_before_reservation(self):
        copied = Path(self.temp.name) / 'tampered'
        shutil.copytree(self.runtime, copied)
        self.git('config', 'new-project.ticketStoreRoot', str(copied))

        def rejected():
            result = self.allocate(None, '--path', 'src/feature.txt')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('GOV-TICKET-ALLOCATION-003', result.stderr)
            self.assertFalse(self.database.exists())
            self.assertFalse((self.primary / '.git/new-project-ticket-high-water').exists())

        with (copied / 'storage-common.mjs').open('a') as stream:
            stream.write('\n// changed dependency\n')
        rejected()
        (copied / 'storage-common.mjs').unlink()
        rejected()
        # Isolate a missing pin from the damaged-module refusals above.
        self.git('config', 'new-project.ticketStoreRoot', str(self.runtime))
        self.git('config', '--unset', 'new-project.ticketStoreSha256')
        rejected()

    def test_linked_worktree_and_legacy_allocator_share_reserved_ids(self):
        self.create_ready_ticket()
        self.assertEqual(self.allocate().returncode, 3, 'active branch must reuse its ticket')
        self.update('README.md', '# Ticket\n\n- **Status**: BLOCKED\n', 2)
        linked = self.primary / '.worktrees/preparation'
        self.git('worktree', 'add', '--relative-paths', '-qb', 'preparation', str(linked), self.base)
        # New helper is staged in the fixture seed, so the linked tree gets the
        # same managed release, while Git configuration and DB stay clone-wide.
        result = self.allocate(linked)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([row['ticket'] for row in ticket_input.configured_records(linked)],
                         ['ticket-001', 'ticket-002'])
        self.assertFalse((linked / 'project.sqlite').exists())
        self.assertFalse((linked / 'project/ticket-002').exists())
        self.assertEqual(self.allocate(linked).returncode, 3, 'second ticket reserves the slot too')
        ticket_storage.invoke(self.runtime, PIN, 'update', '--repository', str(self.primary),
            '--ticket', 'ticket-002', '--file', 'README.md', '--expected-revision', '1',
            content='# Ticket\n\n- **Status**: BLOCKED\n')
        # Even if the compatibility cache is lost, a file-mode allocator sees
        # IDs reserved only in SQLite and cannot reuse one.
        (self.primary / '.git/new-project-ticket-high-water').unlink()
        result = self.allocate(linked, '--storage', 'files')
        self.assertEqual(result.returncode, 0, result.stderr)
        receipts = [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]
        self.assertEqual(len(receipts), 1, result.stdout)
        receipt = receipts[0]
        self.assertEqual(receipt['schema'], 'new-project.ticket-allocation-result/v1')
        self.assertEqual((receipt['ticket'], receipt['storage']), ('ticket-003', 'files'))
        checkout = self.primary / '.worktrees/ticket-003--actual-sqlite-allocation'
        self.assertEqual(receipt['worktreePath'], str(checkout))
        self.assertEqual(receipt['branch'], 'ticket/003-actual-sqlite-allocation')
        lease_path = self.primary / '.subactor/leases' / (checkout.name + '.json')
        self.assertEqual(receipt['leasePath'], str(lease_path))
        issued = json.loads(lease_path.read_bytes())
        self.assertEqual(issued['ticketId'], 'ticket-003')
        self.assertEqual(issued['branchRef'], 'refs/heads/' + receipt['branch'])
        self.assertEqual(issued['worktreeId'], checkout.name)
        self.assertEqual(receipt['writerEnvironment'], {
            'NEW_PROJECT_WRITER_ACTOR': self.writer['NEW_PROJECT_WRITER_ACTOR'],
            'NEW_PROJECT_WRITER_SESSION': self.writer['NEW_PROJECT_WRITER_SESSION'],
            'NEW_PROJECT_LEASE_REVISION': str(issued['leaseRevision']),
            'NEW_PROJECT_FENCING_TOKEN': str(issued['fencingToken']),
        })
        self.assertEqual(ticket_input.git(checkout, 'branch', '--show-current').decode().strip(), receipt['branch'])
        intent = Path('project/ticket-003/intent.json')
        self.assertEqual(json.loads((checkout / intent).read_bytes())['ticket'], 'ticket-003')
        self.assertFalse((linked / intent).exists())
        self.assertFalse((self.primary / intent).exists())
        self.assertEqual([row['ticket'] for row in ticket_input.configured_records(linked)],
                         ['ticket-001', 'ticket-002'])

    def test_scoped_sqlite_intent_retains_admitted_paths(self):
        result = self.allocate(None, '--path', 'src/new/**', '--path', 'src/new/**')
        self.assertEqual(result.returncode, 0, result.stderr)
        intent = json.loads(ticket_input.read_file(self.root, 'ticket-001', 'intent.json'))
        self.assertEqual(intent['allowedPaths'], ['project/ticket-001/**', 'src/new/**'])
        self.assertFalse((self.root / 'project/ticket-001').exists())

    def test_invalid_scope_does_not_reserve_sqlite_identity(self):
        rejected = self.allocate(None, '--path', '../outside/**')
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn('GOV-WORK-START-001', rejected.stderr)
        self.assertFalse(self.database.exists())
        self.assertFalse((self.root / '.git/new-project-ticket-high-water').exists())


class RuntimeBoundaryTests(unittest.TestCase):
    def test_independent_pin_is_required_before_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ticket_storage.RUNTIME_FILES:
                (root / name).write_text('throw new Error("must never execute");\n')
            pin = ticket_storage.runtime_digest(root)
            ticket_storage.verify_runtime(root, pin)
            for missing in (None, '', '0' * 64):
                with self.assertRaises(ValueError):
                    ticket_storage.invoke(root, missing, 'init')
            (root / 'storage-common.mjs').write_text('changed dependency')
            with self.assertRaises(ValueError):
                ticket_storage.invoke(root, pin, 'init')

    def test_unknown_local_mode_is_not_a_legacy_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            subprocess.run(['git', '-C', str(root), 'config', 'new-project.ticketStorage', 'unknown'], check=True)
            with self.assertRaises(ticket_input.TicketInputError):
                ticket_input.configured_records(root)


if __name__ == '__main__':
    unittest.main()
