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
    shutil.copy2(ROOT / "governance/ticket-allocation.json", repo / ".governance")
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


def _invoke_allocator(repo: Path, allocator: Path, *, slug: str = "first") -> subprocess.CompletedProcess[str]:
    return _run(
        [
            "bash",
            str(allocator),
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
            "--worktree-slug",
            slug,
            "--path",
            f"app/{slug}.py",
        ],
        repo,
        check=False,
    )


def _adopter(base: Path, *, legacy: bool = True) -> Path:
    """Keep admission and allocation real. Only the installed reader predates the batch API."""
    repo = _init_fixture(base)
    governance = repo / ".governance"
    shutil.copy2(ROOT / "project/readme.sh", repo / "project")
    shutil.copytree(ROOT / "template/files", repo / "template/files")
    shutil.copy2(ROOT / "governance/manifest.default.json", governance / "manifest.json")
    shutil.copy2(ROOT / "governance/work-classification.dsl.json", governance)
    for name in (
        "ticket_input.py", "work_start_check.py", "worktree_overlap_check.py", "ticket_storage.py",
        "ticket_allocation.py", "governance_check.py", "repository_policy.py",
    ):
        shutil.copy2(ROOT / "scripts" / name, governance)
    shutil.copy2(ROOT / "subprojects/worktrees/conformance.py", governance / "worktree_path_check.py")
    if legacy:
        reader = governance / "ticket_activity.py"
        reader.write_text(
            reader.read_text(encoding="utf-8").replace("_registry_receipts_by_ticket", "_legacy_registry"),
            encoding="utf-8",
        )
    _run(["git", "add", "."], repo)
    _run(["git", "commit", "-m", "adopter"], repo)
    return repo


def _registry(repo: Path, *, empty: bool = False) -> dict[str, object]:
    head = _run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
    return {
        "schema": "new-project.terminal-receipt-registry/v1",
        "repositoryRef": "git@github.com:example/oql-store",
        "receipts": [] if empty else [{
            "ticket": "ticket-29462",
            "outcome": "merged",
            "targetBranch": "main",
            "headSha": head,
            "terminalSha": head,
            "occurredAt": "2026-12-24T09:28:44Z",
            "receiptRef": "receipt:github-pr:example/oql-store:6",
        }],
    }


def _read_floor(
    repo: Path, package: Path | None = None, plan: str = "", *, check: bool = True
) -> subprocess.CompletedProcess[str]:
    cmd = (
        'set -euo pipefail; ALLOCATOR_PACKAGE_ROOT="$1"; STANDARD_ADOPTION_PLAN="$2"; '
        'eval "$(sed -n \'/^terminal_receipts_highest() {/,/^}/p\' project/new-ticket.sh)"; '
        'terminal_receipts_highest'
    )
    return _run(["bash", "-c", cmd, "probe", str(package or repo), plan], repo, check=check)


