#!/usr/bin/env python3
"""Reconcile a first native adoption's intent and reservation under its current owner."""
from contextlib import nullcontext
from datetime import datetime, timezone
import argparse
import base64
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys


def sibling(name):
    path = Path(__file__).parent
    sys.path.insert(0, str(path))
    try:
        spec = importlib.util.spec_from_file_location('_packaging_scope_' + name, path / (name + '.py'))
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


store = sibling('terminal_lease_release')
start = sibling('work_start_check')
allocation = sibling('snapshot_allocation')
FIELDS = {'schema', 'requestId', 'ticket', 'headSha', 'paths', 'leaseRevision',
          'fencingToken', 'leaseSha256', 'intentSha256', 'bootstrapReceiptSha256'}
# Closed capability of this published controller. A target-owned contract and
# its rewritten hashes cannot introduce another executable source path.
SUPPORTED_MARKERS = frozenset({'pyproject.toml', 'package.json'})
ADOPTION_CONTROLS = frozenset({'.gitattributes', '.gitignore', 'CHANGELOG.md',
                               'VERSION', 'project.bat', 'project.sh'})
CHECKSUM_INVENTORY = 'SHA256SUMS'
SHA256SUMS_LINE = re.compile(r'^([0-9a-f]{64})  ([^\r\n\0]+)$')
CHECKSUM_REFRESH_FIELDS = (FIELDS - {'paths'}) | {'originalChecksumsSha256'}
BOOTSTRAP_RECEIPT = '.subactor/receipts/bootstrap-adoption.json'
# The same four carriers the pinned adopter's --bootstrap-native-adoption
# treats as committed native governance. Other tracked files under
# .governance/ (for example goal's delivery-events.jsonl) are not governance
# and must not turn a fresh base into an "existing governance" base (#715).
NATIVE_GOVERNANCE_CARRIERS = ('manifest.json', 'manifest.lock.json',
                              'manifest.base.json', 'package-manifest.json')


# Container prerequisites (#715 item 2): a first adoption must pin existing
# images (GOV-DOCKER-002) but no ticket owns those files yet. Only names that
# the installer-bound .governance/manifest.json declares under docker and that
# have a container file shape at the repository root can join the scope.
CONTAINER_FILE = re.compile(
    r'(?:Dockerfile(?:\.[A-Za-z0-9_-]+)?|[A-Za-z0-9_-]+\.Dockerfile'
    r'|(?:docker-)?compose(?:\.[A-Za-z0-9_-]+)?\.ya?ml)')


def container_prerequisites(root, files):
    """Return the manifest-declared container files this bootstrap may scope."""
    manifest_path = '.governance/manifest.json'
    manifest_raw = raw(root / manifest_path)
    require(files.get(manifest_path) == sha(manifest_raw), 'container_contract_unbound')
    docker = store.decode(manifest_raw).get('docker')
    require(isinstance(docker, dict), 'container_contract_invalid')
    names = set()
    for key in ('dockerfiles', 'composeFiles'):
        values = docker.get(key, [])
        require(isinstance(values, list) and all(isinstance(value, str) for value in values),
                'container_contract_invalid')
        names.update(value for value in values if CONTAINER_FILE.fullmatch(value))
    return names


def native_governance_at(root, revision):
    """Return whether *revision* commits any native governance carrier."""
    names = ['.governance/' + name for name in NATIVE_GOVERNANCE_CARRIERS]
    return bool(store.git(root, 'ls-tree', '--name-only', revision, '--', *names))
require, sha, encoded = store.require, store.sha, store.encoded


def raw(path):
    with store.directory(path.parent) as (fd, verify):
        value = store.read_at(fd, path.name, private=True)
        verify()
        return value


def request_value(path, primary, *, first_adoption=False):
    path = path.absolute()
    require(not path.is_relative_to(primary), 'request_must_be_external')
    request = store.decode(raw(path))
    fields = FIELDS | {'bootstrapDirtyDigest'} if first_adoption else FIELDS
    schema = ('new-project.bootstrap-adoption-scope/v1' if first_adoption
              else 'new-project.bootstrap-packaging-scope/v1')
    require(isinstance(request, dict) and set(request) == fields and request['schema'] == schema,
            'invalid_request')
    require(isinstance(request['requestId'], str)
            and re.fullmatch('[a-z0-9][a-z0-9.-]{0,95}', request['requestId']), 'invalid_request_id')
    require(isinstance(request['ticket'], str) and re.fullmatch('ticket-[0-9]{3,}', request['ticket']), 'invalid_ticket')
    digests = ['leaseSha256', 'intentSha256', 'bootstrapReceiptSha256']
    if first_adoption:
        digests.append('bootstrapDirtyDigest')
    for key in digests:
        require(isinstance(request[key], str) and re.fullmatch('[0-9a-f]{64}', request[key]), 'invalid_digest')
    require(isinstance(request['headSha'], str) and re.fullmatch('[0-9a-f]{40}', request['headSha']), 'invalid_head')
    require(all(type(request[k]) is int and request[k] > 0 for k in ('leaseRevision', 'fencingToken')), 'invalid_cas')
    paths = request['paths']
    require(isinstance(paths, list) and 0 < len(paths) <= 8
            and all(isinstance(p, str) and re.fullmatch('[A-Za-z0-9_.-]+', p)
                    and p not in {'.', '..'} for p in paths)
            and len(paths) == len(set(paths)), 'literal_unique_scope_paths_required')
    return request


