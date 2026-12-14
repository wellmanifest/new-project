"""The managed pre-push hook refuses direct pushes to the declared target branch (GOV-PUSH-001)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from change_lease_safety_test import lease

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "template/files/pre-push.template.sh"


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=check, env=env)


class PrePushHookTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="pre-push-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.remote = self.tmp / "remote.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.remote))
        self.repo = self.tmp / "repo"
        git(self.tmp, "init", "-q", "-b", "main", str(self.repo))
        hooks = self.repo / ".githooks"
        hooks.mkdir()
        shutil.copy2(HOOK, hooks / "pre-push")
        (hooks / "pre-push").chmod(0o755)
        git(self.repo, "config", "core.hooksPath", ".githooks")
        git(self.repo, "remote", "add", "origin", str(self.remote))
        (self.repo / "README.md").write_text("x\n")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "-q", "-m", "init")
        self.seed = git(self.repo, "rev-parse", "HEAD").stdout.strip()

    def reset_delivery(self) -> None:
        """Return the fixture to an unmerged, freshly allocated delivery."""
        primary = getattr(self, "primary", self.repo)
        if self.repo != primary and self.repo.exists():
            git(primary, "worktree", "remove", "-f", str(self.repo), check=False)
        git(primary, "branch", "-D", "ticket/001-example", check=False)
        git(self.remote, "branch", "-D", "ticket/001-example", check=False)
        git(primary, "reset", "--hard", "-q", self.seed, check=False)
        self.repo = primary
        self.install_writer()

    def advance_delivery(self) -> str:
        """Commit ticket work so the branch tip is not yet part of the target."""
        (self.repo / "README.md").write_text("ticket work\n")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "-q", "-m", "ticket work")
        return git(self.repo, "rev-parse", "HEAD").stdout.strip()

    def retire_delivery(self) -> None:
        """Model a finished, released delivery: worktree removed and lease released."""
        git(self.primary, "worktree", "remove", "-f", str(self.repo))
        self.writer_lease.update(phase="released", headSha="a" * 40)
        self.save_lease()

    def test_merged_ticket_ref_is_deletable_after_the_delivery_is_retired(self) -> None:
        for source in (HOOK, ROOT / ".githooks/pre-push"):
            with self.subTest(source=str(source)):
                self.reset_delivery()
                for base in (self.repo, self.primary):
                    shutil.copy2(source, base / ".githooks/pre-push")
                    (base / ".githooks/pre-push").chmod(0o755)
                tip = self.advance_delivery()
                git(self.repo, "push", "origin", "ticket/001-example")
                merged = self.primary / "merged.txt"
                merged.write_text("merged\n")
                git(self.primary, "add", "merged.txt")
                git(self.primary, "commit", "-q", "-m", "merge delivery")
                git(self.primary, "merge", "-q", "--no-ff", "-m", "merge ticket", "ticket/001-example")
                self.assertTrue(git(self.primary, "merge-base", "--is-ancestor", tip,
                                    "refs/heads/main", check=False).returncode == 0)
                self.retire_delivery()
                result = git(self.primary, "push", "origin", ":ticket/001-example", check=False)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(git(self.remote, "rev-parse", "--verify",
                                     "refs/heads/ticket/001-example", check=False).stdout.strip(), "")

    def test_unmerged_ticket_ref_delete_is_refused_without_a_live_writer(self) -> None:
        for source in (HOOK, ROOT / ".githooks/pre-push"):
            with self.subTest(source=str(source)):
                self.reset_delivery()
                for base in (self.repo, self.primary):
                    shutil.copy2(source, base / ".githooks/pre-push")
                    (base / ".githooks/pre-push").chmod(0o755)
                self.advance_delivery()
                git(self.repo, "push", "origin", "ticket/001-example")
                before = git(self.remote, "rev-parse", "refs/heads/ticket/001-example").stdout.strip()
                self.retire_delivery()
                result = git(self.primary, "push", "origin", ":ticket/001-example", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("GOV-CHANGE-LEASE-004", result.stdout + result.stderr)
                self.assertEqual(git(self.remote, "rev-parse", "refs/heads/ticket/001-example").stdout.strip(), before)

    def install_writer(self, branch="ticket/001-example"):
        self.primary = self.repo
        self.writer_env = patch.dict(os.environ, {
            "NEW_PROJECT_WRITER_ACTOR": "agent:fixture",
            "NEW_PROJECT_WRITER_SESSION": "session-fixture",
            "NEW_PROJECT_LEASE_REVISION": "1", "NEW_PROJECT_FENCING_TOKEN": "1"})
        self.writer_env.start()
        self.addCleanup(self.writer_env.stop)
        self.repo = self.primary / ".worktrees/ticket-001--example"
        git(self.primary, "worktree", "add", "-q", "-b", branch, str(self.repo))
        for base in (self.primary, self.repo):
            managed = base / ".governance"
            managed.mkdir(exist_ok=True)
            shutil.copy2(ROOT / "scripts/change_lease_check.py", managed / "change_lease_check.py")
            shutil.copy2(ROOT / "subprojects/change-lease/change-lease.schema.json", managed / "change-lease.schema.json")
        (self.repo / ".githooks").mkdir(exist_ok=True)
        shutil.copy2(HOOK, self.repo / ".githooks/pre-push")
        (self.repo / ".githooks/pre-push").chmod(0o755)
        self.lease_path = self.primary / ".subactor/leases/ticket-001--example.json"
        self.lease_path.parent.mkdir(parents=True, exist_ok=True)
        self.writer_lease = lease()
        self.writer_lease.update(branchRef="refs/heads/" + branch, worktreeId="ticket-001--example",
            repositoryRef="local/" + hashlib.sha256(str(self.primary.resolve()).encode()).hexdigest())
        self.save_lease()

    def save_lease(self):
        self.lease_path.write_text(json.dumps(self.writer_lease))

    def test_other_session_push_and_force_push_leave_remote_unchanged(self):
        self.install_writer()
        for source in (HOOK, ROOT / ".githooks/pre-push"):
            for base in (self.repo, self.primary):
                shutil.copy2(source, base / ".githooks/pre-push")
                (base / ".githooks/pre-push").chmod(0o755)
            git(self.repo, "push", "origin", "ticket/001-example")
            before = git(self.remote, "rev-parse", "refs/heads/ticket/001-example").stdout
            (self.repo / "README.md").write_text(before)
            git(self.repo, "add", "README.md")
            git(self.repo, "commit", "--allow-empty", "-m", "another change")
            with patch.dict(os.environ, {"NEW_PROJECT_WRITER_SESSION": "second-session"}):
                for base in (self.repo, self.primary):
                    for force in ([], ["--force"]):
                        result = git(base, "push", *force, "origin", "ticket/001-example", check=False)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn("GOV-CHANGE-LEASE-002", result.stdout + result.stderr)
                        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/ticket/001-example").stdout, before)
            git(self.primary, "push", "--force", "origin", "ticket/001-example")

    def test_forced_rewrite_and_delete_require_the_writer(self):
        self.install_writer()
        git(self.repo, "push", "origin", "ticket/001-example")
        before = git(self.remote, "rev-parse", "refs/heads/ticket/001-example").stdout
        (self.repo / "README.md").write_text("rewritten history")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "--amend", "-m", "rewritten seed")
        for source in (HOOK, ROOT / ".githooks/pre-push"):
            shutil.copy2(source, self.repo / ".githooks/pre-push")
            with patch.dict(os.environ, {"NEW_PROJECT_WRITER_SESSION": "second-session"}):
                for args in (("--force", "origin", "ticket/001-example"),
                             ("origin", ":ticket/001-example")):
                    result = git(self.repo, "push", *args, check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("GOV-CHANGE-LEASE-002", result.stdout + result.stderr)
                    self.assertEqual(git(self.remote, "rev-parse", "refs/heads/ticket/001-example").stdout, before)
        git(self.repo, "push", "--force", "origin", "ticket/001-example")
        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/ticket/001-example").stdout,
                         git(self.repo, "rev-parse", "HEAD").stdout)

    def test_all_refs_and_profile_exceptions_are_fenced(self):
        self.install_writer()
        for name in ("local-audit", "main-only-files", "main-only-planfile"):
            self.profile(name)
            with patch.dict(os.environ, {"NEW_PROJECT_WRITER_SESSION": "another-session"}):
                result = git(self.repo, "push", "origin", "main", "ticket/001-example", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("GOV-CHANGE-LEASE-002", result.stdout + result.stderr)
                self.assertEqual(git(self.remote, "show-ref", check=False).stdout, "")
        result = git(self.primary, "push", "origin", "main:ticket/002-unowned", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("GOV-CHANGE-LEASE-001", result.stdout + result.stderr)

    def test_both_commit_hooks_fence_amends(self):
        self.install_writer()
        ticket = self.repo / "project/ticket-001"
        ticket.mkdir(parents=True)
        (ticket / "README.md").write_text("- **Status**: IN_PROGRESS\n")
        (self.repo / ".governance/worktree_guard.py").write_text("raise SystemExit(0)\n")
        for source in (ROOT / ".githooks/pre-commit", ROOT / "template/files/pre-commit.template.sh"):
            shutil.copy2(source, self.repo / ".githooks/pre-commit")
            (self.repo / ".githooks/pre-commit").chmod(0o755)
            (self.repo / "README.md").write_text(str(source))
            git(self.repo, "add", "README.md", "project/ticket-001/README.md")
            git(self.repo, "commit", "-m", "ticket-001 owner")
            (self.repo / "README.md").write_text(str(source) + " amend")
            git(self.repo, "add", "README.md")
            before = git(self.repo, "rev-parse", "HEAD").stdout
            with patch.dict(os.environ, {"NEW_PROJECT_WRITER_SESSION": "other-session"}):
                for args in (("commit", "-m", "ticket-001 other"), ("commit", "--amend", "--no-edit")):
                    result = git(self.repo, *args, check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("GOV-CHANGE-LEASE-002", result.stdout + result.stderr)
                    self.assertEqual(git(self.repo, "rev-parse", "HEAD").stdout, before)
            git(self.repo, "commit", "--amend", "--no-edit")

    def test_missing_checker_blocks_commits_and_amends_without_changing_head(self):
        self.install_writer()
        ticket = self.repo / "project/ticket-001"
        ticket.mkdir(parents=True)
        (ticket / "README.md").write_text("- **Status**: IN_PROGRESS\n")
        (self.repo / ".governance/worktree_guard.py").write_text("raise SystemExit(0)\n")
        (self.repo / ".governance/change_lease_check.py").unlink()
        before = git(self.repo, "rev-parse", "HEAD").stdout
        for source in (ROOT / ".githooks/pre-commit", ROOT / "template/files/pre-commit.template.sh"):
            shutil.copy2(source, self.repo / ".githooks/pre-commit")
            (self.repo / ".githooks/pre-commit").chmod(0o755)
            (self.repo / "README.md").write_text(str(source))
            git(self.repo, "add", "README.md", "project/ticket-001/README.md")
            for args in (("commit", "-m", "ticket-001 missing checker"),
                         ("commit", "--amend", "--no-edit")):
                result = git(self.repo, *args, check=False)
                self.assertNotEqual(result.returncode, 0, str(source))
                self.assertIn("GOV-CHANGE-LEASE-001", result.stdout + result.stderr)
                self.assertEqual(git(self.repo, "rev-parse", "HEAD").stdout, before)

    def test_missing_checker_blocks_ticket_push_without_changing_remote(self):
        self.install_writer()
        (self.repo / ".governance/change_lease_check.py").unlink()
        before = git(self.remote, "show-ref", check=False).stdout
        for source in (HOOK, ROOT / ".githooks/pre-push"):
            shutil.copy2(source, self.repo / ".githooks/pre-push")
            (self.repo / ".githooks/pre-push").chmod(0o755)
            result = git(self.repo, "push", "origin", "ticket/001-example", check=False)
            self.assertNotEqual(result.returncode, 0, str(source))
            self.assertIn("GOV-CHANGE-LEASE-001", result.stdout + result.stderr)
            self.assertEqual(git(self.remote, "show-ref", check=False).stdout, before)

    def test_real_hub_checker_fallback_allows_owner_commit_and_push(self):
        self.install_writer()
        scripts = self.repo / "scripts"
        scripts.mkdir()
        (self.repo / ".governance/change_lease_check.py").rename(scripts / "change_lease_check.py")
        shutil.copy2(self.repo / ".governance/change-lease.schema.json", scripts / "change-lease.schema.json")
        ticket = self.repo / "project/ticket-001"
        ticket.mkdir(parents=True)
        (ticket / "README.md").write_text("- **Status**: IN_PROGRESS\n")
        (self.repo / ".governance/worktree_guard.py").write_text("raise SystemExit(0)\n")
        for commit_hook, push_hook in (
                (ROOT / ".githooks/pre-commit", ROOT / ".githooks/pre-push"),
                (ROOT / "template/files/pre-commit.template.sh", HOOK)):
            for source, name in ((commit_hook, "pre-commit"), (push_hook, "pre-push")):
                shutil.copy2(source, self.repo / ".githooks" / name)
                (self.repo / ".githooks" / name).chmod(0o755)
            (self.repo / "README.md").write_text(str(commit_hook))
            git(self.repo, "add", "README.md", "project/ticket-001/README.md")
            git(self.repo, "commit", "-m", "ticket-001 real hub checker")
            git(self.repo, "push", "origin", "ticket/001-example")
            self.assertEqual(git(self.remote, "rev-parse", "refs/heads/ticket/001-example").stdout,
                             git(self.repo, "rev-parse", "HEAD").stdout)

    def manifest(self, branches: list[str]) -> None:
        (self.repo / ".governance").mkdir(exist_ok=True)
        (self.repo / ".governance/manifest.json").write_text(
            json.dumps({"schema": "new-project.governance/v2", "delivery": {"targetBranches": branches}}))

    def profile(self, name: str) -> None:
        (self.repo / ".governance").mkdir(exist_ok=True)
        (self.repo / ".governance/repository_policy.py").write_text(
            "import sys\nif '--profile' in sys.argv:\n    print(%r)\n" % name)

    def test_direct_push_to_main_is_refused(self) -> None:
        result = git(self.repo, "push", "origin", "main", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("GOV-PUSH-001", result.stderr)
        self.assertEqual(git(self.remote, "branch", "--list", "main").stdout.strip(), "")

    def test_ticket_branch_push_is_allowed(self) -> None:
        self.install_writer()

        result = git(self.repo, "push", "origin", "ticket/001-example", check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_refspec_onto_main_from_another_branch_is_refused(self) -> None:
        git(self.repo, "switch", "-q", "-c", "ticket/002-example")
        result = git(self.repo, "push", "origin", "HEAD:main", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("GOV-PUSH-001", result.stderr)

    def test_declared_target_branch_is_used(self) -> None:
        self.manifest(["master"])
        git(self.repo, "add", ".governance")
        git(self.repo, "commit", "-q", "-m", "manifest")
        self.assertEqual(git(self.repo, "push", "origin", "main", check=False).returncode, 0)
        result = git(self.repo, "push", "origin", "main:master", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("'master'", result.stderr)

    def test_main_only_profiles_push_to_main_by_design(self) -> None:
        for name in ("main-only-planfile", "main-only-files", "local-audit"):
            with self.subTest(profile=name):
                self.profile(name)
                result = git(self.repo, "push", "--force", "origin", "main", check=False)
                self.assertEqual(result.returncode, 0, result.stderr)


    def test_invalid_target_policy_never_pushes_custom_branch(self):
        git(self.repo, "branch", "stable")
        invalid = ["{ invalid", '{"delivery": null}', '{"delivery":{"targetBranches":null}}',
                   '{"delivery":{"targetBranches":[]}}', '{"delivery":{"targetBranches":[1]}}',
                   '{"delivery":{"targetBranches":[""]}}']
        for source in (HOOK, ROOT / ".githooks/pre-push"):
            shutil.copy2(source, self.repo / ".githooks/pre-push")
            for value in invalid:
                with self.subTest(source=source, manifest=value):
                    self.manifest(["stable"])
                    (self.repo / ".governance/manifest.json").write_text(value)
                    result = git(self.repo, "push", "origin", "stable", check=False)
                    self.assertNotEqual(result.returncode, 0, result.stderr)
                    self.assertIn("GOV-PUSH-001", result.stderr)
                    self.assertEqual(git(self.remote, "show-ref", check=False).stdout, "")

    def test_prefixed_ticket_source_and_destination_require_writer(self):
        for source in (HOOK, ROOT / ".githooks/pre-push"):
            shutil.copy2(source, self.repo / ".githooks/pre-push")
            for ref in ("feature/ticket-001-unowned", "feature/ticket/001-unowned"):
                git(self.repo, "branch", ref, check=False)
                for spec in (ref, "main:" + ref):
                    with self.subTest(source=source, spec=spec):
                        result = git(self.repo, "push", "origin", spec, check=False)
                        self.assertNotEqual(result.returncode, 0, result.stderr)
                        self.assertIn("GOV-CHANGE-LEASE-001", result.stderr)
                        self.assertEqual(git(self.remote, "show-ref", check=False).stdout, "")

    def test_prefixed_ticket_commit_is_fenced_before_profile_exception(self):
        git(self.repo, "checkout", "-q", "-b", "feature/ticket-001-unowned")
        self.profile("local-audit")
        before = git(self.repo, "rev-parse", "HEAD").stdout
        for source in (ROOT / ".githooks/pre-commit", ROOT / "template/files/pre-commit.template.sh"):
            shutil.copy2(source, self.repo / ".githooks/pre-commit")
            (self.repo / ".githooks/pre-commit").chmod(0o755)
            result = git(self.repo, "commit", "--allow-empty", "-m", "unowned prefix", check=False)
            self.assertNotEqual(result.returncode, 0, str(source))
            self.assertIn("GOV-CHANGE-LEASE-001", result.stderr)
            self.assertEqual(git(self.repo, "rev-parse", "HEAD").stdout, before)

    def test_embedded_ticket_substrings_do_not_fence_ordinary_pushes(self):
        for hook_index, source in enumerate((HOOK, ROOT / ".githooks/pre-push")):
            shutil.copy2(source, self.repo / ".githooks/pre-push")
            for index, branch in enumerate(("noticket-001", "feature/noticket-001", "plain-ticket-001")):
                local = f"{branch}-source-{hook_index}"
                git(self.repo, "branch", local)
                for spec, destination in (
                    (f"{local}:ordinary-{hook_index}-{index}", f"ordinary-{hook_index}-{index}"),
                    (f"main:{branch}-destination-{hook_index}", f"{branch}-destination-{hook_index}"),
                ):
                    with self.subTest(source=source, spec=spec):
                        result = git(self.repo, "push", "origin", spec, check=False)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(git(self.remote, "rev-parse", "refs/heads/" + destination).stdout,
                                         git(self.repo, "rev-parse", "HEAD").stdout)

    def test_embedded_ticket_substrings_are_not_native_commit_bindings(self):
        before = git(self.repo, "rev-parse", "HEAD").stdout
        for index, source in enumerate((ROOT / ".githooks/pre-commit", ROOT / "template/files/pre-commit.template.sh")):
            shutil.copy2(source, self.repo / ".githooks/pre-commit")
            (self.repo / ".githooks/pre-commit").chmod(0o755)
            for branch in ("noticket-001", "feature/noticket-001", "plain-ticket-001"):
                git(self.repo, "checkout", "-q", "-b", f"{branch}-{index}")
                (self.repo / "README.md").write_text(f"ordinary branch {branch}\n")
                git(self.repo, "add", "README.md")
                result = git(self.repo, "commit", "-m", "ordinary branch has no native ticket", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("GOV-AGENT-HOST-001", result.stderr)
                self.assertNotIn("GOV-CHANGE-LEASE-001", result.stderr)
                self.assertEqual(git(self.repo, "rev-parse", "HEAD").stdout, before)

    def test_local_audit_adopter_does_not_fence_embedded_ticket_substrings(self):
        self.profile("local-audit")
        shutil.copy2(ROOT / "template/files/pre-commit.template.sh", self.repo / ".githooks/pre-commit")
        (self.repo / ".githooks/pre-commit").chmod(0o755)
        for branch in ("noticket-001", "feature/noticket-001", "plain-ticket-001"):
            git(self.repo, "checkout", "-q", "-b", branch)
            (self.repo / "README.md").write_text(f"local audit ordinary branch {branch}\n")
            git(self.repo, "add", "README.md")
            result = git(self.repo, "commit", "-m", "ordinary local audit change", check=False)
            self.assertEqual(result.returncode, 0, result.stderr)

    def _build_seed_repo(self, name: str, hook_source: Path, *, extra_product_file: bool = False) -> tuple[Path, Path, str]:
        base = self.tmp / name
        remote = base / "remote.git"
        repo = base / "repo"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(remote))
        git(self.tmp, "init", "-q", "-b", "main", str(repo))
        (repo / ".githooks").mkdir(parents=True)
        shutil.copy2(hook_source, repo / ".githooks/pre-push")
        (repo / ".githooks/pre-push").chmod(0o755)
        git(repo, "config", "core.hooksPath", ".githooks")
        git(repo, "remote", "add", "origin", str(remote))

        pkg = {
            "schema": "new-project.package-manifest/v1",
            "files": [
                {"source": "template/files/pre-push.template.sh", "target": ".githooks/pre-push", "strategy": "managed", "executable": True},
                {"source": "governance/package-manifest.json", "target": ".governance/package-manifest.json", "strategy": "managed", "executable": False},
            ],
        }
        pkg_bytes = json.dumps(pkg, sort_keys=True).encode("utf-8")
        (repo / ".governance").mkdir()
        (repo / ".governance/package-manifest.json").write_bytes(pkg_bytes)
        (repo / ".governance/manifest.json").write_text(json.dumps({"schema": "new-project.governance/v2", "delivery": {"targetBranches": ["main"]}}))
        (repo / ".governance/required-checks.json").write_text(json.dumps({"repository": "example/demo"}))
        lock = {
            "schema": "new-project.lock/v1",
            "standard": {"id": "wellmanifest/new-project", "version": "0.20.175", "publicationStatus": "published"},
            "managedFiles": {".governance/package-manifest.json": hashlib.sha256(pkg_bytes).hexdigest()},
        }
        (repo / ".governance/manifest.lock.json").write_text(json.dumps(lock, sort_keys=True))
        for fname in ("README.md", "VERSION", "CHANGELOG.md", "TODO.md", ".gitignore"):
            (repo / fname).write_text("seed\n")
        (repo / "project/ticket-001").mkdir(parents=True)
        (repo / "project/TICKETS.md").write_text("| ticket-001 | open |\n")
        (repo / "project/ticket-001/README.md").write_text("# Ticket 001\n")
        (repo / "project/ticket-001/intent.json").write_text(json.dumps({"schema": "new-project.intent/v3", "ticket": "ticket-001"}))
        if extra_product_file:
            (repo / "src").mkdir()
            (repo / "src/app.py").write_text("print('hi')\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "chore: establish governed baseline (ticket-001)")
        sha = git(repo, "rev-parse", "HEAD").stdout.strip()
        receipt = {
            "schema": "new-project.seed-baseline-receipt/v1",
            "ticket": "ticket-001",
            "baselineSha": sha,
            "requestSha256": "a" * 64,
            "seedProfileRef": "seed-profile:new-project-native",
            "sourceAuthority": "session-new-repository-only",
            "productSourcePresent": False,
            "remoteEffects": 0,
        }
        (repo / ".subactor/receipts").mkdir(parents=True)
        (repo / ".subactor/receipts/seed-baseline.json").write_text(json.dumps(receipt))
        return repo, remote, sha

    def test_initial_empty_remote_seed_baseline_push_is_allowed_once_and_strictly_bounded(self) -> None:
        for idx, source in enumerate((HOOK, ROOT / ".githooks/pre-push")):
            with self.subTest(source=str(source)):
                # Positive: first push of valid single-root seed commit with receipt succeeds.
                repo, remote, sha = self._build_seed_repo(f"seed-ok-{idx}", source)
                ok = git(repo, "push", "-u", "origin", "main", check=False)
                self.assertEqual(ok.returncode, 0, ok.stderr)
                self.assertEqual(git(remote, "rev-parse", "refs/heads/main").stdout.strip(), sha)

                # Negative 1: once remote main exists, a second push to main is refused (GOV-PUSH-001).
                (repo / "README.md").write_text("second commit\n")
                git(repo, "add", "README.md")
                git(repo, "commit", "-q", "-m", "follow-up on main")
                second = git(repo, "push", "origin", "main", check=False)
                self.assertNotEqual(second.returncode, 0)
                self.assertIn("GOV-PUSH-001", second.stderr)
                self.assertEqual(git(remote, "rev-parse", "refs/heads/main").stdout.strip(), sha)

                # Negative 2: product file (src/app.py) in root commit with matching receipt is refused.
                repo_prod, rem_prod, _ = self._build_seed_repo(f"seed-prod-{idx}", source, extra_product_file=True)
                res_prod = git(repo_prod, "push", "origin", "main", check=False)
                self.assertNotEqual(res_prod.returncode, 0)
                self.assertIn("GOV-PUSH-001", res_prod.stderr)
                self.assertEqual(git(rem_prod, "show-ref", check=False).stdout.strip(), "")

                # Negative 3: symlinked receipt or another-branch:main refspec is refused.
                repo_sym, rem_sym, _ = self._build_seed_repo(f"seed-sym-{idx}", source)
                git(repo_sym, "branch", "ticket/001-other")
                refspec = git(repo_sym, "push", "origin", "ticket/001-other:main", check=False)
                self.assertNotEqual(refspec.returncode, 0)
                self.assertIn("GOV-PUSH-001", refspec.stderr)
                rfile = repo_sym / ".subactor/receipts/seed-baseline.json"
                real_copy = repo_sym / "real-receipt.json"
                shutil.copy2(rfile, real_copy)
                rfile.unlink()
                rfile.symlink_to(real_copy)
                sym_res = git(repo_sym, "push", "origin", "main", check=False)
                self.assertNotEqual(sym_res.returncode, 0)
                self.assertIn("GOV-PUSH-001", sym_res.stderr)
                self.assertEqual(git(rem_sym, "show-ref", check=False).stdout.strip(), "")

                # Negative 4: two-commit history on empty remote is refused.
                repo_two, rem_two, _ = self._build_seed_repo(f"seed-two-{idx}", source)
                (repo_two / "README.md").write_text("two\n")
                git(repo_two, "add", "README.md")
                git(repo_two, "commit", "-q", "-m", "chore: establish governed baseline (ticket-001)")
                two_sha = git(repo_two, "rev-parse", "HEAD").stdout.strip()
                rpath2 = repo_two / ".subactor/receipts/seed-baseline.json"
                rec2 = json.loads(rpath2.read_text())
                rec2["baselineSha"] = two_sha
                rpath2.write_text(json.dumps(rec2))
                res_two = git(repo_two, "push", "origin", "main", check=False)
                self.assertNotEqual(res_two.returncode, 0)
                self.assertIn("GOV-PUSH-001", res_two.stderr)
                self.assertEqual(git(rem_two, "show-ref", check=False).stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
