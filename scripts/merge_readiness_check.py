#!/usr/bin/env python3
"""Read-only, fail-closed merge readiness evaluator over GitHub statusCheckRollup.

Private repositories on free plans can refuse branch protection, allowing a pull
request to be merged while checks are failing or pending. This helper evaluates
an observed pull-request statusCheckRollup snapshot (file, stdin, or read-only
``gh pr view``) and exits 0 only when every check passes and every declared
required check is present with conclusion SUCCESS.

It never invokes ``gh pr merge``, ``gh pr review``, or any write mutation, and
its output explicitly carries ``grantsAuthority: false``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Iterable, Mapping, Sequence

REPORT_SCHEMA = "new-project.merge-readiness-report/v1"
HEX_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
NON_REQUIRED_OK_CONCLUSIONS = frozenset({"SUCCESS", "SKIPPED", "NEUTRAL"})
ZERO_TIME = "0001-01-01T00:00:00Z"


def _check_name(entry: Mapping[str, Any]) -> str:
    return str(entry.get("name") or entry.get("context") or "").strip()


def _check_status(entry: Mapping[str, Any]) -> str:
    raw = entry.get("status")
    if raw is not None and str(raw).strip():
        return str(raw).strip().upper()
    state = str(entry.get("state") or "").strip().upper()
    if state in {"PENDING", "EXPECTED"}:
        return "PENDING"
    return "COMPLETED" if state else ""


def _check_conclusion(entry: Mapping[str, Any]) -> str:
    raw = entry.get("conclusion")
    if raw is not None and str(raw).strip():
        return str(raw).strip().upper()
    return str(entry.get("state") or "").strip().upper()


def _sort_key(entry: Mapping[str, Any], index: int) -> tuple[int, str, int]:
    stamp = str(entry.get("completedAt") or entry.get("startedAt") or "").strip()
    if not stamp or stamp == ZERO_TIME:
        return (0, "", index)
    return (1, stamp, index)


def load_required_checks(path: Path) -> list[str]:
    """Load declared required check names from a governance/required-checks.json file.

    Supports both valid shapes of ``new-project.required-checks/v1``:
    - hub format: ``requiredCheckNames`` (list of non-empty strings)
    - adopter format: ``requiredChecks`` (list of ``{"name", "workflowFile"}`` objects)
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("required-checks file must contain a JSON object")
    schema = data.get("schema")
    if schema is not None and schema != "new-project.required-checks/v1":
        raise ValueError(f"unsupported required-checks schema: {schema!r}")
    has_names = "requiredCheckNames" in data
    has_checks = "requiredChecks" in data
    if has_names == has_checks:
        raise ValueError("required-checks file must define exactly one of requiredCheckNames or requiredChecks")
    names: list[str] = []
    if has_names:
        items = data["requiredCheckNames"]
        if not isinstance(items, list) or not items:
            raise ValueError("requiredCheckNames must be a non-empty list")
        for item in items:
            if not isinstance(item, str) or not item.strip():
                raise ValueError("requiredCheckNames entries must be non-empty strings")
            names.append(item.strip())
    else:
        items = data["requiredChecks"]
        if not isinstance(items, list) or not items:
            raise ValueError("requiredChecks must be a non-empty list")
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"].strip():
                raise ValueError("requiredChecks entries must be objects with a non-empty string 'name'")
            names.append(item["name"].strip())
    return sorted(set(names))


