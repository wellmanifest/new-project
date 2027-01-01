#!/usr/bin/env python3
"""Read-only plan for an exact, merged scaffold migration. Apply is controller-only."""
import argparse
import hashlib
import json
import os
import re
import select
import stat
import subprocess
import tempfile
from pathlib import Path

import bootstrap_packaging_scope as scope

store, start = scope.store, scope.start
handoff = scope.sibling('owner_handoff')
require, encoded, sha, git = store.require, store.encoded, store.sha, start.git
LOCAL = 'refs/heads/main'
REMOTE = 'refs/remotes/origin/main'
SCHEMA = 'new-project.bootstrap-primary-reconciliation/v1'


def _root(path):
    path = Path(path).absolute()
    observed, primary, common = scope.allocation.context(path)
    require(path == observed == primary and common == primary / '.git', 'registered_primary_required')
    require(store._controller_root(primary)[0] == primary, 'local_controller_required')
    require(scope.raw(common / 'HEAD').strip() == b'ref: refs/heads/main'
            and git(path, 'symbolic-ref', 'HEAD').strip() == LOCAL, 'primary_branch_changed')
    scope.raw(common / 'index')
    require(not git(path, 'ls-files', '--unmerged') and
            git(path, 'config', '--bool', 'core.sparseCheckout', optional=True) != 'true\n',
            'complete_index_required')
    require(git(path, 'rev-parse', '--is-shallow-repository').strip() == 'false'
            and not git(path, 'for-each-ref', 'refs/replace'), 'complete_history_required')
    for name in ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'BISECT_LOG', 'rebase-apply',
                 'rebase-merge', 'sequencer', 'info/grafts', 'HEAD.lock', 'refs/heads/main.lock'):
        require(not os.path.lexists(common / name), 'git_operation_in_progress')
    return primary


def _tree(root, revision=None):
    rows = git(root, 'ls-tree', '-rz', revision) if revision else git(root, 'ls-files', '--stage', '-z')
    result = {}
    for entry in filter(None, rows.split('\0')):
        fields, path = entry.split('\t', 1)
        mode, middle, last = fields.split()
        require(mode in ('100644', '100755') and (middle == 'blob' if revision else last == '0')
                and path not in result, 'regular_stage_zero_files_required')
        result[path] = (mode, last if revision else middle)
    return result


def _file(root, name):
    """Compare raw Git bytes and executable bit even with filters or stale stat caches."""
    path = root / name
    require(not Path(name).is_absolute() and path.is_relative_to(root), 'invalid_path')
    require('..' not in path.parts and '.git' not in path.relative_to(root).parts, 'invalid_path')
    if not os.path.lexists(path):
        require(not any(p.is_symlink() for p in path.parents), 'unsafe_parent')
        return None
    data = scope.raw(path)
    mode = path.lstat().st_mode
    require(stat.S_ISREG(mode), 'regular_file_required')
    oid = hashlib.sha1(b'blob %d\0' % len(data) + data, usedforsecurity=False).hexdigest()
    return ('100755' if mode & stat.S_IXUSR else '100644', oid)


