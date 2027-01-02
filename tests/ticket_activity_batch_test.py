"""Real Git histories exercise batch invalidation and invocation isolation."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import governance_check as gate
import ticket_activity as activity
import worktree_overlap_check as overlap

SOURCE = Path(__file__).resolve().parents[1]


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'repo'
        self.root.mkdir()
        self.git('init', '-q', '--initial-branch=main')
        self.git('config', 'user.name', 'activity-test')
        self.git('config', 'user.email', 'activity@example.invalid')
        self.git('remote', 'add', 'origin', 'https://example.invalid/shared.git')
        (self.root / 'governance').mkdir()
        shutil.copyfile(SOURCE / 'governance/ticket-activity.json', self.root / 'governance/ticket-activity.json')
        self.tickets = []
        for number in range(1, 41):
            directory = self.root / 'project' / f'ticket-{number:03}'
            directory.mkdir(parents=True)
            (directory / 'README.md').write_text('- **Status**: IN_PROGRESS\n')
            (directory / 'intent.json').write_text(json.dumps({'allowedPaths': [f'src/{number}.py']}))
            self.tickets.append(directory)
        self.git('add', '.')
        self.git('commit', '-qm', 'tickets')
        self.head = self.git('rev-parse', 'HEAD')
        (self.root / 'delivery').write_text('delivered')
        self.git('add', '.')
        self.git('commit', '-qm', 'integrate')
        self.terminal = self.git('rev-parse', 'HEAD')
        self.registry = activity.registry_path(self.root)
        self.registry.parent.mkdir(parents=True)
        self.registry.write_text(json.dumps({
            'schema': 'new-project.terminal-receipt-registry/v1',
            'repositoryRef': activity.repository_ref(self.root),
            'receipts': [dict(receiptRef=f'receipt:test/{t.name}', ticket=t.name,
                             outcome='merged', headSha=self.head, terminalSha=self.terminal,
                             targetBranch='main', occurredAt='2026-09-14T08:00:00Z') for t in self.tickets]}))

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), *args], text=True, stderr=subprocess.DEVNULL).strip()

    def resolve(self, index=0):
        return activity.resolve(self.root, self.tickets[index], {'IN_PROGRESS'})

    def _single_receipt(self, *, index_only=False):
        """One detached source, one newer base, and two ordinary receipts."""
        def deliver(index):
            (self.root / 'project/TICKETS.md').write_text(index)
            if not index_only:
                (self.root / 'payload.bin').write_bytes(b'\0binary\xff')
            self.git('add', '.')
            self.git('commit', '-qm', index)
            return self.git('rev-parse', 'HEAD')

        self.git('switch', '-qc', 'ticket/003-work', self.head)
        head = deliver('source index')
        self.git('switch', '-q', 'main')
        terminal = deliver('published index')
        data = json.loads(self.registry.read_text())
        data['receipts'][0]['terminalSha'] = self.head
        data['receipts'][2].update(headSha=head, terminalSha=terminal)
        self.registry.write_text(json.dumps(data))
        return head, terminal

    def _inspect_three(self):
        with activity.ActivityReadBatch(self.root):
            return [self.resolve(i) for i in range(3)]

    def test_single_rewrite_checks_binary_patch_and_reactivated_branch(self):
        self._single_receipt()
        plain = [self.resolve(i) for i in range(3)]
        self.assertEqual(self._inspect_three(), plain)
        self.assertEqual(plain[2].reason, 'verified-terminal')
        self.git('switch', '-q', 'ticket/003-work')
        self.git('commit', '--allow-empty', '-qm', 'more work')
        self.assertEqual(self._inspect_three(), [self.resolve(i) for i in range(3)])
        self.assertTrue(self._inspect_three()[2].active)

    def test_root_receipt_falls_back_to_the_full_history(self):
        head, _ = self._single_receipt()
        data = json.loads(self.registry.read_text())
        data['receipts'][2]['terminalSha'] = self.head  # The root has no parent.
        self.registry.write_text(json.dumps(data))
        ordinary = self.resolve(2)
        self.assertTrue(ordinary.active)
        with patch.object(activity, '_rebased_patch_series', wraps=activity._rebased_patch_series) as full:
            self.assertEqual(self._inspect_three()[2], ordinary)
        full.assert_called_once_with(self.root, head, self.head)

    def test_empty_patches_are_not_proof_even_when_both_indexes_changed(self):
        self._single_receipt(index_only=True)
        self.assertTrue(self.resolve(2).active)
        self.assertEqual(self._inspect_three()[2], self.resolve(2))

    def test_rewrite_parent_observation_must_be_repeated_on_exit(self):
        self._single_receipt()
        real = activity._run_git
        reads = []

        def change_on_reread(root, *args, **kwargs):
            result = real(root, *args, **kwargs)
            if '--no-walk=unsorted' in args:
                reads.append(args)
                if len(reads) == 2:
                    return ''
            return result

        with patch.object(activity, '_run_git', side_effect=change_on_reread):
            with self.assertRaisesRegex(activity.ActivityError, 'Git state changed'):
                self._inspect_three()
        self.assertEqual(len(reads), 2)
        self.assertEqual(reads[0], reads[1])
        self.assertIsNone(activity._READ_BATCH.get())
        self.assertFalse(self._inspect_three()[2].active)

    def test_paired_proof_rejects_failed_queries_and_unbound_patch_ids(self):
        head, terminal = self._single_receipt()
        real = subprocess.run
        digest = 'b' * 40
        wrong = f'{digest} {terminal}\n{digest} {head}\n'.encode()

        def run(args, **kw):
            if verb in args and (verb == 'patch-id' or '--no-walk=unsorted' in args):
                calls.append(args)
                return subprocess.CompletedProcess(args, code, output, b'')
            return real(args, **kw)

        for verb, code, output in (
            ('rev-list', 1, ''),
            ('rev-list', 0, f'{terminal} {self.terminal}\n{head} {self.head}\n'),
            ('rev-list', 0, f'{head} bad\n{terminal} {self.terminal}\n'),
            ('rev-list', 0, f'{head} {self.head}\n{terminal} bad\n'),
            ('show', 1, b''),
            ('patch-id', 1, wrong),
            ('patch-id', 0, wrong),
            ('patch-id', 0, f'bad {head}\nbad {terminal}\n'.encode()),
            ('patch-id', 0, f'{digest} {head}\nbad {terminal}\n'.encode()),
            ('patch-id', 0, f'{digest} {head}\n'.encode()),
        ):
            calls = []
            with self.subTest(verb=verb, code=code, output=output):
                with patch.object(activity.subprocess, 'run', side_effect=run):
                    self.assertTrue(self._inspect_three()[2].active)
                self.assertTrue(calls)

    def test_batch_parity_and_subprocess_bound(self):
        with patch.object(activity.subprocess, 'run', wraps=subprocess.run) as calls:
            ordinary = [self.resolve(i) for i in range(len(self.tickets))]
            baseline = calls.call_count
        with patch.object(activity.subprocess, 'run', wraps=subprocess.run) as calls:
            with activity.ActivityReadBatch(self.root):
                batched = [self.resolve(i) for i in range(len(self.tickets))]
            optimized = calls.call_count
        self.assertEqual(ordinary, batched)
        self.assertTrue(all(not r.active for r in batched))
        self.assertLess(optimized, baseline // 2, (baseline, optimized))
        print(f'activity subprocesses: standalone={baseline}, batch={optimized}, tickets={len(self.tickets)}')

    def assert_invalidated(self, mutate):
        with self.assertRaisesRegex(activity.ActivityError, 'changed'):
            with activity.ActivityReadBatch(self.root):
                self.assertFalse(self.resolve().active)
                mutate()
        self.assertIsNone(activity._READ_BATCH.get())

    def test_target_ref_changed(self):
        self.assert_invalidated(lambda: self.git('update-ref', 'refs/heads/main', self.head))
        self.assertTrue(self.resolve().active)

    def test_remote_target_appears(self):
        self.assert_invalidated(lambda: self.git('update-ref', 'refs/remotes/origin/main', self.head))

    def test_registry_changed(self):
        self.assert_invalidated(lambda: self.registry.write_text('{}'))
        with self.assertRaises(activity.ActivityError):
            self.resolve()

    def test_registry_created_after_absence(self):
        saved = self.registry.read_text()
        self.registry.unlink()
        with self.assertRaisesRegex(activity.ActivityError, 'changed'):
            with activity.ActivityReadBatch(self.root):
                self.assertTrue(self.resolve().active)
                self.registry.write_text(saved)

    def test_policy_changed(self):
        self.assert_invalidated(lambda: (self.root / 'governance/ticket-activity.json').write_text('{}'))

    def test_override_appears(self):
        self.assert_invalidated(lambda: (self.root / 'governance/ticket-activity.override.json').write_text('{}'))

    def test_projection_changed(self):
        self.assert_invalidated(lambda: (self.tickets[0] / 'README.md').write_text('- **Status**: BLOCKED\n'))

    def test_missing_projection_created(self):
        readme = self.tickets[0] / 'README.md'
        readme.unlink()
        self.assert_invalidated(lambda: readme.write_text('- **Status**: IN_PROGRESS\n'))

    def test_ticket_inventory_changed(self):
        self.assert_invalidated(lambda: (self.root / 'project/ticket-041').mkdir())

    def test_checkout_changed(self):
        self.assert_invalidated(lambda: self.git('switch', '-qc', 'another-branch'))

    def test_registry_repository_binding_still_enforced(self):
        self.assert_invalidated(lambda: self.git('remote', 'set-url', 'origin', 'https://example.invalid/other.git'))
        with self.assertRaises(activity.ActivityError):
            self.resolve()

    def test_next_invocation_observes_reactivated_ticket(self):
        batch = activity.ActivityReadBatch(self.root)
        with batch:
            self.assertFalse(self.resolve().active)
        self.assertEqual(batch.queries, {})
        self.assertEqual(batch.files, {})
        self.assertEqual(batch.ancestors, {})
        self.assertEqual(batch.derived, {})
        self.git('switch', '-qc', 'ticket/001-followup')
        (self.root / 'followup').write_text('new work')
        self.git('add', '.')
        self.git('commit', '-qm', 'reopen')
        with batch:
            self.assertTrue(self.resolve().active)

    def test_same_remote_independent_clone_has_no_shared_receipts(self):
        clone = Path(self.temp.name) / 'clone'
        self.git('clone', '-q', str(self.root), str(clone))
        subprocess.check_call(['git', '-C', str(clone), 'remote', 'set-url', 'origin', 'https://example.invalid/shared.git'])
        with activity.ActivityReadBatch(self.root):
            self.assertFalse(self.resolve().active)
            with self.assertRaisesRegex(activity.ActivityError, 'cross checkouts'):
                activity.resolve(clone, clone / 'project/ticket-001', {'IN_PROGRESS'})
            with activity.ActivityReadBatch(clone):
                self.assertTrue(activity.resolve(clone, clone / 'project/ticket-001', {'IN_PROGRESS'}).active)
            self.assertFalse(self.resolve().active)

    def test_ancestry_policy_rechecks_branch_object_ids(self):
        self.registry.unlink()
        policy = self.root / 'governance/ticket-activity.json'
        value = json.loads(policy.read_text())
        value['registry']['missingPolicy'] = 'git-ancestry'
        policy.write_text(json.dumps(value))
        self.git('branch', 'ticket/001-followup', self.head)
        self.assert_invalidated(lambda: self.git('update-ref', 'refs/heads/ticket/001-followup', self.terminal))

    def test_git_ancestry_batch_avoids_per_ticket_cat_file_and_ancestor_subprocesses(self):
        self.registry.unlink()
        policy = self.root / 'governance/ticket-activity.json'
        value = json.loads(policy.read_text())
        value['registry']['missingPolicy'] = 'git-ancestry'
        policy.write_text(json.dumps(value))
        self.git('branch', 'ticket/002-active', self.terminal)
        (self.root / 'extra').write_text('unmerged')
        self.git('switch', '-q', 'ticket/002-active')
        self.git('add', 'extra')
        self.git('commit', '-qm', 'unmerged ticket branch')
        self.git('switch', '-q', 'main')

        with patch.object(activity.subprocess, 'run', wraps=subprocess.run) as calls:
            ordinary = [self.resolve(i) for i in range(len(self.tickets))]
            baseline = calls.call_count
        with patch.object(activity.subprocess, 'run', wraps=subprocess.run) as calls:
            with activity.ActivityReadBatch(self.root):
                batched = [self.resolve(i) for i in range(len(self.tickets))]
            optimized = calls.call_count

        self.assertEqual(ordinary, batched)
        self.assertEqual([r.ticket for r in batched if r.active], ['ticket-002'])
        self.assertLessEqual(optimized, 20, (baseline, optimized))
        self.assertLess(optimized * 4, baseline, (baseline, optimized))

    def test_scoped_overlap_discovery_skips_unrelated_identity_ticket_scopes(self):
        workspace = Path(self.temp.name) / 'workspace'
        workspace.mkdir()
        target_repo = workspace / 'target'
        sibling_repo = workspace / 'sibling'
        shutil.copytree(self.root, target_repo)
        shutil.copytree(self.root, sibling_repo)
        subprocess.check_call(['git', '-C', str(target_repo), 'remote', 'set-url', 'origin', 'https://example.invalid/target.git'])
        subprocess.check_call(['git', '-C', str(sibling_repo), 'remote', 'set-url', 'origin', 'https://example.invalid/sibling.git'])
        (target_repo / 'dirty.txt').write_text('target edit\n')
        (sibling_repo / 'dirty.txt').write_text('sibling edit\n')

        only_identity = overlap.repository_identity(target_repo)
        with patch.object(overlap, 'ticket_scopes', wraps=overlap.ticket_scopes) as scope_calls:
            checkouts = overlap.discover_checkouts(workspace, overlap.DEFAULT_IGNORE, only_identity)
        self.assertEqual(len(checkouts), 2)
        self.assertEqual([call.args[0] for call in scope_calls.call_args_list], [target_repo.resolve()])

    def test_failed_batch_cannot_produce_clean_overlap_report(self):
        original = overlap.resolve_ticket_activity
        changed = False
        def mutate(*args, **kwargs):
            nonlocal changed
            result = original(*args, **kwargs)
            if not changed:
                self.registry.write_text('{}')
                changed = True
            return result
        with patch.object(overlap, 'active_statuses', return_value={'IN_PROGRESS'}), patch.object(overlap, 'resolve_ticket_activity', side_effect=mutate):
            _, errors = overlap.ticket_scopes(self.root)
        self.assertTrue(any('changed' in e for e in errors), errors)

    def test_transient_git_invalidation_retries_once_and_persistent_git_churn_fails_closed(self):
        original = overlap.resolve_ticket_activity
        flips = 0

        def transient_git_flip(*args, **kwargs):
            nonlocal flips
            result = original(*args, **kwargs)
            if flips == 0:
                self.git('update-ref', 'refs/remotes/origin/main', self.head)
                flips += 1
            return result

        with patch.object(overlap, 'active_statuses', return_value={'IN_PROGRESS'}), patch.object(
            overlap, 'resolve_ticket_activity', side_effect=transient_git_flip
        ):
            scopes, errors = overlap.ticket_scopes(self.root)
        self.assertEqual(errors, ())
        self.assertEqual(len(scopes), len(self.tickets))

        step = 0

        def persistent_git_flip(*args, **kwargs):
            nonlocal step
            result = original(*args, **kwargs)
            if args[1] == self.tickets[0]:
                target_sha = self.terminal if step % 2 == 0 else self.head
                self.git('update-ref', 'refs/remotes/origin/main', target_sha)
                step += 1
            return result

        with patch.object(overlap, 'active_statuses', return_value={'IN_PROGRESS'}), patch.object(
            overlap, 'resolve_ticket_activity', side_effect=persistent_git_flip
        ):
            _, persistent_errors = overlap.ticket_scopes(self.root)
        self.assertTrue(any('Git state changed during activity inspection; retry' in e for e in persistent_errors))

    def test_governance_gate_repeats_an_invalidated_inspection(self):
        records = [gate.TicketRecord(t, 'IN_PROGRESS', None, {}, None) for t in self.tickets]
        original, calls = gate.resolve_ticket_activity, []

        def flip(limit):
            def resolve(*args, **kwargs):
                result = original(*args, **kwargs)
                if args[1] == self.tickets[0]:
                    if len(calls) < limit:
                        target = self.head if len(calls) % 2 == 0 else self.terminal
                        self.git('update-ref', 'refs/remotes/origin/main', target)
                    calls.append(args[1])
                return result
            return resolve

        for limit, attempts, expected in ((0, 1, 0), (1, 2, 0), (99, 3, 1)):
            with self.subTest(changes=limit):
                calls.clear()
                self.git('update-ref', 'refs/remotes/origin/main', self.terminal)
                report = gate.Report(self.root)
                with patch.object(gate, 'resolve_ticket_activity', side_effect=flip(limit)):
                    active = gate.active_ticket_records(self.root, {}, records, report)
                self.assertEqual(len(calls), attempts)
                self.assertEqual([f.code for f in report.findings], [gate.TICKET_ACTIVITY_ERROR] * expected)
                if expected:
                    # Nothing from an invalidated inspection may retire a ticket.
                    self.assertEqual(active, records)

    def test_sibling_worktree_commit_does_not_invalidate_inspected_checkout_batch(self):
        sibling_a = Path(self.temp.name) / 'wt-099'
        sibling_b = Path(self.temp.name) / 'wt-100'
        self.git('worktree', 'add', '-q', '-b', 'ticket/099-sibling', str(sibling_a), 'main')

        # 1. Terminal-receipt mode: sibling commit + new sibling worktree mid-batch succeed.
        with activity.ActivityReadBatch(self.root):
            self.assertFalse(self.resolve(0).active)
            (sibling_a / 'sibling.txt').write_text('disjoint work\n')
            subprocess.check_call(['git', '-C', str(sibling_a), 'add', 'sibling.txt'])
            subprocess.check_call(['git', '-C', str(sibling_a), 'commit', '-qm', 'sibling commit 1'])
            self.git('worktree', 'add', '-q', '-b', 'ticket/100-sibling', str(sibling_b), 'main')

        # 2. git-ancestry mode: unconsulted sibling ticket commit mid-batch succeeds.
        self.registry.unlink()
        policy = self.root / 'governance/ticket-activity.json'
        value = json.loads(policy.read_text())
        value['registry']['missingPolicy'] = 'git-ancestry'
        policy.write_text(json.dumps(value))

        with activity.ActivityReadBatch(self.root):
            self.assertFalse(self.resolve(0).active)
            (sibling_b / 'sibling2.txt').write_text('more disjoint work\n')
            subprocess.check_call(['git', '-C', str(sibling_b), 'add', 'sibling2.txt'])
            subprocess.check_call(['git', '-C', str(sibling_b), 'commit', '-qm', 'sibling commit 2'])

        # 3. Mutating the inspected worktree's own registration (e.g. locking it) still invalidates.
        with self.assertRaisesRegex(activity.ActivityError, 'changed'):
            with activity.ActivityReadBatch(sibling_a):
                self.assertTrue(activity.resolve(sibling_a, sibling_a / 'project/ticket-001', {'IN_PROGRESS'}).active)
                self.git('worktree', 'lock', str(sibling_a))

    def merged_history_with_distinct_terminals(self):
        """One merge commit per ticket, plus an unmerged head and an unmerged terminal."""
        receipts = []
        for index, ticket in enumerate(self.tickets):
            branch = f'ticket/{index + 1:03}-work'
            self.git('switch', '-qc', branch, 'main')
            self.git('commit', '-q', '--allow-empty', '-m', f'{ticket.name} work')
            head = self.git('rev-parse', 'HEAD')
            self.git('switch', '-q', 'main')
            self.git('merge', '-q', '--no-ff', '-m', f'merge {ticket.name}', branch)
            self.git('branch', '-qD', branch)
            receipts.append([ticket.name, head, self.git('rev-parse', 'HEAD')])
        self.git('switch', '-qc', 'side', 'main')
        self.git('commit', '-q', '--allow-empty', '-m', 'unmerged side work')
        side = self.git('rev-parse', 'HEAD')
        self.git('switch', '-q', 'main')
        receipts[4][1] = side      # head never integrated: stays active
        receipts[6][2] = side      # terminal not on the target: stays active
        self.registry.write_text(json.dumps({
            'schema': 'new-project.terminal-receipt-registry/v1',
            'repositoryRef': activity.repository_ref(self.root),
            'receipts': [dict(receiptRef=f'receipt:test/{name}', ticket=name, outcome='merged',
                              headSha=head, terminalSha=terminal, targetBranch='main',
                              occurredAt='2026-09-14T08:00:00Z') for name, head, terminal in receipts]}))

    def test_distinct_terminal_receipts_share_one_graph_and_one_registry_validation(self):
        self.merged_history_with_distinct_terminals()
        with patch.object(activity.subprocess, 'run', wraps=subprocess.run) as calls:
            ordinary = [self.resolve(i) for i in range(len(self.tickets))]
            baseline = calls.call_count
        with patch.object(activity.subprocess, 'run', wraps=subprocess.run) as calls, \
                patch.object(activity, '_validate_registry', wraps=activity._validate_registry) as validations:
            with activity.ActivityReadBatch(self.root):
                batched = [self.resolve(i) for i in range(len(self.tickets))]
            optimized = calls.call_count
        self.assertEqual(ordinary, batched)
        self.assertEqual([r.ticket for r in batched if r.active], ['ticket-005', 'ticket-007'])
        self.assertEqual(validations.call_count, 1)
        # Every receipt has its own terminal commit. Ancestry is answered from
        # one topological graph read, and re-answered from one fresh read on
        # exit, instead of two merge-base processes per receipt and exit check.
        self.assertLess(optimized, len(self.tickets), (baseline, optimized))
        self.assertLess(optimized * 6, baseline, (baseline, optimized))
        print(f'distinct-terminal subprocesses: standalone={baseline}, batch={optimized}, tickets={len(self.tickets)}')

    def test_graph_ancestry_matches_merge_base_on_every_commit_pair(self):
        self.merged_history_with_distinct_terminals()
        self.git('switch', '-qc', 'criss', 'main~3')
        self.git('commit', '-q', '--allow-empty', '-m', 'criss')
        self.git('merge', '-q', '--no-ff', '-m', 'criss-cross', 'main~1')
        tip = self.git('rev-parse', 'HEAD')
        self.git('switch', '-q', 'main')
        graph = activity._run_graph(self.root, tip)
        commits = list(graph[1])[:30] + [self.git('rev-parse', 'side'), '0' * 40]
        for older in commits:
            for newer in commits:
                expected = activity._run_ancestor(self.root, older, newer)
                answer = activity._answer_from_graphs({tip: graph}, older, newer)
                if answer is not None:
                    self.assertEqual(answer, expected, (older, newer))
        self.assertFalse(activity._answer_from_graphs({'1' * 40: None}, self.head, '1' * 40))
        self.assertIsNone(activity._answer_from_graphs({tip: graph}, self.head, 'HEAD'))

    def test_linear_series_uses_single_parent_query_and_matches_exact_chain(self):
        self.git('switch', '-qc', 'linear-work', 'main')
        base = self.git('rev-parse', 'HEAD')
        commits = []
        for idx in range(4):
            (self.root / f'linear-{idx}.txt').write_text(f'step {idx}\n')
            self.git('add', f'linear-{idx}.txt')
            self.git('commit', '-qm', f'linear commit {idx}')
            commits.append(self.git('rev-parse', 'HEAD'))
        head = commits[-1]

        recorded = []
        orig_run_git = activity._run_git

        def spy_run_git(root, *args, **kwargs):
            recorded.append(args)
            return orig_run_git(root, *args, **kwargs)

        with patch.object(activity, '_run_git', side_effect=spy_run_git):
            standalone = activity._linear_series(self.root, base, head)
        self.assertEqual(standalone, commits)
        self.assertEqual(
            recorded,
            [('rev-list', '--reverse', '--ancestry-path', '--parents', f'{base}..{head}', '--')],
        )
        self.assertFalse(any(cmd[:2] == ('show', '-s') for cmd in recorded))

        batched_recorded = []

        def spy_batch_git(root, *args, **kwargs):
            batched_recorded.append(args)
            return orig_run_git(root, *args, **kwargs)

        with patch.object(activity, '_run_git', side_effect=spy_batch_git):
            with activity.ActivityReadBatch(self.root) as batch:
                batched = activity._linear_series(self.root, base, head)
                repeat = activity._linear_series(self.root, base, head)
                expected_key = (('rev-list', '--reverse', '--ancestry-path', '--parents', f'{base}..{head}', '--'), False)
                self.assertIn(expected_key, batch.queries)
        self.assertEqual(batched, commits)
        self.assertEqual(repeat, commits)
        rev_list_queries = [c for c in batched_recorded if c and c[0] == 'rev-list']
        # Once inside _linear_series (memoized on repeat), once during batch exit revalidation.
        self.assertEqual(len(rev_list_queries), 2)
        self.assertFalse(any(cmd[:2] == ('show', '-s') for cmd in batched_recorded))

    def test_linear_series_rejects_empty_disconnected_merges_and_non_sha_inputs(self):
        self.git('switch', '-qc', 'side-a', 'main')
        base = self.git('rev-parse', 'HEAD')
        (self.root / 'a1.txt').write_text('a1\n')
        self.git('add', 'a1.txt')
        self.git('commit', '-qm', 'a1')
        a1 = self.git('rev-parse', 'HEAD')

        self.git('switch', '-qc', 'side-b', base)
        (self.root / 'b1.txt').write_text('b1\n')
        self.git('add', 'b1.txt')
        self.git('commit', '-qm', 'b1')
        b1 = self.git('rev-parse', 'HEAD')

        # Merge commit at head and merge commit followed by a linear commit.
        self.git('switch', '-q', 'side-a')
        self.git('merge', '-q', '--no-ff', 'side-b', '-m', 'merge side-b')
        merge_head = self.git('rev-parse', 'HEAD')
        (self.root / 'after-merge.txt').write_text('after\n')
        self.git('add', 'after-merge.txt')
        self.git('commit', '-qm', 'after merge')
        after_merge = self.git('rev-parse', 'HEAD')

        self.assertIsNone(activity._linear_series(self.root, base, base))
        self.assertIsNone(activity._linear_series(self.root, a1, base))
        self.assertIsNone(activity._linear_series(self.root, a1, b1))
        self.assertIsNone(activity._linear_series(self.root, base, merge_head))
        self.assertIsNone(activity._linear_series(self.root, base, after_merge))

        # Non-SHA / short-SHA / flag-like inputs fail closed before invoking Git.
        with patch.object(activity, '_git', side_effect=AssertionError('unexpected _git call')):
            for bad in ('HEAD', a1[:12], '--parents', '0' * 39, 'z' * 40):
                self.assertIsNone(activity._linear_series(self.root, bad, a1))
                self.assertIsNone(activity._linear_series(self.root, base, bad))

    def test_linear_series_rejects_malformed_parent_outputs(self):
        base = 'a' * 40
        c1 = 'b' * 40
        head = 'c' * 40
        malformed_outputs = [
            f'{c1}\n{head} {c1}',                         # 0-parent root line
            f'{c1} {base} {"d" * 40}\n{head} {c1}',       # 2-parent merge line
            f'{c1} {"d" * 40}\n{head} {c1}',              # wrong parent / gap in chain
            f'{c1} {base}',                               # final commit != head
            f'{"z" * 40} {base}\n{head} {"z" * 40}',      # non-hex commit SHA
            f'{c1} {base}\n{c1} {c1}\n{head} {c1}',       # duplicate/cyclic commit
            f'{c1} {base}\n\n{head} {c1}',                # interior blank line
        ]
        for raw in malformed_outputs:
            with patch.object(activity, '_git', return_value=raw):
                self.assertIsNone(activity._linear_series(self.root, base, head), raw)

    def test_rebased_multi_commit_history_in_batch_and_revalidation(self):
        rebased_tickets = self.tickets[:4]
        receipts = []
        for idx, tdir in enumerate(rebased_tickets):
            branch = f'ticket/{idx + 1:03}-rebase'
            self.git('switch', '-qc', branch, 'main')
            orig_commits = []
            for step in range(3):
                (self.root / f'r-{idx}-{step}.txt').write_text(f'{idx}:{step}\n')
                self.git('add', f'r-{idx}-{step}.txt')
                self.git('commit', '-qm', f'{tdir.name} step {step}')
                orig_commits.append(self.git('rev-parse', 'HEAD'))
            head_sha = orig_commits[-1]

            self.git('switch', '-q', 'main')
            (self.root / f'advance-{idx}.txt').write_text(f'adv {idx}\n')
            self.git('add', f'advance-{idx}.txt')
            self.git('commit', '-qm', f'advance main {idx}')
            for sha in orig_commits:
                self.git('cherry-pick', sha)
            terminal_sha = self.git('rev-parse', 'HEAD')
            self.git('branch', '-qD', branch)
            receipts.append({
                'receiptRef': f'receipt:test/rebase/{tdir.name}',
                'ticket': tdir.name,
                'outcome': 'merged',
                'headSha': head_sha,
                'terminalSha': terminal_sha,
                'targetBranch': 'main',
                'occurredAt': '2026-09-14T09:00:00Z',
            })

        self.registry.write_text(json.dumps({
            'schema': 'new-project.terminal-receipt-registry/v1',
            'repositoryRef': activity.repository_ref(self.root),
            'receipts': receipts,
        }))

        standalone_calls = []
        orig_run_git = activity._run_git

        def count_standalone(root, *args, **kwargs):
            standalone_calls.append(args)
            return orig_run_git(root, *args, **kwargs)

        with patch.object(activity, '_run_git', side_effect=count_standalone):
            ordinary = [self.resolve(i) for i in range(len(rebased_tickets))]

        batch_calls = []

        def count_batch(root, *args, **kwargs):
            batch_calls.append(args)
            return orig_run_git(root, *args, **kwargs)

        with patch.object(activity, '_run_git', side_effect=count_batch):
            with activity.ActivityReadBatch(self.root) as batch:
                batched = [self.resolve(i) for i in range(len(rebased_tickets))]
                # Each rebased 3-commit range uses 1 original + 1 rebased rev-list --parents query (2 per ticket).
                linear_queries = [
                    q for (q, _) in batch.queries
                    if len(q) >= 4 and q[0] == 'rev-list' and '--ancestry-path' in q and '--parents' in q
                ]
                self.assertEqual(len(linear_queries), len(rebased_tickets) * 2)

        self.assertEqual(ordinary, batched)
        self.assertTrue(all(not r.active and r.authority == 'terminal-receipt' for r in batched))
        self.assertFalse(any(cmd[:2] == ('show', '-s') for cmd in standalone_calls))
        self.assertFalse(any(cmd[:2] == ('show', '-s') for cmd in batch_calls))

        # Tampering with a rebased commit of equal chain length fails patch-ID verification.
        self.git('switch', '-qc', 'ticket/001-tamper-src', self.head)
        (self.root / 'tamper-0.txt').write_text('orig 0\n')
        self.git('add', 'tamper-0.txt')
        self.git('commit', '-qm', 'tamper orig 0')
        orig0 = self.git('rev-parse', 'HEAD')
        (self.root / 'tamper-1.txt').write_text('orig 1\n')
        self.git('add', 'tamper-1.txt')
        self.git('commit', '-qm', 'tamper orig 1')
        orig_tamper_head = self.git('rev-parse', 'HEAD')

        self.git('switch', '-q', 'main')
        self.git('cherry-pick', orig0)
        (self.root / 'tamper-1.txt').write_text('tampered 1\n')
        self.git('add', 'tamper-1.txt')
        self.git('commit', '-qm', 'tampered second commit')
        tampered_terminal = self.git('rev-parse', 'HEAD')
        self.git('branch', '-qD', 'ticket/001-tamper-src')

        tampered_receipts = list(receipts)
        tampered_receipts[0] = dict(
            receipts[0],
            receiptRef='receipt:test/rebase/tampered',
            headSha=orig_tamper_head,
            terminalSha=tampered_terminal,
        )
        self.registry.write_text(json.dumps({
            'schema': 'new-project.terminal-receipt-registry/v1',
            'repositoryRef': activity.repository_ref(self.root),
            'receipts': tampered_receipts,
        }))
        self.assertTrue(self.resolve(0).active)

        # Mid-batch ref mutation on a consulted rebased receipt still invalidates on __exit__.
        with self.assertRaisesRegex(activity.ActivityError, 'changed'):
            with activity.ActivityReadBatch(self.root):
                self.assertFalse(self.resolve(1).active)
                self.git('update-ref', 'refs/heads/main', self.head)


if __name__ == '__main__':
    unittest.main()
