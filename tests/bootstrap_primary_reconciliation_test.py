"""Reproduce the two allocations in disposable Git repositories without any remote traffic."""
import io
import json
import shutil
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'scripts')]
import bootstrap_primary_reconciliation as controller
import scaffold_bootstrap_test as fixtures

ID = 'ticket-001--adoption'
REPO = 'fixture/product'
MARKER = 'pyproject.toml'


def packaged_product():
    class PackagedProduct(fixtures.BootstrapTest):
        def command(self, cwd, *args, check=True):
            if cwd == getattr(self, 'target', None) and args == ('git', 'add', '.'):
                (cwd / MARKER).write_text('[project]\nname = "fixture"\nversion = "1.0.0"\n')
            return super().command(cwd, *args, check=check)
    return PackagedProduct()


class ReconciliationTest(unittest.TestCase):
    def setUp(self):
        fixture = self.fixture = packaged_product()
        with redirect_stdout(io.StringIO()):
            fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root = root = fixture.target
        self.peer = peer = root / '.worktrees' / ID
        self.receipt = root / controller.scope.BOOTSTRAP_RECEIPT
        receipt = json.loads(self.receipt.read_bytes())
        self.base = fixture.head
        self.git = lambda *args: fixture.command(root, 'git', *args).stdout.strip()
        branch_git = lambda *args: fixture.command(peer, 'git', *args).stdout.strip()
        self.git('remote', 'add', 'origin', 'https://github.com/' + REPO + '.git')
        args = ['bash', './project/new-ticket.sh', '--title', 'Adopt governance', '--agent', 'fixture',
                '--writer-actor', 'agent:fixture', '--writer-session', 'fixture-adoption',
                '--workstream', 'governance', '--worktree-slug', 'adoption',
                '--bootstrap-adoption-digest', fixture.checksum()]
        for name in receipt['files']:
            args.extend(['--path', name])
        fixture.command(root, *args)
        for name in receipt['files']:
            (peer / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / name, peer / name)
        intent_path = peer / 'project/ticket-001/intent.json'
        intent = json.loads(intent_path.read_bytes())
        intent['delivery'] = {'acceptedBaseSha': self.base, 'targetBranch': 'main',
                              'standardAdoption': {'sourceRepository': 'wellmanifest/new-project',
                                                   'fromRevision': None, 'toRevision': receipt['sourceRevision']}}
        intent['allowedPaths'].append(MARKER)
        intent_path.write_bytes(controller.encoded(intent))
        (peer / MARKER).write_bytes((root / MARKER).read_bytes() + b'\n[tool.wellmanifest]\n')
        branch_git('add', '--', *receipt['files'], MARKER, 'project/ticket-001')
        tree = branch_git('write-tree')
        self.head = branch_git('commit-tree', tree, '-p', self.base, '-m', 'Fixture adoption')
        branch_git('update-ref', 'HEAD', self.head, self.base)
        self.merged = self.git('commit-tree', tree, '-p', self.base, '-p', self.head, '-m', 'Fixture merge')
        self.git('update-ref', controller.REMOTE, self.merged)
        ref = 'receipt:github-pr:' + REPO + ':1'
        self.registry = controller.store.activity.record(root, {
            'receiptRef': ref, 'ticket': 'ticket-001', 'outcome': 'merged', 'headSha': self.head,
            'terminalSha': self.merged, 'targetBranch': 'main', 'occurredAt': '2026-10-28T01:00:00Z'})
        self.lease = root / '.subactor/leases' / (ID + '.json')
        raw = self.lease.read_bytes()
        lease = json.loads(raw)
        request = {'schema': controller.store.REQUEST_SCHEMA, 'requestId': 'fixture-release', 'ownerHandoff': True,
                       'worktreeId': ID, 'ownerActor': lease['ownerActor'], 'ownerSession': lease['ownerSession'],
                       'expectedRevision': lease['leaseRevision'], 'expectedFencingToken': lease['fencingToken'],
                       'expectedLeaseSha256': controller.sha(raw), 'terminalReceiptRef': ref}
        controller.store.release_owner(root, request, apply=True, actor=lease['ownerActor'], session=lease['ownerSession'])
        self.proposal = controller.plan(root, ID)
        self.authorization = fixture.base / 'authorization.json'
        self.proof = {'operation': controller.SCHEMA, 'exclusiveWriter': True, 'verificationRef': 'receipt:fixture-verification',
                          'mergeAuthority': 'manual-owner-override', 'requestDigest': self.proposal['requestDigest'],
                          'headSha': self.head, 'targetSha': self.merged}
        self.authorization.write_bytes(controller.encoded(self.proof))

    def apply(self, proposal=None):
        def fixture_verifier(request, authorization):
            self.assertEqual(authorization, json.loads(self.authorization.read_bytes()))
            return self.proof

        with self.authorization.open('rb') as stream:
            return controller.reconcile(self.root, proposal or self.proposal,
                                        authorization_fd=stream.fileno(), verifier=fixture_verifier)

    def test_retained_bootstrap_then_real_second_admission(self):
        result, before = self.fixture.observation()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before['route'], 'RECONCILE')
        paths = self.proposal['request']['retained']
        retained = {name: ((self.root / name).stat().st_ino, (self.root / name).read_bytes()) for name in paths}
        self.assertEqual(self.proposal, controller.plan(self.root, ID))
        self.assertFalse(self.proposal['request']['grantsAuthority'])
        applied = self.apply()
        self.assertEqual((applied['status'], applied['mergeAuthority']), ('reconciled', 'manual-owner-override'))
        self.assertEqual(self.apply()['status'], 'already_reconciled')
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.merged)
        self.assertEqual(self.git('rev-parse', 'refs/heads/ticket/001-adoption'), self.head)
        self.assertEqual(self.git('status', '--porcelain', '-uall'), '')
        self.assertEqual((self.root / MARKER).read_bytes(), (self.peer / MARKER).read_bytes())
        self.assertEqual(retained, {name: ((self.root / name).stat().st_ino, (self.root / name).read_bytes())
                                    for name in paths})
        result, after = self.fixture.observation()
        self.assertEqual(result.returncode, 0, result.stdout[-1000:])
        self.assertEqual(after['route'], 'NEW_TICKET_CANDIDATE')
        self.assertFalse(after['grantsAuthority'])
        self.fixture.command(self.root, sys.executable, '.governance/worktree_overlap_check.py',
                             '--workspace-root', str(self.fixture.base), '--identity-of', str(self.root),
                             '--focus-checkout', str(self.root), '--format', 'json')

    def snapshot(self):
        names = [self.root / '.git/index', self.receipt, self.registry, self.lease,
                 self.root / MARKER, self.root / 'foreign.txt', self.root / '.governance/manifest.json',
                 self.root / 'project/ticket-001/intent.json', self.root / 'project/ticket-001/README.md']
        return (self.git('show-ref'), self.git('worktree', 'list', '--porcelain'),
                [(p.name, p.lstat().st_mode, p.read_bytes()) if p.is_file() else None for p in names],
                sorted(self.root.glob('.git/new-project-bootstrap-*.json')))

    def test_refuse_authority_confusion_and_plan_drift_before_effects(self):
        before = self.snapshot()
        with self.assertRaises(ValueError):
            controller.reconcile(self.root, self.proposal)
        with self.assertRaises(PermissionError):
            self.apply(dict(self.proposal, requestDigest='0' * 64))
        changed = dict(self.proposal['request'], materialize=['foreign.txt'])
        with self.assertRaises(ValueError):
            self.apply(dict(self.proposal, request=changed, requestDigest=controller.sha(controller.encoded(changed))))
        for bad in ({'exclusiveWriter': False}, {'operation': 'different'}, {'targetSha': self.base},
                    {'headSha': self.base}, {'mergeAuthority': 'unobserved'},
                    {'mergeAuthority': 'autonomous-validator-proof'},
                    {'independentReviewRef': 'receipt:not-an-approval'}):
            with self.subTest(bad=bad), patch.dict(self.proof, bad), self.assertRaises(PermissionError):
                self.apply()
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / '.git/index.lock').exists())

    def test_decline_changed_bytes_hidden_index_leases_and_receipts(self):
        def refused():
            before = self.snapshot()
            with self.assertRaises((OSError, ValueError, controller.start.ObservationError)):
                controller.plan(self.root, ID)
            self.assertEqual(self.snapshot(), before)

        for path in [self.receipt, self.registry, self.lease]:
            raw = path.read_bytes()
            path.unlink()
            refused()
            path.write_bytes(raw)
        for path, replacement in [
                (self.lease, {'phase': 'editing'}), (self.lease, {'repositoryRef': 'wrong/product'}),
                (self.receipt, {'baseSha': self.head}), (self.receipt, {'commonGitDir': '/wrong'}),
                (self.receipt, {'grantsWriterAuthority': True}), (self.receipt, {'files': {}}),
                (self.registry, {'receipts': []})]:
            with self.subTest(path=path.name, replacement=replacement):
                raw = path.read_bytes()
                path.write_bytes(controller.encoded(dict(json.loads(raw), **replacement)))
                refused()
                path.write_bytes(raw)
        index = self.root / '.git/index'
        alternate = self.fixture.base / 'alternate-index'
        index.rename(alternate)
        index.symlink_to(alternate)
        refused()
        index.unlink()
        alternate.rename(index)
        sibling = self.lease.with_name('ticket-002--collision.json')
        sibling.write_bytes(self.lease.read_bytes())
        refused()
        sibling.unlink()
        for name in ['foreign.txt', '.governance/manifest.json', MARKER]:
            path = self.root / name
            raw = path.read_bytes()
            path.write_bytes(raw + b'\n')
            refused()
            path.write_bytes(raw)
        foreign = self.root / 'foreign.txt'
        foreign.chmod(0o755)
        refused()
        foreign.chmod(0o644)
        link = self.root / '.governance/manifest.json'
        saved = self.fixture.base / 'saved-manifest'
        link.rename(saved)
        link.symlink_to(saved)
        refused()
        link.unlink()
        saved.rename(link)
        unrelated = self.root / 'unrelated.txt'
        unrelated.write_text('other writer\n')
        refused()
        unrelated.unlink()
        self.git('update-index', '--assume-unchanged', 'foreign.txt')
        refused()
        self.git('update-index', '--no-assume-unchanged', 'foreign.txt')
        self.git('update-index', '--skip-worktree', 'foreign.txt')
        refused()
        self.git('update-index', '--no-skip-worktree', 'foreign.txt')
        self.git('add', '--', '.governance/manifest.json')
        refused()

    def test_verified_approval_interruption_and_replay(self):
        self.proof.update(mergeAuthority='autonomous-validator-proof', approvedHeadSha=self.head,
                          independentReviewRef='receipt:fixture-validator-exact-head')
        materialize = controller._materialize

        def interrupt_after_one(root, request, pending):
            materialize(root, request, pending[:1])
            raise InterruptedError

        with patch.object(controller, '_materialize', interrupt_after_one), self.assertRaises(InterruptedError):
            self.apply()
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)
        self.assertEqual(sum((self.root / p).is_file() for p in self.proposal['request']['materialize']), 2)
        with patch.object(controller, '_advance', side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.apply()
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)
        self.assertFalse((self.root / '.git/index.lock').exists())
        self.assertFalse((self.root / '.git/new-project-ticket-allocation.lock').exists())
        path = self.root / MARKER
        raw = path.read_bytes()
        path.write_bytes(raw + b'new writer\n')
        before = self.snapshot()
        with self.assertRaises(PermissionError):
            self.apply()
        self.assertEqual(self.snapshot(), before)
        path.write_bytes(raw)
        with patch.dict(self.proof, verificationRef='receipt:different'), self.assertRaises(PermissionError):
            self.apply()
        self.assertEqual(self.apply()['mergeAuthority'], 'autonomous-validator-proof')
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.merged)
        self.assertEqual(self.git('status', '--porcelain', '-uall'), '')
        self.assertEqual(self.apply()['status'], 'already_reconciled')

    def test_ref_target_drift_and_busy_index(self):
        lock = self.root / '.git/index.lock'
        lock.write_text('foreign lock')
        with self.assertRaises(PermissionError):
            self.apply()
        self.assertEqual(lock.read_text(), 'foreign lock')
        lock.unlink()
        self.git('update-ref', controller.REMOTE, self.git('commit-tree', self.merged + '^{tree}',
                                                           '-p', self.merged, '-m', 'Later delivery'), self.merged)
        before = self.snapshot()
        with self.assertRaises(PermissionError):
            self.apply()
        self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
