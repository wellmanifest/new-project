"""`record --pull-request` reads GitHub facts; the managed checks still decide."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ticket_activity as activity

SOURCE = Path(__file__).resolve().parents[1]


class PullRequestReceiptTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'repo'
        self.root.mkdir()
        self.git('init', '-q', '--initial-branch=main')
        self.git('remote', 'add', 'origin', 'git@github.com:owner/repo.name.git')
        shutil.copytree(SOURCE / 'governance', self.root / 'governance')
        self.commit('base')
        self.git('switch', '-qc', 'ticket/012-change')
        self.head = self.commit('change')
        self.git('switch', '-q', 'main')
        self.git('merge', '-q', '--no-ff', '-m', 'merge', 'ticket/012-change')
        self.merge = self.git('rev-parse', 'HEAD')
        self.git('update-ref', 'refs/remotes/origin/main', self.merge)
        # A stand-in for the GitHub client that also keeps its arguments.
        tools = Path(temp.name) / 'bin'
        tools.mkdir()
        self.answer, self.calls = tools / 'answer.json', tools / 'calls'
        client = tools / 'gh'
        client.write_text(f'#!/bin/sh\necho "$@" >> {self.calls}\n[ -f {self.answer} ] || {{ echo "no pull request" >&2; exit 1; }}\ncat {self.answer}\n')
        client.chmod(0o755)
        environment = patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}'})
        environment.start()
        self.addCleanup(environment.stop)

    def git(self, *args):
        return subprocess.check_output(
            ['git', '-C', str(self.root), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid',
             '-c', 'core.hooksPath=/dev/null', *args], text=True).strip()

    def commit(self, name):
        (self.root / name).write_text(name)
        self.git('add', '.')
        self.git('commit', '-qm', name)
        return self.git('rev-parse', 'HEAD')

    def record(self, **changes):
        self.answer.write_text(json.dumps({
            'state': 'MERGED', 'headRefName': 'ticket/012-change', 'headRefOid': self.head, 'baseRefName': 'main',
            'mergedAt': '2027-01-01T00:00:00Z', 'mergeCommit': {'oid': self.merge}, **changes}))
        return self.run_command()

    def run_command(self):
        output, errors = io.StringIO(), io.StringIO()
        arguments = ['ticket_activity.py', '--root', str(self.root), 'record', '--pull-request', '7']
        with patch.object(sys, 'argv', arguments), contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = activity.main()
        return code, output.getvalue() + errors.getvalue()

    def receipts(self):
        path = activity.registry_path(self.root)
        return json.loads(path.read_text())['receipts'] if path.exists() else []

    def test_merged_pull_request_is_recorded_once(self):
        for _ in range(2):
            code, output = self.record()
            self.assertEqual(code, 0, output)
            self.assertEqual(json.loads(output)['ticket'], 'ticket-012')
        self.assertEqual(self.receipts(), [{
            'receiptRef': 'receipt:github-pr:owner/repo.name:7', 'ticket': 'ticket-012', 'outcome': 'merged',
            'headSha': self.head, 'terminalSha': self.merge, 'targetBranch': 'main',
            'occurredAt': '2027-01-01T00:00:00Z'}])
        self.assertIn('pr view 7 --repo owner/repo.name', self.calls.read_text())

    def test_unusable_pull_requests_leave_no_receipt(self):
        self.git('switch', '-qc', 'elsewhere')
        outside = self.commit('outside')
        for changes, reason in (
            ({'state': 'OPEN', 'mergedAt': None, 'mergeCommit': None}, 'is open, not merged'),
            ({'state': 'CLOSED', 'mergedAt': None, 'mergeCommit': None}, 'is closed, not merged'),
            ({'headRefName': 'dependabot/pip/ruff'}, 'names no ticket'),
            ({'headRefName': 'sticket/012-x'}, 'names no ticket'),
            ({'mergeCommit': {'oid': outside}}, 'does not verify'),
            ({'mergeCommit': {}}, 'SHA binding is invalid'),
        ):
            with self.subTest(changes=changes):
                code, output = self.record(**changes)
                self.assertEqual(code, 2, output)
                self.assertIn(reason, output)
        self.assertEqual(self.receipts(), [])

    def test_unavailable_answer_and_other_hosts_are_refused(self):
        code, output = self.run_command()
        self.assertEqual(code, 2)
        self.assertIn('no pull request', output)
        self.answer.write_text('[]')
        self.assertEqual(self.run_command()[0], 2)
        self.git('remote', 'set-url', 'origin', 'https://github.com.example.org/owner/repo.git')
        code, output = self.run_command()
        self.assertEqual(code, 2)
        self.assertIn('not a GitHub repository', output)


if __name__ == '__main__':
    unittest.main()