def _subject(root, worktree_id, base, merged, repository):
    match = store.WORKTREE_ID_RE.fullmatch(worktree_id)
    require(match, 'canonical_worktree_required')
    ticket, number, slug = match.groups()
    ref = f'refs/heads/ticket/{number}-{slug}'
    peer = root / '.worktrees' / worktree_id
    leases = {}
    for path in sorted((root / '.subactor/leases').glob('*.json')):
        raw = scope.raw(path)
        row = store.decode(raw)
        require(row.get('phase') == 'released' and row.get('publicationFrozen', False) is False
                and row.get('ownerSession') and (row.get('ownerActor') or row.get('owner'))
                and path.stem.startswith(str(row.get('ticketId')) + '--'), 'active_or_unknown_lease')
        if path.stem != worktree_id:
            require(row.get('ticketId') != ticket and row.get('branchRef') != ref
                    and row.get('worktreeId') != worktree_id, 'ambiguous_lease')
        leases[path.name] = sha(raw)
    lease = store.decode(scope.raw(root / '.subactor/leases' / (worktree_id + '.json')))
    require(lease['repositoryRef'] == repository and lease['headSha'] == base, 'lease_binding_changed')
    require(git(root, 'for-each-ref', '--format=%(refname)', f'refs/heads/ticket/{number}-*').splitlines()
            == [ref], 'ambiguous_ticket_ref')
    for name in (ref, LOCAL, REMOTE):
        require(git(root, 'symbolic-ref', '--quiet', name, optional=True) is None, 'indirect_ref')
    head = git(root, 'rev-parse', '--verify', ref).strip()
    entry = {'ticket': ticket, 'branch': ref, 'path': str(peer), 'headSha': head, 'workstream': 'governance'}
    require(start._is_released_canonical_lease(root, entry, 'main'), 'released_canonical_lease_required')
    worktrees = start.worktrees(root)
    require([w['worktree'] for w in worktrees if w.get('branch') == ref] == [str(peer)]
            and [w['worktree'] for w in worktrees if w.get('branch') == LOCAL] == [str(root)],
            'unique_registrations_required')
    require(not any('locked' in item or 'prunable' in item for item in worktrees), 'unsettled_registration')
    for item in worktrees[1:]:
        path = Path(item['worktree'])
        require(path.resolve() == path and path.parent == root / '.worktrees'
                and 'prunable' not in item and 'locked' not in item and start._peer_checkout_clean(path),
                'unsettled_peer')
        require(git(root, 'merge-base', item['HEAD'], merged).strip() == item['HEAD'],
                'unintegrated_peer')
    proof = start._verified_merged_terminal_receipt(peer, entry, 'main', merged)
    require(proof, 'verified_terminal_merge_required')
    record, registry, checksum = proof
    rows = store.activity._validate_registry(store.decode(scope.raw(registry)), store.activity.repository_ref(root))
    require([row for row in rows if row['ticket'] == ticket] == [record]
            and record['outcome'] == 'merged' and record['terminalSha'] == merged
            and re.fullmatch('receipt:github-pr:' + re.escape(repository) + ':[1-9][0-9]*', record['receiptRef']),
            'unique_repository_merge_required')
    require(git(root, 'rev-list', '--parents', '-1', merged).split() == [merged, base, head]
            and git(root, 'rev-parse', head + '^{tree}') == git(root, 'rev-parse', merged + '^{tree}'),
            'exact_merge_required')
    refs = git(root, 'for-each-ref', '--format=%(refname) %(objectname)', 'refs/heads').splitlines()
    return lease, {'ticket': ticket, 'worktreeId': worktree_id, 'branch': ref, 'headSha': head,
                       'leaseDigests': leases, 'terminalReceipt': record, 'registrySha256': checksum,
                       'peerSha256': sha(encoded(worktrees[1:])),
                       'branchSha256': sha(encoded([r for r in refs if not r.startswith(LOCAL + ' ')]))}


