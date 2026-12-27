#!/usr/bin/env python3
"""Real-Git regression tests for terminal-receipt high-water floor in project/new-ticket.sh."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEW_TICKET = ROOT / "project" / "new-ticket.sh"
TICKET_ACTIVITY = ROOT / "scripts" / "ticket_activity.py"
TICKET_ACTIVITY_POLICY = ROOT / "governance" / "ticket-activity.json"


def _run(
    args: list[str],
    cwd: Path,
    *,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(
        args,
        cwd=cwd,
        env=merged,
        text=True,
        capture_output=True,
        check=check,
    )


def _init_fixture(base: Path) -> Path:
    repo = base / "repo"
    (repo / "project" / "ticket-29460").mkdir(parents=True)
    (repo / ".governance").mkdir(parents=True)
    shutil.copy2(NEW_TICKET, repo / "project" / "new-ticket.sh")
    shutil.copy2(TICKET_ACTIVITY, repo / ".governance" / "ticket_activity.py")
    shutil.copy2(TICKET_ACTIVITY_POLICY, repo / ".governance" / "ticket-activity.json")
    (repo / "project" / "ticket-29460" / "README.md").write_text(
        "# Ticket 29460\n\n- **Status**: DONE\n- **Workflow state**: DONE\n",
        encoding="utf-8",
    )
    (repo / "project" / "TICKETS.md").write_text(
        "# Tickets\n\n<!-- AUTO:TICKET_INDEX:START -->\n<!-- AUTO:TICKET_INDEX:END -->\n",
        encoding="utf-8",
    )
    (repo / "app").mkdir()
    (repo / "app" / "service.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".worktrees/\n.subactor/\n", encoding="utf-8")
    manifest = {
        "schema": "new-project.manifest/v1",
        "standard": {"id": "wellmanifest/new-project", "version": "0.20.184"},
        "coordination": {
            "mode": "workstreams",
            "maxActiveTicketsPerWorkstream": 8,
            "rejectActiveScopeOverlap": True,
            "workstreams": {
                "application": {"ownedPaths": ["app/**"]},
                "governance": {"ownedPaths": ["project/**", ".governance/**", ".subactor/**"]},
            },
        },
        "ticket": {
            "root": "project",
            "directoryPattern": "^ticket-[0-9]{3,}$",
            "requiredFiles": ["README.md", "intent.json"],
            "requiredAgentFiles": [],
            "activeStatuses": ["IN_PROGRESS"],
            "closedStatuses": ["DONE", "CANCELLED"],
            "implementationStates": ["EDIT", "VALIDATION", "PUBLICATION"],
            "intentFile": "intent.json",
        },
    }
    (repo / ".governance" / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (repo / ".governance" / "ticket-allocation.json").write_text(
        json.dumps({"schema": "new-project.ticket-allocation/v1", "mode": "local-single-clone"}, indent=2) + "\n",
        encoding="utf-8",
    )
    (repo / ".governance" / "work-classification.dsl.json").write_text(
        json.dumps(
            {
                "schema": "new-project.work-classification/v1",
                "kinds": ["BUG", "FEATURE", "SERVICE"],
                "priorities": ["P0", "P1", "P2", "P3"],
                "origins": ["health", "regression", "feature"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    _run(["git", "init", "-b", "main"], repo)
    _run(["git", "config", "user.name", "Test User"], repo)
    _run(["git", "config", "user.email", "test@example.com"], repo)
    _run(["git", "remote", "add", "origin", "git@github.com:example/oql-store.git"], repo)
    _run(["git", "add", "."], repo)
    _run(["git", "commit", "-m", "init"], repo)
    return repo


def _write_receipt_registry(repo: Path, payload: dict[str, object] | str) -> Path:
    path = repo / ".git" / "new-project" / "terminal-receipts.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def _invoke_allocator(repo: Path) -> subprocess.CompletedProcess[str]:
    return _run(
        [
            "bash",
            str(repo / "project" / "new-ticket.sh"),
            "-t",
            "Clean imports",
            "-a",
            "antigravity",
            "-w",
            "application",
            "-k",
            "SERVICE",
            "-p",
            "P3",
            "-o",
            "health",
            "--writer-actor",
            "agent:antigravity",
            "--writer-session",
            "test-session-receipt-floor",
            "--path",
            "app/service.py",
        ],
        repo,
        check=False,
    )


class TerminalReceiptFloorTests(unittest.TestCase):
    def test_shell_function_extracts_highest_terminal_ticket_number(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_fixture(Path(tmp))
            head = _run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
            _write_receipt_registry(
                repo,
                {
                    "schema": "new-project.terminal-receipt-registry/v1",
                    "repositoryRef": "git@github.com:example/oql-store",
                    "receipts": [
                        {
                            "ticket": "ticket-29461",
                            "outcome": "merged",
                            "targetBranch": "main",
                            "headSha": head,
                            "terminalSha": head,
                            "occurredAt": "2026-12-24T09:18:59Z",
                            "receiptRef": "receipt:github-pr:example/oql-store:5",
                        },
                        {
                            "ticket": "ticket-29462",
                            "outcome": "merged",
                            "targetBranch": "main",
                            "headSha": head,
                            "terminalSha": head,
                            "occurredAt": "2026-12-24T09:28:44Z",
                            "receiptRef": "receipt:github-pr:example/oql-store:6",
                        },
                    ],
                },
            )
            script = (
                "set -euo pipefail; STANDARD_ADOPTION_PLAN=''; ALLOCATOR_PACKAGE_ROOT=''; "
                "eval \"$(sed -n '/^terminal_receipts_highest() {/,/^}/p' project/new-ticket.sh)\"; "
                "terminal_receipts_highest"
            )
            result = _run(["bash", "-c", script], repo)
            self.assertEqual(result.stdout.strip(), "29462")

    def test_shell_function_returns_zero_when_registry_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_fixture(Path(tmp))
            script = (
                "set -euo pipefail; STANDARD_ADOPTION_PLAN=''; ALLOCATOR_PACKAGE_ROOT=''; "
                "eval \"$(sed -n '/^terminal_receipts_highest() {/,/^}/p' project/new-ticket.sh)\"; "
                "terminal_receipts_highest"
            )
            result = _run(["bash", "-c", script], repo)
            self.assertEqual(result.stdout.strip(), "0")

    def test_shell_function_fails_closed_on_corrupt_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_fixture(Path(tmp))
            _write_receipt_registry(repo, "{not-valid-json")
            script = (
                "set -euo pipefail; STANDARD_ADOPTION_PLAN=''; ALLOCATOR_PACKAGE_ROOT=''; "
                "eval \"$(sed -n '/^terminal_receipts_highest() {/,/^}/p' project/new-ticket.sh)\"; "
                "terminal_receipts_highest"
            )
            result = _run(["bash", "-c", script], repo, check=False)
            self.assertEqual(result.returncode, 4)
            self.assertIn("GOV-TICKET-LOCK-002", result.stderr)

    def test_shell_function_fails_closed_on_foreign_repository_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_fixture(Path(tmp))
            head = _run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
            _write_receipt_registry(
                repo,
                {
                    "schema": "new-project.terminal-receipt-registry/v1",
                    "repositoryRef": "git@github.com:other/repo",
                    "receipts": [
                        {
                            "ticket": "ticket-29999",
                            "outcome": "merged",
                            "targetBranch": "main",
                            "headSha": head,
                            "terminalSha": head,
                            "occurredAt": "2026-12-24T09:18:59Z",
                            "receiptRef": "receipt:github-pr:other/repo:1",
                        }
                    ],
                },
            )
            script = (
                "set -euo pipefail; STANDARD_ADOPTION_PLAN=''; ALLOCATOR_PACKAGE_ROOT=''; "
                "eval \"$(sed -n '/^terminal_receipts_highest() {/,/^}/p' project/new-ticket.sh)\"; "
                "terminal_receipts_highest"
            )
            result = _run(["bash", "-c", script], repo, check=False)
            self.assertEqual(result.returncode, 4)
            self.assertIn("GOV-TICKET-LOCK-002", result.stderr)

    def test_shell_function_prefers_allocator_copy_during_standard_adoption_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_fixture(Path(tmp))
            head = _run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
            _write_receipt_registry(
                repo,
                {
                    "schema": "new-project.terminal-receipt-registry/v1",
                    "repositoryRef": "git@github.com:example/oql-store",
                    "receipts": [
                        {
                            "ticket": "ticket-29462",
                            "outcome": "merged",
                            "targetBranch": "main",
                            "headSha": head,
                            "terminalSha": head,
                            "occurredAt": "2026-12-24T09:18:59Z",
                            "receiptRef": "receipt:github-pr:example/oql-store:5",
                        }
                    ],
                },
            )
            # Simulate an older installed adopter (e.g. 0.20.35) whose
            # .governance/ticket_activity.py lacks _registry_receipts_by_ticket.
            legacy = repo / ".governance" / "ticket_activity.py"
            legacy.write_text(
                "class ActivityError(Exception): pass\n"
                "class ActivityPolicyMissing(ActivityError): pass\n"
                "def load_policy(root): raise AssertionError('legacy resolver must not be selected')\n",
                encoding="utf-8",
            )
            allocator_root = Path(tmp) / "allocator"
            (allocator_root / "scripts").mkdir(parents=True)
            shutil.copyfile(TICKET_ACTIVITY, allocator_root / "scripts" / "ticket_activity.py")
            script = (
                f"set -euo pipefail; STANDARD_ADOPTION_PLAN=/tmp/plan.json; ALLOCATOR_PACKAGE_ROOT={allocator_root!s}; "
                "eval \"$(sed -n '/^terminal_receipts_highest() {/,/^}/p' project/new-ticket.sh)\"; "
                "terminal_receipts_highest"
            )
            result = _run(["bash", "-c", script], repo)
            self.assertEqual(result.stdout.strip(), "29462")


if __name__ == "__main__":
    unittest.main()
