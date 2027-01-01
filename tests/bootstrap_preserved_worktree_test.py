#!/usr/bin/env python3
"""Real-Git regression tests for exact preserved terminal noncanonical checkouts."""

from contextlib import redirect_stdout
import hashlib
import importlib.util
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

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
SOURCE_FILES = (
    'project/new-ticket.sh',
    'scripts/create_adoption_lock.py',
    'scripts/work_start_check.py',
    'scripts/ticket_storage.py',
    'scripts/governance_check.py',
    'scripts/ticket_activity.py',
)
ALGITEX_BRANCH = 'refs/heads/chore/replace-qwen25-coder-3b-with-qwen35-4b'
ALGITEX_WORKTREE = '.worktrees/chore--replace-qwen25-coder-3b-with-qwen35-4b'


class PreservedNoncanonicalBootstrapTest(unittest.TestCase):
    fresh = False

    def command(self, cwd, *args, check=True):
        result = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'},
        )
        if check and result.returncode:
            self.fail(result.stdout + result.stderr)
        return result

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / 'standard'
        self.target = self.base / 'product'
        self.remote = self.base / 'origin.git'

        self.command(
            self.base, 'git', 'clone', '--quiet', '--shared', '--no-hardlinks',
            str(ROOT), str(self.source),
        )
        for rel in SOURCE_FILES:
            shutil.copy2(ROOT / rel, self.source / rel)
        self.command(self.source, 'git', 'config', 'user.name', 'Fixture')
        self.command(self.source, 'git', 'config', 'user.email', 'fixture@example.invalid')
        self.command(self.source, 'git', 'add', *SOURCE_FILES)
        self.command(self.source, 'git', 'commit', '--quiet', '--allow-empty', '-m', 'Fixture source')
        self.revision = self.command(self.source, 'git', 'rev-parse', 'HEAD').stdout.strip()

        self.command(self.base, 'git', 'init', '--quiet', '--bare', str(self.remote))
        self.command(self.base, 'git', 'init', '--quiet', '-b', 'main', str(self.target))
        self.command(self.target, 'git', 'config', 'user.name', 'Fixture')
        self.command(self.target, 'git', 'config', 'user.email', 'fixture@example.invalid')
        self.command(self.target, 'git', 'remote', 'add', 'origin', str(self.remote))
        self.command(self.target, 'git', 'remote', 'set-url', 'origin', 'https://github.com/semcod/algitex.git')
        self.repository = 'semcod/algitex'

        (self.target / '.gitignore').write_text(
            '/.worktrees/\n/.subactor/receipts/\n.pytest_cache/\n__pycache__/\n',
            encoding='utf-8',
        )
        (self.target / 'README.md').write_text('# Product\n', encoding='utf-8')
        (self.target / 'VERSION').write_text('0.1.0\n', encoding='utf-8')
        (self.target / 'CHANGELOG.md').write_text('# Changelog\n', encoding='utf-8')
        (self.target / 'TODO.md').write_text('# TODO\n', encoding='utf-8')
        (self.target / 'project').mkdir()
        (self.target / 'project/TICKETS.md').write_text('# Tickets\n', encoding='utf-8')
        (self.target / 'src').mkdir()
        (self.target / 'src/mod.py').write_text('MODEL = "qwen2.5-coder:3b"\n', encoding='utf-8')
        if not self.fresh:
            (self.target / '.governance').mkdir()
            (self.target / '.governance/manifest.json').write_text(json.dumps({
                'schema': 'wellmanifest.manifest/v1',
                'standard': {'id': 'profile:baseline', 'version': '0.24.0'},
            }), encoding='utf-8')
        self.command(self.target, 'git', 'add', '.')
        self.command(self.target, 'git', 'commit', '--quiet', '-m', 'Initial product')
        self.fork_base = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()

        self.legacy_path = self.target / ALGITEX_WORKTREE
        self.command(
            self.target, 'git', 'worktree', 'add', '--quiet',
            '-b', ALGITEX_BRANCH.removeprefix('refs/heads/'), str(self.legacy_path), self.fork_base,
        )
        (self.legacy_path / 'src/mod.py').write_text('MODEL = "qwen3.5:4b"\n', encoding='utf-8')
        self.command(self.legacy_path, 'git', 'add', 'src/mod.py')
        self.command(self.legacy_path, 'git', 'commit', '--quiet', '-m', 'chore: replace qwen2.5-coder:3b with qwen3.5:4b')
        self.legacy_head = self.command(self.legacy_path, 'git', 'rev-parse', 'HEAD').stdout.strip()

        # Squash-merge into main so main matches legacy_head^{tree} without merge-base ancestry.
        (self.target / 'src/mod.py').write_text('MODEL = "qwen3.5:4b"\n', encoding='utf-8')
        self.command(self.target, 'git', 'add', 'src/mod.py')
        self.command(self.target, 'git', 'commit', '--quiet', '-m', 'chore: replace qwen2.5-coder:3b with qwen3.5:4b (#18)')
        self.head = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.merge_sha = self.head
        self.command(self.target, 'git', 'update-ref', 'refs/remotes/origin/main', self.head)

        # Retained ignored caches inside preserved legacy checkout.
        (self.legacy_path / '.pytest_cache').mkdir()
        (self.legacy_path / '.pytest_cache/cache.bin').write_bytes(b'pytest-cache-v1\x00')
        (self.legacy_path / 'src/__pycache__').mkdir()
        (self.legacy_path / 'src/__pycache__/mod.pyc').write_bytes(b'pyc-data\x01\x02')

        self.plan_path = self.base / 'preserved-plan.json'
        self.plan = self.build_plan()
        self.write_plan()

        spec = importlib.util.spec_from_file_location('fixture_adopter', self.source / 'scripts/create_adoption_lock.py')
        self.adopter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.adopter)
        self.mode_flag = '--bootstrap-native-adoption' if self.fresh else '--migrate-wellman-scaffold'

    def build_plan(
        self,
        *,
        worktree_path=ALGITEX_WORKTREE,
        branch=ALGITEX_BRANCH,
        head_sha=None,
        merge_sha=None,
        base_sha=None,
        dirty_digest=None,
        repository=None,
        authority='manual-owner-override',
    ):
        common = self.command(
            self.target, 'git', 'rev-parse', '--path-format=absolute', '--git-common-dir',
        ).stdout.strip()
        wt_root = self.target / worktree_path
        wt_digest = dirty_digest or self.checkout_digest(wt_root)
        return {
            'schema': 'new-project.bootstrap-preserved-worktrees-plan/v1',
            'baseSha': base_sha or self.head,
            'commonGitDir': common,
            'repository': repository or self.repository,
            'grantsWriterAuthority': False,
            'grantsPublicationAuthority': False,
            'checkouts': [{
                'worktreePath': worktree_path,
                'branch': branch,
                'headSha': head_sha or self.legacy_head,
                'dirtyDigest': wt_digest,
                'mergeEvidence': {
                    'pullRequest': 18,
                    'mergeCommitSha': merge_sha or self.merge_sha,
                    'mergedBy': 'tom-sapletta-com',
                    'mergedAt': '2026-12-15T22:14:58Z',
                    'authority': authority,
                },
            }],
        }

    def write_plan(self, doc=None):
        data = self.plan if doc is None else doc
        self.plan_path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')

    def checkout_digest(self, path):
        result = self.command(
            path,
            sys.executable,
            '-c',
            (
                'import sys; from pathlib import Path; '
                f'sys.path.insert(0, {str(self.source / "scripts")!r}); '
                'import work_start_check; print(work_start_check.dirty_observation(Path("."))[1])'
            ),
        )
        return result.stdout.strip()

    def run_adopt(self, *options):
        out = io.StringIO()
        args = [
            '--target-root', str(self.target),
            '--source-revision', self.revision,
            self.mode_flag,
            *options,
        ]
        with patch.object(self.adopter, 'verify_publication_evidence'), redirect_stdout(out):
            code = self.adopter.main(args)
        return code, out.getvalue()

    def snapshot_tree(self, root):
        return {
            p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*')
            if p.is_file() and not p.is_symlink() and '.git' not in p.relative_to(root).parts
        }

    def observation(self, checksum=None, *extra_paths):
        args = [
            sys.executable, '.governance/work_start_check.py', '--root', '.',
            '--workstream', 'governance', '--path', '.governance/**',
        ]
        for path in extra_paths:
            args.extend(['--path', path])
        args.append('--allocation-check')
        if checksum:
            args += ['--bootstrap-adoption-digest', checksum]
        result = self.command(self.target, *args, check=False)
        return result, json.loads(result.stdout)

    def _terminal_tip(self):
        """One regular merged PR whose retained ticket branch advanced to its merge."""
        ref = 'ticket/025-retain-release'
        rel = '.worktrees/ticket-025--retain-release'
        checkout = self.target / rel
        parent = self.head
        self.command(self.target, 'git', 'worktree', 'add', '-q', '-b', ref, str(checkout), parent)
        (checkout / 'VERSION').write_text('0.2.0\n', encoding='utf-8')
        self.command(checkout, 'git', 'commit', '-qam', 'Release')
        pull_head = self.command(checkout, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.command(self.target, 'git', 'merge', '-q', '--no-ff', ref,
                     '-m', f'Merge pull request #39 from semcod/{ref}')
        self.head = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.command(self.target, 'git', 'update-ref', 'refs/remotes/origin/main', self.head)
        self.command(self.target, 'git', 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/main')
        self.command(checkout, 'git', 'merge', '-q', '--ff-only', 'main')
        lease = self.target / '.subactor/leases' / (checkout.name + '.json')
        lease.parent.mkdir(parents=True)
        with (self.target / '.git/info/exclude').open('a', encoding='utf-8') as exclude:
            exclude.write('\n/.subactor/leases/\n')
        record = dict(ticketId='ticket-025', phase='released', owner='agent:fixture',
                      ownerSession='fixture-release', worktree=rel, createdAt='2020-01-01T00:00:00Z')
        lease.write_text(json.dumps(record) + '\n', encoding='utf-8')
        merged = self.command(self.target, 'git', 'show', '-s', '--format=%cI', 'HEAD').stdout.strip()
        self.plan.update(schema='new-project.bootstrap-preserved-worktrees-plan/v2', baseSha=self.head)
        self.plan['checkouts'].append({
            'worktreePath': rel, 'branch': 'refs/heads/' + ref, 'headSha': self.head,
            'dirtyDigest': self.checkout_digest(checkout),
            'mergeEvidence': dict(pullRequest=39, mergeCommitSha=self.head, mergedAt=merged,
                                  mergedBy='owner', authority='manual-owner-override'),
            'terminalTip': dict(baseParentSha=parent, pullHeadSha=pull_head,
                                releasedLeaseSha256=hashlib.sha256(lease.read_bytes()).hexdigest()),
        })
        self.write_plan()
        return checkout, lease

    def test_terminal_tip_requires_reviewed_evidence_and_preserves_history(self):
        checkout, lease = self._terminal_tip()
        before = self.snapshot_tree(checkout), self.snapshot_tree(self.legacy_path), lease.read_bytes()
        args = ('--bootstrap-preserved-worktree-plan', str(self.plan_path))
        code, stdout = self.run_adopt(*args, '--check')
        self.assertEqual(code, 1)
        self.assertIn('canonical merge tip', stdout)
        self.assertEqual(self.run_adopt(*args, '--upgrade')[0], 0)
        checksum = self.checkout_digest(self.target)
        result, report = self.observation(checksum)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report['route'], 'NEW_TICKET_CANDIDATE')
        self.assertFalse(report['grantsAuthority'])
        # A second local reservation remains ambiguous even at the exact same base.
        self.command(self.target, 'git', 'branch', 'ticket/026-reservation', self.head)
        self.assertNotEqual(self.observation(checksum)[0].returncode, 0)
        self.command(self.target, 'git', 'branch', '-d', 'ticket/026-reservation')
        alternate = lease.with_name('ticket-025--other.json')
        alternate.write_text('{"phase":"claimed"}', encoding='utf-8')
        self.assertNotEqual(self.observation(checksum)[0].returncode, 0)
        alternate.unlink()
        lease.write_bytes(before[2] + b' ')
        self.assertNotEqual(self.observation(checksum)[0].returncode, 0)
        lease.write_bytes(before[2])
        receipt = self.target / '.subactor/receipts/bootstrap-adoption.json'
        original = receipt.read_bytes()
        changed = json.loads(original)
        changed['preservedNoncanonicalWorktrees']['checkouts'][-1]['mergeEvidence']['mergedBy'] = 'edited'
        receipt.write_text(json.dumps(changed), encoding='utf-8')
        self.assertNotEqual(self.observation(checksum)[0].returncode, 0)
        receipt.write_bytes(original)
        allocated = self.command(
            self.target, 'bash', './project/new-ticket.sh', '--title', 'Adopt governed allocator',
            '--agent', 'fixture', '--workstream', 'governance', '--path', '.governance/**',
            '--worktree-slug', 'native-adoption', '--bootstrap-adoption-digest', checksum,
        )
        self.assertIn('Successfully allocated ticket-026', allocated.stdout)
        self.assertEqual(before, (self.snapshot_tree(checkout), self.snapshot_tree(self.legacy_path),
                                  lease.read_bytes()))
        self.assertEqual(self.command(checkout, 'git', 'rev-parse', 'HEAD').stdout.strip(), self.head)
        self.assertEqual(self.command(checkout, 'git', 'symbolic-ref', 'HEAD').stdout.strip(),
                         'refs/heads/ticket/025-retain-release')

    def test_terminal_tip_rejects_changed_merge_or_unproven_checkout(self):
        checkout, lease = self._terminal_tip()
        args = ('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')

        def reject(plan):
            self.write_plan(plan)
            with self.assertRaises(SystemExit):
                self.run_adopt(*args)

        entry = self.plan['checkouts'][-1]
        reject({**self.plan, 'schema': 'new-project.bootstrap-preserved-worktrees-plan/v1'})
        reject({**self.plan, 'checkouts': self.plan['checkouts'][:1]})
        for field, value in (
            ('branch', 'refs/heads/ticket/025-wrong'),
            ('worktreePath', '.worktrees/../outside'),
            ('dirtyDigest', 'a' * 64), ('headSha', self.fork_base),
            ('terminalTip', {**entry['terminalTip'], 'pullHeadSha': self.fork_base}),
            ('terminalTip', {**entry['terminalTip'], 'baseParentSha': self.fork_base}),
            ('terminalTip', {**entry['terminalTip'], 'unknown': True}),
            ('mergeEvidence', {**entry['mergeEvidence'], 'pullRequest': 40}),
            ('mergeEvidence', {**entry['mergeEvidence'], 'mergeCommitSha': self.fork_base}),
            ('mergeEvidence', {**entry['mergeEvidence'], 'mergedAt': '2020-12-01T00:00:00Z'}),
        ):
            with self.subTest(field=field, value=value):
                reject({**self.plan, 'checkouts': [self.plan['checkouts'][0], {**entry, field: value}]})
        self.write_plan()
        self.command(self.target, 'git', 'update-ref', 'refs/remotes/origin/main', self.fork_base)
        reject(self.plan)
        self.command(self.target, 'git', 'update-ref', 'refs/remotes/origin/main', self.head)
        self.command(checkout, 'git', 'update-index', '--skip-worktree', 'VERSION')
        reject(self.plan)
        self.command(checkout, 'git', 'update-index', '--no-skip-worktree', 'VERSION')
        (checkout / 'uncommitted').write_text('preserve', encoding='utf-8')
        reject(self.plan)
        self.assertEqual((checkout / 'uncommitted').read_text(encoding='utf-8'), 'preserve')
        (checkout / 'uncommitted').unlink()
        lease.rename(lease.with_suffix('.retained'))
        reject(self.plan)
        self.assertFalse(lease.exists())

    def test_terminal_squash_merged_noncanonical_check_upgrade_and_allocate(self):
        before_target = self.snapshot_tree(self.target)
        before_legacy = self.snapshot_tree(self.legacy_path)

        # --check stays completely read-only and reports the planned checkout.
        code, stdout = self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.assertEqual(code, 1)
        self.assertIn('PLANNED preserved terminal noncanonical checkout ' + ALGITEX_WORKTREE, stdout)
        self.assertEqual(self.snapshot_tree(self.target), before_target)
        self.assertEqual(self.snapshot_tree(self.legacy_path), before_legacy)

        # --upgrade installs bootstrap files and binds preservedNoncanonicalWorktrees.
        code, stdout = self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--upgrade')
        self.assertEqual(code, 0)
        self.assertIn('PLANNED preserved terminal noncanonical checkout ' + ALGITEX_WORKTREE, stdout)
        self.assertEqual(self.snapshot_tree(self.legacy_path), before_legacy)

        receipt_path = self.target / '.subactor/receipts/bootstrap-adoption.json'
        receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
        plan_sha = hashlib.sha256(self.plan_path.read_bytes()).hexdigest()
        self.assertIn('preservedNoncanonicalWorktrees', receipt)
        self.assertEqual(receipt['preservedNoncanonicalWorktrees']['planSha256'], plan_sha)
        self.assertEqual(receipt['preservedNoncanonicalWorktrees']['repository'], self.repository)
        self.assertEqual(receipt['preservedNoncanonicalWorktrees']['checkouts'][0]['worktreePath'], ALGITEX_WORKTREE)

        checksum = self.checkout_digest(self.target)
        result, report = self.observation(checksum)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report['route'], 'NEW_TICKET_CANDIDATE')
        self.assertFalse(report['grantsAuthority'])

        allocated = self.command(
            self.target, 'bash', './project/new-ticket.sh',
            '--title', 'Adopt native governance',
            '--agent', 'fixture',
            '--workstream', 'governance',
            '--path', '.governance/**',
            '--worktree-slug', 'native-adoption',
            '--bootstrap-adoption-digest', checksum,
        )
        self.assertIn('Successfully allocated ticket-001', allocated.stdout)
        self.assertEqual(self.snapshot_tree(self.legacy_path), before_legacy)
        self.assertEqual((self.legacy_path / '.pytest_cache/cache.bin').read_bytes(), b'pytest-cache-v1\x00')
        self.assertEqual((self.legacy_path / 'src/__pycache__/mod.pyc').read_bytes(), b'pyc-data\x01\x02')
        self.assertEqual(self.command(self.legacy_path, 'git', 'rev-parse', 'HEAD').stdout.strip(), self.legacy_head)
        self.assertEqual(self.command(self.legacy_path, 'git', 'symbolic-ref', 'HEAD').stdout.strip(), ALGITEX_BRANCH)

        # Second allocation must not reuse the bootstrap acknowledgement.
        result, _ = self.observation(checksum)
        self.assertNotEqual(result.returncode, 0)

    def test_overlap_with_bootstrap_path_single_parent_patch_id_and_regular_merge(self):
        # Touch README.md on legacy branch, squash-merge PR #18, then add another commit on main
        # so legacy_head^{tree} != merge_sha^{tree} (patch-id verifies the single-parent squash).
        (self.legacy_path / 'README.md').write_text('# Product updated in legacy PR\n', encoding='utf-8')
        self.command(self.legacy_path, 'git', 'add', 'README.md')
        self.command(self.legacy_path, 'git', 'commit', '--quiet', '-m', 'Update README on legacy branch')
        self.legacy_head = self.command(self.legacy_path, 'git', 'rev-parse', 'HEAD').stdout.strip()

        (self.target / 'README.md').write_text('# Product updated in legacy PR\n', encoding='utf-8')
        self.command(self.target, 'git', 'add', 'README.md')
        self.command(self.target, 'git', 'commit', '--quiet', '-m', 'Squash README PR (#19)')
        self.merge_sha = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()

        # Advance main past merge_sha so tree parity differs, exercising patch-id path.
        (self.target / 'extra.txt').write_text('later commit on main\n', encoding='utf-8')
        self.command(self.target, 'git', 'add', 'extra.txt')
        self.command(self.target, 'git', 'commit', '--quiet', '-m', 'Post-merge main commit')
        post_merge_main = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()

        # Start with origin/main lagging behind merge_sha to verify fail-closed pending-delta.
        self.head = post_merge_main
        self.command(self.target, 'git', 'update-ref', 'refs/remotes/origin/main', self.fork_base)
        self.plan = self.build_plan()
        self.write_plan()
        code, _ = self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--upgrade')
        self.assertEqual(code, 0)

        checksum = self.checkout_digest(self.target)
        res, rep = self.observation(checksum, 'README.md')
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(rep['route'], 'RECONCILE')

        # Now update origin/main to contain merge_sha; README.md scope is admitted cleanly.
        self.command(self.target, 'git', 'update-ref', 'refs/remotes/origin/main', self.head)
        res, rep = self.observation(checksum, 'README.md')
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(rep['route'], 'NEW_TICKET_CANDIDATE')

    def test_regular_merge_commit_and_multiple_checkouts(self):
        # Retain existing squash-merged checkout AND add a regular (--no-ff) merge checkout.
        no_hooks = self.base / 'fixture-no-hooks'
        no_hooks.mkdir(exist_ok=True)
        reg_wt = self.target / '.worktrees/feature--regular-merge'
        self.command(self.target, 'git', 'worktree', 'add', '--quiet', '-b', 'feature/regular-merge', str(reg_wt), self.head)
        (reg_wt / 'reg.txt').write_text('regular merge payload\n', encoding='utf-8')
        self.command(reg_wt, 'git', 'add', 'reg.txt')
        self.command(reg_wt, 'git', 'commit', '--quiet', '-m', 'Regular feature commit')
        reg_head = self.command(reg_wt, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.command(
            self.target, 'git', '-c', f'core.hooksPath={no_hooks}',
            'merge', '--quiet', '--no-ff', '-m', 'Merge PR #20', 'feature/regular-merge',
        )
        reg_merge = self.command(self.target, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.command(self.target, 'git', 'update-ref', 'refs/remotes/origin/main', reg_merge)
        self.head = reg_merge

        reg_plan = self.build_plan(
            worktree_path='.worktrees/feature--regular-merge',
            branch='refs/heads/feature/regular-merge',
            head_sha=reg_head,
            merge_sha=reg_merge,
            base_sha=reg_merge,
            authority='trusted-validator-app',
        )
        reg_plan['checkouts'].append(self.plan['checkouts'][0])
        self.write_plan(reg_plan)
        code, _ = self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--upgrade')
        self.assertEqual(code, 0)
        res, rep = self.observation(self.checkout_digest(self.target), 'reg.txt')
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(rep['route'], 'NEW_TICKET_CANDIDATE')

    def test_stale_plan_and_receipt_rejections(self):
        code, _ = self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--upgrade')
        self.assertEqual(code, 0)
        receipt_path = self.target / '.subactor/receipts/bootstrap-adoption.json'
        original_receipt = json.loads(receipt_path.read_text(encoding='utf-8'))

        # Tamper planSha256 format, dirtyDigest, repository, add extra receipt field.
        for mutator in (
            lambda r: r['preservedNoncanonicalWorktrees'].update(planSha256='not-a-sha'),
            lambda r: r['preservedNoncanonicalWorktrees']['checkouts'][0].update(dirtyDigest='1' * 64),
            lambda r: r['preservedNoncanonicalWorktrees'].update(repository='other/repo'),
            lambda r: r.update(unexpectedExtraField=True),
        ):
            tampered = json.loads(json.dumps(original_receipt))
            mutator(tampered)
            receipt_path.write_text(json.dumps(tampered), encoding='utf-8')
            res, _ = self.observation(self.checkout_digest(self.target))
            self.assertNotEqual(res.returncode, 0)

        receipt_path.write_text(json.dumps(original_receipt), encoding='utf-8')

        # Wrong commonGitDir / repository / moved baseSha on plan input.
        bad_common = dict(self.plan, commonGitDir='/other/repo/.git')
        self.write_plan(bad_common)
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')

        bad_repo = self.build_plan(repository='other/repo')
        self.write_plan(bad_repo)
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')

        # Move primary HEAD cleanly after receipt creation -> stale receipt rejected.
        no_hooks = self.base / 'fixture-no-hooks'
        no_hooks.mkdir(exist_ok=True)
        self.command(
            self.target, 'git', '-c', f'core.hooksPath={no_hooks}',
            'commit', '--quiet', '--allow-empty', '-m', 'Advance main past receipt',
        )
        res, _ = self.observation(self.checkout_digest(self.target))
        self.assertNotEqual(res.returncode, 0)

    def test_active_unmerged_and_lease_rejections(self):
        # Unmerged non-empty commit on legacy checkout must be rejected.
        (self.legacy_path / 'unmerged.txt').write_text('still pending\n', encoding='utf-8')
        self.command(self.legacy_path, 'git', 'add', 'unmerged.txt')
        self.command(self.legacy_path, 'git', 'commit', '--quiet', '-m', 'Unmerged change')
        unmerged_head = self.command(self.legacy_path, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.plan = self.build_plan(head_sha=unmerged_head)
        self.write_plan()
        with self.assertRaisesRegex(SystemExit, 'not verified merged'):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')

        # Empty commit whose tree equals ancestor (not PR changes) must also be rejected.
        self.command(self.legacy_path, 'git', 'reset', '--quiet', '--hard', self.fork_base)
        self.command(self.legacy_path, 'git', 'commit', '--quiet', '--allow-empty', '-m', 'Empty unmerged commit')
        empty_head = self.command(self.legacy_path, 'git', 'rev-parse', 'HEAD').stdout.strip()
        self.plan = self.build_plan(head_sha=empty_head)
        self.write_plan()
        with self.assertRaisesRegex(SystemExit, 'not verified merged'):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')

        # Restore original legacy HEAD, test active/live lease and unclosed expired lease.
        self.command(self.legacy_path, 'git', 'reset', '--quiet', '--hard', self.legacy_head)
        self.plan = self.build_plan()
        self.write_plan()

        leases = self.target / '.subactor/leases'
        leases.mkdir(parents=True, exist_ok=True)
        lease_file = leases / 'chore-active.json'
        for lease_payload in (
            {'branchRef': ALGITEX_BRANCH, 'phase': 'editing', 'expiresAt': '2099-01-01T00:00:00Z'},
            {'worktreeId': Path(ALGITEX_WORKTREE).name, 'phase': 'released', 'expiresAt': '2099-01-01T00:00:00Z'},
            {'branchRef': ALGITEX_BRANCH, 'phase': 'editing', 'expiresAt': '2000-01-01T00:00:00Z'},
            {'branchRef': ALGITEX_BRANCH, 'phase': 'released', 'expiresAt': 'invalid'},
        ):
            lease_file.write_text(json.dumps(lease_payload), encoding='utf-8')
            with self.assertRaises(SystemExit):
                self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')

        # Released and expired lease does not falsely block.
        lease_file.write_text(json.dumps({
            'branchRef': ALGITEX_BRANCH, 'phase': 'released', 'expiresAt': '2000-01-01T00:00:00Z',
        }), encoding='utf-8')
        code, _ = self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.assertEqual(code, 1)
        lease_file.unlink()

        # mergeCommitSha not ancestor of primary HEAD must refuse.
        unmerged_main_side = self.command(
            self.target, 'git', 'commit-tree', f'{self.head}^{{tree}}', '-p', self.fork_base,
            '-m', 'Side commit not in main',
        ).stdout.strip()
        self.plan = self.build_plan(merge_sha=unmerged_main_side)
        self.write_plan()
        with self.assertRaisesRegex(SystemExit, 'not verified merged'):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')

        # headSha == baseSha must refuse.
        self.command(self.legacy_path, 'git', 'reset', '--quiet', '--hard', self.head)
        self.plan = self.build_plan(head_sha=self.head)
        self.write_plan()
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.command(self.legacy_path, 'git', 'reset', '--quiet', '--hard', self.legacy_head)

        # Locked or detached noncanonical worktree must refuse.
        self.plan = self.build_plan()
        self.write_plan()
        self.command(self.target, 'git', 'worktree', 'lock', str(self.legacy_path))
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.command(self.target, 'git', 'worktree', 'unlock', str(self.legacy_path))

        self.command(self.legacy_path, 'git', 'checkout', '--quiet', '--detach')
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.command(self.legacy_path, 'git', 'checkout', '--quiet', ALGITEX_BRANCH.removeprefix('refs/heads/'))

    def test_unknown_dirty_hidden_index_canonical_bypass_symlink_and_cli_rejections(self):
        # Extra undeclared noncanonical worktree refuses without deleting it.
        extra = self.target / '.worktrees/extra--unknown'
        self.command(self.target, 'git', 'worktree', 'add', '--quiet', '-b', 'chore/extra', str(extra), self.fork_base)
        with self.assertRaisesRegex(SystemExit, 'preserved canonical'):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.assertTrue(extra.is_dir())
        self.command(self.target, 'git', 'worktree', 'remove', str(extra))
        self.command(self.target, 'git', 'branch', '-D', 'chore/extra')

        # Dirty tracked file, untracked file, and assume-unchanged hidden flag all refuse without deletion.
        (self.legacy_path / 'src/mod.py').write_text('MODEL = "dirty"\n', encoding='utf-8')
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.assertEqual((self.legacy_path / 'src/mod.py').read_text(encoding='utf-8'), 'MODEL = "dirty"\n')
        self.command(self.legacy_path, 'git', 'checkout', '--', 'src/mod.py')

        untracked = self.legacy_path / 'scratch.txt'
        untracked.write_text('keep me\n', encoding='utf-8')
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.assertEqual(untracked.read_text(encoding='utf-8'), 'keep me\n')
        untracked.unlink()

        self.command(self.legacy_path, 'git', 'update-index', '--assume-unchanged', 'src/mod.py')
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.command(self.legacy_path, 'git', 'update-index', '--no-assume-unchanged', 'src/mod.py')

        # Symlinked plan, internal plan, duplicate keys, grantsWriterAuthority: true, bad authority.
        real_plan = self.base / 'real-plan.json'
        real_plan.write_bytes(self.plan_path.read_bytes())
        self.plan_path.unlink()
        self.plan_path.symlink_to(real_plan)
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.plan_path.unlink()
        real_plan.rename(self.plan_path)

        internal_plan = self.target / 'internal-plan.json'
        internal_plan.write_bytes(self.plan_path.read_bytes())
        with self.assertRaisesRegex(SystemExit, 'external'):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(internal_plan), '--check')
        internal_plan.unlink()

        raw_plan = self.plan_path.read_text(encoding='utf-8')
        self.plan_path.write_text(raw_plan[:-2] + ',"repository":"semcod/algitex"}\n', encoding='utf-8')
        with self.assertRaisesRegex(SystemExit, 'invalid bootstrap preserved worktree plan JSON'):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.write_plan()

        for mut in (
            {'grantsWriterAuthority': True},
            {'grantsPublicationAuthority': True},
            {'extraKey': 1},
        ):
            bad = {**self.plan, **mut}
            self.write_plan(bad)
            with self.assertRaises(SystemExit):
                self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')

        bad_auth = self.build_plan(authority='self-approved')
        self.write_plan(bad_auth)
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')

        # Canonical ticket/ worktree cannot bypass via preserved-worktree-plan.
        canon_wt = self.target / '.worktrees/ticket-003--foo'
        self.command(self.target, 'git', 'worktree', 'add', '--quiet', '-b', 'ticket/003-foo', str(canon_wt), self.fork_base)
        canon_plan = self.build_plan(
            worktree_path='.worktrees/ticket-003--foo',
            branch='refs/heads/ticket/003-foo',
            head_sha=self.fork_base,
        )
        self.write_plan(canon_plan)
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        self.command(self.target, 'git', 'worktree', 'remove', str(canon_wt))
        self.command(self.target, 'git', 'branch', '-D', 'ticket/003-foo')
        self.plan = self.build_plan()
        self.write_plan()

        # Symlinked worktree path component must refuse.
        real_worktrees = self.base / 'moved-worktrees'
        (self.target / '.worktrees').rename(real_worktrees)
        (self.target / '.worktrees').symlink_to(real_worktrees, target_is_directory=True)
        with self.assertRaises(SystemExit):
            self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check')
        (self.target / '.worktrees').unlink()
        real_worktrees.rename(self.target / '.worktrees')

        # CLI misuse: refused without first bootstrap / with refresh / with allocation-plan.
        for bad_cli in (
            ['--target-root', str(self.target), '--source-revision', self.revision,
             '--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check'],
            ['--target-root', str(self.target), '--source-revision', self.revision,
             '--refresh-bootstrap-receipt', '--bootstrap-preserved-worktree-plan', str(self.plan_path), '--upgrade'],
            ['--target-root', str(self.target), '--source-revision', self.revision,
             '--allocation-plan', '--bootstrap-preserved-worktree-plan', str(self.plan_path), '--check'],
        ):
            with self.assertRaises(SystemExit):
                with redirect_stdout(io.StringIO()):
                    self.adopter.main(bad_cli)

    def test_concurrent_drift_during_upgrade_and_allocation_refuses(self):
        # 1) Drift between --upgrade preflight check and atomic write.
        orig = self.adopter.bootstrap_preserved_worktrees_plan
        calls = 0

        def mutating_plan(target_root, external):
            nonlocal calls
            calls += 1
            res = orig(target_root, external)
            if calls == 1:
                (self.legacy_path / 'concurrent.txt').write_text('writer appeared\n', encoding='utf-8')
            return res

        with patch.object(self.adopter, 'bootstrap_preserved_worktrees_plan', side_effect=mutating_plan):
            with self.assertRaises(SystemExit):
                self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--upgrade')
        self.assertEqual((self.legacy_path / 'concurrent.txt').read_text(encoding='utf-8'), 'writer appeared\n')
        (self.legacy_path / 'concurrent.txt').unlink()

        # 2) Drift during bootstrap_owned_paths double observation.
        code, _ = self.run_adopt('--bootstrap-preserved-worktree-plan', str(self.plan_path), '--upgrade')
        self.assertEqual(code, 0)
        checksum = self.checkout_digest(self.target)
        res = self.command(
            self.target,
            sys.executable,
            '-c',
            (
                'import json, sys\n'
                'from pathlib import Path\n'
                'from unittest.mock import patch\n'
                'sys.path.insert(0, ".governance")\n'
                'import work_start_check as checker\n'
                'root = Path.cwd()\n'
                'manifest = json.loads((root / ".governance/manifest.json").read_text())\n'
                'orig_wt = checker.worktrees\n'
                'count = 0\n'
                'def observe(*args):\n'
                '    global count\n'
                '    count += 1\n'
                '    if count == 2:\n'
                '        (Path(sys.argv[2]) / "during_alloc.txt").write_text("late change")\n'
                '    return orig_wt(*args)\n'
                'with patch.object(checker, "worktrees", side_effect=observe):\n'
                '    try:\n'
                '        checker.bootstrap_owned_paths(root, manifest, sys.argv[1])\n'
                '    except checker.ObservationError:\n'
                '        assert count == 2\n'
                '    else:\n'
                '        raise AssertionError("concurrent noncanonical mutation accepted")\n'
            ),
            checksum,
            str(self.legacy_path),
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual((self.legacy_path / 'during_alloc.txt').read_text(encoding='utf-8'), 'late change')


class FreshPreservedNoncanonicalBootstrapTest(PreservedNoncanonicalBootstrapTest):
    fresh = True


if __name__ == '__main__':
    unittest.main()
