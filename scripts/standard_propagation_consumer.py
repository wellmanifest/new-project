#!/usr/bin/env python3
"""Read-only consumer for immutable new-project.standard-propagation-request/v1 artifacts.

Independently validates request bytes, source release pins, revocation status,
and explicit candidate adopter lockfiles without modifying any repository or
widening the closed producer schema (``targets`` remains ``[]``).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections.abc import Callable, Collection, Sequence
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

import create_adoption_lock as publication
import standard_propagation_request as producer

REVIEW_SCHEMA = 'new-project.standard-propagation-review/v1'
DEFAULT_SCHEMA_PATH = (
    Path(__file__).resolve().parents[1]
    / 'governance/standard-propagation-request.schema.json'
)
SHA40 = re.compile(r'[0-9a-f]{40}', re.ASCII)
SHA64 = re.compile(r'[0-9a-f]{64}', re.ASCII)
LOCK_RELATIVE_PATH = Path('.governance/manifest.lock.json')


def _canonical_json(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=True,
    ).encode('utf-8')


def _reject_constant(_: str) -> Any:
    raise ValueError('invalid JSON constant')


def load_and_validate_request(
    raw_bytes: bytes,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
) -> tuple[dict[str, Any], str]:
    """Validate bounded request bytes against the closed producer schema."""
    if len(raw_bytes) > producer.MAX_EVENT_BYTES:
        raise ValueError('request exceeds size limit')
    payload = json.loads(
        raw_bytes,
        object_pairs_hook=producer.unique_object,
        parse_constant=_reject_constant,
    )
    if not isinstance(payload, dict):
        raise ValueError('request must be an object')
    schema = json.loads(schema_path.read_text(encoding='utf-8'))
    errors = sorted(
        Draft202012Validator(schema).iter_errors(payload),
        key=lambda err: list(err.path),
    )
    if errors:
        raise ValueError(f'request schema violation: {errors[0].message}')
    source = payload['source']
    if source['tag'] != 'v' + source['version']:
        raise ValueError('source tag and version disagree')
    return payload, hashlib.sha256(raw_bytes).hexdigest()


def verify_source_release(
    source_root: Path,
    request: dict[str, Any],
    *,
    revoked_revisions: Collection[str] = (),
    verify_release_fn: Callable[[str, str], None] | None = None,
) -> None:
    """Re-verify release status and immutable Git digests at ``source.revision``."""
    source = request['source']
    revision = source['revision']
    version = source['version']
    if revision in set(revoked_revisions):
        raise ValueError('revoked_release')
    verifier = verify_release_fn or publication.verify_publication_evidence
    verifier(revision, version)
    source_version = publication.git_bytes(source_root, revision, 'VERSION').decode('ascii').strip()
    if source_version != version:
        raise ValueError('canonical tag and source VERSION disagree')
    for field_name, path in (
        ('packageManifestSha256', 'governance/package-manifest.json'),
        ('adoptionToolSha256', 'scripts/create_adoption_lock.py'),
    ):
        observed = hashlib.sha256(publication.git_bytes(source_root, revision, path)).hexdigest()
        if observed != source[field_name]:
            raise ValueError(f'source digest mismatch for {field_name}')


def _read_head_sha(repo_root: Path) -> str | None:
    proc = subprocess.run(
        ['git', '-C', str(repo_root), 'rev-parse', 'HEAD'],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    sha = proc.stdout.strip()
    return sha if SHA40.fullmatch(sha) else None


def _extract_lock_pin(lock_data: dict[str, Any]) -> tuple[str | None, str | None]:
    nested = lock_data.get('source')
    if isinstance(nested, dict):
        ver = nested.get('version')
        rev = nested.get('revision')
    else:
        ver = lock_data.get('standardVersion', lock_data.get('version'))
        rev = lock_data.get('standardRevision', lock_data.get('revision'))
    ver_s = ver if isinstance(ver, str) and ver.strip() else None
    rev_s = rev if isinstance(rev, str) and SHA40.fullmatch(rev) else None
    return ver_s, rev_s


def _read_lock_snapshot(repo_root: Path) -> tuple[bytes | None, str | None]:
    lock_path = repo_root / LOCK_RELATIVE_PATH
    if not lock_path.is_file():
        return None, None
    raw = lock_path.read_bytes()
    return raw, hashlib.sha256(raw).hexdigest()


def evaluate_adopter(
    adopter_id: str,
    repo_root: Path,
    request: dict[str, Any],
    *,
    expected_head_sha: str | None = None,
    expected_lock_sha256: str | None = None,
    revoked_revisions: Collection[str] = (),
    post_read_hook: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Classify one explicit adopter repo read-only with race and revoke checks."""
    if not adopter_id or not isinstance(adopter_id, str):
        raise ValueError('adopter_id required')
    if expected_head_sha is not None and not SHA40.fullmatch(expected_head_sha):
        raise ValueError('expected_head_sha must be a 40-char hex SHA')
    if expected_lock_sha256 is not None and not SHA64.fullmatch(expected_lock_sha256):
        raise ValueError('expected_lock_sha256 must be a 64-char hex digest')

    source = request['source']
    head_before = _read_head_sha(repo_root)
    raw_before, lock_sha_before = _read_lock_snapshot(repo_root)

    base: dict[str, Any] = {
        'adopter': adopter_id,
        'executionAuthorized': False,
        'observedHeadSha': head_before,
        'observedLockSha256': lock_sha_before,
        'observedVersion': None,
        'observedRevision': None,
    }

    if expected_head_sha is not None and head_before != expected_head_sha:
        return {**base, 'status': 'refused', 'reason': 'head_moved_race'}

    if raw_before is None:
        status, reason = 'unknown', 'missing_manifest_lock'
    elif expected_lock_sha256 is not None and lock_sha_before != expected_lock_sha256:
        status, reason = 'refused', 'lock_changed_race'
    else:
        try:
            lock_data = json.loads(
                raw_before,
                object_pairs_hook=producer.unique_object,
                parse_constant=_reject_constant,
            )
        except (ValueError, UnicodeError):
            lock_data = None
        if not isinstance(lock_data, dict):
            status, reason = 'unknown', 'invalid_manifest_lock'
        else:
            obs_ver, obs_rev = _extract_lock_pin(lock_data)
            base['observedVersion'] = obs_ver
            base['observedRevision'] = obs_rev
            if obs_ver is None or obs_rev is None:
                status, reason = 'unknown', 'incomplete_manifest_lock'
            elif obs_rev in set(revoked_revisions):
                status, reason = 'refused', 'adopter_on_revoked_release'
            elif obs_ver == source['version'] and obs_rev == source['revision']:
                status, reason = 'current', 'already_at_target'
            elif obs_ver == source['version'] and obs_rev != source['revision']:
                status, reason = 'refused', 'pin_mismatch'
            else:
                status, reason = 'candidate', 'adoption_candidate'

    if post_read_hook is not None:
        post_read_hook()

    head_after = _read_head_sha(repo_root)
    _, lock_sha_after = _read_lock_snapshot(repo_root)
    if head_after != head_before or lock_sha_after != lock_sha_before:
        return {
            **base,
            'observedHeadSha': head_after,
            'observedLockSha256': lock_sha_after,
            'status': 'refused',
            'reason': 'head_or_lock_raced',
        }
    return {**base, 'status': status, 'reason': reason}


