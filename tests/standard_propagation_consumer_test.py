#!/usr/bin/env python3
"""Tests for read-only standard propagation request consumer and review receipts."""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import standard_propagation_consumer as consumer


def _git(repo: Path, *args: str) -> str:
    return subprocess.check_output(
        ['git', *args],
        cwd=repo,
        text=True,
        env=consumer.publication.plan_git_environment(),
    ).strip()


def _init_repo(repo: Path, files: dict[str, str], message: str = 'init') -> str:
    for rel, content in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    _git(repo, 'init', '-q')
    _git(repo, 'add', '.')
    _git(
        repo,
        '-c', 'user.name=Test',
        '-c', 'user.email=test@example.invalid',
        '-c', 'core.hooksPath=/dev/null',
        'commit', '-qm', message,
    )
    return _git(repo, 'rev-parse', 'HEAD')


def _commit_update(repo: Path, rel: str, content: str, message: str = 'update') -> str:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    _git(repo, 'add', rel)
    _git(
        repo,
        '-c', 'user.name=Test',
        '-c', 'user.email=test@example.invalid',
        '-c', 'core.hooksPath=/dev/null',
        'commit', '-qm', message,
    )
    return _git(repo, 'rev-parse', 'HEAD')


class PropagationConsumerTests(unittest.TestCase):
    def setUp(self):
        cache = ROOT / '.subactor/cache'
        cache.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=cache, prefix='prop-consumer-test-')
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

        self.manifest_bytes = b'{"files": []}\n'
        self.tool_bytes = b'# adoption tool bytes\n'
        self.source_repo = self.base / 'source'
        self.source_rev = _init_repo(
            self.source_repo,
            {
                'VERSION': '0.20.185\n',
                'governance/package-manifest.json': self.manifest_bytes.decode(),
                'scripts/create_adoption_lock.py': self.tool_bytes.decode(),
            },
        )
        self.request = {
            'schema': 'new-project.standard-propagation-request/v1',
            'readOnly': True,
            'executionAuthorized': False,
            'targets': [],
            'source': {
                'repository': 'wellmanifest/new-project',
                'version': '0.20.185',
                'tag': 'v0.20.185',
                'revision': self.source_rev,
                'publicationStatus': 'published',
                'packageManifestSha256': hashlib.sha256(self.manifest_bytes).hexdigest(),
                'adoptionToolSha256': hashlib.sha256(self.tool_bytes).hexdigest(),
            },
        }
        self.raw_request = json.dumps(self.request, sort_keys=True).encode('utf-8')
        self.verify_calls: list[tuple[str, str]] = []

    def _verify_ok(self, revision: str, version: str) -> None:
        self.verify_calls.append((revision, version))

    def _make_adopter(self, name: str, lock_payload: dict | str | None) -> tuple[Path, str]:
        repo = self.base / name
        files: dict[str, str] = {'README.md': f'# {name}\n'}
        if isinstance(lock_payload, dict):
            files['.governance/manifest.lock.json'] = json.dumps(lock_payload)
        elif isinstance(lock_payload, str):
            files['.governance/manifest.lock.json'] = lock_payload
        head = _init_repo(repo, files)
        return repo, head

    def test_classifies_current_candidate_and_unknown_with_deterministic_receipt(self):
        cur_repo, cur_head = self._make_adopter(
            'adopter-current',
            {'source': {'version': '0.20.185', 'revision': self.source_rev}},
        )
        cand_repo, cand_head = self._make_adopter(
            'adopter-candidate',
            {'source': {'version': '0.20.168', 'revision': '1' * 40}},
        )
        unk_repo, _ = self._make_adopter('adopter-missing-lock', None)
        inc_repo, _ = self._make_adopter('adopter-incomplete-lock', {'source': {'version': '0.20.168'}})

        adopters = [
            {'adopter': 'wellmanifest/z-missing', 'repoRoot': str(unk_repo)},
            {'adopter': 'wellmanifest/a-current', 'repoRoot': str(cur_repo), 'expectedHeadSha': cur_head},
            {'adopter': 'wellmanifest/b-candidate', 'repoRoot': str(cand_repo), 'expectedHeadSha': cand_head},
            {'adopter': 'wellmanifest/c-incomplete', 'repoRoot': str(inc_repo)},
        ]
        first = consumer.build_review_receipt(
            self.raw_request,
            self.source_repo,
            adopters,
            verify_release_fn=self._verify_ok,
        )
        second = consumer.build_review_receipt(
            self.raw_request,
            self.source_repo,
            list(reversed(adopters)),
            verify_release_fn=self._verify_ok,
        )
        self.assertEqual(first['receiptSha256'], second['receiptSha256'])
        self.assertIs(first['executionAuthorized'], False)
        self.assertIs(first['readOnly'], True)
        self.assertEqual(self.verify_calls[0], (self.source_rev, '0.20.185'))
        by_id = {row['adopter']: row for row in first['evaluations']}
        self.assertEqual(by_id['wellmanifest/a-current']['status'], 'current')
        self.assertEqual(by_id['wellmanifest/b-candidate']['status'], 'candidate')
        self.assertEqual(by_id['wellmanifest/z-missing']['status'], 'unknown')
        self.assertEqual(by_id['wellmanifest/z-missing']['reason'], 'missing_manifest_lock')
        self.assertEqual(by_id['wellmanifest/c-incomplete']['status'], 'unknown')
        self.assertEqual(by_id['wellmanifest/c-incomplete']['reason'], 'incomplete_manifest_lock')

    def test_closed_schema_and_tampered_request_refused(self):
        for patch in (
            {'targets': ['wellmanifest/a']},
            {'executionAuthorized': True},
            {'readOnly': False},
            {'extra': 1},
        ):
            bad = copy.deepcopy(self.request)
            bad.update(patch)
            with self.subTest(patch=patch):
                with self.assertRaises(ValueError):
                    consumer.load_and_validate_request(json.dumps(bad).encode('utf-8'))

        bad_tag = copy.deepcopy(self.request)
        bad_tag['source']['tag'] = 'v0.20.184'
        with self.assertRaisesRegex(ValueError, 'tag and version disagree'):
            consumer.load_and_validate_request(json.dumps(bad_tag).encode('utf-8'))

        dup_bytes = (
            b'{"schema":"new-project.standard-propagation-request/v1",'
            b'"schema":"new-project.standard-propagation-request/v1"}'
        )
        with self.assertRaisesRegex(ValueError, 'duplicate event key'):
            consumer.load_and_validate_request(dup_bytes)

    def test_source_digest_mismatch_and_revoked_release_refused(self):
        tampered = copy.deepcopy(self.request)
        tampered['source']['adoptionToolSha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'adoptionToolSha256'):
            consumer.build_review_receipt(
                json.dumps(tampered).encode('utf-8'),
                self.source_repo,
                [],
                verify_release_fn=self._verify_ok,
            )

        with self.assertRaisesRegex(ValueError, 'revoked_release'):
            consumer.build_review_receipt(
                self.raw_request,
                self.source_repo,
                [],
                revoked_revisions=[self.source_rev],
                verify_release_fn=self._verify_ok,
            )

    def test_adopter_revoked_pin_mismatch_and_race_refused(self):
        revoked_rev = '2' * 40
        rev_repo, _ = self._make_adopter(
            'adopter-revoked',
            {'source': {'version': '0.20.150', 'revision': revoked_rev}},
        )
        res_rev = consumer.evaluate_adopter(
            'wellmanifest/rev',
            rev_repo,
            self.request,
            revoked_revisions=[revoked_rev],
        )
        self.assertEqual((res_rev['status'], res_rev['reason']), ('refused', 'adopter_on_revoked_release'))

        mismatch_repo, _ = self._make_adopter(
            'adopter-mismatch',
            {'source': {'version': '0.20.185', 'revision': '3' * 40}},
        )
        res_mis = consumer.evaluate_adopter('wellmanifest/mis', mismatch_repo, self.request)
        self.assertEqual((res_mis['status'], res_mis['reason']), ('refused', 'pin_mismatch'))

        race_repo, initial_head = self._make_adopter(
            'adopter-race',
            {'source': {'version': '0.20.168', 'revision': '4' * 40}},
        )
        moved = consumer.evaluate_adopter(
            'wellmanifest/race-expected',
            race_repo,
            self.request,
            expected_head_sha='5' * 40,
        )
        self.assertEqual((moved['status'], moved['reason']), ('refused', 'head_moved_race'))

        def mutate_during_read() -> None:
            _commit_update(
                race_repo,
                '.governance/manifest.lock.json',
                json.dumps({'source': {'version': '0.20.170', 'revision': '6' * 40}}),
            )

        raced = consumer.evaluate_adopter(
            'wellmanifest/race-live',
            race_repo,
            self.request,
            expected_head_sha=initial_head,
            post_read_hook=mutate_during_read,
        )
        self.assertEqual((raced['status'], raced['reason']), ('refused', 'head_or_lock_raced'))


if __name__ == '__main__':
    unittest.main()
