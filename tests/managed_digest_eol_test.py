#!/usr/bin/env python3
"""Managed digests cover committed bytes, not Windows checkout conversion."""
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


GOVERNANCE = load('managed_digest_eol_governance', 'scripts/governance_check.py')
OVERLAP = load('managed_digest_eol_git_environment', 'scripts/worktree_overlap_check.py')
CONTENT = b'#!/bin/sh\nexec true\n'
DIGEST = hashlib.sha256(CONTENT).hexdigest()


class ManagedDigestEolTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / 'repository'
        environment = patch.dict(os.environ, OVERLAP.detached_git_env(), clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        self.git('init', '--quiet', '--initial-branch=main', str(self.root))
        self.git('-C', str(self.root), 'config', 'user.name', 'Disposable fixture')
        self.git('-C', str(self.root), 'config', 'user.email', 'fixture@example.invalid')
        self.git('-C', str(self.root), 'config', 'core.autocrlf', 'false')
        self.hook = self.root / '.githooks' / 'pre-commit'
        self.hook.parent.mkdir()
        self.hook.write_bytes(CONTENT)
        self.git('-C', str(self.root), 'add', '.')
        self.git('-C', str(self.root), 'commit', '--quiet', '-m', 'fixture')

    def git(self, *args):
        return subprocess.run(['git', *args], check=True, capture_output=True)

    def windows_checkout(self):
        (self.root / '.gitattributes').write_text('* text=auto eol=crlf\n')
        self.hook.unlink()
        self.git('-C', str(self.root), 'checkout', '--', '.githooks/pre-commit')
        self.assertIn(b'\r\n', self.hook.read_bytes())

    def check(self):
        report = GOVERNANCE.Report(self.root)
        GOVERNANCE.check_managed_file(self.root, '.githooks/pre-commit', DIGEST, report)
        return [finding.code for finding in report.findings]

    def test_lf_checkout_matches(self):
        self.assertEqual(GOVERNANCE.checkout_content_digest(self.root, self.hook), DIGEST)
        self.assertEqual(self.check(), [])

    def test_git_checkout_conversion_matches_committed_digest(self):
        self.windows_checkout()
        self.assertEqual(GOVERNANCE.checkout_content_digest(self.root, self.hook), DIGEST)
        self.assertEqual(self.check(), [])

    def test_crlf_edit_without_git_conversion_still_differs(self):
        self.hook.write_bytes(CONTENT.replace(b'\n', b'\r\n'))
        self.assertNotEqual(GOVERNANCE.checkout_content_digest(self.root, self.hook), DIGEST)
        self.assertEqual(self.check(), ['GOV-SYNC-001'])

    def test_converted_checkout_with_content_change_still_differs(self):
        self.windows_checkout()
        self.hook.write_bytes(self.hook.read_bytes() + b'echo tampered\r\n')
        self.assertEqual(self.check(), ['GOV-SYNC-001'])

    def test_committed_crlf_blob_still_differs(self):
        self.hook.write_bytes(CONTENT.replace(b'\n', b'\r\n'))
        (self.root / '.gitattributes').write_text('* -text\n')
        self.git('-C', str(self.root), 'add', '.')
        self.git('-C', str(self.root), 'commit', '--quiet', '-m', 'crlf blob')
        self.assertEqual(self.check(), ['GOV-SYNC-001'])


if __name__ == '__main__':
    unittest.main()