def build_review_receipt(
    raw_request_bytes: bytes,
    source_root: Path,
    adopters: Sequence[dict[str, Any]],
    *,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    revoked_revisions: Collection[str] = (),
    verify_release_fn: Callable[[str, str], None] | None = None,
) -> dict[str, Any]:
    """Produce a deterministic read-only review receipt without any repo mutation."""
    request, request_sha256 = load_and_validate_request(raw_request_bytes, schema_path)
    verify_source_release(
        source_root,
        request,
        revoked_revisions=revoked_revisions,
        verify_release_fn=verify_release_fn,
    )
    evaluations = [
        evaluate_adopter(
            entry['adopter'],
            Path(entry['repoRoot']),
            request,
            expected_head_sha=entry.get('expectedHeadSha'),
            expected_lock_sha256=entry.get('expectedLockSha256'),
            revoked_revisions=revoked_revisions,
        )
        for entry in sorted(adopters, key=lambda item: item['adopter'])
    ]
    body = {
        'schema': REVIEW_SCHEMA,
        'readOnly': True,
        'executionAuthorized': False,
        'requestSha256': request_sha256,
        'source': dict(request['source']),
        'evaluations': evaluations,
    }
    return {
        **body,
        'receiptSha256': hashlib.sha256(_canonical_json(body)).hexdigest(),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request-path', required=True, type=Path)
    parser.add_argument('--source-root', required=True, type=Path)
    parser.add_argument('--adopters-path', required=True, type=Path)
    parser.add_argument('--schema-path', type=Path, default=DEFAULT_SCHEMA_PATH)
    parser.add_argument('--revoked-revision', action='append', default=[])
    args = parser.parse_args(argv)
    try:
        adopters = json.loads(
            args.adopters_path.read_text(encoding='utf-8'),
            object_pairs_hook=producer.unique_object,
            parse_constant=_reject_constant,
        )
        if not isinstance(adopters, list):
            raise ValueError('adopters file must be a JSON array')
        receipt = build_review_receipt(
            args.request_path.read_bytes(),
            args.source_root,
            adopters,
            schema_path=args.schema_path,
            revoked_revisions=args.revoked_revision,
        )
    except (ValueError, OSError, UnicodeError, subprocess.SubprocessError, SystemExit) as error:
        print(f'Propagation review refused: {error}', file=sys.stderr)
        return 1
    print(json.dumps(receipt, sort_keys=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