class DirectAllocationTests(unittest.TestCase):
    def test_external_package_preserves_floor_and_existing_reservations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _adopter(Path(tmp))
            registry = _write_receipt_registry(repo, _registry(repo))
            ledger = registry.read_bytes()
            high = repo / ".git/new-project-ticket-high-water"
            high.write_text("29461\n", encoding="utf-8")
            _run(["git", "branch", "keep-existing"], repo)
            old_refs = _run(["git", "show-ref", "--heads"], repo).stdout.splitlines()
            for slug, number in (("first", 29463), ("second", 29464)):
                result = _invoke_allocator(repo, NEW_TICKET, slug=slug)
                self.assertEqual(result.returncode, 0, result.stderr)
                receipt = json.loads(result.stdout.splitlines()[-1])
                self.assertEqual(receipt["ticket"], f"ticket-{number}")
                self.assertEqual(receipt["branch"], f"ticket/{number}-{slug}")
                self.assertEqual(high.read_text().strip(), str(number))
                self.assertEqual(registry.read_bytes(), ledger)
                self.assertEqual(_run(["git", "status", "--porcelain"], repo).stdout, "")
                self.assertTrue(set(old_refs) <= set(_run(["git", "show-ref", "--heads"], repo).stdout.splitlines()))

    def test_installed_current_reader_with_empty_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _adopter(Path(tmp), legacy=False)
            _write_receipt_registry(repo, _registry(repo, empty=True))
            result = _invoke_allocator(repo, repo / "project/new-ticket.sh")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout.splitlines()[-1])["ticket"], "ticket-29461")

    def test_missing_package_reader_or_policy_cannot_hide_a_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_fixture(Path(tmp))
            registry = _write_receipt_registry(repo, _registry(repo))
            original = registry.read_bytes()
            # Exercise the same entry point for direct calls and standard upgrades.
            incomplete = Path(tmp) / "incomplete package"
            incomplete.mkdir()
            for plan in ("", "plan.json"):
                with self.subTest(plan=plan):
                    result = _read_floor(repo, incomplete, plan, check=False)
                    self.assertEqual(result.returncode, 4)
                    self.assertIn("GOV-TICKET-LOCK-002", result.stderr)
            (repo / ".governance/ticket-activity.json").unlink()
            result = _read_floor(repo, ROOT, check=False)
            self.assertEqual(result.returncode, 4)
            self.assertIn("GOV-TICKET-LOCK-002", result.stderr)
            self.assertEqual(registry.read_bytes(), original)

    @unittest.skipIf(os.name == "nt", "symlink creation may require privileges")
    def test_dangling_registry_is_not_an_absent_optional_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_fixture(Path(tmp))
            registry = _write_receipt_registry(repo, _registry(repo))
            registry.unlink()
            registry.symlink_to("missing.json")
            result = _read_floor(repo, check=False)
            self.assertEqual(result.returncode, 4)
            self.assertIn("GOV-TICKET-LOCK-002", result.stderr)
            self.assertTrue(registry.is_symlink())

    def test_invalid_or_unreadable_evidence_fails_before_reservation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _adopter(Path(tmp))
            branches = _run(["git", "show-ref", "--heads"], repo).stdout
            high = repo / ".git/new-project-ticket-high-water"
            valid = _registry(repo)
            for reason, allocator, payload in (
                ("missing reader API", repo / "project/new-ticket.sh", valid),
                ("malformed", NEW_TICKET, "{"),
                ("wrong repository", NEW_TICKET, dict(valid, repositoryRef="git@github.com:another/project")),
            ):
                with self.subTest(reason=reason):
                    registry = _write_receipt_registry(repo, payload)
                    before = registry.read_bytes()
                    result = _invoke_allocator(repo, allocator)
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertIn("GOV-TICKET-LOCK-002", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse(high.exists())
                    self.assertEqual(registry.read_bytes(), before)
                    self.assertEqual(_run(["git", "show-ref", "--heads"], repo).stdout, branches)
                    self.assertFalse((repo / ".git/new-project-ticket-allocation.lock").exists())
                    self.assertFalse((repo / ".worktrees").exists())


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
            result = _read_floor(repo)
            self.assertEqual(result.stdout.strip(), "29462")

    def test_shell_function_returns_zero_when_registry_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_fixture(Path(tmp))
            result = _read_floor(repo)
            self.assertEqual(result.stdout.strip(), "0")

    def test_shell_function_fails_closed_on_corrupt_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_fixture(Path(tmp))
            _write_receipt_registry(repo, "{not-valid-json")
            result = _read_floor(repo, check=False)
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
            result = _read_floor(repo, check=False)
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
            allocator_root = Path(tmp) / "allocator package"
            (allocator_root / "scripts").mkdir(parents=True)
            shutil.copyfile(TICKET_ACTIVITY, allocator_root / "scripts" / "ticket_activity.py")
            result = _read_floor(repo, allocator_root, "plan.json")
            self.assertEqual(result.stdout.strip(), "29462")


if __name__ == "__main__":
    unittest.main()