def _collapse_latest(rollup: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    chosen: dict[str, tuple[tuple[int, str, int], dict[str, Any]]] = {}
    for index, raw in enumerate(rollup):
        if not isinstance(raw, Mapping):
            continue
        name = _check_name(raw)
        if not name:
            continue
        normalized = {
            "name": name,
            "status": _check_status(raw),
            "conclusion": _check_conclusion(raw),
            "startedAt": str(raw.get("startedAt") or ""),
            "completedAt": str(raw.get("completedAt") or ""),
        }
        key = _sort_key(normalized, index)
        prev = chosen.get(name)
        if prev is None or key >= prev[0]:
            chosen[name] = (key, normalized)
    return {name: pair[1] for name, pair in sorted(chosen.items())}


def evaluate_merge_readiness(
    pr_payload: Mapping[str, Any],
    *,
    required_checks: Iterable[str] = (),
    expected_head_sha: str | None = None,
) -> dict[str, Any]:
    """Evaluate merge readiness fail-closed without performing any mutation."""
    findings: list[dict[str, str]] = []
    required = sorted({str(name).strip() for name in required_checks if str(name).strip()})
    head_sha = str(pr_payload.get("headRefOid") or "").strip()
    state = str(pr_payload.get("state") or "").strip().upper()
    is_draft = bool(pr_payload.get("isDraft", False))

    if expected_head_sha is not None:
        want = expected_head_sha.strip()
        if not HEX_SHA_RE.fullmatch(want):
            findings.append({
                "code": "GOV-MERGE-HEAD-INVALID",
                "message": f"Expected head SHA must be 40 lowercase hex chars, got {want!r}.",
            })
        elif head_sha != want:
            findings.append({
                "code": "GOV-MERGE-HEAD-MOVED",
                "message": f"Pull request head moved: expected {want}, observed {head_sha!r}.",
            })

    if state and state != "OPEN":
        findings.append({
            "code": "GOV-MERGE-PR-NOT-OPEN",
            "message": f"Pull request state is {state}, expected OPEN.",
        })
    if is_draft:
        findings.append({
            "code": "GOV-MERGE-PR-DRAFT",
            "message": "Draft pull request is not merge-ready.",
        })

    rollup = pr_payload.get("statusCheckRollup")
    if not isinstance(rollup, list) or not rollup:
        findings.append({
            "code": "GOV-MERGE-CHECKS-MISSING",
            "message": "statusCheckRollup is missing or empty; refusing fail-closed.",
        })
        return {
            "schema": REPORT_SCHEMA,
            "ready": False,
            "grantsAuthority": False,
            "headRefOid": head_sha or None,
            "requiredChecks": required,
            "missingRequired": required,
            "observedChecks": {},
            "findings": findings,
        }

    observed = _collapse_latest(rollup)
    if not observed:
        findings.append({
            "code": "GOV-MERGE-CHECKS-MISSING",
            "message": "statusCheckRollup contained no named checks; refusing fail-closed.",
        })

    missing_required = [name for name in required if name not in observed]
    for name in missing_required:
        findings.append({
            "code": "GOV-MERGE-REQUIRED-MISSING",
            "message": f"Required check '{name}' is absent from statusCheckRollup.",
        })

    required_set = set(required)
    for name, entry in observed.items():
        status = entry["status"]
        conclusion = entry["conclusion"]
        if status != "COMPLETED":
            findings.append({
                "code": "GOV-MERGE-CHECK-PENDING",
                "message": f"Check '{name}' is not completed (status={status or 'UNKNOWN'}).",
            })
            continue
        if name in required_set:
            if conclusion != "SUCCESS":
                findings.append({
                    "code": "GOV-MERGE-REQUIRED-NOT-SUCCESS",
                    "message": f"Required check '{name}' ended with conclusion={conclusion or 'EMPTY'} (expected SUCCESS).",
                })
        elif conclusion not in NON_REQUIRED_OK_CONCLUSIONS:
            findings.append({
                "code": "GOV-MERGE-CHECK-FAILED",
                "message": f"Check '{name}' ended with non-passing conclusion={conclusion or 'EMPTY'}.",
            })

    return {
        "schema": REPORT_SCHEMA,
        "ready": not findings,
        "grantsAuthority": False,
        "headRefOid": head_sha or None,
        "requiredChecks": required,
        "missingRequired": missing_required,
        "observedChecks": observed,
        "findings": findings,
    }


def _fetch_pr_payload(repository: str, pull_request: int) -> dict[str, Any]:
    if not REPO_RE.fullmatch(repository):
        raise ValueError(f"invalid repository slug: {repository!r}")
    if pull_request < 1:
        raise ValueError(f"invalid pull request number: {pull_request}")
    proc = subprocess.run(
        [
            "gh", "pr", "view", str(pull_request),
            "--repo", repository,
            "--json", "state,isDraft,headRefOid,statusCheckRollup",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"gh pr view failed ({proc.returncode}): {(proc.stderr or proc.stdout).strip()}")
    data = json.loads(proc.stdout)
    if not isinstance(data, dict):
        raise ValueError("gh pr view returned a non-object JSON payload")
    return data


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fail-closed read-only merge readiness check over GitHub statusCheckRollup."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", help="Path to a PR JSON snapshot file, or '-' for stdin.")
    source.add_argument("--pull-request", type=int, help="PR number to inspect via read-only gh pr view.")
    parser.add_argument("--repository", help="OWNER/REPO (required with --pull-request).")
    parser.add_argument("--require", action="append", default=[], help="Required check name (repeatable).")
    parser.add_argument("--required-checks-file", help="Path to governance/required-checks.json.")
    parser.add_argument("--expected-head-sha", help="Exact 40-char head commit SHA to assert.")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.input:
            raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError("input payload must be a JSON object")
        else:
            if not args.repository:
                raise ValueError("--repository is required with --pull-request")
            payload = _fetch_pr_payload(args.repository, args.pull_request)
        required = list(args.require)
        if args.required_checks_file:
            required.extend(load_required_checks(Path(args.required_checks_file)))
        report = evaluate_merge_readiness(
            payload,
            required_checks=required,
            expected_head_sha=args.expected_head_sha,
        )
    except Exception as exc:
        print(json.dumps({
            "schema": REPORT_SCHEMA,
            "ready": False,
            "grantsAuthority": False,
            "findings": [{"code": "GOV-MERGE-INPUT-INVALID", "message": str(exc)}],
        }, indent=2))
        return 2

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        status_word = "READY" if report["ready"] else "BLOCKED"
        print(f"MERGE-READINESS: {status_word} (grantsAuthority=false)")
        for finding in report["findings"]:
            print(f"  {finding['code']}: {finding['message']}")
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