def _observe(root, worktree_id, *, resume=False, locked=False):
    root = _root(root)
    if not locked:
        require(not os.path.lexists(root / '.git/index.lock'), 'busy_index')
    repository = scope.allocation.repository(root)
    raw = scope.raw(root / scope.BOOTSTRAP_RECEIPT)
    receipt = store.decode(raw)
    base = receipt['baseSha']
    require(re.fullmatch('[a-f0-9]{40}', base) and receipt.get('bootstrapKind', 'legacy-scaffold')
            == 'legacy-scaffold', 'legacy_scaffold_required')
    current = git(root, 'rev-parse', '--verify', LOCAL).strip()
    merged = git(root, 'rev-parse', '--verify', REMOTE).strip()
    require(current == base or (resume and current == merged), 'primary_moved')
    start.validate_bootstrap_receipt(root, receipt, base, str(root / '.git'))
    lease, subject = _subject(root, worktree_id, base, merged, repository)
    for name in ('manifest.json', 'manifest.lock.json', 'package-manifest.json'):
        scope.raw(root / '.governance' / name)
    manifest = store.decode(scope.raw(root / '.governance/manifest.json'))
    files, managed = start.bootstrap_payload_files(root, manifest, receipt, base)
    start.verify_bootstrap_files(root, files, managed)
    prefix = 'project/' + subject['ticket'] + '/'
    intent_path = prefix + 'intent.json'
    intent = store.decode(git(root, 'show', merged + ':' + intent_path))
    require(intent.get('ticket') == subject['ticket'] and intent.get('workstream') == 'governance'
            and intent.get('schema') == 'new-project.intent/v3', 'wrong_adoption_ticket')
    scope.require_adoption_intent(intent, lease, base, receipt['sourceRevision'])
    old, new = _tree(root, base), _tree(root, merged)
    changed = {path for path in new if old.get(path) != new[path]}
    carriers = {prefix + 'README.md', intent_path}
    extras = changed - files.keys()
    require(old.keys() <= new.keys() and files.keys() <= new.keys() and carriers <= extras
            and not carriers.intersection(old) and extras - carriers <= scope.SUPPORTED_MARKERS
            and extras - carriers <= old.keys() and extras - carriers <= set(intent['allowedPaths']),
            'unexpected_merge_delta')
    require(all(new[path][0] == '100644' for path in extras)
            and all(old[path][0] == '100644' for path in extras - carriers), 'unexpected_auxiliary_mode')
    index = _tree(root)
    require(index == old or (resume and index == new), 'staged_changes')
    require(all(row.startswith('H ') for row in git(root, 'ls-files', '-v', '-z').split('\0') if row),
            'hidden_index_flags')
    others = set(filter(None, git(root, 'ls-files', '--others', '--exclude-standard', '-z').split('\0')))
    require(others <= (files.keys() | extras) - index.keys(), 'unrelated_untracked_files')
    pending = []
    for path, target in new.items():
        field = _file(root, path)
        if path in extras and field == old.get(path):
            pending.append(path)
        else:
            require(field == target and (resume or path not in extras), 'worktree_bytes_or_mode_changed')
    require(not pending or (current == base and index == old), 'inconsistent_recovery_state')
    require(current == base or index == new, 'incomplete_index')
    request = dict(schema=SCHEMA, repository=repository, primary=str(root), baseSha=base, targetSha=merged,
                   sourceRevision=receipt['sourceRevision'], bootstrapSha256=sha(raw), retained=files,
                   materialize=sorted(extras), grantsAuthority=False, **subject)
    return request, (current, index == new, pending)


def plan(primary, worktree_id):
    request, _ = _observe(primary, worktree_id)
    return {'request': request, 'requestDigest': sha(encoded(request)), 'readOnly': True}


def _authorize(request, descriptor, verifier):
    """The protected caller selects the verifier and supplies exclusive writer evidence."""
    raw, proof = handoff._authorization(store.decode(encoded(request)), descriptor, verifier)
    kind = proof.get('mergeAuthority')
    require(proof.get('exclusiveWriter') is True and proof.get('operation') == SCHEMA
            and proof.get('targetSha') == request['targetSha'] and proof.get('headSha') == request['headSha'],
            'independent_exact_operation_required')
    if kind == 'autonomous-validator-proof':
        require(proof.get('approvedHeadSha') == request['headSha']
                and isinstance(proof.get('independentReviewRef'), str) and proof['independentReviewRef'],
                'exact_independent_approval_required')
    else:
        require(kind == 'manual-owner-override' and proof.get('approvedHeadSha') is None
                and proof.get('independentReviewRef') is None, 'owner_merge_is_not_approval')
    return {'authorizationSha256': sha(raw), 'requestDigest': sha(encoded(request)),
                'verificationRef': proof['verificationRef'], 'mergeAuthority': kind,
                'independentReviewRef': proof.get('independentReviewRef')}


def _environment(index=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_NO_REPLACE_OBJECTS='1', GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0')
    if index is not None:
        env['GIT_INDEX_FILE'] = str(index)
    return env


def _git_effect(root, *args, index=None):
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True,
                          env=_environment(index), check=True, timeout=30).stdout


def _materialize(root, request, pending):
    old = _tree(root, request['baseSha'])
    new = _tree(root, request['targetSha'])
    for name in pending:
        path = root / name
        raw = _git_effect(root, 'cat-file', 'blob', new[name][1])
        with store.directory(path.parent, create=True) as (fd, verify):
            require(_file(root, name) == old.get(name), 'auxiliary_path_drift')
            verify()
            # Existing markers must still be the original, committed packaging bytes.
            # The original blob remains reachable at the immutable accepted base.
            store.atomic_at(fd, path.name, raw, exclusive=name not in old)
            verify()


