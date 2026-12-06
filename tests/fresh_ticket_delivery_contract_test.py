#!/usr/bin/env python3
"""Verify project/new-ticket.sh seeds a schema-valid delivery contract when required."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
import governance_check as gc  # noqa: E402


class FreshTicketDeliveryContractTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="new-project-fresh-delivery-")
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.base_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Test User")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "core.excludesFile", os.devnull)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def git(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *args],
            cwd=cwd or self.root,
            text=True,
            capture_output=True,
            env=self.base_env,
            check=True,
        )

    def _init_adopter(self, *, required_for_impl: bool, profile_xs_max_files: int | None = None) -> str:
        manifest = json.loads((ROOT / "governance/manifest.default.json").read_text(encoding="utf-8"))
        manifest["delivery"]["requiredForImplementation"] = required_for_impl
        if profile_xs_max_files is not None:
            manifest["delivery"]["profiles"]["XS"]["maxImplementationFiles"] = profile_xs_max_files

        (self.root / ".governance").mkdir(parents=True)
        (self.root / "project").mkdir(parents=True)
        (self.root / "src").mkdir(parents=True)

        (self.root / ".governance/manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        for name in ("work-classification.dsl.json", "ticket-activity.json"):
            shutil.copy2(ROOT / "governance" / name, self.root / ".governance" / name)
        for name in (
            "ticket_activity.py",
            "ticket_input.py",
            "work_start_check.py",
            "worktree_overlap_check.py",
            "ticket_storage.py",
            "ticket_allocation.py",
            "governance_check.py",
            "repository_policy.py",
        ):
            shutil.copy2(ROOT / "scripts" / name, self.root / ".governance" / name)
        shutil.copy2(
            ROOT / "subprojects/worktrees/conformance.py",
            self.root / ".governance/worktree_path_check.py",
        )
        shutil.copy2(ROOT / "project/new-ticket.sh", self.root / "project/new-ticket.sh")
        shutil.copy2(ROOT / "project/readme.sh", self.root / "project/readme.sh")
        shutil.copytree(ROOT / "template/files", self.root / "template/files")
        (self.root / "README.md").write_text("# Fixture\n", encoding="utf-8")
        (self.root / "VERSION").write_text("0.1.0\n", encoding="utf-8")
        (self.root / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")
        (self.root / "TODO.md").write_text("# TODO\n", encoding="utf-8")
        (self.root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
        (self.root / "project/TICKETS.md").write_text("# Tickets\n", encoding="utf-8")
        (self.root / ".gitignore").write_text("/.worktrees/\n/.subactor/leases/\n", encoding="utf-8")
        (self.root / "src/example.py").write_text("VALUE = 1\n", encoding="utf-8")

        self.git("add", "-A")
        self.git("commit", "-m", "chore: seed fixture")
        return self.git("rev-parse", "HEAD").stdout.strip()

    def _allocate(self, *extra_args: str) -> dict:
        proc = subprocess.run(
            [
                "bash",
                "project/new-ticket.sh",
                "--title",
                "Example scoped change",
                "--agent",
                "gemini",
                "--writer-actor",
                "agent:gemini",
                "--writer-session",
                "session-delivery-fixture",
                "--workstream",
                "application",
                *extra_args,
            ],
            cwd=self.root,
            text=True,
            capture_output=True,
            env=self.base_env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        receipts = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
        self.assertEqual(len(receipts), 1, proc.stdout)
        return receipts[0]

    def test_required_delivery_with_explicit_path_passes_delivery_and_lease(self) -> None:
        base_sha = self._init_adopter(required_for_impl=True)
        receipt = self._allocate("--path", "src/example.py")
        worktree = Path(receipt["worktreePath"])
        lease = Path(receipt["leasePath"])

        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text(encoding="utf-8"))
        self.assertIn("src/example.py", intent["allowedPaths"])
        self.assertTrue(all("'" not in p for p in intent["allowedPaths"]), intent["allowedPaths"])
        self.assertIn("delivery", intent)
        self.assertEqual(intent["delivery"]["acceptedBaseSha"], base_sha)
        self.assertIsNone(gc.delivery_intent_error(intent["delivery"]), intent["delivery"])

        verified = subprocess.run(
            [sys.executable, str(ROOT / "scripts/change_lease_check.py"), "validate", str(lease)],
            text=True,
            capture_output=True,
        )
        self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)

        manifest = json.loads((worktree / ".governance/manifest.json").read_text(encoding="utf-8"))
        record = gc.TicketRecord(
            directory=worktree / "project/ticket-001",
            status="IN_PROGRESS",
            workflow="EDIT",
            intent=intent,
            intent_error=None,
        )
        report = gc.Report(worktree)
        gc.check_delivery_gate(worktree, manifest, record, ["src/example.py"], base_sha, None, report)
        codes = [finding.code for finding in report.findings]
        self.assertEqual(codes, [], report.findings)

    def test_required_delivery_without_path_keeps_unscoped_architecture_guard(self) -> None:
        base_sha = self._init_adopter(required_for_impl=True)
        receipt = self._allocate()
        worktree = Path(receipt["worktreePath"])

        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text(encoding="utf-8"))
        self.assertIn("delivery", intent)
        self.assertIsNone(gc.delivery_intent_error(intent["delivery"]), intent["delivery"])

        manifest = json.loads((worktree / ".governance/manifest.json").read_text(encoding="utf-8"))
        record = gc.TicketRecord(
            directory=worktree / "project/ticket-001",
            status="IN_PROGRESS",
            workflow="EDIT",
            intent=intent,
            intent_error=None,
        )
        report = gc.Report(worktree)
        gc.check_delivery_gate(worktree, manifest, record, ["src/example.py"], base_sha, None, report)
        codes = [finding.code for finding in report.findings]
        self.assertNotIn("GOV-DELIVERY-001", codes, codes)
        self.assertIn("GOV-ARCHITECTURE-001", codes, codes)

    def test_required_delivery_respects_tighter_profile_budgets(self) -> None:
        self._init_adopter(required_for_impl=True, profile_xs_max_files=2)
        receipt = self._allocate("--path", "src/example.py")
        worktree = Path(receipt["worktreePath"])
        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text(encoding="utf-8"))
        self.assertEqual(intent["delivery"]["complexity"], "XS")
        self.assertEqual(intent["delivery"]["budgets"]["maxImplementationFiles"], 2)

    def test_optional_delivery_adopter_does_not_seed_delivery(self) -> None:
        self._init_adopter(required_for_impl=False)
        receipt = self._allocate("--path", "src/example.py")
        worktree = Path(receipt["worktreePath"])
        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text(encoding="utf-8"))
        self.assertNotIn("delivery", intent)


if __name__ == "__main__":
    unittest.main()
