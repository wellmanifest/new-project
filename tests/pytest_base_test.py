#!/usr/bin/env python3
"""Actual Git-base and pytest lifecycle regressions in disposable repositories."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


BRIDGE = load('pytest_base_bridge_fixture', 'template/files/wellmanifest_governance.py')
OVERLAP = load('pytest_base_git_environment', 'scripts/worktree_overlap_check.py')


class PytestBaseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / 'repository'
        environment = OVERLAP.detached_git_env()
        for name in ['WELLMANIFEST_BASE_SHA', 'GITHUB_EVENT_PATH', 'GITHUB_BASE_REF',
                     'WELLMANIFEST_GOVERNANCE_ACTIVE']:
            environment.pop(name, None)
        self.environment = patch.dict(os.environ, environment, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.git('init', '--quiet', '--initial-branch=main', str(self.root))
        self.git('-C', str(self.root), 'config', 'user.name', 'Disposable fixture')
        self.git('-C', str(self.root), 'config', 'user.email', 'fixture@example.invalid')
        (self.root / 'changed.py').write_text('value = 1\n')
        self.git('-C', str(self.root), 'add', '.')
        self.git('-C', str(self.root), 'commit', '--quiet', '-m', 'fixture base')
        self.base = self.git('-C', str(self.root), 'rev-parse', 'HEAD').stdout.strip()
        (self.root / 'changed.py').write_text('value = 2\n')
        self.git('-C', str(self.root), 'commit', '--quiet', '-am', 'fixture head')
        self.head = self.git('-C', str(self.root), 'rev-parse', 'HEAD').stdout.strip()

    def git(self, *args):
        return subprocess.run(['git', *args], check=True, capture_output=True, text=True)

    def test_missing_base_does_not_hide_committed_changes(self):
        with self.assertRaisesRegex(BRIDGE.GovernanceGateError, 'GOV-PACKAGING-003'):
            BRIDGE._resolve_base(self.root)

    def test_explicit_base_preserves_committed_changes(self):
        os.environ['WELLMANIFEST_BASE_SHA'] = self.base
        resolved = BRIDGE._resolve_base(self.root)
        self.assertEqual(resolved, self.base)
        self.assertEqual(BRIDGE._changed_paths(self.root, resolved), ['changed.py'])

    def test_event_base_preserves_committed_changes(self):
        event = self.root.parent / 'event.json'
        event.write_text(json.dumps({'pull_request': {'base': {'sha': self.base}}}))
        os.environ['GITHUB_EVENT_PATH'] = str(event)
        resolved = BRIDGE._resolve_base(self.root)
        self.assertEqual(resolved, self.base)
        self.assertEqual(BRIDGE._changed_paths(self.root, resolved), ['changed.py'])

    def test_verified_upstream_preserves_committed_changes(self):
        self.git('-C', str(self.root), 'update-ref', 'refs/remotes/origin/main', self.base)
        resolved = BRIDGE._resolve_base(self.root)
        self.assertEqual(resolved, self.base)
        self.assertEqual(BRIDGE._changed_paths(self.root, resolved), ['changed.py'])

    def test_verified_equal_head_upstream_remains_valid(self):
        self.git('-C', str(self.root), 'update-ref', 'refs/remotes/origin/main', self.head)
        resolved = BRIDGE._resolve_base(self.root)
        self.assertEqual(resolved, self.head)
        self.assertEqual(BRIDGE._changed_paths(self.root, resolved), [])

    def test_selected_github_base_ref_preserves_committed_changes(self):
        self.git('-C', str(self.root), 'update-ref', 'refs/remotes/origin/main', self.head)
        self.git('-C', str(self.root), 'update-ref', 'refs/remotes/origin/release', self.base)
        os.environ['GITHUB_BASE_REF'] = 'release'
        resolved = BRIDGE._resolve_base(self.root)
        self.assertEqual(resolved, self.base)
        self.assertEqual(BRIDGE._changed_paths(self.root, resolved), ['changed.py'])

    def test_missing_base_stops_actual_pytest_lifecycle_before_gate(self):
        project = self.root / 'project'
        project.mkdir()
        gate = project / 'governance-check.sh'
        gate.write_text('#!/usr/bin/env bash\nprintf "invoked\\n" > gate-invoked\n')
        gate.chmod(0o755)
        (project / 'governance-check.bat').write_text('@echo off\necho invoked>gate-invoked\n')
        session = SimpleNamespace(config=SimpleNamespace(rootpath=self.root))
        with self.assertRaisesRegex(BRIDGE.GovernanceGateError, 'GOV-PACKAGING-003'):
            BRIDGE._run_governance_gate(session)
        self.assertFalse((self.root / 'gate-invoked').exists())

    def test_collect_only_needs_no_base_or_gate(self):
        session = SimpleNamespace(config=SimpleNamespace(
            rootpath=self.root, option=SimpleNamespace(collectonly=True)))
        BRIDGE.pytest_sessionstart(session)


class PytestTestMergeBaseTests(unittest.TestCase):
    """The test merge of a pull request starts from the current target branch."""

    setUp = PytestBaseTests.setUp
    git = PytestBaseTests.git

    def merged_pull_request(self, start):
        """Test merge of a pull request opened at `start` after main moved on."""
        run = lambda *args: self.git('-C', str(self.root), *args).stdout.strip()
        run('checkout', '--quiet', '-b', 'ticket/003-fixture', start)
        (self.root / 'feature.py').write_text('feature = 1\n')
        run('add', 'feature.py')
        run('commit', '--quiet', '-m', 'fixture feature')
        feature = run('rev-parse', 'HEAD')
        run('checkout', '--quiet', '--detach', self.head)
        run('merge', '--quiet', '--no-ff', '-m', 'test merge', feature)
        return feature

    def event(self, base, head):
        path = self.root.parent / 'event.json'
        path.write_text(json.dumps({'pull_request': {'base': {'sha': base}, 'head': {'sha': head}}}))
        os.environ['GITHUB_EVENT_PATH'] = str(path)

    def test_stale_event_base_does_not_blame_merged_work_of_others(self):
        self.event(self.base, self.merged_pull_request(self.base))
        resolved = BRIDGE._resolve_base(self.root)
        self.assertEqual(resolved, self.head)
        self.assertEqual(BRIDGE._changed_paths(self.root, resolved), ['feature.py'])

    def test_merge_of_another_head_keeps_the_event_base(self):
        self.merged_pull_request(self.base)
        self.event(self.base, self.head)
        self.assertEqual(BRIDGE._resolve_base(self.root), self.base)

    def test_merge_that_does_not_continue_the_event_base_keeps_it(self):
        feature = self.merged_pull_request(self.base)
        self.event(feature, feature)
        self.assertEqual(BRIDGE._resolve_base(self.root), feature)


class PytestPushRunBaseTests(unittest.TestCase):
    """Push-triggered CI checkouts carry one shallow ref and no PR base."""

    setUp = PytestBaseTests.setUp
    git = PytestBaseTests.git

    def shallow_push_clone(self):
        self.git('-C', str(self.root), 'checkout', '--quiet', '-b', 'ticket/001-fixture')
        (self.root / 'feature.py').write_text('feature = 1\n')
        self.git('-C', str(self.root), 'add', 'feature.py')
        self.git('-C', str(self.root), 'commit', '--quiet', '-m', 'fixture feature')
        self.git('-C', str(self.root), 'checkout', '--quiet', 'main')
        clone = self.root.parent / 'push-checkout'
        self.git('clone', '--quiet', '--depth', '1', '--branch', 'ticket/001-fixture',
                 f'file://{self.root}', str(clone))
        return clone

    def test_ci_push_checkout_fetches_target_branch_history(self):
        clone = self.shallow_push_clone()
        os.environ['CI'] = 'true'
        resolved = BRIDGE._resolve_base(clone)
        self.assertEqual(resolved, self.head)
        self.assertEqual(BRIDGE._changed_paths(clone, resolved), ['feature.py'])

    def test_ci_push_event_default_branch_is_a_target(self):
        self.git('-C', str(self.root), 'branch', '-m', 'main', 'trunk')
        clone = self.shallow_push_clone_from('trunk')
        event = self.root.parent / 'push-event.json'
        event.write_text(json.dumps({'repository': {'default_branch': 'trunk'}}))
        os.environ['GITHUB_EVENT_PATH'] = str(event)
        os.environ['CI'] = 'true'
        resolved = BRIDGE._resolve_base(clone)
        self.assertEqual(resolved, self.head)

    def shallow_push_clone_from(self, target):
        self.git('-C', str(self.root), 'checkout', '--quiet', '-b', 'ticket/002-fixture')
        (self.root / 'other.py').write_text('other = 1\n')
        self.git('-C', str(self.root), 'add', 'other.py')
        self.git('-C', str(self.root), 'commit', '--quiet', '-m', 'fixture other')
        self.git('-C', str(self.root), 'checkout', '--quiet', target)
        clone = self.root.parent / 'push-checkout-default'
        self.git('clone', '--quiet', '--depth', '1', '--branch', 'ticket/002-fixture',
                 f'file://{self.root}', str(clone))
        return clone

    def test_local_shallow_checkout_does_not_fetch(self):
        os.environ.pop('CI', None)
        clone = self.shallow_push_clone()
        with self.assertRaisesRegex(BRIDGE.GovernanceGateError, 'GOV-PACKAGING-003'):
            BRIDGE._resolve_base(clone)
        missing = subprocess.run(
            ['git', '-C', str(clone), 'rev-parse', '--verify', '--quiet', 'refs/remotes/origin/main'],
            capture_output=True, text=True, check=False)
        self.assertNotEqual(missing.returncode, 0)

    def test_unsafe_target_branch_names_are_ignored(self):
        os.environ['GITHUB_BASE_REF'] = '--upload-pack=evil'
        self.assertEqual(BRIDGE._target_branches(), ['main'])


if __name__ == '__main__':
    unittest.main()