def _git_bytes(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def parse_checksum_inventory(raw_bytes):
    require(isinstance(raw_bytes, (bytes, bytearray)) and raw_bytes
            and raw_bytes.endswith(b'\n') and b'\r' not in raw_bytes and b'\0' not in raw_bytes,
            'checksum_inventory_malformed')
    try:
        text = bytes(raw_bytes).decode('utf-8')
    except UnicodeDecodeError as error:
        raise ValueError('checksum_inventory_malformed') from error
    entries = []
    seen = set()
    for line in text.splitlines():
        match = SHA256SUMS_LINE.fullmatch(line)
        require(match is not None, 'checksum_inventory_malformed')
        digest, rel_path = match.group(1), match.group(2)
        parts = rel_path.split('/')
        require(rel_path and not rel_path.startswith('/') and '\\' not in rel_path
                and not any(c in rel_path for c in '*?[')
                and all(part not in {'', '.', '..'} for part in parts)
                and rel_path != CHECKSUM_INVENTORY
                and rel_path not in seen, 'checksum_inventory_malformed')
        seen.add(rel_path)
        entries.append((rel_path, digest))
    require(bool(entries), 'checksum_inventory_malformed')
    return entries


def committed_regular_blob(root, revision, rel_path):
    row = _git_bytes(root, 'ls-tree', '-z', revision, '--', rel_path)
    expected_suffix = b'\t' + rel_path.encode('utf-8') + b'\x00'
    require(row.startswith((b'100644 blob ', b'100755 blob ')) and row.endswith(expected_suffix),
            'committed_regular_checksum_entry_required')
    oid = row.split(b' ', 2)[2].split(b'\t', 1)[0].decode('ascii')
    return _git_bytes(root, 'cat-file', 'blob', oid)


def verify_base_checksum_inventory(root, head, adoption_paths):
    base_bytes = committed_regular_blob(root, head, CHECKSUM_INVENTORY)
    entries = parse_checksum_inventory(base_bytes)
    for rel_path, expected_digest in entries:
        actual_digest = sha(committed_regular_blob(root, head, rel_path))
        require(actual_digest == expected_digest, 'checksum_inventory_base_mismatch')
    require(any(rel_path in adoption_paths for rel_path, _ in entries),
            'checksum_inventory_not_affected_by_adoption')
    return base_bytes, entries


def _safe_repo_bytes(root, rel_path):
    current = root
    for part in rel_path.split('/'):
        current = current / part
        require(not current.is_symlink(), 'checksum_target_symlink_forbidden')
    return raw(current)


def pinned_packaging(root, primary, request, existing_allowed=(), *, allocation_sha):
    receipt_path = root / BOOTSTRAP_RECEIPT
    receipt_raw = raw(receipt_path)
    require(sha(receipt_raw) == request['bootstrapReceiptSha256'], 'bootstrap_receipt_changed')
    receipt = store.decode(receipt_raw)
    lock_raw = raw(root / '.governance/manifest.lock.json')
    lock = store.decode(lock_raw)
    standard = lock.get('standard', {})
    require(receipt.get('schema') == 'new-project.bootstrap-adoption/v1'
            and receipt.get('bootstrapKind') in {'legacy-scaffold', 'fresh'}
            and receipt.get('baseSha') == allocation_sha
            and receipt.get('commonGitDir') == store.git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir')
            and receipt.get('sourceRevision') == standard.get('sourceRevision')
            and standard.get('sourceRepository') == 'wellmanifest/new-project'
            and standard.get('publicationStatus') == 'published'
            and re.fullmatch('[0-9a-f]{40}', str(standard.get('sourceRevision', ''))), 'published_bootstrap_required')
    files = receipt.get('files', {})
    require(isinstance(files, dict) and files.get('.governance/manifest.lock.json') == sha(lock_raw), 'bootstrap_lock_changed')
    managed = lock.get('managedFiles')
    require(isinstance(managed, dict) and managed, 'managed_pin_required')
    for name, digest in managed.items():
        require(isinstance(name, str) and not Path(name).is_absolute()
                and '..' not in Path(name).parts, 'unsafe_managed_path')
        require(sha(raw(root / name)) == digest, 'managed_pin_drift')
    contract_path = '.governance/agent-hosts.json'
    contract_raw = raw(root / contract_path)
    require(files.get(contract_path) == sha(contract_raw)
            and managed.get(contract_path) == sha(contract_raw), 'packaging_contract_unbound')
    contract = store.decode(contract_raw).get('packaging', {})
    require(isinstance(contract, dict), 'packaging_contract_invalid')
    markers = {row.get('marker') for row in contract.values() if isinstance(row, dict)}
    allowed = markers & SUPPORTED_MARKERS
    if not set(request['paths']) <= allowed:
        # On an advanced base the only possible addition is SHA256SUMS.
        # Check the installer-bound original container contract, not the
        # ticket's editable, extended project manifest.
        source = primary if allocation_sha != request['headSha'] else root
        allowed = allowed | container_prerequisites(source, files)
    if CHECKSUM_INVENTORY in request['paths']:
        adoption_paths = (set(existing_allowed) | set(files) | (set(request['paths']) & allowed)) - {CHECKSUM_INVENTORY}
        verify_base_checksum_inventory(root, request['headSha'], adoption_paths)
        allowed = allowed | {CHECKSUM_INVENTORY}
    require(set(request['paths']) <= allowed, 'path_is_not_published_packaging_marker')
    if receipt['bootstrapKind'] == 'legacy-scaffold':
        start.bootstrap_scaffold_at_head(root, request['headSha'])
    else:
        require(not native_governance_at(root, request['headSha']), 'fresh_base_has_governance')
    for name in request['paths']:
        content = raw(root / name)
        row = store.git(root, 'ls-tree', request['headSha'], '--', name)
        require(row.startswith(('100644 blob ', '100755 blob ')) and row.endswith('\t' + name), 'committed_regular_marker_required')
        require(store.git(root, 'hash-object', '--no-filters', '--', name)
                == row.split()[2], 'packaging_source_changed')
        require(store.git(root, 'diff', 'HEAD', '--', name) == '', 'packaging_index_or_mode_changed')
        require(content == raw(root / name), 'packaging_observation_changed')
    return standard['sourceRevision']


def _live_owner(root, primary, request, lease_raw, intent_raw, actor, session):
    lease, intent = store.decode(lease_raw), store.decode(intent_raw)
    require(sha(lease_raw) == request['leaseSha256'] and sha(intent_raw) == request['intentSha256'], 'scope_cas_changed')
    require(not store.canonical.validate_lease(lease), 'invalid_canonical_lease')
    require((lease['ownerActor'], lease['ownerSession']) == (actor, session), 'current_owner_required')
    require((lease['leaseRevision'], lease['fencingToken'])
            == (request['leaseRevision'], request['fencingToken']), 'stale_fencing')
    require(lease['phase'] in {'claimed', 'editing', 'validating'} and not lease['publicationFrozen'], 'inactive_or_frozen_lease')
    now = datetime.now(timezone.utc)
    issued, heartbeat, expiry = (datetime.fromisoformat(lease[k].replace('Z', '+00:00'))
                                 for k in ('issuedAt', 'heartbeatAt', 'expiresAt'))
    require(issued <= heartbeat <= now < expiry, 'live_owner_required')
    require(root.name == lease['worktreeId'] and lease['ticketId'] == request['ticket']
            and lease['workstream'] == intent.get('workstream') == 'governance'
            and intent.get('ticket') == request['ticket']
            and intent.get('schema') == 'new-project.intent/v3', 'ticket_scope_mismatch')
    match = store.WORKTREE_ID_RE.fullmatch(root.name)
    require(match is not None and match[1] == request['ticket'], 'canonical_worktree_required')
    branch = 'refs/heads/ticket/' + match[2] + '-' + match[3]
    require(lease['branchRef'] == branch
            and store.git(root, 'symbolic-ref', 'HEAD') == branch
            and store.git(root, 'rev-parse', 'HEAD') == request['headSha'], 'branch_or_head_changed')
    accepted = store._accepted_repositories(primary)
    require(lease['repositoryRef'] in accepted, 'repository_binding_mismatch')
    old_paths = intent.get('allowedPaths')
    require(isinstance(old_paths, list) and start.digest(old_paths) == lease['scopeHash'], 'intent_scope_unbound')
    return lease, intent


def live_scope_subject(root, primary, request, lease_raw, intent_raw, actor, session):
    lease, intent = _live_owner(root, primary, request, lease_raw, intent_raw, actor, session)
    _check_packaging_base(root, primary, lease, request)
    old_paths = intent['allowedPaths']
    require(not set(request['paths']) & set(old_paths)
            and not any(start.path_ignored(p, tuple(intent.get('forbiddenPaths', []))) for p in request['paths']), 'path_already_owned_or_forbidden')
    return lease, intent


def require_adoption_intent(intent, lease, head, revision):
    delivery = intent.get('delivery')
    require(isinstance(delivery, dict) and delivery.get('acceptedBaseSha') == head
            and delivery.get('targetBranch') == lease['targetBranch']
            and delivery.get('standardAdoption') == {'sourceRepository': 'wellmanifest/new-project',
                    'fromRevision': None, 'toRevision': revision}, 'initial_adoption_intent_required')


def extend_scope(lease, intent, request, actor, stamp, authority):
    intent['allowedPaths'].extend(request['paths'])
    command = {'schema': store.canonical.REQUEST_SCHEMA, 'requestId': request['requestId'] + '-scope',
               'leaseId': lease['leaseId'], 'action': 'heartbeat', 'expectedRevision': lease['leaseRevision'],
               'expectedFencingToken': lease['fencingToken'], 'expectedPhase': lease['phase'],
               'requestedBy': actor, 'idempotencyKey': request['requestId'] + ':scope',
               'targetHeadSha': request['headSha'], 'replacementReceiptRef': None,
               'authorityRef': authority, 'requestedAt': stamp}
    receipt, errors = store.canonical.evaluate_transition(lease, command)
    require(not errors, 'scope_transition_refused')
    lease.update(scopeHash=start.digest(intent['allowedPaths']), leaseRevision=receipt['leaseRevision'],
                 fencingToken=receipt['fencingToken'], heartbeatAt=stamp,
                 previousReceiptRef=receipt['receiptRef'], eventSequence=lease['eventSequence'] + 1)
    require(not store.canonical.validate_lease(lease), 'invalid_amended_lease')
    return encoded(lease), encoded(intent), receipt


def _require_uncontested_scope(root, primary, ticket, head, paths, *, error_code):
    non_sums = [p for p in paths if p != CHECKSUM_INVENTORY]
    report = start.inspect(root, 'governance', non_sums or ['.governance/manifest.json'])
    require(not report.get('diagnostic'), error_code)
    if non_sums:
        require(all(
            b['path'] == str(root) and b['ticket'] == ticket and b['reason'] == 'scope-reservation'
            for b in report['blockers']), error_code)
    if CHECKSUM_INVENTORY in paths:
        for entry in report.get('worktrees', []):
            if entry.get('path') == str(root):
                continue
            if (
                (entry.get('active') and start.path_ignored(CHECKSUM_INVENTORY, tuple(entry.get('allowedPaths', []))))
                or CHECKSUM_INVENTORY in entry.get('allDirtyPaths', [])
                or CHECKSUM_INVENTORY in entry.get('dirtyPaths', [])
            ):
                raise PermissionError(error_code)
        for branch in report.get('uncheckedBranches', []):
            branch_head = branch.get('headSha')
            if branch_head and store.git(
                primary, 'diff', '--name-only', f'{head}..{branch_head}', '--', CHECKSUM_INVENTORY, check=False
            ):
                raise PermissionError(error_code)


def transaction(root, primary, request, lease_raw, intent_raw, actor, session, stamp):
    lease, intent = live_scope_subject(root, primary, request, lease_raw, intent_raw, actor, session)
    revision = pinned_packaging(root, primary, request, existing_allowed=intent['allowedPaths'],
                                allocation_sha=lease['headSha'])
    require_adoption_intent(intent, lease, request['headSha'], revision)
    _require_uncontested_scope(root, primary, request['ticket'], request['headSha'], request['paths'],
                               error_code='packaging_scope_contested')
    return extend_scope(lease, intent, request, actor, stamp, 'policy:explicit-bootstrap-packaging-scope')


def first_adoption_transaction(root, primary, request, lease_raw, intent_raw, actor, session, stamp):
    lease, intent = live_scope_subject(root, primary, request, lease_raw, intent_raw, actor, session)
    head = request['headSha']
    paths = set(request['paths'])
    require(paths <= ADOPTION_CONTROLS, 'path_is_not_a_bootstrap_control')
    require(lease['pullRequest'] is None and lease['validatorRunId'] is None, 'publication_already_started')
    require(store.git(primary, 'rev-parse', 'HEAD') == head
            and store.git(primary, 'symbolic-ref', 'HEAD') == 'refs/heads/' + lease['targetBranch'],
            'bootstrap_primary_changed')
    registrations = start.worktrees(primary)
    require(all(set(item) == {'worktree', 'HEAD', 'branch'} for item in registrations)
            and {item['worktree'] for item in registrations} == {str(primary), str(root)}
            and store.git(primary, 'for-each-ref', '--format=%(refname)', 'refs/heads/ticket/') == lease['branchRef'],
            'bootstrap_requires_a_single_local_ticket')
    for checkout in (primary, root):
        flags = store.git(checkout, 'ls-files', '-v', '-z').split('\0')
        require(all(not entry or entry.startswith('H ') for entry in flags), 'bootstrap_hidden_index_paths')
    carrier = f"project/{request['ticket']}/"
    metadata = {carrier + 'README.md', carrier + 'intent.json'}
    _, _, ticket_dirty = start.dirty_observation(root)
    require(set(ticket_dirty) <= metadata,
            'bootstrap_ticket_already_has_material_changes')
    _, dirty_digest, dirty = start.dirty_observation(primary)
    require(dirty_digest == request['bootstrapDirtyDigest'], 'bootstrap_primary_dirty_digest_changed')
    receipt_bytes = raw(primary / BOOTSTRAP_RECEIPT)
    require(sha(receipt_bytes) == request['bootstrapReceiptSha256'], 'bootstrap_receipt_changed')
    receipt = store.decode(receipt_bytes)
    require(receipt.get('bootstrapKind') in {'fresh', 'legacy-scaffold'}, 'first_adoption_bootstrap_receipt_required')
    common = store.git(primary, 'rev-parse', '--path-format=absolute', '--git-common-dir')
    start.validate_bootstrap_receipt(primary, receipt, head, common)
    manifest = store.decode(raw(primary / '.governance/manifest.json'))
    allocation_policy = store.decode(raw(primary / '.governance/ticket-allocation.json'))
    require(allocation_policy.get('mode') == 'local-single-clone'
            and store.git(primary, 'config', '--get', 'new-project.ticketStorage', check=False) in {'', 'files'},
            'local_file_allocation_required')
    files, managed = start.bootstrap_payload_files(primary, manifest, receipt, head)
    require(paths <= set(dirty) <= files.keys(), 'bootstrap_delta_contains_unowned_paths')
    start.verify_bootstrap_files(primary, files, managed)
    lock = store.decode(raw(primary / '.governance/manifest.lock.json'))
    revision = receipt.get('sourceRevision')
    require(lock['standard'].get('sourceRepository') == 'wellmanifest/new-project'
            and isinstance(revision, str) and re.fullmatch('[a-f0-9]{40}', revision),
            'published_bootstrap_required')
    require_adoption_intent(intent, lease, head, revision)
    require(not any(start.path_ignored(path, tuple(intent['allowedPaths'])) for path in paths),
            'path_already_covered')
    seeds = paths - {'.gitattributes', '.gitignore'}
    require(not seeds or not store.git(primary, 'ls-tree', head, '--', *sorted(seeds)),
            'bootstrap_seed_already_exists_in_base')
    return extend_scope(lease, intent, request, actor, stamp, 'policy:explicit-first-adoption-scope')


def checksum_refresh_request_value(path, primary):
    path = path.absolute()
    require(not path.is_relative_to(primary), 'request_must_be_external')
    request = store.decode(raw(path))
    require(isinstance(request, dict) and set(request) == CHECKSUM_REFRESH_FIELDS
            and request['schema'] == 'new-project.bootstrap-checksum-refresh/v1', 'invalid_request')
    require(isinstance(request['requestId'], str)
            and re.fullmatch('[a-z0-9][a-z0-9.-]{0,95}', request['requestId']), 'invalid_request_id')
    require(isinstance(request['ticket'], str) and re.fullmatch('ticket-[0-9]{3,}', request['ticket']), 'invalid_ticket')
    for key in ('leaseSha256', 'intentSha256', 'bootstrapReceiptSha256', 'originalChecksumsSha256'):
        require(isinstance(request[key], str) and re.fullmatch('[0-9a-f]{64}', request[key]), 'invalid_digest')
    require(isinstance(request['headSha'], str) and re.fullmatch('[0-9a-f]{40}', request['headSha']), 'invalid_head')
    require(all(type(request[k]) is int and request[k] > 0 for k in ('leaseRevision', 'fencingToken')), 'invalid_cas')
    return request


def checksum_refresh_transaction(root, primary, request, lease_raw, intent_raw, actor, session, stamp):
    lease, intent = _live_owner(root, primary, request, lease_raw, intent_raw, actor, session)
    _check_packaging_base(root, primary, lease, request)
    old_paths = intent['allowedPaths']
    require(CHECKSUM_INVENTORY in old_paths, 'checksum_inventory_not_in_scope')
    receipt_raw = raw(root / BOOTSTRAP_RECEIPT)
    require(sha(receipt_raw) == request['bootstrapReceiptSha256'], 'bootstrap_receipt_changed')
    receipt = store.decode(receipt_raw)
    lock_raw = raw(root / '.governance/manifest.lock.json')
    lock = store.decode(lock_raw)
    standard = lock.get('standard', {})
    require(receipt.get('schema') == 'new-project.bootstrap-adoption/v1'
            and receipt.get('bootstrapKind') in {'legacy-scaffold', 'fresh'}
            and receipt.get('baseSha') == lease['headSha']
            and receipt.get('commonGitDir') == store.git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir')
            and receipt.get('sourceRevision') == standard.get('sourceRevision')
            and standard.get('sourceRepository') == 'wellmanifest/new-project'
            and standard.get('publicationStatus') == 'published'
            and re.fullmatch('[0-9a-f]{40}', str(standard.get('sourceRevision', ''))), 'published_bootstrap_required')
    files = receipt.get('files', {})
    require(isinstance(files, dict) and files.get('.governance/manifest.lock.json') == sha(lock_raw), 'bootstrap_lock_changed')
    managed = lock.get('managedFiles')
    require(isinstance(managed, dict) and managed, 'managed_pin_required')
    for name, digest in managed.items():
        require(isinstance(name, str) and not Path(name).is_absolute()
                and '..' not in Path(name).parts, 'unsafe_managed_path')
        require(sha(raw(root / name)) == digest, 'managed_pin_drift')
    if receipt['bootstrapKind'] == 'legacy-scaffold':
        start.bootstrap_scaffold_at_head(root, request['headSha'])
    else:
        require(not native_governance_at(root, request['headSha']), 'fresh_base_has_governance')
    require_adoption_intent(intent, lease, request['headSha'], standard['sourceRevision'])
    _require_uncontested_scope(root, primary, request['ticket'], request['headSha'], [CHECKSUM_INVENTORY],
                               error_code='checksum_scope_contested')
    adoption_paths = (set(old_paths) | set(files)) - {CHECKSUM_INVENTORY}
    base_bytes, base_entries = verify_base_checksum_inventory(root, request['headSha'], adoption_paths)
    require(sha(base_bytes) == request['originalChecksumsSha256'], 'original_checksums_mismatch')
    updated = []
    for rel_path, base_digest in base_entries:
        current_digest = sha(_safe_repo_bytes(root, rel_path))
        if rel_path not in adoption_paths:
            require(current_digest == base_digest, 'unrelated_checksum_target_changed')
            updated.append((rel_path, base_digest))
        else:
            updated.append((rel_path, current_digest))
    refreshed_bytes = ''.join(f'{digest}  {rel_path}\n' for rel_path, digest in updated).encode('utf-8')
    require(refreshed_bytes != base_bytes, 'no_adoption_checksum_changed')
    command = {'schema': store.canonical.REQUEST_SCHEMA, 'requestId': request['requestId'] + '-checksums',
               'leaseId': lease['leaseId'], 'action': 'heartbeat', 'expectedRevision': lease['leaseRevision'],
               'expectedFencingToken': lease['fencingToken'], 'expectedPhase': lease['phase'],
               'requestedBy': actor, 'idempotencyKey': request['requestId'] + ':checksums',
               'targetHeadSha': request['headSha'], 'replacementReceiptRef': None,
               'authorityRef': 'policy:explicit-bootstrap-checksum-refresh', 'requestedAt': stamp}
    receipt_tx, errors = store.canonical.evaluate_transition(lease, command)
    require(not errors, 'checksum_transition_refused')
    lease.update(leaseRevision=receipt_tx['leaseRevision'], fencingToken=receipt_tx['fencingToken'],
                 heartbeatAt=stamp, previousReceiptRef=receipt_tx['receiptRef'],
                 eventSequence=lease['eventSequence'] + 1)
    require(not store.canonical.validate_lease(lease), 'invalid_amended_lease')
    return encoded(lease), base_bytes, refreshed_bytes, receipt_tx


def amend_checksum_refresh(root, request_path, actor, session, *, apply=False):
    root = Path(root).absolute()
    registrations = start.worktrees(root)
    _, primary, common = allocation.context(root)
    require(root == root.resolve() == primary / '.worktrees' / root.name
            and any(row['worktree'] == str(root) for row in registrations), 'canonical_registered_checkout_required')
    request = checksum_refresh_request_value(Path(request_path), primary)
    request_digest = sha(encoded({'request': request, 'actor': actor, 'session': session}))
    operation = 'bootstrap-checksum-refresh'
    journal_dir = primary / '.subactor/receipts' / operation
    journal_name = request['requestId'] + '.json'
    lease_name = root.name + '.json'
    intent_dir = root / 'project' / request['ticket']
    with (allocation.allocation_lock(common) if apply else nullcontext()), \
            store.directory(primary / '.subactor/leases') as (lfd, verify_lease), \
            store.directory(intent_dir) as (ifd, verify_intent), \
            store.directory(root) as (rfd, verify_root):
        with (store.lease_lock(lfd, lease_name, verify_lease) if apply else nullcontext(verify_lease)) as verify:
            current_lease = store.read_at(lfd, lease_name, private=True)
            current_intent = store.read_at(ifd, 'intent.json', private=True)
            current_sums = store.read_at(rfd, CHECKSUM_INVENTORY, private=True)
            saved = None
            try:
                saved = store.decode(raw(journal_dir / (journal_name + '.prepared')))
            except FileNotFoundError:
                pass
            if saved is not None:
                require(saved.get('requestSha256') == request_digest, 'request_identity_reused')
                before_lease = base64.b64decode(saved['beforeLease'], validate=True)
                before_intent = base64.b64decode(saved['beforeIntent'], validate=True)
                stamp = saved['stamp']
            else:
                before_lease, before_intent = current_lease, current_intent
                stamp = datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')
            after_lease, base_sums, refreshed_sums, transition = checksum_refresh_transaction(
                root, primary, request, before_lease, before_intent, actor, session, stamp)
            require(current_sums in (base_sums, refreshed_sums), 'checksum_inventory_unexpected_delta')
            record = {'schema': f'new-project.{operation}-receipt/v1',
                      'requestSha256': request_digest, 'stamp': stamp,
                      'beforeLease': base64.b64encode(before_lease).decode(),
                      'beforeIntent': base64.b64encode(before_intent).decode(),
                      'beforeChecksumsSha256': sha(base_sums),
                      'afterLeaseSha256': sha(after_lease),
                      'afterChecksumsSha256': sha(refreshed_sums),
                      'transition': transition}
            require(saved is None or saved == record, 'prepared_transaction_changed')
            require(current_intent == before_intent and current_lease in (before_lease, after_lease),
                    'partial_transaction_changed')
            if not apply:
                return {'status': 'planned', 'path': CHECKSUM_INVENTORY,
                        'beforeChecksumsSha256': sha(base_sums),
                        'afterChecksumsSha256': sha(refreshed_sums),
                        'grantsAuthority': False}
            with store.directory(journal_dir, create=True) as (jfd, verify_journal):
                if saved is None:
                    store.atomic_at(jfd, journal_name + '.prepared', encoded(record), exclusive=True)
                require(checksum_refresh_transaction(root, primary, request, before_lease, before_intent,
                                                     actor, session, stamp)
                        == (after_lease, base_sums, refreshed_sums, transition), 'scope_observation_changed')
                verify(); verify_intent(); verify_root(); verify_journal()
                require(store.read_at(lfd, lease_name, private=True) == current_lease
                        and store.read_at(ifd, 'intent.json', private=True) == current_intent
                        and store.read_at(rfd, CHECKSUM_INVENTORY, private=True) == current_sums,
                        'scope_cas_changed')
                require(store.git(root, 'rev-parse', 'HEAD') == request['headSha'], 'head_changed_before_apply')
                if current_lease == before_lease:
                    store.atomic_at(lfd, lease_name, after_lease)
                if current_sums == base_sums:
                    store.atomic_at(rfd, CHECKSUM_INVENTORY, refreshed_sums)
                require(store.read_at(lfd, lease_name, private=True) == after_lease
                        and store.read_at(rfd, CHECKSUM_INVENTORY, private=True) == refreshed_sums,
                        'applied_checksums_changed')
                verify(); verify_intent(); verify_root(); verify_journal()
                try:
                    require(store.read_at(jfd, journal_name) == encoded(record), 'completed_receipt_changed')
                except FileNotFoundError:
                    store.atomic_at(jfd, journal_name, encoded(record), exclusive=True)
            lease = store.decode(after_lease)
            return {'status': 'refreshed', 'ticket': request['ticket'], 'worktreePath': str(root),
                    'receipt': str(journal_dir / journal_name), 'path': CHECKSUM_INVENTORY,
                    'beforeChecksumsSha256': sha(base_sums),
                    'afterChecksumsSha256': sha(refreshed_sums),
                    'leaseRevision': lease['leaseRevision'], 'fencingToken': lease['fencingToken'],
                    'expiresAt': lease['expiresAt'], 'grantsEditAuthority': False, 'grantsMergeAuthority': False,
                    'writerEnvironment': {'NEW_PROJECT_WRITER_ACTOR': actor, 'NEW_PROJECT_WRITER_SESSION': session,
                        'NEW_PROJECT_LEASE_REVISION': str(lease['leaseRevision']),
                        'NEW_PROJECT_FENCING_TOKEN': str(lease['fencingToken'])}}


def amend(root, request_path, actor, session, *, apply=False):
    return apply_scope_transaction(root, request_path, actor, session, apply=apply,
                                   operation='bootstrap-packaging-scope',
                                   load_request=request_value, derive=transaction)


def amend_first_adoption(root, request_path, actor, session, *, apply=False):
    return apply_scope_transaction(root, request_path, actor, session, apply=apply,
                                   operation='bootstrap-adoption-scope',
                                   load_request=lambda path, primary: request_value(path, primary, first_adoption=True),
                                   derive=first_adoption_transaction)


def apply_scope_transaction(root, request_path, actor, session, *, apply, operation, load_request, derive):
    root = Path(root).absolute()
    registrations = start.worktrees(root)
    _, primary, common = allocation.context(root)
    require(root == root.resolve() == primary / '.worktrees' / root.name
            and any(row['worktree'] == str(root) for row in registrations), 'canonical_registered_checkout_required')
    request = load_request(Path(request_path), primary)
    request_digest = sha(encoded({'request': request, 'actor': actor, 'session': session}))
    journal_dir = primary / '.subactor/receipts' / operation
    journal_name = request['requestId'] + '.json'
    lease_name = root.name + '.json'
    intent_dir = root / 'project' / request['ticket']
    with (allocation.allocation_lock(common) if apply else nullcontext()), \
            store.directory(primary / '.subactor/leases') as (lfd, verify_lease), \
            store.directory(intent_dir) as (ifd, verify_intent):
        with (store.lease_lock(lfd, lease_name, verify_lease) if apply else nullcontext(verify_lease)) as verify:
            current_lease = store.read_at(lfd, lease_name, private=True)
            current_intent = store.read_at(ifd, 'intent.json', private=True)
            saved = None
            try:
                saved = store.decode(raw(journal_dir / (journal_name + '.prepared')))
            except FileNotFoundError:
                pass
            if saved is not None:
                require(saved.get('requestSha256') == request_digest, 'request_identity_reused')
                before_lease = base64.b64decode(saved['beforeLease'], validate=True)
                before_intent = base64.b64decode(saved['beforeIntent'], validate=True)
                stamp = saved['stamp']
            else:
                before_lease, before_intent = current_lease, current_intent
                stamp = datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')
            after_lease, after_intent, transition = derive(
                root, primary, request, before_lease, before_intent, actor, session, stamp)
            record = {'schema': f'new-project.{operation}-receipt/v1',
                      'requestSha256': request_digest, 'stamp': stamp,
                      'beforeLease': base64.b64encode(before_lease).decode(),
                      'beforeIntent': base64.b64encode(before_intent).decode(),
                      'afterLeaseSha256': sha(after_lease), 'afterIntentSha256': sha(after_intent),
                      'paths': request['paths'], 'transition': transition}
            require(saved is None or saved == record, 'prepared_transaction_changed')
            require((current_lease, current_intent) in ((before_lease, before_intent),
                    (after_lease, before_intent), (after_lease, after_intent)), 'partial_transaction_changed')
            if not apply:
                return {'status': 'planned', 'paths': request['paths'], 'grantsAuthority': False}
            with store.directory(journal_dir, create=True) as (jfd, verify_journal):
                if saved is None:
                    store.atomic_at(jfd, journal_name + '.prepared', encoded(record), exclusive=True)
                # Re-observe pins, packaging bytes and competing reservations at
                # the effect boundary; the durable preparation is not authority.
                require(derive(root, primary, request, before_lease, before_intent,
                                    actor, session, stamp) == (after_lease, after_intent, transition),
                        'scope_observation_changed')
                verify(); verify_intent(); verify_journal()
                require(store.read_at(lfd, lease_name, private=True) == current_lease
                        and store.read_at(ifd, 'intent.json', private=True) == current_intent, 'scope_cas_changed')
                require(store.git(root, 'rev-parse', 'HEAD') == request['headSha'], 'head_changed_before_apply')
                # Fence the prior reservation before changing the intent.
                if current_lease == before_lease:
                    store.atomic_at(lfd, lease_name, after_lease)
                if current_intent == before_intent:
                    store.atomic_at(ifd, 'intent.json', after_intent)
                require(store.read_at(lfd, lease_name, private=True) == after_lease
                        and store.read_at(ifd, 'intent.json', private=True) == after_intent, 'applied_scope_changed')
                verify(); verify_intent(); verify_journal()
                try:
                    require(store.read_at(jfd, journal_name) == encoded(record), 'completed_receipt_changed')
                except FileNotFoundError:
                    store.atomic_at(jfd, journal_name, encoded(record), exclusive=True)
            lease = store.decode(after_lease)
            return {'status': 'amended', 'ticket': request['ticket'], 'worktreePath': str(root),
                    'receipt': str(journal_dir / journal_name), 'paths': request['paths'],
                    'leaseRevision': lease['leaseRevision'], 'fencingToken': lease['fencingToken'],
                    'expiresAt': lease['expiresAt'], 'grantsEditAuthority': False, 'grantsMergeAuthority': False,
                    'writerEnvironment': {'NEW_PROJECT_WRITER_ACTOR': actor, 'NEW_PROJECT_WRITER_SESSION': session,
                        'NEW_PROJECT_LEASE_REVISION': str(lease['leaseRevision']),
                        'NEW_PROJECT_FENCING_TOKEN': str(lease['fencingToken'])}}


BASE_SCHEMA = 'new-project.bootstrap-base-revalidation/v1'


def _base_identity(root, lease, request):
    return {'schema': BASE_SCHEMA, 'worktree': root.name, 'leaseId': lease['leaseId'],
            'owner': lease['ownerActor'], 'session': lease['ownerSession'],
            'allocationSha': lease['headSha'], 'headSha': request['headSha'],
            'bootstrapReceiptSha256': request['bootstrapReceiptSha256']}


def _base_path(primary, identity):
    return primary / '.subactor/receipts/bootstrap-base-revalidation' / (start.digest(identity) + '.json')


def _advanced_target(primary, lease, target):
    old = lease['headSha']
    require(lease['targetBranch'] == 'main' and old != target
            and lease['pullRequest'] is None and lease['validatorRunId'] is None
            and store.git(primary, 'symbolic-ref', 'HEAD') == 'refs/heads/main'
            and store.git(primary, 'rev-parse', 'HEAD') == target
            and store.git(primary, 'rev-parse', '--verify', 'refs/remotes/origin/main') == target,
            'exact_upstream_advance_required')
    common = primary / '.git'
    require(not (common / 'info/grafts').exists() and not store.git(primary, 'for-each-ref', 'refs/replace')
            and store.git(primary, 'rev-parse', '--is-shallow-repository') == 'false'
            and start.git(primary, 'merge-base', old, target).strip() == old, 'target_not_descendant')


def _check_packaging_base(root, primary, lease, request):
    """The lease and ticket receipt always retain the original allocation SHA."""
    if lease['headSha'] == request['headSha']:
        return
    require(request.get('paths', [CHECKSUM_INVENTORY]) == [CHECKSUM_INVENTORY],
            'advanced_base_checksum_only')
    _advanced_target(primary, lease, request['headSha'])
    identity = _base_identity(root, lease, request)
    try:
        record = store.decode(raw(_base_path(primary, identity)))
    except FileNotFoundError as error:
        raise PermissionError('base_revalidation_required') from error
    original = raw(root / BOOTSTRAP_RECEIPT)
    require(isinstance(record, dict) and record.get('identity') == identity
            and record.get('original') == base64.b64encode(original).decode()
            and sha(original) == identity['bootstrapReceiptSha256']
            and raw(primary / BOOTSTRAP_RECEIPT) == encoded(dict(store.decode(original), baseSha=request['headSha'])),
            'revalidation_receipt_mismatch')


def _observe_base(root, primary, common, request, actor, session):
    lease_bytes = raw(primary / '.subactor/leases' / (root.name + '.json'))
    intent_bytes = raw(root / 'project' / request['ticket'] / 'intent.json')
    lease, intent = _live_owner(root, primary, request, lease_bytes, intent_bytes, actor, session)
    old, target = request['allocationSha'], request['headSha']
    require(lease['headSha'] == old, 'allocation_head_changed')
    _advanced_target(primary, lease, target)
    entries = start.worktrees(primary)
    require(len(entries) == 2 and {row['worktree'] for row in entries} == {str(primary), str(root)}
            and all(set(row) == {'worktree', 'HEAD', 'branch'} and row['HEAD'] == target for row in entries),
            'single_registered_adoption_required')
    for checkout in (primary, root):
        flags = start.git(checkout, 'ls-files', '-v', '-z').split('\0')
        require(all(not entry or entry.startswith('H ') for entry in flags)
                and not store.git(checkout, 'diff', '--cached', '--name-only', 'HEAD')
                and store.git(checkout, 'rev-parse', '--path-format=absolute', '--git-common-dir') == str(common),
                'clean_visible_index_required')
    original = raw(root / BOOTSTRAP_RECEIPT)
    receipt = store.decode(original)
    require(sha(original) == request['bootstrapReceiptSha256'], 'bootstrap_receipt_changed')
    refreshed = dict(receipt, baseSha=target)
    start.validate_bootstrap_receipt(primary, receipt, old, str(common))
    start.validate_bootstrap_receipt(primary, refreshed, target, str(common))
    manifest = store.decode(raw(primary / '.governance/manifest.json'))
    files, managed = start.bootstrap_payload_files(primary, manifest, receipt, target)
    start.verify_bootstrap_files(primary, files, managed)
    lock = '.governance/manifest.lock.json'
    require(store.decode(raw(primary / lock))['standard']['sourceRepository'] == 'wellmanifest/new-project'
            and store.decode(raw(primary / '.governance/ticket-allocation.json'))['mode'] == 'local-single-clone'
            and store.git(primary, 'config', '--get', 'new-project.ticketStorage', check=False) in {'', 'files'},
            'local_published_adoption_required')
    require_adoption_intent(intent, lease, target, receipt['sourceRevision'])
    changed = set(start.git(primary, 'diff', '--no-renames', '--name-only', '-z', old, target).split('\0'))
    require(not any(p.startswith('project/ticket-') for p in changed), 'upstream_ticket_collision')
    require(not changed.intersection(files), 'upstream_changed_bootstrap_inputs')
    require(set(start.dirty_observation(primary)[2]) <= set(files), 'foreign_primary_edits')
    _, digest, paths = start.dirty_observation(root)
    require(digest == request['ticketDirtyDigest'], 'ticket_snapshot_changed')
    # Only ticket metadata and literal already-owned paths can differ. The
    # manifest lock and the installed managed payload are never editable here.
    carrier = 'project/' + request['ticket'] + '/'
    require(set(paths) <= set(intent['allowedPaths']) | {carrier + 'README.md', carrier + 'intent.json'},
            'foreign_ticket_edits')
    for name in set(managed) | {lock, '.governance/package-manifest.json'}:
        require(sha(_safe_repo_bytes(root, name)) == files[name], 'managed_pin_drift')
    for name in set(paths) - set(files):
        _safe_repo_bytes(root, name)
    for name in changed.intersection(paths):
        require(name in intent['allowedPaths'] and name != CHECKSUM_INVENTORY,
                'unapproved_component_change')
        committed_regular_blob(root, target, name)
    identity = _base_identity(root, lease, request)
    evidence = {'identity': identity, 'request': request, 'original': base64.b64encode(original).decode()}
    return original, encoded(refreshed), _base_path(primary, identity), encoded(evidence)


def revalidate_base(root, request_path, actor, session, *, apply=False):
    """Rebind only the primary receipt after both refs were fast-forwarded by the owner.

    Submit allocationSha, headSha, ticketDirtyDigest from dirty_observation,
    and the normal owner CAS fields. No refs, lease, source or intent are written.
    The immutable ticket receipt and an exclusive journal retain the original.
    """
    root = Path(root).absolute()
    _, primary, common = allocation.context(root)
    require(root == root.resolve() == primary / '.worktrees' / root.name
            and common == primary / '.git' and store._controller_root(primary)[0] == primary,
            'canonical_registered_checkout_required')
    path = Path(request_path).absolute()
    require(not path.resolve().is_relative_to(primary) and '..' not in path.parts, 'request_must_be_external')
    request = store.decode(raw(path))
    require(isinstance(request, dict) and request.get('schema') == BASE_SCHEMA
            and set(request) == (FIELDS - {'paths'}) | {'allocationSha', 'ticketDirtyDigest'}
            and re.fullmatch('ticket-[0-9]{3,}', request['ticket'])
            and re.fullmatch('[a-z0-9][a-z0-9.-]{0,95}', request['requestId'])
            and all(re.fullmatch('[0-9a-f]{64}', request[k]) for k in
                    ('leaseSha256', 'intentSha256', 'bootstrapReceiptSha256', 'ticketDirtyDigest'))
            and all(re.fullmatch('[0-9a-f]{40}', request[k]) for k in ('headSha', 'allocationSha'))
            and all(type(request[k]) is int and request[k] > 0 for k in ('leaseRevision', 'fencingToken')),
            'invalid_request')
    lease_name = root.name + '.json'
    dest = primary / BOOTSTRAP_RECEIPT
    with (allocation.allocation_lock(common) if apply else nullcontext()), \
            store.directory(primary / '.subactor/leases') as (fd, anchored), \
            (store.lease_lock(fd, lease_name, anchored) if apply else nullcontext(anchored)) as verify, \
            store.directory(dest.parent) as (rfd, verify_receipts):
        args = (root, primary, common, request, actor, session)
        snapshot = _observe_base(*args)
        original, refreshed, journal, proof = snapshot
        current = store.read_at(rfd, dest.name, private=True)
        try:
            require(raw(journal) == proof, 'base_request_changed')
            require(current in (original, refreshed), 'primary_receipt_changed')
        except FileNotFoundError:
            require(current == original, 'original_receipt_required')
        result = {'status': 'planned', 'baseSha': request['headSha'], 'grantsAuthority': False}
        if not apply:
            return result
        with store.directory(journal.parent, create=True) as (jfd, verify_journal):
            try:
                require(store.read_at(jfd, journal.name, private=True) == proof, 'base_request_changed')
            except FileNotFoundError:
                store.atomic_at(jfd, journal.name, proof, exclusive=True)
            require(_observe_base(*args) == snapshot and store.decode(raw(path)) == request,
                    'base_observation_changed')
            verify(); verify_receipts(); verify_journal()
            require(store.read_at(jfd, journal.name, private=True) == proof
                    and store.read_at(rfd, dest.name, private=True) == current
                    and sha(store.read_at(fd, lease_name, private=True)) == request['leaseSha256'],
                    'base_cas_changed')
            if current == original:
                store.atomic_at(rfd, dest.name, refreshed)
            require(store.read_at(rfd, dest.name, private=True) == refreshed, 'receipt_write_changed')
        return dict(result, status='revalidated', evidence=str(journal))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--actor', required=True)
    parser.add_argument('--session', required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--first-adoption', action='store_true',
                      help='Reconcile installer control paths on an unmaterialized first native ticket.')
    mode.add_argument('--revalidate-base', action='store_true',
                      help='Revalidate an active first adoption after an exact upstream fast-forward.')
    mode.add_argument('--refresh-checksums', action='store_true',
                      help='Refresh SHA256SUMS entries strictly for files inside an active first adoption.')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        if args.revalidate_base:
            reconcile = revalidate_base
        elif args.first_adoption:
            reconcile = amend_first_adoption
        elif args.refresh_checksums:
            reconcile = amend_checksum_refresh
        else:
            reconcile = amend
        print(json.dumps(reconcile(args.root, args.request, args.actor, args.session, apply=args.apply), sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, PermissionError, start.ObservationError) as error:
        print('GOV-BOOTSTRAP-PACKAGING: ' + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
