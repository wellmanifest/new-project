"""Real first-adoption scope correction under the allocating owner."""
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import scaffold_bootstrap_test as fixtures


class PackagingScopeTest(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.BootstrapTest()
        with redirect_stdout(io.StringIO()):
            self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.primary = self.fixture.target
        self.git = lambda *args: self.fixture.command(self.primary, 'git', *args).stdout.strip()
        # Only this test's disposable fixture is reset; no production paths.
        self.git('reset', '--hard', 'HEAD')
        self.git('clean', '-fdx')
        (self.primary / 'pyproject.toml').write_text('[project]\nname = "fixture"\nversion = "0.1.0"\n')
        (self.primary / 'Dockerfile').write_text('FROM python:3.13-slim\n')
        self.git('add', 'pyproject.toml', 'Dockerfile')
        self.git('commit', '--quiet', '-m', 'Existing Python package')
        self.head = self.git('rev-parse', 'HEAD')
        package_files = ('scripts/bootstrap_packaging_scope.py', 'governance/package-manifest.json',
                         'VERSION', 'governance/manifest.default.json', 'governance/manifest.hub.json',
                         'packages/wellman/pyproject.toml')
        for name in package_files:
            shutil.copy2(ROOT / name, self.fixture.source / name)
        self.fixture.command(self.fixture.source, 'git', 'add', *package_files)
        self.fixture.command(self.fixture.source, 'git', 'commit', '--quiet', '--allow-empty', '-m', 'Packaging controller fixture')
        self.revision = self.fixture.command(self.fixture.source, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.install(self.primary)
        receipt = json.loads((self.primary / '.subactor/receipts/bootstrap-adoption.json').read_text())
        args = ['bash', './project/new-ticket.sh', '--title', 'Packaging fixture', '--agent', 'fixture',
                '--writer-actor', 'agent:fixture', '--writer-session', 'scope-test',
                '--workstream', 'governance', '--worktree-slug', 'packaging-fixture',
                '--bootstrap-adoption-digest', self.fixture.checksum()]
        for name in receipt['files']:
            args += ['--path', name]
        self.fixture.command(self.primary, *args)
        self.root = self.primary / '.worktrees/ticket-001--packaging-fixture'
        self.install(self.root)
        self.intent = self.root / 'project/ticket-001/intent.json'
        value = json.loads(self.intent.read_text())
        value['delivery'] = {'acceptedBaseSha': self.head, 'targetBranch': 'main',
                             'standardAdoption': {'sourceRepository': 'wellmanifest/new-project',
                                 'fromRevision': None, 'toRevision': self.revision}}
        self.intent.write_text(json.dumps(value, indent=2) + '\n')
        self.lease = self.primary / '.subactor/leases/ticket-001--packaging-fixture.json'
        self.receipt = self.root / '.subactor/receipts/bootstrap-adoption.json'
        self.request_path = self.fixture.base / 'scope-request.json'
        self.request = {'schema': 'new-project.bootstrap-packaging-scope/v1', 'requestId': 'packaging-test',
                        'ticket': 'ticket-001', 'headSha': self.head, 'paths': ['pyproject.toml'],
                        'leaseRevision': 1, 'fencingToken': 1,
                        'leaseSha256': self.sha(self.lease), 'intentSha256': self.sha(self.intent),
                        'bootstrapReceiptSha256': self.sha(self.receipt)}
        self.save()
        self.before = {'lease': self.lease.read_bytes(), 'intent': self.intent.read_bytes(),
                       'package': (self.root / 'pyproject.toml').read_bytes()}

    def install(self, root):
        for name in ('VERSION', 'CHANGELOG.md', 'TODO.md', 'project/TICKETS.md'):
            p = root / name
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text('0.1.0\n' if name == 'VERSION' else '# Fixture\n')
        args = ['adopter', '--target-root', str(root), '--source-revision', self.revision,
                '--migrate-wellman-scaffold', '--upgrade']
        with patch.object(sys, 'argv', args), patch.object(self.fixture.adopter, 'verify_publication_evidence'), redirect_stdout(io.StringIO()):
            self.assertEqual(self.fixture.adopter.main(), 0)

    @staticmethod
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def save(self):
        self.request_path.write_text(json.dumps(self.request))

    def module(self):
        spec = importlib.util.spec_from_file_location('scope_controller', ROOT / 'scripts/bootstrap_packaging_scope.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def amend(self, **kwargs):
        return self.module().amend(self.root, self.request_path,
                                   kwargs.pop('actor', 'agent:fixture'), kwargs.pop('session', 'scope-test'), **kwargs)

    def assert_refused(self, **kwargs):
        lease, intent = self.lease.read_bytes(), self.intent.read_bytes()
        with self.assertRaises((PermissionError, ValueError, OSError)):
            self.amend(**kwargs)
        self.assertEqual(self.lease.read_bytes(), lease)
        self.assertEqual(self.intent.read_bytes(), intent)

    def test_live_owner_adds_only_packaging_scope_and_preserves_expiry_and_source(self):
        result = self.amend(apply=True)
        old = json.loads(self.before['lease']); new = json.loads(self.lease.read_text())
        intent = json.loads(self.intent.read_text())
        self.assertEqual(intent['allowedPaths'][-1], 'pyproject.toml')
        self.assertEqual(intent['allowedPaths'][:-1], json.loads(self.before['intent'])['allowedPaths'])
        self.assertEqual(new['scopeHash'], hashlib.sha256(json.dumps(intent['allowedPaths'], sort_keys=True, separators=(',', ':')).encode()).hexdigest())
        self.assertEqual((new['leaseRevision'], new['fencingToken']), (2, 2))
        self.assertEqual(new['expiresAt'], old['expiresAt'])
        self.assertEqual(new['ownerSession'], old['ownerSession'])
        self.assertEqual((self.root / 'pyproject.toml').read_bytes(), self.before['package'])
        self.assertFalse(result['grantsMergeAuthority'])
        self.assertEqual(self.amend(apply=True)['writerEnvironment'], result['writerEnvironment'])

    def test_manifest_declared_container_file_joins_scope_unchanged(self):
        self.request['paths'] = ['pyproject.toml', 'Dockerfile']; self.save()
        result = self.amend(apply=True)
        intent = json.loads(self.intent.read_text())
        self.assertEqual(intent['allowedPaths'][-2:], ['pyproject.toml', 'Dockerfile'])
        self.assertEqual((self.root / 'Dockerfile').read_text(), 'FROM python:3.13-slim\n')
        self.assertFalse(result['grantsMergeAuthority'])

    def test_container_scope_requires_declared_committed_unchanged_file(self):
        # Declared by the default manifest but absent from the base.
        self.request['paths'] = ['compose.yml']; self.save()
        self.assert_refused(apply=True)
        # Container-shaped but not declared by the installed manifest.
        self.request['paths'] = ['Dockerfile.dev']; self.save()
        with self.assertRaisesRegex(PermissionError, 'path_is_not_published_packaging_marker'):
            self.amend(apply=True)
        self.request['paths'] = ['Dockerfile']; self.save()
        (self.root / 'Dockerfile').write_text('FROM python:latest\n')
        with self.assertRaisesRegex(PermissionError, 'packaging_source_changed'):
            self.amend(apply=True)
        self.assertEqual(self.intent.read_bytes(), self.before['intent'])
        (self.root / 'Dockerfile').write_text('FROM python:3.13-slim\n')

    def test_rewritten_manifest_cannot_declare_product_source_as_container(self):
        path = self.root / '.governance/manifest.json'
        manifest = json.loads(path.read_text())
        manifest['docker']['dockerfiles'].append('Dockerfile.dev')
        path.write_text(json.dumps(manifest))
        self.request['paths'] = ['Dockerfile.dev']; self.save()
        with self.assertRaisesRegex(PermissionError, 'container_contract_unbound'):
            self.amend(apply=True)
        self.assertEqual(self.lease.read_bytes(), self.before['lease'])
        self.assertEqual(self.intent.read_bytes(), self.before['intent'])

    def test_container_file_shape_is_closed(self):
        shape = self.module().CONTAINER_FILE
        for name in ('Dockerfile', 'Dockerfile.e2e', 'api.Dockerfile', 'compose.yml', 'compose.yaml',
                     'compose.e2e.yml', 'docker-compose.yml', 'docker-compose.test.yaml'):
            self.assertTrue(shape.fullmatch(name), name)
        for name in ('pyproject.toml', 'auth.py', 'Dockerfile.e2e.sh', 'compose.json', 'mycompose.yml',
                     'Makefile', 'Containerfile', 'src/Dockerfile'):
            self.assertFalse(shape.fullmatch(name), name)

    def test_plan_is_read_only(self):
        self.assertEqual(self.amend(apply=False)['status'], 'planned')
        result = self.fixture.command(self.root, sys.executable,
            '.governance/bootstrap_packaging_scope.py', '--root', str(self.root),
            '--request', str(self.request_path), '--actor', 'agent:fixture', '--session', 'scope-test')
        self.assertEqual(json.loads(result.stdout)['status'], 'planned')
        self.assertEqual(self.lease.read_bytes(), self.before['lease'])
        self.assertEqual(self.intent.read_bytes(), self.before['intent'])
        self.assertFalse((self.primary / '.subactor/receipts/bootstrap-packaging-scope').exists())

    def test_wrong_actor_and_session_are_refused(self):
        self.assert_refused(actor='agent:other', apply=True)
        self.assert_refused(session='other-session', apply=True)

    def test_stale_lease_and_intent_cas_are_refused(self):
        for key in ('leaseSha256', 'intentSha256', 'bootstrapReceiptSha256'):
            old = self.request[key]; self.request[key] = '0' * 64; self.save()
            self.assert_refused(apply=True)
            self.request[key] = old

    def test_arbitrary_duplicate_and_wildcard_paths_are_refused(self):
        for paths in (['auth.py'], ['pyproject.toml', 'pyproject.toml'], ['*.toml'], ['../pyproject.toml'], []):
            self.request['paths'] = paths; self.save(); self.assert_refused(apply=True)

    def test_packaging_source_changes_are_refused(self):
        (self.root / 'pyproject.toml').write_text('[project]\nname="changed"\n')
        self.assert_refused(apply=True)

    def test_expired_and_frozen_owner_is_refused(self):
        old = json.loads(self.before['lease'])
        for field, value in (('expiresAt', '2000-01-01T00:00:00Z'), ('phase', 'publication_frozen')):
            current = dict(old); current[field] = value
            if field == 'phase': current['publicationFrozen'] = True
            self.lease.write_text(json.dumps(current)); self.request['leaseSha256'] = self.sha(self.lease); self.save()
            self.assert_refused(apply=True)

    def test_contract_drift_and_receipt_drift_are_refused(self):
        path = self.root / '.governance/agent-hosts.json'
        raw = path.read_bytes(); path.write_bytes(raw + b'\n')
        self.assert_refused(apply=True); path.write_bytes(raw)
        value = json.loads(self.receipt.read_text()); value['sourceRevision'] = '0' * 40
        self.receipt.write_text(json.dumps(value)); self.request['bootstrapReceiptSha256'] = self.sha(self.receipt); self.save()
        self.assert_refused(apply=True)

    def test_rewritten_target_pin_cannot_turn_product_source_into_packaging(self):
        contract_path = self.root / '.governance/agent-hosts.json'
        contract = json.loads(contract_path.read_text())
        contract['packaging']['python']['marker'] = 'foreign.txt'
        contract_path.write_text(json.dumps(contract))
        lock_path = self.root / '.governance/manifest.lock.json'
        lock = json.loads(lock_path.read_text())
        lock['managedFiles']['.governance/agent-hosts.json'] = self.sha(contract_path)
        lock_path.write_text(json.dumps(lock))
        receipt = json.loads(self.receipt.read_text())
        receipt['files']['.governance/agent-hosts.json'] = self.sha(contract_path)
        receipt['files']['.governance/manifest.lock.json'] = self.sha(lock_path)
        self.receipt.write_text(json.dumps(receipt))
        self.request.update(paths=['foreign.txt'], bootstrapReceiptSha256=self.sha(self.receipt)); self.save()
        self.assert_refused(apply=True)
        result = self.fixture.command(self.root, sys.executable,
            '.governance/bootstrap_packaging_scope.py', '--root', str(self.root),
            '--request', str(self.request_path), '--actor', 'agent:fixture', '--session', 'scope-test',
            '--apply', check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.lease.read_bytes(), self.before['lease'])
        self.assertEqual(self.intent.read_bytes(), self.before['intent'])

    def test_changed_head_is_refused(self):
        self.request['headSha'] = '0' * 40; self.save(); self.assert_refused(apply=True)
        self.request['headSha'] = self.head
        lease = json.loads(self.before['lease']); lease['headSha'] = '0' * 40
        self.lease.write_text(json.dumps(lease)); self.request['leaseSha256'] = self.sha(self.lease); self.save()
        self.assert_refused(apply=True)

    def test_clone_allocator_lock_serializes_scope_effect(self):
        lock = self.primary / '.git/new-project-ticket-allocation.lock'
        lock.mkdir()
        try:
            self.assert_refused(apply=True)
            self.assertTrue(lock.is_dir())
        finally:
            lock.rmdir()
        module = self.module(); original = module.transaction
        def observed(*args, **kwargs):
            self.assertTrue(lock.is_dir())
            with self.assertRaises(FileExistsError):
                lock.mkdir()
            return original(*args, **kwargs)
        with patch.object(module, 'transaction', side_effect=observed):
            module.amend(self.root, self.request_path, 'agent:fixture', 'scope-test', apply=True)
        self.assertFalse(lock.exists())

    def test_interrupted_fencing_resumes_once_and_rejects_later_lease_change(self):
        module = self.module()
        original = module.store.atomic_at
        def interrupt(fd, name, value, **kwargs):
            if name == 'intent.json':
                raise OSError('simulated interruption after fencing')
            return original(fd, name, value, **kwargs)
        with patch.object(module.store, 'atomic_at', side_effect=interrupt):
            with self.assertRaisesRegex(OSError, 'simulated interruption'):
                module.amend(self.root, self.request_path, 'agent:fixture', 'scope-test', apply=True)
        self.assertEqual(json.loads(self.lease.read_bytes())['fencingToken'], 2)
        self.assertEqual(self.intent.read_bytes(), self.before['intent'])
        self.assertEqual(self.amend(apply=True)['fencingToken'], 2)
        lease = json.loads(self.lease.read_bytes())
        lease['leaseRevision'] += 1; lease['fencingToken'] += 1
        self.lease.write_text(json.dumps(lease))
        self.assert_refused(apply=True)

    def test_foreign_primary_edit_is_contested(self):
        path = self.primary / 'pyproject.toml'
        path.write_text(path.read_text() + '# foreign change\n')
        with self.assertRaisesRegex(PermissionError, 'packaging_scope_contested'):
            self.amend(apply=True)
        self.assertEqual(self.lease.read_bytes(), self.before['lease'])
        self.assertEqual(self.intent.read_bytes(), self.before['intent'])

    def test_registered_peer_reservation_is_contested(self):
        peer = self.primary / '.worktrees/ticket-002--peer'
        self.git('worktree', 'add', '--relative-paths', '-b', 'ticket/002-peer', str(peer), 'HEAD')
        ticket = peer / 'project/ticket-002'; ticket.mkdir(parents=True)
        intent = json.loads(self.before['intent'])
        intent.update(ticket='ticket-002', allowedPaths=['pyproject.toml'])
        (ticket / 'intent.json').write_text(json.dumps(intent))
        (ticket / 'README.md').write_text('# Peer\n\n- **Status**: IN_PROGRESS\n')
        self.assert_refused(apply=True)
        self.assertEqual(json.loads((ticket / 'intent.json').read_text()), intent)

    def test_symlink_and_hardlink_marker_are_refused(self):
        path = self.root / 'pyproject.toml'
        external = self.fixture.base / 'external-package.toml'
        external.write_bytes(path.read_bytes())
        path.unlink(); path.symlink_to(external)
        self.assert_refused(apply=True)
        path.unlink(); path.hardlink_to(external)
        self.assert_refused(apply=True)
        self.assertEqual(external.read_bytes(), self.before['package'])

    def test_source_drift_after_prepare_is_refused_without_scope_write(self):
        module = self.module()
        original = module.store.atomic_at
        def drift(fd, name, value, **kwargs):
            result = original(fd, name, value, **kwargs)
            if name.endswith('.prepared'):
                path = self.root / 'pyproject.toml'
                path.write_text(path.read_text() + '# raced edit\n')
            return result
        with patch.object(module.store, 'atomic_at', side_effect=drift):
            with self.assertRaisesRegex(PermissionError, 'packaging_source_changed'):
                module.amend(self.root, self.request_path, 'agent:fixture', 'scope-test', apply=True)
        self.assertEqual(self.lease.read_bytes(), self.before['lease'])
        self.assertEqual(self.intent.read_bytes(), self.before['intent'])


class FirstAdoptionScopeTest(unittest.TestCase):
    fixture_class = fixtures.FreshBootstrapTest

    def setUp(self):
        self.fixture = self.fixture_class()
        with redirect_stdout(io.StringIO()):
            self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.primary = self.fixture.target
        self.fixture.command(
            self.primary, 'bash', './project/new-ticket.sh', '--title', 'Adoption fixture',
            '--agent', 'fixture', '--writer-actor', 'agent:fixture', '--writer-session', 'adoption-test',
            '--workstream', 'governance', '--worktree-slug', 'adoption-fixture', '--path', '.governance/**',
            '--bootstrap-adoption-digest', self.fixture.checksum(),
        )
        self.root = self.primary / '.worktrees/ticket-001--adoption-fixture'
        self.lease = self.primary / '.subactor/leases/ticket-001--adoption-fixture.json'
        self.intent = self.root / 'project/ticket-001/intent.json'
        self.receipt = self.primary / '.subactor/receipts/bootstrap-adoption.json'
        receipt = json.loads(self.receipt.read_text())
        intent = json.loads(self.intent.read_text())
        intent['delivery'] = {'acceptedBaseSha': self.fixture.head, 'targetBranch': 'main',
                              'standardAdoption': {'sourceRepository': 'wellmanifest/new-project',
                                                   'fromRevision': None, 'toRevision': receipt['sourceRevision']}}
        self.intent.write_text(json.dumps(intent, indent=2) + '\n')
        self.request_path = self.fixture.base / 'adoption-scope-request.json'
        self.request = {'schema': 'new-project.bootstrap-adoption-scope/v1', 'requestId': 'adoption-scope-test',
                        'ticket': 'ticket-001', 'headSha': self.fixture.head,
                        'paths': ['.gitattributes', '.gitignore', 'CHANGELOG.md', 'VERSION', 'project.bat', 'project.sh'],
                        'leaseRevision': 1, 'fencingToken': 1,
                        'leaseSha256': hashlib.sha256(self.lease.read_bytes()).hexdigest(),
                        'intentSha256': hashlib.sha256(self.intent.read_bytes()).hexdigest(),
                        'bootstrapReceiptSha256': hashlib.sha256(self.receipt.read_bytes()).hexdigest(),
                        'bootstrapDirtyDigest': self.fixture.checksum()}
        self.before_lease = self.lease.read_bytes()
        self.before_intent = self.intent.read_bytes()

    def reconcile(self, *, apply=False, actor='agent:fixture'):
        self.request_path.write_text(json.dumps(self.request))
        args = [sys.executable, str(ROOT / 'scripts/bootstrap_packaging_scope.py'), '--root', str(self.root),
                '--request', str(self.request_path), '--actor', actor, '--session', 'adoption-test', '--first-adoption']
        if apply:
            args.append('--apply')
        return self.fixture.command(self.root, *args, check=False)

    def assert_refused(self, reason, **kwargs):
        result = self.reconcile(apply=True, **kwargs)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(reason, result.stderr)
        self.assertEqual(self.lease.read_bytes(), self.before_lease)
        self.assertEqual(self.intent.read_bytes(), self.before_intent)

    def test_exact_first_adoption_plans_applies_and_replays(self):
        before = json.loads(self.before_lease)
        plan = self.reconcile()
        self.assertEqual(plan.returncode, 0, plan.stderr)
        self.assertEqual(json.loads(plan.stdout)['status'], 'planned')
        self.assertEqual(self.lease.read_bytes(), self.before_lease)
        self.assertEqual(self.intent.read_bytes(), self.before_intent)
        result = self.reconcile(apply=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        applied = json.loads(result.stdout)
        new = json.loads(self.lease.read_bytes())
        paths = json.loads(self.intent.read_bytes())['allowedPaths']
        self.assertEqual(paths, json.loads(self.before_intent)['allowedPaths'] + self.request['paths'])
        self.assertEqual((applied['leaseRevision'], applied['fencingToken']), (2, 2))
        self.assertFalse(applied['grantsEditAuthority'])
        self.assertFalse(applied['grantsMergeAuthority'])
        self.assertEqual(new['expiresAt'], before['expiresAt'])
        self.assertEqual(new['headSha'], before['headSha'])
        self.assertEqual(json.loads(self.reconcile(apply=True).stdout), applied)
        self.assertFalse((self.root / 'VERSION').exists())
        self.assertEqual(self.fixture.checksum(), self.request['bootstrapDirtyDigest'])

    def test_out_of_scope_or_stale_evidence_is_refused(self):
        original = dict(self.request)
        for key, value, diagnostic in (
            ('paths', ['foreign.txt'], 'path_is_not_a_bootstrap_control'),
            ('bootstrapDirtyDigest', '0' * 64, 'bootstrap_primary_dirty_digest_changed'),
            ('bootstrapReceiptSha256', '0' * 64, 'bootstrap_receipt_changed'),
            ('leaseSha256', '0' * 64, 'scope_cas_changed'),
            ('intentSha256', '0' * 64, 'scope_cas_changed'),
            ('leaseRevision', 2, 'stale_fencing'),
        ):
            with self.subTest(key=key):
                self.request = {**original, key: value}
                self.assert_refused(diagnostic)
        self.request = original
        self.assert_refused('current_owner_required', actor='agent:other')
        self.fixture.command(self.root, 'git', 'update-index', '--assume-unchanged', 'foreign.txt')
        self.assert_refused('bootstrap_hidden_index_paths')
        self.fixture.command(self.root, 'git', 'update-index', '--no-assume-unchanged', 'foreign.txt')
        (self.root / 'foreign.txt').write_text('uncommitted change\n')
        self.assert_refused('bootstrap_ticket_already_has_material_changes')
        (self.root / 'foreign.txt').write_text('original\n')
        (self.primary / 'VERSION').write_text('9.9.9\n')
        self.request['bootstrapDirtyDigest'] = self.fixture.checksum()
        self.assert_refused('Bootstrap payload changed')



class LegacyFirstAdoptionScopeTest(FirstAdoptionScopeTest):
    fixture_class = fixtures.BootstrapTest

    def test_legacy_receipt_requires_verified_provenance(self):
        original = self.receipt.read_bytes()
        receipt = json.loads(original)
        self.assertEqual(receipt['bootstrapKind'], 'legacy-scaffold')
        for change, diagnostic in (
            ({'bootstrapKind': 'fresh'}, 'Fresh bootstrap cannot replace committed governance'),
            ({'bootstrapKind': 'unknown'}, 'first_adoption_bootstrap_receipt_required'),
            ({'sourceRevision': '0' * 40}, 'Bootstrap requires a published adoption lock'),
            ({'baseSha': '0' * 40}, 'Bootstrap receipt bindings are invalid'),
        ):
            with self.subTest(change=change):
                self.receipt.write_text(json.dumps({**receipt, **change}) + '\n')
                self.request['bootstrapReceiptSha256'] = hashlib.sha256(self.receipt.read_bytes()).hexdigest()
                self.assert_refused(diagnostic)
        self.receipt.write_bytes(original)

    def test_legacy_first_adoption_requires_live_owner(self):
        lease = json.loads(self.before_lease)
        lease.update(issuedAt='2000-01-01T00:00:00Z', heartbeatAt='2000-01-01T00:00:00Z',
                     expiresAt='2000-01-01T01:00:00Z')
        self.lease.write_text(json.dumps(lease) + '\n')
        self.before_lease = self.lease.read_bytes()
        self.request['leaseSha256'] = hashlib.sha256(self.before_lease).hexdigest()
        self.assert_refused('live_owner_required')


class NativeGovernancePredicateTest(unittest.TestCase):
    """#715: a fresh base may track goal's non-native .governance artifacts."""

    def setUp(self):
        import subprocess
        import tempfile
        self.repo = Path(tempfile.mkdtemp(prefix='native-governance-'))
        self.addCleanup(shutil.rmtree, self.repo, True)
        self.run_git = lambda *args: subprocess.run(
            ['git', '-C', str(self.repo), *args], check=True, capture_output=True, text=True).stdout.strip()
        self.run_git('init', '--quiet', '-b', 'main')
        self.run_git('config', 'user.email', 'fixture@example.invalid')
        self.run_git('config', 'user.name', 'fixture')
        spec = importlib.util.spec_from_file_location('scope_predicate', ROOT / 'scripts/bootstrap_packaging_scope.py')
        self.scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.scope)

    def commit(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        self.run_git('add', name)
        self.run_git('commit', '--quiet', '-m', name)
        return self.run_git('rev-parse', 'HEAD')

    def test_goal_delivery_events_alone_is_not_native_governance(self):
        head = self.commit('.governance/delivery-events.jsonl', '{"event":"published"}\n')
        self.assertFalse(self.scope.native_governance_at(self.repo, head))

    def test_each_native_carrier_is_committed_governance(self):
        base = self.commit('README.md', 'fixture\n')
        self.assertFalse(self.scope.native_governance_at(self.repo, base))
        for name in self.scope.NATIVE_GOVERNANCE_CARRIERS:
            with self.subTest(name=name):
                self.run_git('reset', '--quiet', '--hard', base)
                head = self.commit('.governance/' + name, '{}\n')
                self.assertTrue(self.scope.native_governance_at(self.repo, head))

    def test_carriers_match_the_pinned_adopter_fresh_precondition(self):
        adopter = (ROOT / 'scripts/create_adoption_lock.py').read_text()
        carriers = '(' + ', '.join(repr(name).replace("'", '"') for name in self.scope.NATIVE_GOVERNANCE_CARRIERS) + ')'
        self.assertIn('for name in ' + carriers + ':', adopter)

    def test_split_controller_uses_the_shared_predicate(self):
        split = (ROOT / 'scripts/bootstrap_adoption_split.py').read_text()
        self.assertIn('scope.native_governance_at(root, base)', split)
        self.assertNotIn("'ls-tree', base, '--', '.governance'", split)


class ChecksumRefreshScopeTest(unittest.TestCase):
    """PLF-44839: bounded SHA256SUMS scoping and refresh for first adoptions."""

    def setUp(self):
        self.fixture = fixtures.BootstrapTest()
        with redirect_stdout(io.StringIO()):
            self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.primary = self.fixture.target
        self.git = lambda *args: self.fixture.command(self.primary, 'git', *args).stdout.strip()
        self.git('reset', '--hard', 'HEAD')
        self.git('clean', '-fdx')
        (self.primary / 'Dockerfile').write_text('FROM python:3.13-slim\n')
        (self.primary / 'compose.yaml').write_text('services:\n  app:\n    image: python:3.13-slim\n')
        (self.primary / '.gitignore').write_text('__pycache__/\n')
        (self.primary / 'README.md').write_text('# Unrelated\n')
        self.order = ['Dockerfile', 'compose.yaml', '.gitignore', 'README.md']
        self.base_sums = self._format_sums(self.primary, self.order)
        (self.primary / 'SHA256SUMS').write_bytes(self.base_sums)
        self.git('add', *self.order, 'SHA256SUMS')
        self.git('commit', '--quiet', '-m', 'Initial files with SHA256SUMS')
        self.head = self.git('rev-parse', 'HEAD')
        package_files = (
            'scripts/bootstrap_packaging_scope.py',
            'scripts/governance_check.py',
            'governance/package-manifest.json',
            'VERSION',
            'governance/manifest.default.json',
            'governance/manifest.hub.json',
            'packages/wellman/pyproject.toml',
        )
        for name in package_files:
            shutil.copy2(ROOT / name, self.fixture.source / name)
        self.fixture.command(self.fixture.source, 'git', 'add', *package_files)
        self.fixture.command(self.fixture.source, 'git', 'commit', '--quiet', '--allow-empty', '-m', 'Checksum controller fixture')
        self.revision = self.fixture.command(self.fixture.source, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.install(self.primary)
        receipt = json.loads((self.primary / '.subactor/receipts/bootstrap-adoption.json').read_text())
        args = [
            'bash', './project/new-ticket.sh', '--title', 'Checksum fixture', '--agent', 'fixture',
            '--writer-actor', 'agent:fixture', '--writer-session', 'checksum-test',
            '--workstream', 'governance', '--worktree-slug', 'checksum-fixture',
            '--bootstrap-adoption-digest', self.fixture.checksum(),
        ]
        for name in receipt['files']:
            args += ['--path', name]
        self.fixture.command(self.primary, *args)
        self.root = self.primary / '.worktrees/ticket-001--checksum-fixture'
        self.install(self.root)
        self.intent = self.root / 'project/ticket-001/intent.json'
        value = json.loads(self.intent.read_text())
        value['delivery'] = {
            'acceptedBaseSha': self.head,
            'targetBranch': 'main',
            'standardAdoption': {
                'sourceRepository': 'wellmanifest/new-project',
                'fromRevision': None,
                'toRevision': self.revision,
            },
        }
        self.intent.write_text(json.dumps(value, indent=2) + '\n')
        self.lease = self.primary / '.subactor/leases/ticket-001--checksum-fixture.json'
        self.receipt = self.root / '.subactor/receipts/bootstrap-adoption.json'
        self.scope_request_path = self.fixture.base / 'checksum-scope-request.json'
        self.refresh_request_path = self.fixture.base / 'checksum-refresh-request.json'

    @staticmethod
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @staticmethod
    def _format_sums(root, names):
        return ''.join(
            f'{hashlib.sha256((root / name).read_bytes()).hexdigest()}  {name}\n'
            for name in names
        ).encode('utf-8')

    def install(self, root):
        for name in ('VERSION', 'CHANGELOG.md', 'TODO.md', 'project/TICKETS.md'):
            p = root / name
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text('0.1.0\n' if name == 'VERSION' else '# Fixture\n')
        args = ['adopter', '--target-root', str(root), '--source-revision', self.revision,
                '--migrate-wellman-scaffold', '--upgrade']
        with patch.object(sys, 'argv', args), patch.object(self.fixture.adopter, 'verify_publication_evidence'), redirect_stdout(io.StringIO()):
            self.assertEqual(self.fixture.adopter.main(), 0)

    def module(self):
        spec = importlib.util.spec_from_file_location('checksum_scope_controller', ROOT / 'scripts/bootstrap_packaging_scope.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def governance_module(self):
        spec = importlib.util.spec_from_file_location('checksum_gov_check', ROOT / 'scripts/governance_check.py')
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    def _add_scope(self, paths):
        req = {
            'schema': 'new-project.bootstrap-packaging-scope/v1',
            'requestId': 'checksum-scope-' + str(json.loads(self.lease.read_text())['leaseRevision']),
            'ticket': 'ticket-001',
            'headSha': self.head,
            'paths': paths,
            'leaseRevision': json.loads(self.lease.read_text())['leaseRevision'],
            'fencingToken': json.loads(self.lease.read_text())['fencingToken'],
            'leaseSha256': self.sha(self.lease),
            'intentSha256': self.sha(self.intent),
            'bootstrapReceiptSha256': self.sha(self.receipt),
        }
        self.scope_request_path.write_text(json.dumps(req))
        return self.module().amend(self.root, self.scope_request_path, 'agent:fixture', 'checksum-test', apply=True)

    def _refresh_request(self, **overrides):
        lease = json.loads(self.lease.read_text())
        req = {
            'schema': 'new-project.bootstrap-checksum-refresh/v1',
            'requestId': 'checksum-refresh-1',
            'ticket': 'ticket-001',
            'headSha': self.head,
            'leaseRevision': lease['leaseRevision'],
            'fencingToken': lease['fencingToken'],
            'leaseSha256': self.sha(self.lease),
            'intentSha256': self.sha(self.intent),
            'bootstrapReceiptSha256': self.sha(self.receipt),
            'originalChecksumsSha256': hashlib.sha256(self.base_sums).hexdigest(),
        }
        req.update(overrides)
        self.refresh_request_path.write_text(json.dumps(req))
        return req

    def _modify_in_scope(self):
        (self.root / 'Dockerfile').write_text('FROM python:3.13-slim@sha256:' + 'a' * 64 + '\n')
        (self.root / 'compose.yaml').write_text('services:\n  app:\n    image: python:3.13-slim@sha256:' + 'b' * 64 + '\n')
        (self.root / '.gitignore').write_text('__pycache__/\n/.worktrees/\n')

    def test_adds_sha256sums_and_refreshes_only_in_scope_entries_idempotently(self):
        self._add_scope(['Dockerfile', 'compose.yaml', 'SHA256SUMS'])
        intent = json.loads(self.intent.read_text())
        self.assertIn('SHA256SUMS', intent['allowedPaths'])
        self._modify_in_scope()
        self._refresh_request()
        planned = self.module().amend_checksum_refresh(
            self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=False
        )
        self.assertEqual(planned['status'], 'planned')
        self.assertFalse(planned['grantsAuthority'])
        self.assertEqual((self.root / 'SHA256SUMS').read_bytes(), self.base_sums)

        cli_plan = self.fixture.command(
            self.root, sys.executable, '.governance/bootstrap_packaging_scope.py',
            '--root', str(self.root), '--request', str(self.refresh_request_path),
            '--actor', 'agent:fixture', '--session', 'checksum-test', '--refresh-checksums',
        )
        self.assertEqual(json.loads(cli_plan.stdout)['status'], 'planned')

        refreshed = self.module().amend_checksum_refresh(
            self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True
        )
        self.assertEqual(refreshed['status'], 'refreshed')
        self.assertFalse(refreshed['grantsEditAuthority'])
        self.assertFalse(refreshed['grantsMergeAuthority'])
        self.assertTrue(Path(refreshed['receipt']).is_file())
        expected = self._format_sums(self.root, self.order)
        self.assertEqual((self.root / 'SHA256SUMS').read_bytes(), expected)

        old_lines = self.base_sums.decode('utf-8').splitlines()
        new_lines = expected.decode('utf-8').splitlines()
        self.assertEqual([ln.split('  ', 1)[1] for ln in new_lines], self.order)
        self.assertEqual(new_lines[3], old_lines[3])  # README.md untouched
        self.assertNotEqual(new_lines[0], old_lines[0])
        self.assertNotEqual(new_lines[1], old_lines[1])
        self.assertNotEqual(new_lines[2], old_lines[2])

        replay = self.module().amend_checksum_refresh(
            self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True
        )
        self.assertEqual(replay['writerEnvironment'], refreshed['writerEnvironment'])

    def test_rejects_sha256sums_without_adoption_overlap(self):
        (self.primary / 'SHA256SUMS').write_bytes(self._format_sums(self.primary, ['README.md']))
        self.git('add', 'SHA256SUMS')
        self.git('-c', 'core.hooksPath=/dev/null', 'commit', '--quiet', '-m', 'Unrelated SHA256SUMS')
        new_head = self.git('rev-parse', 'HEAD')
        self.head = new_head
        # Re-bind intent/lease/receipt head to test the overlap rule directly.
        intent = json.loads(self.intent.read_text())
        intent['delivery']['acceptedBaseSha'] = new_head
        self.intent.write_text(json.dumps(intent, indent=2) + '\n')
        lease = json.loads(self.lease.read_text())
        lease['headSha'] = new_head
        self.lease.write_text(json.dumps(lease, indent=2) + '\n')
        receipt = json.loads(self.receipt.read_text())
        receipt['baseSha'] = new_head
        self.receipt.write_text(json.dumps(receipt, indent=2) + '\n')
        self.fixture.command(self.root, 'git', 'reset', '--soft', new_head)
        self.fixture.command(self.root, 'git', 'checkout', new_head, '--', 'SHA256SUMS')
        receipt = json.loads(self.receipt.read_text())
        receipt['baseSha'] = new_head
        self.receipt.write_text(json.dumps(receipt, indent=2) + '\n')
        with self.assertRaisesRegex(PermissionError, 'checksum_inventory_not_affected_by_adoption'):
            self._add_scope(['SHA256SUMS'])

    def test_rejects_malformed_extra_missing_reordered_and_forged_checksums(self):
        self._add_scope(['Dockerfile', 'compose.yaml', 'SHA256SUMS'])
        self._modify_in_scope()
        self._refresh_request()
        valid_lines = self._format_sums(self.root, self.order).decode('utf-8').splitlines()
        bad_contents = [
            b'not-a-checksum-line\n',
            ('\n'.join(valid_lines + ['0' * 64 + '  extra.txt']) + '\n').encode('utf-8'),
            ('\n'.join(valid_lines[:-1]) + '\n').encode('utf-8'),
            ('\n'.join([valid_lines[1], valid_lines[0], valid_lines[2], valid_lines[3]]) + '\n').encode('utf-8'),
            ('\n'.join(['0' * 64 + '  Dockerfile'] + valid_lines[1:]) + '\n').encode('utf-8'),
        ]
        for payload in bad_contents:
            with self.subTest(payload=payload[:40]):
                (self.root / 'SHA256SUMS').write_bytes(payload)
                with self.assertRaisesRegex(PermissionError, 'checksum_inventory_unexpected_delta'):
                    self.module().amend_checksum_refresh(
                        self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True
                    )
        (self.root / 'SHA256SUMS').write_bytes(self.base_sums)

    def test_rejects_unrelated_file_change_and_symlink_targets(self):
        self._add_scope(['Dockerfile', 'compose.yaml', 'SHA256SUMS'])
        self._modify_in_scope()
        self._refresh_request()
        readme = self.root / 'README.md'
        original_readme = readme.read_bytes()
        readme.write_text('# Changed unrelated\n')
        with self.assertRaisesRegex(PermissionError, 'unrelated_checksum_target_changed'):
            self.module().amend_checksum_refresh(
                self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True
            )
        readme.write_bytes(original_readme)

        sums = self.root / 'SHA256SUMS'
        sums.unlink()
        sums.symlink_to(self.fixture.base / 'fake-sums')
        with self.assertRaises(OSError):
            self.module().amend_checksum_refresh(
                self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True
            )
        sums.unlink()
        sums.write_bytes(self.base_sums)

        dockerfile = self.root / 'Dockerfile'
        saved_docker = dockerfile.read_bytes()
        dockerfile.unlink()
        external = self.fixture.base / 'external-dockerfile'
        external.write_bytes(saved_docker)
        dockerfile.symlink_to(external)
        with self.assertRaisesRegex(PermissionError, 'checksum_target_symlink_forbidden'):
            self.module().amend_checksum_refresh(
                self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True
            )
        dockerfile.unlink()
        dockerfile.write_bytes(saved_docker)

    def test_rejects_stale_cas_expired_foreign_and_concurrent_changes(self):
        self._add_scope(['Dockerfile', 'compose.yaml', 'SHA256SUMS'])
        self._modify_in_scope()
        for overrides in (
            {'originalChecksumsSha256': '0' * 64},
            {'headSha': '0' * 40},
            {'leaseSha256': '0' * 64},
            {'leaseRevision': 99},
            {'fencingToken': 99},
        ):
            with self.subTest(overrides=overrides):
                self._refresh_request(**overrides)
                with self.assertRaises((PermissionError, ValueError)):
                    self.module().amend_checksum_refresh(
                        self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True
                    )
        self._refresh_request()
        with self.assertRaisesRegex(PermissionError, 'current_owner_required'):
            self.module().amend_checksum_refresh(
                self.root, self.refresh_request_path, 'agent:other', 'checksum-test', apply=True
            )
        lease = json.loads(self.lease.read_text())
        lease.update(issuedAt='2000-01-01T00:00:00Z', heartbeatAt='2000-01-01T00:00:00Z',
                     expiresAt='2000-01-01T01:00:00Z')
        self.lease.write_text(json.dumps(lease) + '\n')
        self._refresh_request()
        with self.assertRaisesRegex(PermissionError, 'live_owner_required'):
            self.module().amend_checksum_refresh(
                self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True
            )

    def test_governance_check_binds_sha256sums_only_when_exact(self):
        self._add_scope(['Dockerfile', 'compose.yaml', 'SHA256SUMS'])
        self._modify_in_scope()
        self._refresh_request()
        self.module().amend_checksum_refresh(
            self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True
        )
        gov = self.governance_module()
        manifest = json.loads((self.root / '.governance/manifest.json').read_text())
        intent = json.loads(self.intent.read_text())
        self.assertIn('SHA256SUMS', gov.atomic_adoption_binding_paths(self.root, manifest, intent))

        valid_lines = (self.root / 'SHA256SUMS').read_text().splitlines()
        bad_payloads = [
            b'malformed\n',
            ('\n'.join(valid_lines + ['0' * 64 + '  extra.txt']) + '\n').encode('utf-8'),
            ('\n'.join(valid_lines[:-1]) + '\n').encode('utf-8'),
            ('\n'.join([valid_lines[1], valid_lines[0], valid_lines[2], valid_lines[3]]) + '\n').encode('utf-8'),
            ('\n'.join(['0' * 64 + '  Dockerfile'] + valid_lines[1:]) + '\n').encode('utf-8'),
        ]
        for payload in bad_payloads:
            with self.subTest(payload=payload[:40]):
                (self.root / 'SHA256SUMS').write_bytes(payload)
                self.assertNotIn('SHA256SUMS', gov.atomic_adoption_binding_paths(self.root, manifest, intent))

        (self.root / 'SHA256SUMS').write_text('\n'.join(valid_lines) + '\n')
        (self.root / 'README.md').write_text('# Tampered\n')
        self.assertNotIn('SHA256SUMS', gov.atomic_adoption_binding_paths(self.root, manifest, intent))
        (self.root / 'README.md').write_text('# Unrelated\n')

        sums = self.root / 'SHA256SUMS'
        saved = sums.read_bytes()
        external = self.fixture.base / 'ext-sums'
        external.write_bytes(saved)
        sums.unlink()
        sums.symlink_to(external)
        self.assertNotIn('SHA256SUMS', gov.atomic_adoption_binding_paths(self.root, manifest, intent))
        sums.unlink()
        sums.write_bytes(saved)


    def _advance_target(self):
        self._add_scope(['Dockerfile', 'compose.yaml'])
        old = self.head
        upstream = self.fixture.base / 'upstream'
        self.fixture.command(self.fixture.base, 'git', 'clone', '--quiet', '--no-hardlinks',
                             str(self.primary), str(upstream))
        def upstream_git(*args):
            self.fixture.command(upstream, 'git', *args)
        upstream_git('config', 'user.name', 'Fixture')
        upstream_git('config', 'user.email', 'fixture@example.invalid')
        tracked = upstream / 'compose.yaml'
        tracked.write_text('services:\n  app:\n    image: python:3.14-slim\n')
        rows = self.base_sums.decode().splitlines()
        self.base_sums = ''.join((self.sha(tracked) + '  compose.yaml' if row.endswith('  compose.yaml')
                                  else row) + '\n' for row in rows).encode()
        (upstream / 'SHA256SUMS').write_bytes(self.base_sums)
        upstream_git('commit', '--quiet', '-m', 'Advance target', '--', 'compose.yaml', 'SHA256SUMS')
        self.git('fetch', '--quiet', str(upstream), 'main:refs/remotes/origin/main')
        self.git('merge', '--ff-only', 'refs/remotes/origin/main')
        self.head = self.git('rev-parse', 'HEAD')
        self.fixture.command(self.root, 'git', 'merge', '--ff-only', self.head)
        intent = json.loads(self.intent.read_bytes())
        intent['delivery']['acceptedBaseSha'] = self.head
        self.intent.write_text(json.dumps(intent, indent=2) + '\n')
        self.primary_receipt = self.primary / '.subactor/receipts/bootstrap-adoption.json'
        self.assertEqual(self.receipt.read_bytes(), self.primary_receipt.read_bytes())
        # The target may already have local changes to the newly advanced component.
        (self.root / 'compose.yaml').write_text('services:\n  app:\n    image: local-only\n')
        manifest = self.root / '.governance/manifest.json'
        manifest.write_bytes(manifest.read_bytes() + b'\n')
        self.base_request = self._refresh_request(
            schema='new-project.bootstrap-base-revalidation/v1', requestId='verify-new-base',
            allocationSha=old, ticketDirtyDigest=self.module().start.dirty_observation(self.root)[1])
        del self.base_request['originalChecksumsSha256']
        self.base_request_path = self.fixture.base / 'new-base.json'
        self.base_request_path.write_text(json.dumps(self.base_request))

    def test_advanced_base_revalidates_exact_receipt_before_checksum_scope(self):
        self._advance_target()
        c = self.module()
        overlap = c.sibling('worktree_overlap_check')
        def contested():
            a, b = [overlap.inspect_checkout(p, overlap.DEFAULT_IGNORE) for p in (self.primary, self.root)]
            return overlap.contested_paths(a, b, overlap.DEFAULT_IGNORE)
        self.assertTrue(contested())
        with self.assertRaisesRegex(PermissionError, 'base_revalidation_required'):
            self._add_scope(['SHA256SUMS'])
        original = self.receipt.read_bytes()
        lease = self.lease.read_bytes()
        args = (self.root, self.base_request_path, 'agent:fixture', 'checksum-test')
        self.assertEqual(c.revalidate_base(*args)['status'], 'planned')
        self.assertEqual(original, self.primary_receipt.read_bytes())
        result = c.revalidate_base(*args, apply=True)
        self.assertEqual(result['status'], 'revalidated')
        self.assertEqual(c.revalidate_base(*args, apply=True), result)
        self.assertEqual(original, self.receipt.read_bytes())
        self.assertEqual(lease, self.lease.read_bytes())
        self.assertEqual(json.loads(self.primary_receipt.read_bytes()),
                         dict(json.loads(original), baseSha=self.head))
        self.assertEqual(contested(), ())
        self._add_scope(['SHA256SUMS'])
        self._modify_in_scope()
        self._refresh_request()
        c.amend_checksum_refresh(self.root, self.refresh_request_path, 'agent:fixture', 'checksum-test', apply=True)
        self.assertEqual((self.root / 'SHA256SUMS').read_bytes(), self._format_sums(self.root, self.order))

    def test_advanced_base_refuses_stale_inputs_and_recovers_prepared_write(self):
        self._advance_target()
        c = self.module()
        lease, original = self.lease.read_bytes(), self.receipt.read_bytes()
        args = (self.root, self.base_request_path, 'agent:fixture', 'checksum-test')
        def reject(*params):
            with self.assertRaises((PermissionError, ValueError, OSError, c.start.ObservationError)):
                c.revalidate_base(*(params or args), apply=True)
            self.assertEqual(self.lease.read_bytes(), lease)
            self.assertEqual(self.primary_receipt.read_bytes(), original)
        reject(self.root, self.base_request_path, 'agent:foreign', 'checksum-test')
        reject(self.root, self.base_request_path, 'agent:fixture', 'foreign')
        for change in (dict(fencingToken=12), dict(leaseRevision=0), dict(allocationSha='b' * 40),
                       dict(headSha=self.base_request['allocationSha']), dict(ticketDirtyDigest='f' * 64),
                       dict(bootstrapReceiptSha256='f' * 64), dict(intentSha256='e' * 64)):
            with self.subTest(change=change):
                self.base_request_path.write_text(json.dumps({**self.base_request, **change}))
                reject()
        self.base_request_path.write_text(json.dumps(self.base_request))
        self.git('update-ref', 'refs/remotes/origin/main', self.base_request['allocationSha'])
        reject()
        self.git('update-ref', 'refs/remotes/origin/main', self.head)
        self.git('update-index', '--assume-unchanged', 'README.md')
        reject()
        self.git('update-index', '--no-assume-unchanged', 'README.md')
        for path in (self.primary / 'VERSION', self.primary / 'unrelated', self.root / 'unrelated',
                     self.root / 'compose.yaml', self.primary / '.governance/governance_check.py'):
            before = path.read_bytes() if path.exists() else None
            try:
                path.write_bytes(b'changed\n')
                reject()
            finally:
                if before is None:
                    path.unlink()
                else:
                    path.write_bytes(before)
        atomic = c.store.atomic_at
        def interrupt(fd, name, data, **kw):
            if name == 'bootstrap-adoption.json':
                raise OSError('interrupted')
            return atomic(fd, name, data, **kw)
        with patch.object(c.store, 'atomic_at', interrupt):
            with self.assertRaisesRegex(OSError, 'interrupted'):
                c.revalidate_base(*args, apply=True)
        self.assertEqual(self.primary_receipt.read_bytes(), original)
        self.assertEqual(c.revalidate_base(*args, apply=True)['status'], 'revalidated')
        self.assertEqual(self.receipt.read_bytes(), original)
        self.assertEqual(self.lease.read_bytes(), lease)

if __name__ == '__main__':
    unittest.main()