def _advance(root, request):
    # Updating the checked-out branch locks HEAD implicitly. A second explicit
    # symref-verify in this transaction would be a duplicate update in Git.
    args = ['git', '-C', str(root), 'update-ref', '--stdin', '-m', 'Reconcile merged first adoption']
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          bufsize=0, env=_environment()) as process:
        def command(text, phase):
            process.stdin.write(text.encode())
            require(select.select([process.stdout], [], [], 30)[0]
                    and process.stdout.readline() == (phase + ': ok\n').encode(), 'ref_transaction_failed')

        try:
            command('start\n', 'start')
            command(f'verify {REMOTE} {request["targetSha"]}\n'
                    f'verify {request["branch"]} {request["headSha"]}\n'
                    f'update {LOCAL} {request["targetSha"]} {request["baseSha"]}\n'
                    'prepare\n', 'prepare')
            require(git(root, 'symbolic-ref', 'HEAD').strip() == LOCAL, 'branch_changed_at_commit')
            command('commit\n', 'commit')
        finally:
            # EOF before commit aborts the transaction and releases the locks.
            process.stdin.close()
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
        require(process.returncode == 0, 'ref_transaction_incomplete')


def _execute(root, request, authority, fd, verify, journal, replay):
    def observe():
        verify()
        actual, state = _observe(root, request['worktreeId'], resume=True, locked=True)
        require(encoded(request) == encoded(actual), 'observation_changed')
        return state

    current, ready, pending = observe()
    if current == request['targetSha']:
        require(replay, 'missing_recovery_journal')
        return 'already_reconciled'
    if not replay:
        require(not ready and sorted(pending) == request['materialize'], 'unexpected_recovery_state')
        store.atomic_at(fd, journal, encoded(authority), exclusive=True)
    if pending:
        _materialize(root, request, pending)
    if not ready:
        with tempfile.TemporaryDirectory(dir=root / '.git', prefix='bootstrap-index-') as folder:
            index = Path(folder) / 'index'
            _git_effect(root, 'read-tree', request['targetSha'], index=index)
            prepared = scope.raw(index)
            require(observe() == (request['baseSha'], False, []), 'index_precondition_changed')
            store.atomic_at(fd, 'index', prepared)
    require(observe() == (request['baseSha'], True, []), 'ref_precondition_changed')
    _advance(root, request)
    require(observe() == (request['targetSha'], True, []), 'reconciliation_incomplete')
    return 'reconciled'


def reconcile(primary, proposal, *, authorization_fd=None, verifier=None):
    """Trusted local controller entry point. Never select a verifier from the checkout."""
    root = _root(primary)
    request = store.decode(encoded(proposal['request']))
    digest = sha(encoded(request))
    require(proposal.get('readOnly') is True and proposal['requestDigest'] == digest and request['schema'] == SCHEMA
            and request['primary'] == str(root) and store.WORKTREE_ID_RE.fullmatch(request['worktreeId']),
            'invalid_plan_binding')
    authority = _authorize(request, authorization_fd, verifier)
    common = root / '.git'
    journal = 'new-project-bootstrap-' + digest + '.json'
    with scope.allocation.allocation_lock(common), store.directory(common) as (fd, verify_git), \
            store.directory(root / '.subactor/leases') as (leases, verify_leases), \
            store.lease_lock(leases, request['worktreeId'] + '.json', verify_leases) as verify_lease:
        replay = os.path.lexists(common / journal)
        if replay:
            require(store.read_at(fd, journal, private=True) == encoded(authority), 'different_recovery_authority')
        proposal_now, _ = _observe(root, request['worktreeId'], resume=replay)
        require(encoded(request) == encoded(proposal_now), 'plan_changed')
        require(_authorize(request, authorization_fd, verifier) == authority, 'authorization_changed')
        verify_git()
        verify_lease()
        lock = os.open('index.lock', os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            def verify():
                verify_git()
                verify_lease()
                require(os.path.samestat(os.fstat(lock), os.stat('index.lock', dir_fd=fd, follow_symlinks=False)),
                        'index_lock_changed')

            status = _execute(root, request, authority, fd, verify, journal, replay)
        finally:
            try:
                verify()
                os.unlink('index.lock', dir_fd=fd)
            finally:
                os.close(lock)
    return dict(authority, status=status, targetSha=request['targetSha'], grantsAuthority=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--primary', type=Path, required=True)
    parser.add_argument('--worktree-id', required=True)
    args = parser.parse_args()
    try:
        result = plan(args.primary, args.worktree_id)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, start.ObservationError,
            subprocess.SubprocessError) as error:
        parser.error('Cannot verify retained adoption (' + type(error).__name__ + ')')
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
