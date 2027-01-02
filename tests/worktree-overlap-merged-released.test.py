#!/usr/bin/env python3
"""Real-Git regressions for verified merged released overlap path clearing."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
CHECKER = SCRIPTS / "worktree_overlap_check.py"
SPEC = importlib.util.spec_from_file_location("overlap_merged_released", CHECKER)
overlap = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = overlap
SPEC.loader.exec_module(overlap)
import ticket_activity


class MergedReleasedOverlapTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name).resolve() / "workspace"
        self.workspace.mkdir(parents=True)
        self.primary = self.workspace / "app"
        self.primary.mkdir()
        self._init_repo()

    def git(self, repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        return subprocess.run(
            ["git", "-C", str(repo), *args],
            check=check,
            text=True,
            capture_output=True,
            env=env,
        )

    def _init_repo(self) -> None:
        self.git(self.primary, "init", "-b", "main")
        self.git(self.primary, "config", "user.email", "overlap-test@example.invalid")
        self.git(self.primary, "config", "user.name", "Overlap Test")
        self.git(self.primary, "remote", "add", "origin", "git@github.com:example/app.git")
        (self.primary / ".gitignore").write_text("/.worktrees/\n/.subactor/\n", encoding="utf-8")
        (self.primary / "api").mkdir(parents=True, exist_ok=True)
        (self.primary / "api/a.txt").write_text("base a\n", encoding="utf-8")
        (self.primary / "api/b.txt").write_text("base b\n", encoding="utf-8")
        (self.primary / "ui").mkdir(parents=True, exist_ok=True)
        (self.primary / "ui/a.txt").write_text("base ui\n", encoding="utf-8")
        (self.primary / ".governance").mkdir(parents=True, exist_ok=True)
        manifest = json.loads((ROOT / "governance/manifest.hub.json").read_text(encoding="utf-8"))
        manifest["requiredFiles"] = []
        (self.primary / ".governance/manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        (self.primary / ".governance/ticket-activity.json").write_text(
            (ROOT / "governance/ticket-activity.json").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (self.primary / ".governance/worktree_guard.py").write_text(
            (ROOT / "scripts/worktree_guard.py").read_text(encoding="utf-8"), encoding="utf-8"
        )
        (self.primary / ".governance/worktree_overlap_check.py").write_text(
            CHECKER.read_text(encoding="utf-8"), encoding="utf-8"
        )
        (self.primary / ".governance/ticket_activity.py").write_text(
            (SCRIPTS / "ticket_activity.py").read_text(encoding="utf-8"), encoding="utf-8"
        )
        (self.primary / ".governance/worktree_path_check.py").write_text(
            (ROOT / "subprojects/worktrees/conformance.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (self.primary / "worktree-guard.yaml").write_text(
            (ROOT / "worktree-guard.yaml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (self.primary / ".githooks").mkdir(parents=True, exist_ok=True)
        hook = self.primary / ".githooks/pre-commit"
        hook.write_text(
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            'root="$(git rev-parse --show-toplevel)"\n'
            'exec python3 "$root/.governance/worktree_guard.py" --root "$root" --once\n',
            encoding="utf-8",
        )
        if os.name == "posix":
            hook.chmod(0o755)
        self.git(self.primary, "add", ".")
        self.git(self.primary, "commit", "-m", "initial base")
        self.base_sha = self.git(self.primary, "rev-parse", "HEAD").stdout.strip()
        self.git(self.primary, "update-ref", "refs/remotes/origin/main", self.base_sha)
        self.git(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")

    def _released_lease_doc(
        self,
        *,
        ticket: str = "ticket-001",
        worktree_id: str = "ticket-001--fixture",
        branch: str = "refs/heads/ticket/001-fixture",
        head_sha: str | None = None,
        phase: str = "released",
        target_branch: str = "main",
        stream: str = "governance",
        repo_ref: str = "example/app",
        publication_frozen: bool | None = None,
    ) -> dict:
        if publication_frozen is None:
            publication_frozen = phase in {"publication_frozen", "dispatching", "approved"}
        return {
            "schema": "wellmanifest.change-lease/v1",
            "leaseId": f"allocation-{worktree_id}",
            "repositoryRef": repo_ref,
            "targetBranch": target_branch,
            "ticketId": ticket,
            "workstream": stream,
            "scopeHash": "a" * 64,
            "branchRef": branch,
            "worktreeId": worktree_id,
            "ownerActor": "agent:fixture",
            "ownerSession": "fixture-session",
            "phase": phase,
            "leaseRevision": 3,
            "fencingToken": 3,
            "issuedAt": "2026-12-20T20:00:00Z",
            "heartbeatAt": "2026-12-20T20:30:00Z",
            "expiresAt": "2026-12-20T22:58:41Z",
            "headSha": head_sha or self.base_sha,
            "pullRequest": None,
            "validatorRunId": None,
            "publicationFrozen": publication_frozen,
            "planHash": "b" * 64,
            "previousReceiptRef": "receipt://change-lease/fixture/release",
            "eventSequence": 3,
        }

    def _write_lease(self, doc: dict, filename: str = "ticket-001--fixture.json") -> Path:
        leases = self.primary / ".subactor/leases"
        leases.mkdir(parents=True, exist_ok=True)
        path = leases / filename
        path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return path

    def _create_ticket_worktree(
        self,
        *,
        ticket: str = "ticket-002",
        slug: str = "follow-up",
        base_rev: str = "main",
    ) -> Path:
        num = ticket.split("-", 1)[1]
        wt = self.primary / ".worktrees" / f"{ticket}--{slug}"
        branch = f"ticket/{num}-{slug}"
        self.git(self.primary, "worktree", "add", "--quiet", "-b", branch, str(wt), base_rev)
        tdir = wt / "project" / ticket
        tdir.mkdir(parents=True, exist_ok=True)
        (tdir / "README.md").write_text(f"# {ticket}\n- **Status**: IN_PROGRESS\n", encoding="utf-8")
        intent = {
            "schema": "new-project.intent/v3",
            "ticket": ticket,
            "summary": f"{ticket} follow-up",
            "workstream": "governance",
            "allowedPaths": [f"project/{ticket}/**", "api/**", "ui/**"],
            "forbiddenPaths": [],
            "stacks": [],
            "dependsOn": [],
            "conflictsWith": [],
            "integrationTicket": None,
        }
        (tdir / "intent.json").write_text(json.dumps(intent, indent=2) + "\n", encoding="utf-8")
        return wt

    def _squash_merged_released_peer(
        self,
        *,
        status: str = "IN_PROGRESS",
        files: dict[str, str | None] | None = None,
        paths: list[str] | None = None,
        lease_head_at_base: bool = False,
        update_origin: bool = True,
    ) -> tuple[Path, str, str, Path, Path]:
        peer = self.primary / ".worktrees/ticket-001--fixture"
        self.git(self.primary, "worktree", "add", "--quiet", "-b", "ticket/001-fixture", str(peer), self.base_sha)
        tdir = peer / "project/ticket-001"
        tdir.mkdir(parents=True, exist_ok=True)
        (tdir / "README.md").write_text(f"# ticket-001\n- **Status**: {status}\n", encoding="utf-8")
        intent = {
            "schema": "new-project.intent/v3",
            "ticket": "ticket-001",
            "summary": "Fixture delivery",
            "workstream": "governance",
            "allowedPaths": paths or ["project/ticket-001/**", "api/**"],
            "forbiddenPaths": [],
            "stacks": [],
            "dependsOn": [],
            "conflictsWith": [],
            "integrationTicket": None,
        }
        (tdir / "intent.json").write_text(json.dumps(intent, indent=2) + "\n", encoding="utf-8")
        for rel, content in (files or {"api/a.txt": "delivered via squash\n"}).items():
            target = peer / rel
            if content is None:
                if target.exists():
                    target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
        self.git(peer, "add", "-A")
        self.git(peer, "commit", "-m", "ticket-001 implementation")
        branch_head = self.git(peer, "rev-parse", "HEAD").stdout.strip()

        self.git(self.primary, "merge", "--squash", "ticket/001-fixture")
        self.git(self.primary, "commit", "-m", "ticket-001: squashed delivery (#203)")
        terminal_sha = self.git(self.primary, "rev-parse", "HEAD").stdout.strip()
        self.assertNotEqual(branch_head, terminal_sha)
        if update_origin:
            self.git(self.primary, "update-ref", "refs/remotes/origin/main", terminal_sha)

        receipt = {
            "receiptRef": "receipt:test/merged-001",
            "ticket": "ticket-001",
            "outcome": "merged",
            "headSha": branch_head,
            "terminalSha": terminal_sha,
            "targetBranch": "main",
            "occurredAt": "2026-12-20T21:00:00Z",
        }
        reg_path = ticket_activity.record(self.primary, receipt)
        lease_path = self._write_lease(
            self._released_lease_doc(head_sha=(self.base_sha if lease_head_at_base else branch_head))
        )
        return peer, branch_head, terminal_sha, lease_path, reg_path

    def _run_checker(self, focus: Path | None = None) -> tuple[int, dict]:
        cmd = [
            sys.executable,
            str(CHECKER),
            "--workspace-root",
            str(self.workspace),
            "--identity-of",
            str(self.primary),
            "--format",
            "json",
        ]
        if focus is not None:
            cmd.extend(["--focus-checkout", str(focus)])
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return res.returncode, json.loads(res.stdout)

    def _check_in_process(self, focus: Path) -> tuple[int, dict]:
        identity = overlap.repository_identity(self.primary)
        checkouts = overlap.discover_checkouts(self.workspace, overlap.DEFAULT_IGNORE, identity)
        inventory = overlap.workspace_inventory(checkouts)
        findings = overlap.overlap_findings(
            checkouts,
            overlap.DEFAULT_IGNORE,
            identity,
            focus.resolve(),
            inventory,
        )
        payload = overlap.report_payload(findings, checkouts, identity, inventory)
        return (0 if payload["status"] == "passed" else 1), payload

    def _race(self, peer, *, during="inspection", change=None, second_change=None, focus=None):
        """Remove only a synthetic peer between registry discovery and its next read."""
        original_git = overlap.run_git
        original_inspect = overlap.inspect_checkout
        original_candidates = overlap.workspace_candidates
        fired = False

        def vanish():
            nonlocal fired
            self.assertFalse(fired)
            fired = True
            if change is not None:
                change()
            else:
                self.git(self.primary, "worktree", "remove", str(peer))

        def git(root, *args):
            if (not fired and during == "discovery" and root == peer
                    and args == ("rev-parse", "--path-format=absolute", "--git-common-dir")):
                vanish()
            return original_git(root, *args)

        def inspect(path, *args):
            if not fired and during == "inspection" and path == peer:
                vanish()
            return original_inspect(path, *args)

        def candidates(path):
            if fired and second_change is not None:
                second_change()
            return original_candidates(path)

        argv = ["--workspace-root", str(self.workspace), "--identity-of", str(self.primary),
                "--format", "json"]
        if focus:
            argv += ["--focus-checkout", str(focus)]
        out, err = io.StringIO(), io.StringIO()
        with (patch.object(overlap, "run_git", side_effect=git),
              patch.object(overlap, "inspect_checkout", side_effect=inspect),
              patch.object(overlap, "workspace_candidates", side_effect=candidates) as scans,
              contextlib.redirect_stdout(out), contextlib.redirect_stderr(err)):
            result = overlap.main(argv)
        self.assertTrue(fired)
        report = json.loads(out.getvalue())
        self.assertEqual(result, int(report["status"] == "failed"))
        return report, scans.call_count, err.getvalue()

    def test_retirement_during_registry_discovery(self):
        peer, _, _, lease, receipts = self._squash_merged_released_peer()
        proof = (lease.read_bytes(), receipts.read_bytes())
        report, scans, reason = self._race(peer, during="discovery")
        self.assertEqual(report["status"], "passed", report["findings"])
        self.assertEqual(scans, 2)
        self.assertIn("GOV-WORKTREE-OVERLAP-RESCAN", reason)
        self.assertIn(peer.name, reason)
        self.assertEqual(report["summary"]["checkouts"], 1)
        self.assertEqual(proof, (lease.read_bytes(), receipts.read_bytes()))

    def test_retirement_during_checkout_inspection_reloads_conflicts(self):
        peer, *_ = self._squash_merged_released_peer()
        focus = self._create_ticket_worktree()
        (focus / "api/b.txt").write_text("new left\n")

        def competitor():
            other = self._create_ticket_worktree(ticket="ticket-003", slug="other")
            (other / "api/b.txt").write_text("new right\n")

        report, scans, _ = self._race(peer, focus=focus, second_change=competitor)
        self.assertEqual(scans, 2)
        self.assertEqual(report["summary"]["checkouts"], 3)
        self.assertIn("GOV-WORKTREE-OVERLAP-001", {f["code"] for f in report["findings"]})
        self.assertNotIn(str(peer), {row["path"] for row in report["inventory"]["entries"]})

    def _blocked_race(self, peer, *, expected_scans=1, **kwargs):
        report, scans, reason = self._race(peer, **kwargs)
        self.assertEqual(scans, expected_scans, report)
        self.assertEqual([row["code"] for row in report["findings"]],
                         ["GOV-WORKTREE-OVERLAP-003"])
        self.assertNotIn("GOV-WORKTREE-OVERLAP-RESCAN", reason)

    def test_retirement_unreleased_lease(self):
        peer, head, *_ = self._squash_merged_released_peer()
        self._write_lease(self._released_lease_doc(head_sha=head, phase="claimed"))
        self._blocked_race(peer)

    def test_retirement_missing_lease(self):
        peer, _, _, lease, _ = self._squash_merged_released_peer()
        lease.unlink()
        self._blocked_race(peer)

    def test_retirement_missing_terminal_record(self):
        peer, _, _, _, receipts = self._squash_merged_released_peer()
        receipts.unlink()
        self._blocked_race(peer)

    def test_retirement_other_repository(self):
        peer, head, *_ = self._squash_merged_released_peer()
        self._write_lease(self._released_lease_doc(head_sha=head, repo_ref="unrelated/app"))
        self._blocked_race(peer)

    def test_retirement_lease_changes_after_discovery(self):
        peer, head, *_ = self._squash_merged_released_peer()

        def change():
            self.git(self.primary, "worktree", "remove", str(peer))
            self._write_lease(dict(self._released_lease_doc(head_sha=head), fencingToken=4))

        self._blocked_race(peer, change=change)

    def test_retirement_does_not_drop_the_focus(self):
        peer, *_ = self._squash_merged_released_peer()
        self._blocked_race(peer, focus=peer)

    def test_retirement_dirty_peer(self):
        peer, *_ = self._squash_merged_released_peer()
        (peer / "api/b.txt").write_text("pending\n")

        def change():
            self.git(peer, "restore", "--", "api/b.txt")
            self.git(self.primary, "worktree", "remove", str(peer))

        self._blocked_race(peer, change=change)

    def test_retirement_moved_peer(self):
        peer, *_ = self._squash_merged_released_peer()
        self._blocked_race(peer, change=lambda: self.git(
            self.primary, "worktree", "move", str(peer), str(self.workspace / "moved")
        ))

    def test_retirement_path_reused_by_another_clone(self):
        peer, *_ = self._squash_merged_released_peer()

        def replace():
            self.git(self.primary, "worktree", "remove", str(peer))
            self.git(self.primary, "clone", "--quiet", "--local", str(self.primary), str(peer))

        self._blocked_race(peer, change=replace)

    def test_retirement_proof_revoked_during_rescan(self):
        peer, *_rest, receipts = self._squash_merged_released_peer()
        self._blocked_race(peer, expected_scans=2, second_change=receipts.unlink)

    def test_retirement_replaced_during_rescan(self):
        peer, *_ = self._squash_merged_released_peer()
        self._blocked_race(peer, second_change=peer.mkdir, expected_scans=2)

    def test_retirement_disallows_second_disappearance(self):
        peer, *_ = self._squash_merged_released_peer()
        other = self.primary / ".worktrees/ticket-003--other"
        self.git(self.primary, "worktree", "add", "-b", "ticket/003-other", str(other))
        self._blocked_race(peer, expected_scans=2, second_change=lambda:
                           self.git(self.primary, "worktree", "remove", str(other)))

    def test_retirement_does_not_retry_other_git_errors(self):
        peer, *_ = self._squash_merged_released_peer()

        def change():
            self.git(self.primary, "worktree", "remove", str(peer))
            raise overlap.AuditError("unrelated Git error")

        self._blocked_race(peer, change=change)

    def test_verified_terminal_receipt_and_released_lease_clears_covered_overlap(self) -> None:
        for status in ("IN_PROGRESS", "DONE"):
            with self.subTest(status=status):
                self.setUp()
                peer, branch_head, terminal_sha, lease_path, reg_path = self._squash_merged_released_peer(
                    status=status, lease_head_at_base=True
                )
                (self.primary / "ui/a.txt").write_text("later unrelated main commit\n", encoding="utf-8")
                self.git(self.primary, "commit", "-am", "unrelated ui change on main")
                main_head = self.git(self.primary, "rev-parse", "HEAD").stdout.strip()
                self.git(self.primary, "update-ref", "refs/remotes/origin/main", main_head)

                wt = self._create_ticket_worktree()
                (wt / "api/a.txt").write_text("next ticket edit on covered path\n", encoding="utf-8")

                refs_before = self.git(self.primary, "show-ref").stdout
                peer_head_before = self.git(peer, "rev-parse", "HEAD").stdout.strip()
                lease_bytes_before = lease_path.read_bytes()
                reg_bytes_before = reg_path.read_bytes()

                code, report = self._run_checker(focus=wt)
                self.assertEqual(code, 0, report)
                self.assertEqual(report["status"], "passed")
                self.assertEqual(report["findings"], [])

                peer_co = overlap.inspect_checkout(peer, overlap.DEFAULT_IGNORE)
                wt_co = overlap.inspect_checkout(wt, overlap.DEFAULT_IGNORE)
                self.assertEqual(overlap.contested_paths(peer_co, wt_co, overlap.DEFAULT_IGNORE), ())
                self.assertEqual(overlap.contested_paths(wt_co, peer_co, overlap.DEFAULT_IGNORE), ())

                self.assertTrue(peer.exists())
                self.assertEqual(self.git(self.primary, "show-ref").stdout, refs_before)
                self.assertEqual(self.git(peer, "rev-parse", "HEAD").stdout.strip(), peer_head_before)
                self.assertEqual(peer_head_before, branch_head)
                self.assertEqual(self.git(peer, "status", "--porcelain").stdout, "")
                self.assertEqual(lease_path.read_bytes(), lease_bytes_before)
                self.assertEqual(reg_path.read_bytes(), reg_bytes_before)
                self.assertEqual(terminal_sha != main_head, True)

    def test_committed_overlap_and_deleted_file_clear_with_and_without_origin_ref(self) -> None:
        # 1. With origin/main present and committed change on covered path + deleted file.
        peer, _, _, _, _ = self._squash_merged_released_peer(
            status="DONE",
            files={"api/a.txt": "delivered via squash\n", "api/b.txt": None},
        )
        wt = self._create_ticket_worktree()
        (wt / "api/a.txt").write_text("follow-up committed edit\n", encoding="utf-8")
        (wt / "api/b.txt").write_text("re-added b\n", encoding="utf-8")
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-m", "follow-up on covered paths")
        code, report = self._run_checker(focus=wt)
        self.assertEqual(code, 0, report)

        # 2. Without refs/remotes/origin/main (shared_default=False fallback using merge_tree_conflicts).
        self.git(self.primary, "symbolic-ref", "-d", "refs/remotes/origin/HEAD")
        self.git(self.primary, "update-ref", "-d", "refs/remotes/origin/main")
        code_no_origin, report_no_origin = self._run_checker(focus=wt)
        self.assertEqual(code_no_origin, 0, report_no_origin)
        self.assertTrue(peer.exists())

    def test_real_pre_commit_hook_passes_and_blocks_peer_drift(self) -> None:
        peer, _, _, _, _ = self._squash_merged_released_peer(status="IN_PROGRESS")
        wt = self._create_ticket_worktree()
        self.git(self.primary, "config", "core.hooksPath", ".githooks")

        (wt / "api/a.txt").write_text("follow-up via hook\n", encoding="utf-8")
        self.git(wt, "add", "-A")
        commit = self.git(wt, "commit", "-m", "feat: update api/a (ticket-002)", check=False)
        self.assertEqual(commit.returncode, 0, commit.stdout + commit.stderr)
        self.assertIn("GOV-WORKTREE-OVERLAP-PASS", commit.stdout + commit.stderr)

        (peer / "api/a.txt").write_text("dirty preserved peer\n", encoding="utf-8")
        (wt / "api/a.txt").write_text("blocked second edit\n", encoding="utf-8")
        self.git(wt, "add", "api/a.txt")
        blocked = self.git(wt, "commit", "-m", "fix: blocked (ticket-002)", check=False)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("GOV-WORKTREE-OVERLAP-FAIL", blocked.stdout + blocked.stderr)

    def test_partial_coverage_diverged_target_and_out_of_scope_fail_closed(self) -> None:
        self._squash_merged_released_peer(
            status="IN_PROGRESS",
            paths=["project/ticket-001/**", "api/**"],
            files={
                "api/a.txt": "covered change\n",
                "api/b.txt": "initial b\n",
                "ui/a.txt": "out of intent scope\n",
            },
        )
        (self.primary / "api/b.txt").write_text("later target edit to b\n", encoding="utf-8")
        self.git(self.primary, "commit", "-am", "main advances b")
        self.git(self.primary, "update-ref", "refs/remotes/origin/main", self.git(self.primary, "rev-parse", "HEAD").stdout.strip())

        wt = self._create_ticket_worktree()
        (wt / "api/a.txt").write_text("only covered edit\n", encoding="utf-8")
        code_ok, report_ok = self._run_checker(focus=wt)
        self.assertEqual(code_ok, 0, report_ok)

        (wt / "api/b.txt").write_text("diverged b conflict\n", encoding="utf-8")
        code_b, report_b = self._run_checker(focus=wt)
        self.assertEqual(code_b, 1, report_b)
        finding_b = next(f for f in report_b["findings"] if f["code"] == "GOV-WORKTREE-OVERLAP-001")
        self.assertEqual(finding_b["evidence"]["overlappingPaths"], ["api/b.txt"])
        (wt / "api/b.txt").write_text("later target edit to b\n", encoding="utf-8")
        self.git(wt, "checkout", "--", "api/b.txt")

        (wt / "ui/a.txt").write_text("out of scope ui conflict\n", encoding="utf-8")
        code_ui, report_ui = self._run_checker(focus=wt)
        self.assertEqual(code_ui, 1, report_ui)
        finding_ui = next(f for f in report_ui["findings"] if f["code"] == "GOV-WORKTREE-OVERLAP-001")
        self.assertEqual(finding_ui["evidence"]["overlappingPaths"], ["ui/a.txt"])

    def test_dirty_staged_untracked_hidden_or_newer_commit_peer_fails_closed(self) -> None:
        peer, branch_head, _, _, _ = self._squash_merged_released_peer(status="IN_PROGRESS")
        wt = self._create_ticket_worktree()
        (wt / "api/a.txt").write_text("wt change\n", encoding="utf-8")

        # 1. Unstaged dirty edit
        (peer / "api/a.txt").write_text("unstaged work\n", encoding="utf-8")
        self.assertEqual(self._check_in_process(wt)[0], 1)

        # 2. Staged edit
        self.git(peer, "add", "api/a.txt")
        self.assertEqual(self._check_in_process(wt)[0], 1)
        self.git(peer, "reset", "--hard", "HEAD")

        # 3. Untracked file
        (peer / "api/untracked.txt").write_text("untracked\n", encoding="utf-8")
        self.assertEqual(self._check_in_process(wt)[0], 1)
        (peer / "api/untracked.txt").unlink()

        # 4. assume-unchanged hidden edit
        self.git(peer, "update-index", "--assume-unchanged", "api/a.txt")
        (peer / "api/a.txt").write_text("hidden raw modification\n", encoding="utf-8")
        self.assertEqual(self._check_in_process(wt)[0], 1)
        self.git(peer, "update-index", "--no-assume-unchanged", "api/a.txt")
        self.git(peer, "checkout", "HEAD", "--", "api/a.txt")
        self.assertEqual(self._check_in_process(wt)[0], 0)

        # 5. Newer commit even with DONE and reverted bytes
        (peer / "project/ticket-001/README.md").write_text("# ticket-001\n- **Status**: DONE\n", encoding="utf-8")
        self.git(peer, "commit", "-am", "new commit after receipt")
        self.assertNotEqual(self.git(peer, "rev-parse", "HEAD").stdout.strip(), branch_head)
        self.assertEqual(self._check_in_process(wt)[0], 1)

    def test_unreleased_frozen_mismatched_duplicate_or_missing_lease_fails_closed(self) -> None:
        _, branch_head, _, lease_path, _ = self._squash_merged_released_peer(status="IN_PROGRESS")
        wt = self._create_ticket_worktree()
        (wt / "api/a.txt").write_text("wt edit\n", encoding="utf-8")
        valid_lease = json.loads(lease_path.read_text(encoding="utf-8"))

        for phase in ("claimed", "editing", "merged", "closed", "expired"):
            with self.subTest(phase=phase):
                lease_path.write_text(
                    json.dumps(dict(valid_lease, phase=phase, publicationFrozen=False)),
                    encoding="utf-8",
                )
                self.assertEqual(self._check_in_process(wt)[0], 1)

        lease_path.write_text(json.dumps(dict(valid_lease, publicationFrozen=True)), encoding="utf-8")
        self.assertEqual(self._check_in_process(wt)[0], 1)

        for patch in (
            {"ticketId": "ticket-999"},
            {"branchRef": "refs/heads/ticket/001-other"},
            {"worktreeId": "ticket-001--other"},
            {"targetBranch": "release"},
            {"repositoryRef": "example/wrong"},
            {"workstream": "ui"},
            {"headSha": "0" * 40},
        ):
            with self.subTest(patch=patch):
                lease_path.write_text(json.dumps({**valid_lease, **patch}), encoding="utf-8")
                self.assertEqual(self._check_in_process(wt)[0], 1)

        lease_path.write_text(json.dumps(valid_lease), encoding="utf-8")
        dup = self._write_lease(
            self._released_lease_doc(head_sha=branch_head, phase="claimed"),
            filename="ticket-001--duplicate.json",
        )
        self.assertEqual(self._check_in_process(wt)[0], 1)
        dup.unlink()

        lease_path.unlink()
        self.assertEqual(self._check_in_process(wt)[0], 1)

    def test_mismatched_cancelled_or_symlinked_receipt_and_noncanonical_peer_fail_closed(self) -> None:
        _, branch_head, terminal_sha, lease_path, reg_path = self._squash_merged_released_peer(status="DONE")
        wt = self._create_ticket_worktree()
        (wt / "api/a.txt").write_text("wt edit\n", encoding="utf-8")
        reg_doc = json.loads(reg_path.read_text(encoding="utf-8"))

        # 1. Off-target terminalSha
        reg_path.write_text(
            json.dumps({**reg_doc, "receipts": [dict(reg_doc["receipts"][0], terminalSha=branch_head)]}),
            encoding="utf-8",
        )
        self.assertEqual(self._check_in_process(wt)[0], 1)

        # 2. Wrong headSha
        reg_path.write_text(
            json.dumps({**reg_doc, "receipts": [dict(reg_doc["receipts"][0], headSha=self.base_sha)]}),
            encoding="utf-8",
        )
        self.assertEqual(self._check_in_process(wt)[0], 1)

        # 3. Cancelled owner-decision receipt
        reg_path.write_text(
            json.dumps({
                "schema": "new-project.terminal-receipt-registry/v1",
                "repositoryRef": reg_doc["repositoryRef"],
                "receipts": [{
                    "receiptRef": "receipt:test/cancelled-001",
                    "ticket": "ticket-001",
                    "outcome": "cancelled",
                    "headSha": branch_head,
                    "terminalSha": terminal_sha,
                    "targetBranch": "main",
                    "occurredAt": "2026-12-20T21:00:00Z",
                    "decision": {
                        "pullRequest": 1,
                        "pullRequestState": "closed-unmerged",
                        "decidedBy": "owner:fixture",
                        "decisionRef": "pr-close:1",
                    },
                }],
            }),
            encoding="utf-8",
        )
        self.assertEqual(self._check_in_process(wt)[0], 1)

        # 4. Symlinked lease / registry fail closed on POSIX
        reg_path.write_text(json.dumps(reg_doc), encoding="utf-8")
        if sys.platform != "win32":
            outside_lease = self.workspace / "outside-lease.json"
            outside_lease.write_bytes(lease_path.read_bytes())
            lease_path.unlink()
            lease_path.symlink_to(outside_lease)
            self.assertEqual(self._check_in_process(wt)[0], 1)
            lease_path.unlink()
            lease_path.write_bytes(outside_lease.read_bytes())

            outside_reg = self.workspace / "outside-reg.json"
            outside_reg.write_bytes(reg_path.read_bytes())
            reg_path.unlink()
            reg_path.symlink_to(outside_reg)
            self.assertEqual(self._check_in_process(wt)[0], 1)
            reg_path.unlink()
            reg_path.write_bytes(outside_reg.read_bytes())

        # 5. Noncanonical peer branch/path fails closed even when overlapping
        legacy = self.primary / ".worktrees/legacy-manual"
        self.git(self.primary, "worktree", "add", "--quiet", "-b", "feature/legacy", str(legacy), self.base_sha)
        (legacy / "api/a.txt").write_text("legacy edit\n", encoding="utf-8")
        self.git(legacy, "add", "api/a.txt")
        self.git(legacy, "commit", "-m", "legacy commit")
        self.assertEqual(self._check_in_process(legacy)[0], 1)


if __name__ == "__main__":
    unittest.main()
