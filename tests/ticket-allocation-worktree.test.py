#!/usr/bin/env python3
"""Integration coverage for canonical file-backed ticket allocation."""

from __future__ import annotations

import json
import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlparse
from unittest.mock import patch

from adoption_upgrade_harmonization_test import AdoptionPlanFixture, ExistingOwnershipFixture

ROOT = Path(__file__).resolve().parents[1]


class TicketAllocationWorktreeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="new-project-ticket-allocation-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repository"
        self.root.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "core.excludesFile", os.devnull)
        (self.root / "project").mkdir()
        (self.root / ".governance").mkdir()
        shutil.copy2(ROOT / "project/new-ticket.sh", self.root / "project/new-ticket.sh")
        shutil.copy2(ROOT / "project/readme.sh", self.root / "project/readme.sh")
        shutil.copytree(ROOT / "template/files", self.root / "template/files")
        for name in ("manifest.default.json", "work-classification.dsl.json", "ticket-activity.json"):
            source = ROOT / "governance" / name
            target = self.root / ".governance" / ("manifest.json" if name == "manifest.default.json" else name)
            shutil.copy2(source, target)
        for name in ("ticket_activity.py", "ticket_input.py", "work_start_check.py", "worktree_overlap_check.py",
                     "ticket_storage.py", "ticket_allocation.py", "governance_check.py", "repository_policy.py"):
            shutil.copy2(ROOT / "scripts" / name, self.root / ".governance" / name)
        shutil.copy2(ROOT / "subprojects/worktrees/conformance.py", self.root / ".governance/worktree_path_check.py")
        (self.root / ".gitignore").write_text("/.worktrees/\n/.subactor/leases/\n", encoding="utf-8")
        (self.root / "README.md").write_text("fixture\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-m", "fixture baseline")

    def git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", *args], cwd=self.root, check=check, text=True,
                              capture_output=True, env={key: value for key, value in os.environ.items()
                                                         if not key.startswith("GIT_")})

    def allocate(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", "project/new-ticket.sh", "--title", "Canonical ticket", "--agent", "codex",
             "--writer-actor", "agent:codex", "--writer-session", "session-fixture",
             "--workstream", "application", "--worktree-slug", "canonical-ticket", *args],
            cwd=self.root, text=True, capture_output=True,
            env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
        )

    def test_file_ticket_is_created_only_in_canonical_linked_worktree(self) -> None:
        result = self.allocate()
        self.assertEqual(result.returncode, 0, result.stderr)
        receipts = [json.loads(line) for line in result.stdout.splitlines()
                    if line.startswith('{')]
        self.assertEqual(len(receipts), 1, result.stdout)
        receipt = receipts[0]
        self.assertEqual(receipt['schema'], 'new-project.ticket-allocation-result/v1')
        self.assertEqual(receipt['ticket'], 'ticket-001')
        self.assertEqual(receipt['branch'], 'ticket/001-canonical-ticket')
        self.assertEqual(receipt['worktreePath'], str(self.root / '.worktrees/ticket-001--canonical-ticket'))
        self.assertEqual(receipt['leasePath'], str(self.root / '.subactor/leases/ticket-001--canonical-ticket.json'))
        self.assertEqual(receipt['writerEnvironment'], {
            'NEW_PROJECT_WRITER_ACTOR': 'agent:codex',
            'NEW_PROJECT_WRITER_SESSION': 'session-fixture',
            'NEW_PROJECT_LEASE_REVISION': '1',
            'NEW_PROJECT_FENCING_TOKEN': '1',
        })
        self.assertEqual(receipt['storage'], 'files')
        self.assertEqual(receipt['kind'], 'delivery')
        self.assertFalse(receipt['executionAuthorized'])
        worktree = self.root / ".worktrees/ticket-001--canonical-ticket"
        self.assertTrue(worktree.is_dir())
        self.assertFalse((self.root / "project/ticket-001").exists())
        self.assertTrue((worktree / "project/ticket-001/README.md").is_file())
        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text(encoding="utf-8"))
        self.assertEqual(intent["ticket"], "ticket-001")
        self.assertEqual(self.git("-C", str(worktree), "branch", "--show-current").stdout.strip(),
                         "ticket/001-canonical-ticket")
        registration = (worktree / ".git").read_text(encoding="utf-8")
        self.assertNotIn(str(self.root), registration)
        self.assertEqual((self.root / ".git/new-project-ticket-high-water").read_text().strip(), "1")
        lease = self.root / ".subactor/leases/ticket-001--canonical-ticket.json"
        self.assertTrue(lease.is_file())
        payload = json.loads(lease.read_text(encoding="utf-8"))
        self.assertEqual(payload["ownerActor"], "agent:codex")
        self.assertEqual(payload["ownerSession"], "session-fixture")
        self.assertEqual(payload["ticketId"], "ticket-001")
        self.assertEqual(payload["branchRef"], "refs/heads/ticket/001-canonical-ticket")
        self.assertEqual(payload["worktreeId"], "ticket-001--canonical-ticket")
        verified = subprocess.run([sys.executable, str(ROOT / "scripts/change_lease_check.py"),
                                   "validate", str(lease)], text=True, capture_output=True)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(self.git("status", "--porcelain").stdout, "")

    def test_local_lease_uses_canonical_repository_slug_not_checkout_basename(self) -> None:
        origin = "git@github.com:example-org/canonical-project.git"
        self.git("remote", "add", "origin", origin)

        result = self.allocate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        worktree = self.root / ".worktrees/ticket-001--canonical-ticket"
        lease = json.loads((self.root / ".subactor/leases/ticket-001--canonical-ticket.json").read_text())
        self.assertEqual(lease["repositoryRef"], "example-org/canonical-project")
        self.assertNotEqual(lease["repositoryRef"], self.root.name)
        self.assertEqual(worktree.name, "ticket-001--canonical-ticket")
        verified = subprocess.run(
            [sys.executable, str(ROOT / "scripts/change_lease_check.py"), "validate",
             str(self.root / ".subactor/leases/ticket-001--canonical-ticket.json")],
            text=True,
            capture_output=True,
        )
        self.assertEqual(verified.returncode, 0, verified.stderr)

    def test_existing_repository_ref_normalizer_returns_canonical_uri_for_lease_slug(self) -> None:
        cases = (
            ("git@github.com:example-org/canonical-project.git", "git+ssh://github.com/example-org/canonical-project"),
            ("https://github.com/example-org/canonical-project.git", "https://github.com/example-org/canonical-project"),
            ("ssh://git@github.com/example-org/canonical-project.git", "git+ssh://github.com/example-org/canonical-project"),
        )
        for origin, expected in cases:
            with self.subTest(origin=origin):
                normalized = subprocess.run(
                    [sys.executable, str(ROOT / "scripts/ticket_allocation.py"), "repository-ref", "--url", origin],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.strip()
                parsed = urlparse(normalized)
                repository = "/".join(parsed.path.strip("/").split("/"))
                self.assertEqual(normalized, expected)
                self.assertEqual(repository, "example-org/canonical-project")
        source = (ROOT / "project/new-ticket.sh").read_text()
        self.assertIn('plan --repository "$layout_repository_name"', source)
        self.assertIn('"$WORKTREE_BRANCH" "$WORKTREE_SLUG" "$repository_ref"', source)

    def test_local_lease_without_origin_uses_canonical_clone_local_ref(self) -> None:
        expected = "local/" + hashlib.sha256(str(self.root.resolve()).encode()).hexdigest()

        result = self.allocate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        lease_path = self.root / ".subactor/leases/ticket-001--canonical-ticket.json"
        lease = json.loads(lease_path.read_text(encoding="utf-8"))
        self.assertEqual(lease["repositoryRef"], expected)
        verified = subprocess.run(
            [sys.executable, str(ROOT / "scripts/change_lease_check.py"), "validate", str(lease_path)],
            text=True,
            capture_output=True,
        )
        self.assertEqual(verified.returncode, 0, verified.stderr)

    def test_invalid_or_missing_identity_has_no_effect(self):
        before = self.git("status", "--porcelain").stdout
        for actor, session in (("", ""), ("agent:codex", "bad session"), ("bad\nactor", "session")):
            result = subprocess.run(["bash", "project/new-ticket.sh", "--workstream", "application"],
                cwd=self.root, text=True, capture_output=True,
                env={**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
                     "NEW_PROJECT_WRITER_ACTOR": actor, "NEW_PROJECT_WRITER_SESSION": session})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("GOV-CHANGE-LEASE-001", result.stderr)
            self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
            self.assertFalse((self.root / ".worktrees").exists())
            self.assertEqual(self.git("status", "--porcelain").stdout, before)

    def test_symlinked_canonical_component_fails_before_ticket_reservation(self) -> None:
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (self.root / ".worktrees").symlink_to(outside, target_is_directory=True)
        result = self.allocate()
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('new-project.ticket-allocation-result/v1', result.stdout)
        self.assertFalse((self.root / "project/ticket-001").exists())
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertFalse((outside / "ticket-001--canonical-ticket").exists())

    def dirty_primary(self) -> dict[str, bytes]:
        (self.root / "src").mkdir()
        (self.root / "src/other.py").write_text("original\n")
        self.git("add", "src/other.py")
        self.git("commit", "-m", "tracked unrelated source")
        (self.root / "src/other.py").write_text("staged change\n")
        self.git("add", "src/other.py")
        (self.root / "src/other.py").write_text("unstaged change\n")
        (self.root / ".planfile").mkdir()
        (self.root / ".planfile/current.yaml").write_text("operational: unchanged\n")
        return {name: (self.root / name).read_bytes()
                for name in ("src/other.py", ".planfile/current.yaml", ".git/index")}

    def test_scoped_allocation_preserves_unrelated_dirty_primary(self) -> None:
        before = self.dirty_primary()
        status = self.git("status", "--porcelain=v1", "--untracked-files=all").stdout
        head = self.git("rev-parse", "HEAD").stdout.strip()
        result = self.allocate("--path", "src/fix.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name, content in before.items():
            self.assertEqual((self.root / name).read_bytes(), content, name)
        self.assertEqual(self.git("status", "--porcelain=v1", "--untracked-files=all").stdout, status)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), head)
        self.assertEqual(self.git("branch", "--show-current").stdout.strip(), "main")
        worktree = self.root / ".worktrees/ticket-001--canonical-ticket"
        self.assertEqual(self.git("-C", str(worktree), "rev-parse", "HEAD").stdout.strip(), head)
        self.assertEqual((worktree / "src/other.py").read_text(), "original\n")
        self.assertFalse((worktree / ".planfile/current.yaml").exists())

    def test_exact_primary_alias_preserves_dirty_bytes_and_allocates_target(self) -> None:
        before = self.dirty_primary()
        head = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("update-ref", "refs/remotes/origin/main", head)
        self.git("checkout", "-b", "maintenance-alias")
        result = self.allocate("--path", "src/fix.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.git("branch", "--show-current").stdout.strip(), "maintenance-alias")
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), head)
        for name, content in before.items():
            self.assertEqual((self.root / name).read_bytes(), content, name)
        worktree = self.root / ".worktrees/ticket-001--canonical-ticket"
        self.assertEqual(self.git("-C", str(worktree), "rev-parse", "HEAD").stdout.strip(), head)
        self.assertEqual((worktree / "src/other.py").read_text(), "original\n")

    def test_refresh_remote_allocates_from_refreshed_origin_main(self) -> None:
        remote = Path(self.temp.name) / "origin.git"
        self.git("init", "--bare", "--quiet", str(remote))
        self.git("remote", "add", "origin", str(remote))
        self.git("push", "--quiet", "origin", "main")
        local = self.git("rev-parse", "HEAD").stdout.strip()
        refreshed = self.git("commit-tree", "HEAD^{tree}", "-p", local,
                             "-m", "origin main advanced").stdout.strip()
        self.git("push", "--quiet", "origin", f"{refreshed}:main")
        # Leave the local target and its tracking ref stale; --refresh-remote is
        # the explicit request to observe the refreshed origin target.
        self.git("update-ref", "refs/remotes/origin/main", local)
        result = self.allocate("--refresh-remote")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        worktree = self.root / ".worktrees/ticket-001--canonical-ticket"
        self.assertEqual(
            self.git("-C", str(worktree), "rev-parse", "HEAD").stdout.strip(),
            refreshed,
        )
        self.assertEqual(self.git("rev-parse", "refs/heads/main").stdout.strip(), local)

    def _prepare_refreshed_manifest_remote(self, mutator) -> tuple[str, str]:
        shutil.copy2(self.root / ".governance/manifest.json", self.root / ".governance/manifest.base.json")
        self.git("add", ".governance/manifest.base.json")
        self.git("commit", "-m", "record base manifest")
        remote = Path(self.temp.name) / "origin.git"
        self.git("init", "--bare", "--quiet", "-b", "main", str(remote))
        self.git("remote", "add", "origin", str(remote))
        self.git("push", "--quiet", "origin", "main")
        local = self.git("rev-parse", "HEAD").stdout.strip()

        clone = Path(self.temp.name) / "updater"
        subprocess.run(["git", "clone", "--quiet", "-b", "main", str(remote), str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "config", "user.name", "Fixture"], check=True)
        subprocess.run(["git", "-C", str(clone), "config", "user.email", "fixture@example.invalid"], check=True)
        manifest_path = clone / ".governance/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        mutator(manifest)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(clone), "add", ".governance/manifest.json"], check=True)
        subprocess.run(["git", "-C", str(clone), "commit", "-qm", "update manifest ownership"], check=True)
        refreshed = subprocess.check_output(["git", "-C", str(clone), "rev-parse", "HEAD"], text=True).strip()
        subprocess.run(["git", "-C", str(clone), "push", "--quiet", "origin", "main"], check=True)
        # Keep refs/remotes/origin/main stale at local so --refresh-remote triggers the fetch.
        self.git("update-ref", "refs/remotes/origin/main", local)
        return local, refreshed

    def test_refresh_remote_refuses_scope_removed_by_refreshed_target_before_reservation(self) -> None:
        def remove_src_ownership(manifest: dict) -> None:
            manifest["coordination"]["workstreams"]["application"]["ownedPaths"] = ["app/**"]

        local, _ = self._prepare_refreshed_manifest_remote(remove_src_ownership)
        result = self.allocate("--refresh-remote", "--path", "src/example.py")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("GOV-TICKET-ALLOCATION-003", result.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")
        self.assertTrue(not (self.root / ".worktrees").exists() or list((self.root / ".worktrees").iterdir()) == [])
        self.assertTrue(
            not (self.root / ".subactor/leases").exists() or list((self.root / ".subactor/leases").iterdir()) == []
        )
        self.assertEqual(self.git("rev-parse", "refs/heads/main").stdout.strip(), local)

        # Also test removal of the entire workstream on a fresh commit on origin/main.
        remote_clone = Path(self.temp.name) / "updater"
        manifest_path = remote_clone / ".governance/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        del manifest["coordination"]["workstreams"]["application"]
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(remote_clone), "add", ".governance/manifest.json"], check=True)
        subprocess.run(["git", "-C", str(remote_clone), "commit", "-qm", "drop application workstream"], check=True)
        subprocess.run(["git", "-C", str(remote_clone), "push", "--quiet", "origin", "main"], check=True)
        self.git("update-ref", "refs/remotes/origin/main", local)
        drop_result = self.allocate("--refresh-remote", "--path", "src/example.py")
        self.assertNotEqual(drop_result.returncode, 0)
        self.assertIn("GOV-TICKET-ALLOCATION-003", drop_result.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")
        self.assertTrue(not (self.root / ".worktrees").exists() or list((self.root / ".worktrees").iterdir()) == [])
        self.assertTrue(
            not (self.root / ".subactor/leases").exists() or list((self.root / ".subactor/leases").iterdir()) == []
        )

    def test_refresh_remote_admits_scope_still_owned_by_refreshed_target(self) -> None:
        def narrow_src_ownership(manifest: dict) -> None:
            manifest["coordination"]["workstreams"]["application"]["ownedPaths"] = ["src/example.py"]

        local, refreshed = self._prepare_refreshed_manifest_remote(narrow_src_ownership)
        result = self.allocate("--refresh-remote", "--path", "src/example.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        worktree = self.root / ".worktrees/ticket-001--canonical-ticket"
        self.assertEqual(self.git("-C", str(worktree), "rev-parse", "HEAD").stdout.strip(), refreshed)
        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text(encoding="utf-8"))
        self.assertIn("src/example.py", intent["allowedPaths"])
        lease_path = self.root / ".subactor/leases/ticket-001--canonical-ticket.json"
        self.assertTrue(lease_path.is_file())
        lease = json.loads(lease_path.read_text(encoding="utf-8"))
        self.assertEqual(lease["headSha"], refreshed)
        self.assertEqual(self.git("rev-parse", "refs/heads/main").stdout.strip(), local)

    def test_refresh_remote_preserves_an_ahead_local_target(self) -> None:
        remote = Path(self.temp.name) / "origin.git"
        self.git("init", "--bare", "--quiet", str(remote))
        self.git("remote", "add", "origin", str(remote))
        self.git("push", "--quiet", "origin", "main")
        local = self.git("rev-parse", "HEAD").stdout.strip()
        ahead = self.git("commit-tree", "HEAD^{tree}", "-p", local,
                         "-m", "local-only target commit").stdout.strip()
        self.git("checkout", "--quiet", "--force", "-B", "main", ahead)
        self.git("update-ref", "refs/remotes/origin/main", local)
        result = self.allocate("--refresh-remote")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        worktree = self.root / ".worktrees/ticket-001--canonical-ticket"
        self.assertEqual(
            self.git("-C", str(worktree), "rev-parse", "HEAD").stdout.strip(),
            ahead,
        )

    def allocate_raw(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", "project/new-ticket.sh", "--agent", "codex",
             "--writer-actor", "agent:codex", "--writer-session", "session-fixture", *args],
            cwd=self.root, text=True, capture_output=True,
            env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
        )

    def test_from_planfile_id_lookup_auto_refreshes_and_seeds_read_only(self) -> None:
        (self.root / ".gitignore").write_text("/.worktrees/\n/.subactor/leases/\n/.planfile/\n", encoding="utf-8")
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "ignore planfile store")

        def allow_scripts_in_refreshed(manifest: dict) -> None:
            manifest["coordination"]["workstreams"]["governance"]["ownedPaths"].append("scripts/**")

        local, refreshed = self._prepare_refreshed_manifest_remote(allow_scripts_in_refreshed)
        sprints_dir = self.root / ".planfile/sprints"
        sprints_dir.mkdir(parents=True)
        sprint_payload = {
            "version": 1,
            "data": {
                "sprint": {
                    "id": "current",
                    "tickets": {
                        "NP-094": {
                            "id": "NP-094",
                            "contract_version": "planfile.ticket/v1",
                            "name": "Seed allocator metadata from Planfile ticket",
                            "status": "open",
                            "priority": "high",
                            "labels": ["allocator", "ux", "feature"],
                            "files": ["project/new-ticket.sh", "scripts/runtime.sh"],
                            "description": (
                                "Summary line\n\n## Acceptance criteria\n"
                                "- [ ] Ingest planfile.ticket/v1 read-only\n"
                                "- [ ] Seed README.md and intent.json paths\n"
                            ),
                            "sync": {
                                "github": {
                                    "url": "https://github.com/wellmanifest/new-project/issues/809"
                                }
                            },
                        }
                    },
                }
            },
        }
        fast_path = sprints_dir / "current.yaml.fast.json"
        fast_bytes = json.dumps(sprint_payload, indent=2).encode("utf-8")
        fast_path.write_bytes(fast_bytes)

        result = self.allocate_raw("--workstream", "governance", "--from-planfile", "NP-094")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        receipt = next(json.loads(line) for line in result.stdout.splitlines() if line.startswith("{"))
        worktree = Path(receipt["worktreePath"])
        self.assertEqual(self.git("-C", str(worktree), "rev-parse", "HEAD").stdout.strip(), refreshed)
        self.assertEqual(self.git("rev-parse", "refs/heads/main").stdout.strip(), local)
        self.assertEqual(fast_path.read_bytes(), fast_bytes)

        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text(encoding="utf-8"))
        self.assertEqual(intent["summary"], "Seed allocator metadata from Planfile ticket")
        self.assertEqual(intent["classification"], {"kind": "FEATURE", "priority": "P1", "origin": "requested"})
        self.assertIn("project/new-ticket.sh", intent["allowedPaths"])
        self.assertIn("scripts/runtime.sh", intent["allowedPaths"])
        readme = (worktree / "project/ticket-001/README.md").read_text(encoding="utf-8")
        self.assertIn("Seeded read-only from Planfile ticket `NP-094` (https://github.com/wellmanifest/new-project/issues/809)", readme)
        self.assertIn("- [ ] AC-01: Ingest planfile.ticket/v1 read-only", readme)
        self.assertIn("- [ ] AC-02: Seed README.md and intent.json paths", readme)

    def test_from_planfile_explicit_file_and_cli_override_precedence(self) -> None:
        ticket_file = Path(self.temp.name) / "external-ticket.json"
        ticket_file.write_text(json.dumps({
            "id": "PLF-404",
            "contract_version": "planfile.ticket/v1",
            "name": "Seeded Title Should Be Overridden",
            "status": "open",
            "priority": "low",
            "labels": ["bug"],
            "files": ["src/from_planfile.py"],
            "acceptance_criteria": ["First seeded criterion"],
        }), encoding="utf-8")

        result = self.allocate_raw(
            "--workstream", "application",
            "--from-planfile", str(ticket_file),
            "--title", "Explicit CLI Title",
            "--priority", "P0",
            "--path", "src/extra_cli.py",
            "--worktree-slug", "explicit-override-slug",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        worktree = self.root / ".worktrees/ticket-001--explicit-override-slug"
        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text(encoding="utf-8"))
        self.assertEqual(intent["summary"], "Explicit CLI Title")
        self.assertEqual(intent["classification"], {"kind": "BUG", "priority": "P0", "origin": "regression"})
        self.assertIn("src/extra_cli.py", intent["allowedPaths"])
        self.assertIn("src/from_planfile.py", intent["allowedPaths"])
        readme = (worktree / "project/ticket-001/README.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] AC-01: First seeded criterion", readme)

    def _planfile_intake(self, paths: list[str]) -> dict:
        return {
            "id": "PLF-211",
            "contract_version": "planfile.ticket/v1",
            "name": "Use bounded scope",
            "status": "open",
            "inputs": {"autonomous_intake": {
                "schema": "wellmanifest.autonomy/autonomous-ticket-intake/v1",
                "repository": "Fixture/Example",
                "route": {"executor": "subactor-coding-agent", "operation": "code_implementation"},
                "goal": "Retain the exact selected files",
                "scope": {"allowedPaths": paths},
                "successCriteria": ["No unintended paths appear in the intent"],
                "consent": {"status": "valid", "grantId": "fixture-grant"},
            }},
        }

    def _seeded_allocation(self, ticket: dict, *args: str) -> subprocess.CompletedProcess[str]:
        seed = Path(self.temp.name) / "seed.json"
        original = json.dumps(ticket)
        seed.write_text(original, encoding="utf-8")
        result = self.allocate_raw(
            "--workstream", "application", "--from-planfile", str(seed),
            "--worktree-slug", "intake", *args,
        )
        self.assertEqual(seed.read_text(encoding="utf-8"), original)
        return result

    def _local_seed_origin(self) -> None:
        # Keep the canonical configured identity. Git transport is local only.
        remote = Path(self.temp.name) / "mirror.git"
        self.git("init", "--bare", "--quiet", "-b", "main", str(remote))
        url = "git@github.com:Fixture/Example.git"
        self.git("config", "protocol.allow", "never")
        self.git("config", "protocol.file.allow", "always")
        self.git("config", f"url.{remote.as_uri()}.insteadOf", url)
        self.git("remote", "add", "origin", url)
        self.git("push", "--quiet", "origin", "main")

    def test_from_planfile_keeps_nested_paths_without_files(self) -> None:
        self._local_seed_origin()
        paths = ["src/Case,Example.py", "src/other.py"]
        result = self._seeded_allocation(self._planfile_intake(paths))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        worktree = self.root / ".worktrees/ticket-001--intake"
        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text())
        self.assertCountEqual(
            intent["allowedPaths"], ["project/ticket-001/**", "TODO.md", "project/TICKETS.md", *paths],
        )
        lease = json.loads((self.root / ".subactor/leases/ticket-001--intake.json").read_text())
        self.assertEqual(lease["repositoryRef"], "Fixture/Example")

    def test_from_planfile_checks_equivalent_sources_against_nested_scope(self) -> None:
        self._local_seed_origin()
        paths = ["src/First.py", "src/second.py"]
        ticket = self._planfile_intake(paths)
        ticket.update(files=[], allowedPaths=list(reversed(paths)), labels=["repo:Fixture/Example"])
        ticket["sync"] = {"github": {"key": "Fixture/Example#201"}}
        ticket["inputs"]["autonomous_intake"]["scope"] = paths
        result = self._seeded_allocation(ticket, "--path", paths[0])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        intent = self.root / ".worktrees/ticket-001--intake/project/ticket-001/intent.json"
        self.assertCountEqual(
            json.loads(intent.read_text())["allowedPaths"],
            ["project/ticket-001/**", "TODO.md", "project/TICKETS.md", *paths],
        )

    def _reject_seed(self, ticket: dict, *args: str) -> None:
        previous = self.git("show-ref").stdout
        result = self._seeded_allocation(ticket, *args)
        self.assertEqual(result.returncode, 5, result.stdout + result.stderr)
        self.assertIn("GOV-TICKET-ALLOCATION-003", result.stderr)
        self.assertEqual(self.git("show-ref").stdout, previous)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertFalse((self.root / ".git/FETCH_HEAD").exists())
        self.assertFalse(list(self.root.glob(".worktrees/ticket-*")))
        self.assertFalse(list(self.root.glob(".subactor/leases/ticket-*")))
        self.assertFalse(list(self.root.glob("project/ticket-*")))

    def test_from_planfile_refuses_inconsistent_join_before_fetch(self) -> None:
        # No network or local mirror. A late refusal at fetch must fail this test.
        self.git("config", "protocol.allow", "never")
        self.git("remote", "add", "origin", "https://github.com/Fixture/Example.git")
        paths = ["src/one.py", "src/two.py"]
        self._reject_seed(dict(self._planfile_intake(paths), files=[",".join(paths)]))

    def test_from_planfile_refuses_conflicting_github_identity_before_fetch(self) -> None:
        self.git("config", "protocol.allow", "never")
        self.git("remote", "add", "origin", "https://github.com/Fixture/Example.git")
        ticket = self._planfile_intake(["src/first.py"])
        binding = {
            "repository": "Fixture/Example", "key": "Fixture/Example#201",
            "url": "https://github.com/Fixture/Example/issues/201", "id": "201",
        }
        for conflict in ({"repository": "Other/Example"}, {"id": 202},
                         {"key": "Fixture/Example#202"}, {"url": "https://github.com/Fixture/Example/issues/202"}):
            with self.subTest(conflict=conflict):
                self._reject_seed(dict(ticket, sync={"github": {**binding, **conflict}}))
        self._reject_seed(dict(ticket, sync="malformed"))
        self.git("remote", "set-url", "origin", "https://mirror.invalid/Fixture/Example.git")
        self._reject_seed(dict(ticket, sync={"github": binding}))
        self._reject_seed(dict(ticket, integration=["github"]))

    def test_from_planfile_refuses_bad_intake_without_side_effects(self) -> None:
        self.git("config", "protocol.allow", "never")
        self.git("remote", "add", "origin", "https://github.com/Fixture/Example.git")
        paths = ["src/Case.py", "src/second.py"]
        valid = self._planfile_intake(paths)
        for override in (
            {"files": ["src/case.py", paths[1]]}, {"files": paths[:1]},
            {"allowedPaths": paths + ["src/add.py"]}, {"allowedPaths": paths[0]},
            {"files": None}, {"inputs": {"autonomous_intake": "malformed"}},
            {"outputs": {"autonomous_admission": {"admitted": False}}},
            {"inputs": {"autonomous_intake": None}}, {"inputs": "malformed"},
            {"labels": ["repo:Another/Project"]},
            {"sync": {"github": {"key": "Other/Example#10"}}},
            {"sync": {"github": {"url": "https://github.com/Other/Example/issues/3"}}},
        ):
            with self.subTest(override=override):
                self._reject_seed(dict(valid, **override))
        for field in (
            {"repository": "Other/Example"}, {"repository": ""}, {"scope": None},
            {"scope": {}}, {"scope": {"allowedPaths": []}},
            {"scope": {"allowedPaths": paths, "forbiddenPaths": [paths[0]]}},
            {"scope": {"allowedPaths": paths, "unknown": []}},
            {"consent": {"status": "missing"}}, {"consent": {"status": "valid"}},
            {"consent": {"status": "valid", "grantId": "fixture", "expiresAt": "not-a-date"}},
            {"consent": {"status": "valid", "grantId": "fixture", "expiresAt": "2000-01-01T00:00:00Z"}},
            {"scope": {"allowedPaths": paths, "components": "invalid"}},
        ):
            with self.subTest(field=field):
                ticket = self._planfile_intake(paths)
                ticket["inputs"]["autonomous_intake"].update(field)
                self._reject_seed(ticket)
        for path in (None, 42, "", " ", " src/x", "src/../other", "src//x", "/outside",
                     "C:/file", "src\\file", "src/\nother", "src/\x00x", "**", "**/file"):
            with self.subTest(path=path):
                self._reject_seed(self._planfile_intake([path]))
        self._reject_seed(valid, "--path", "src/not-admitted.py")
        self.git("remote", "remove", "origin")
        self._reject_seed(valid)

    def test_from_planfile_rejects_duplicate_nested_keys_in_json_and_yaml(self) -> None:
        self.git("config", "protocol.allow", "never")
        self.git("remote", "add", "origin", "git@github.com:Fixture/Example.git")
        ticket = self._planfile_intake(["src/first.py"])
        raw = json.dumps(ticket).replace('"allowedPaths":', '"allowedPaths":["src/extra.py"],"allowedPaths":')
        for suffix in ("json", "yaml"):
            with self.subTest(suffix=suffix):
                seed = Path(self.temp.name) / f"ambiguous.{suffix}"
                seed.write_text(raw, encoding="utf-8")
                result = self.allocate_raw("--from-planfile", str(seed), "--workstream", "application")
                self.assertEqual(result.returncode, 5, result.stdout + result.stderr)
                self.assertIn("GOV-TICKET-ALLOCATION-003", result.stderr)
                self.assertFalse((self.root / ".git/FETCH_HEAD").exists())
                self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())

    def test_from_planfile_preserves_legacy_allowed_paths(self) -> None:
        ticket = {
            "id": "PLF-214", "name": "Legacy scope", "status": "open",
            "contract_version": "planfile.ticket/v1",
            "allowedPaths": ["src/Literal,File.py"],
        }
        result = self._seeded_allocation(ticket)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        intent = self.root / ".worktrees/ticket-001--intake/project/ticket-001/intent.json"
        self.assertIn("src/Literal,File.py", json.loads(intent.read_text())["allowedPaths"])

    def test_from_planfile_refuses_unowned_workstream_scope_before_reservation(self) -> None:
        ticket_file = Path(self.temp.name) / "unowned-scope.json"
        ticket_file.write_text(json.dumps({
            "id": "PLF-901",
            "contract_version": "planfile.ticket/v1",
            "name": "Frontend change routed to wrong workstream",
            "status": "open",
            "priority": "normal",
            "files": ["frontend/app.ts"],
        }), encoding="utf-8")
        local_head = self.git("rev-parse", "HEAD").stdout.strip()
        result = self.allocate_raw("--workstream", "governance", "--from-planfile", str(ticket_file))
        self.assertEqual(result.returncode, 5, result.stdout + result.stderr)
        self.assertIn("GOV-TICKET-ALLOCATION-003", result.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")
        self.assertTrue(not (self.root / ".worktrees").exists() or list((self.root / ".worktrees").iterdir()) == [])
        self.assertTrue(
            not (self.root / ".subactor/leases").exists() or list((self.root / ".subactor/leases").iterdir()) == []
        )
        self.assertEqual(self.git("rev-parse", "refs/heads/main").stdout.strip(), local_head)

    def test_from_planfile_refuses_missing_invalid_terminal_and_unsafe_paths_before_reservation(self) -> None:
        sprints_dir = self.root / ".planfile/sprints"
        sprints_dir.mkdir(parents=True)
        (sprints_dir / "current.yaml.fast.json").write_text("{}", encoding="utf-8")
        bad_schema = Path(self.temp.name) / "bad-schema.json"
        bad_schema.write_text(json.dumps({
            "id": "PLF-1", "contract_version": "planfile.ticket/v99", "name": "Bad", "status": "open",
        }), encoding="utf-8")
        terminal = Path(self.temp.name) / "terminal.json"
        terminal.write_text(json.dumps({
            "id": "PLF-2", "contract_version": "planfile.ticket/v1", "name": "Closed", "status": "done",
        }), encoding="utf-8")
        traversal = Path(self.temp.name) / "traversal.json"
        traversal.write_text(json.dumps({
            "id": "PLF-3", "contract_version": "planfile.ticket/v1", "name": "Unsafe", "status": "open",
            "files": ["../escape.py"],
        }), encoding="utf-8")
        absolute = Path(self.temp.name) / "absolute.json"
        absolute.write_text(json.dumps({
            "id": "PLF-4", "contract_version": "planfile.ticket/v1", "name": "Abs", "status": "open",
            "files": ["/etc/passwd"],
        }), encoding="utf-8")

        for selector in ("NP-MISSING", str(bad_schema), str(terminal), str(traversal), str(absolute)):
            with self.subTest(selector=selector):
                result = self.allocate_raw("--workstream", "application", "--from-planfile", selector)
                self.assertEqual(result.returncode, 5, result.stdout + result.stderr)
                self.assertIn("GOV-TICKET-ALLOCATION-003", result.stderr)
                self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
                self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")

    def test_nonmatching_primary_alias_is_refused_before_reservation(self) -> None:
        head = self.git("rev-parse", "HEAD").stdout.strip()
        other = self.git("commit-tree", "HEAD^{tree}", "-p", head, "-m", "Other observed commit").stdout.strip()
        self.git("checkout", "-b", "maintenance-alias")
        for local, remote, detached in ((head, None, False), (head, other, False),
                                        (other, head, False), (head, head, True)):
            with self.subTest(local=local, remote=remote, detached=detached):
                self.git("update-ref", "refs/heads/main", local)
                if remote:
                    self.git("update-ref", "refs/remotes/origin/main", remote)
                else:
                    self.git("update-ref", "-d", "refs/remotes/origin/main")
                if detached:
                    self.git("checkout", "--detach", head)
                result = self.allocate("--path", "src/fix.py")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("GOV-TICKET-ALLOCATION-003", result.stderr)
                self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
                self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")

    @unittest.skipUnless(os.name == "posix", "executable interpreter fixture")
    def test_alias_target_race_is_refused_before_reservation(self) -> None:
        head = self.git("rev-parse", "HEAD").stdout.strip()
        other = self.git("commit-tree", "HEAD^{tree}", "-p", head, "-m", "Changed target").stdout.strip()
        self.git("update-ref", "refs/remotes/origin/main", head)
        self.git("checkout", "-b", "maintenance-alias")
        shim = Path(self.temp.name) / "shim"
        shim.mkdir()
        interpreter = shim / "python3"
        interpreter.write_text("#!" + sys.executable + "\n" + "\n".join([
            "import subprocess, sys",
            "args = sys.argv[1:]",
            "result = subprocess.run([" + repr(sys.executable) + ", *args])",
            "if len(args) >= 2 and args[0].endswith('worktree_path_check.py') and args[1] == 'validate':",
            "    subprocess.run(['git', 'update-ref', 'refs/remotes/origin/main', " + repr(other) + "], check=True)",
            "raise SystemExit(result.returncode)",
        ]) + "\n")
        interpreter.chmod(0o755)
        with patch.dict(os.environ, {"PATH": str(shim) + os.pathsep + os.environ["PATH"]}):
            result = self.allocate("--path", "src/fix.py")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("changed before ticket reservation", result.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")
        self.assertEqual(self.git("branch", "--show-current").stdout.strip(), "maintenance-alias")

    def test_overlapping_dirty_primary_refused_without_reservation(self) -> None:
        before = self.dirty_primary()
        result = self.allocate("--path", "src/other.py")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pending-delta", result.stdout + result.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")
        for name, content in before.items():
            self.assertEqual((self.root / name).read_bytes(), content, name)

    def test_unscoped_dirty_primary_refused_without_reservation(self) -> None:
        (self.root / ".planfile").mkdir()
        (self.root / ".planfile/current.yaml").write_text("operational: unchanged\n")
        result = self.allocate()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("explicit", result.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")
        self.assertEqual((self.root / ".planfile/current.yaml").read_text(), "operational: unchanged\n")

    def test_linked_checkout_request_still_materializes_only_in_primary_layout(self) -> None:
        first = self.allocate()
        self.assertEqual(first.returncode, 0, first.stderr)
        linked = self.root / ".worktrees/ticket-001--canonical-ticket"
        second = subprocess.run(
            ["bash", "project/new-ticket.sh", "--title", "Second ticket", "--agent", "codex",
             "--writer-actor", "agent:codex", "--writer-session", "session-fixture",
             "--workstream", "application", "--worktree-slug", "second-ticket"],
            cwd=linked, text=True, capture_output=True,
            env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
        )
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertTrue((self.root / ".worktrees/ticket-002--second-ticket/project/ticket-002").is_dir())
        self.assertFalse((linked / "project/ticket-002").exists())
        self.assertFalse((self.root / "project/ticket-002").exists())
        self.assertEqual((self.root / ".git/new-project-ticket-high-water").read_text().strip(), "2")

    def test_long_title_bounds_derived_slug_within_lease_id_limit_and_allows_commit(self) -> None:
        shutil.copy2(ROOT / "scripts/change_lease_check.py", self.root / ".governance/change_lease_check.py")
        shutil.copy2(ROOT / "subprojects/change-lease/change-lease.schema.json", self.root / ".governance/change-lease.schema.json")
        self.git("add", ".governance/change_lease_check.py", ".governance/change-lease.schema.json")
        self.git("commit", "-m", "install change_lease_check")
        long_title = (
            "Align fakturapp version source across all billing connectors and standardize "
            "retry handling when upstream VAT validation endpoints return transient errors "
            "during scheduled nightly invoice reconciliation across tenant clusters"
        )
        self.assertGreater(len(long_title), 180)
        result = subprocess.run(
            ["bash", "project/new-ticket.sh", "--title", long_title, "--agent", "codex",
             "--writer-actor", "agent:codex", "--writer-session", "session-fixture",
             "--workstream", "application"],
            cwd=self.root, text=True, capture_output=True,
            env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        receipt = json.loads([line for line in result.stdout.splitlines() if line.startswith("{")][-1])
        lease_path = Path(receipt["leasePath"])
        lease = json.loads(lease_path.read_text(encoding="utf-8"))
        self.assertLessEqual(len(lease["leaseId"]), 160)
        self.assertRegex(lease["worktreeId"], r"^ticket-001--[a-z0-9]+(-[a-z0-9]+)*$")
        verified = subprocess.run(
            [sys.executable, str(ROOT / "scripts/change_lease_check.py"), "validate", str(lease_path)],
            text=True, capture_output=True,
        )
        self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)
        writer_ok = subprocess.run(
            [sys.executable, str(ROOT / "scripts/change_lease_check.py"),
             "writer-check", "--root", receipt["worktreePath"], "--operation", "commit",
             "--ref", lease["branchRef"], "--actor", "agent:codex", "--session", "session-fixture",
             "--revision", "1", "--fencing", "1"],
            text=True, capture_output=True,
        )
        self.assertEqual(writer_ok.returncode, 0, writer_ok.stdout + writer_ok.stderr)

    def test_distinct_long_titles_with_shared_prefix_produce_distinct_bounded_slugs(self) -> None:
        prefix = "standardize " + "-".join(["component"] * 18) + " "
        self.assertGreater(len(prefix), 160)
        slugs = []
        for idx in ("alpha", "beta"):
            res = subprocess.run(
                ["bash", "project/new-ticket.sh", "--title", f"{prefix}{idx}", "--agent", "codex",
                 "--writer-actor", "agent:codex", "--writer-session", f"session-{idx}",
                 "--workstream", "application", "--force-new"],
                cwd=self.root, text=True, capture_output=True,
                env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            receipt = json.loads([line for line in res.stdout.splitlines() if line.startswith("{")][-1])
            lease = json.loads(Path(receipt["leasePath"]).read_text(encoding="utf-8"))
            self.assertLessEqual(len(lease["leaseId"]), 160)
            slugs.append(lease["leaseId"].split(f"allocation-{receipt['ticket']}-", 1)[1])
        self.assertEqual(len(set(slugs)), 2)

    def test_explicit_overlong_worktree_slug_fails_before_reserving_ticket_or_worktree(self) -> None:
        overlong_slug = "-".join(["segment"] * 22)  # 22*8 - 1 = 175 chars -> leaseId > 160
        result = subprocess.run(
            ["bash", "project/new-ticket.sh", "--title", "Short title", "--agent", "codex",
             "--writer-actor", "agent:codex", "--writer-session", "session-fixture",
             "--workstream", "application", "--worktree-slug", overlong_slug],
            cwd=self.root, text=True, capture_output=True,
            env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
        )
        self.assertEqual(result.returncode, 5)
        self.assertIn("--worktree-slug", result.stderr)
        self.assertIn("160", result.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertFalse((self.root / ".worktrees").exists())
        self.assertFalse((self.root / ".subactor/leases").exists())

    def test_implicit_allocation_emits_writer_environment_and_passes_precommit_without_reading_lease(self) -> None:
        (self.root / ".githooks").mkdir(exist_ok=True)
        hook_target = self.root / ".githooks/pre-commit"
        shutil.copy2(ROOT / ".githooks/pre-commit", hook_target)
        hook_target.chmod(hook_target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        shutil.copy2(ROOT / "scripts/change_lease_check.py", self.root / ".governance/change_lease_check.py")
        shutil.copy2(ROOT / "subprojects/change-lease/change-lease.schema.json", self.root / ".governance/change-lease.schema.json")
        self.git("add", ".githooks/pre-commit", ".governance/change_lease_check.py", ".governance/change-lease.schema.json")
        self.git("commit", "-m", "enable writer hook in fixture")
        self.git("config", "core.hooksPath", ".githooks")

        clean_env = {
            key: value for key, value in os.environ.items()
            if not key.startswith("GIT_") and not key.startswith("NEW_PROJECT_")
        }
        result = subprocess.run(
            ["bash", "project/new-ticket.sh", "--title", "Implicit writer ticket", "--agent", "codex",
             "--workstream", "application", "--worktree-slug", "implicit-writer-ticket"],
            cwd=self.root, text=True, capture_output=True, env=clean_env,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        receipt = next(
            json.loads(line) for line in result.stdout.splitlines()
            if line.startswith("{") and "new-project.ticket-allocation-result/v1" in line
        )
        writer_env = receipt["writerEnvironment"]
        self.assertIsInstance(writer_env, dict)
        self.assertEqual(set(writer_env), {
            "NEW_PROJECT_WRITER_ACTOR",
            "NEW_PROJECT_WRITER_SESSION",
            "NEW_PROJECT_LEASE_REVISION",
            "NEW_PROJECT_FENCING_TOKEN",
        })
        self.assertEqual(writer_env["NEW_PROJECT_WRITER_ACTOR"], "agent:codex")
        self.assertTrue(writer_env["NEW_PROJECT_WRITER_SESSION"].startswith("allocation-"), writer_env)
        self.assertEqual(writer_env["NEW_PROJECT_LEASE_REVISION"], "1")
        self.assertEqual(writer_env["NEW_PROJECT_FENCING_TOKEN"], "1")

        worktree = Path(receipt["worktreePath"])
        (worktree / "src").mkdir(exist_ok=True)
        (worktree / "src/deliverable.py").write_text("VALUE = 1\n", encoding="utf-8")
        self.git("-C", str(worktree), "add", "src/deliverable.py", f"project/{receipt['ticket']}")

        missing = subprocess.run(
            ["git", "-C", str(worktree), "commit", "-m", "commit without writerEnvironment"],
            text=True, capture_output=True, env=clean_env,
        )
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("GOV-CHANGE-LEASE-001", missing.stdout + missing.stderr)

        wrong_fence = subprocess.run(
            ["git", "-C", str(worktree), "commit", "-m", "commit with stale fencing"],
            text=True, capture_output=True, env={**clean_env, **writer_env, "NEW_PROJECT_FENCING_TOKEN": "2"},
        )
        self.assertNotEqual(wrong_fence.returncode, 0)
        self.assertIn("GOV-CHANGE-LEASE-002", wrong_fence.stdout + wrong_fence.stderr)

        ok = subprocess.run(
            ["git", "-C", str(worktree), "commit", "-m", "commit using emitted writerEnvironment"],
            text=True, capture_output=True, env={**clean_env, **writer_env},
        )
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("GOV-CHANGE-LEASE-PASS", ok.stdout + ok.stderr)

    def test_scaffold_only_allocation_emits_null_writer_environment(self) -> None:
        scaffold = Path(self.temp.name) / "non_git_scaffold"
        (scaffold / "project").mkdir(parents=True)
        (scaffold / ".governance").mkdir()
        shutil.copy2(ROOT / "project/new-ticket.sh", scaffold / "project/new-ticket.sh")
        shutil.copy2(ROOT / "project/readme.sh", scaffold / "project/readme.sh")
        shutil.copytree(ROOT / "template/files", scaffold / "template/files")
        for name in ("manifest.default.json", "work-classification.dsl.json", "ticket-activity.json"):
            source = ROOT / "governance" / name
            target = scaffold / ".governance" / ("manifest.json" if name == "manifest.default.json" else name)
            shutil.copy2(source, target)
        for name in (
            "ticket_activity.py", "ticket_input.py", "work_start_check.py", "worktree_overlap_check.py",
            "ticket_storage.py", "ticket_allocation.py", "governance_check.py", "repository_policy.py",
        ):
            shutil.copy2(ROOT / "scripts" / name, scaffold / ".governance" / name)

        clean_env = {
            key: value for key, value in os.environ.items()
            if not key.startswith("GIT_") and not key.startswith("NEW_PROJECT_")
        }
        # Test data may live inside another checkout. This scenario needs a standalone scaffold.
        clean_env["GIT_CEILING_DIRECTORIES"] = str(scaffold.parent.resolve())
        result = subprocess.run(
            ["bash", "project/new-ticket.sh", "--title", "Scaffold only", "--agent", "codex",
             "--workstream", "application"],
            cwd=scaffold, text=True, capture_output=True, env=clean_env,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        receipt = next(
            json.loads(line) for line in result.stdout.splitlines()
            if line.startswith("{") and "new-project.ticket-allocation-result/v1" in line
        )
        self.assertEqual(receipt["kind"], "scaffold-only")
        self.assertIsNone(receipt["leasePath"])
        self.assertIsNone(receipt["writerEnvironment"])

    def test_integration_required_paths_rejected_in_other_workstreams(self) -> None:
        manifest_path = self.root / ".governance/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["coordination"]["workstreams"]["application"]["ownedPaths"] = ["src/**", "tests/**", "contracts/**"]
        manifest["coordination"]["workstreams"]["integration"]["ownedPaths"].extend(["tests/test_worker.py", "contracts/**"])
        manifest["coordination"]["integration"]["requiredForPaths"] = ["tests/test_worker.py", "contracts/**"]
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        self.git("add", ".governance/manifest.json")
        self.git("commit", "-m", "configure integration requiredForPaths")
        local = self.git("rev-parse", "HEAD").stdout.strip()

        refused = self.allocate("--path", "tests/test_worker.py")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("owned by integration", refused.stderr)
        self.assertIn("integration requiredForPaths", refused.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")
        self.assertFalse((self.root / ".worktrees").exists())
        self.assertFalse((self.root / ".subactor/leases").exists())
        self.assertEqual(self.git("rev-parse", "refs/heads/main").stdout.strip(), local)

        sys.path.insert(0, str(self.root / ".governance"))
        try:
            import ticket_storage
            for shared_path in ("tests/test_worker.py", "contracts/api.json"):
                with self.subTest(shared_path=shared_path):
                    with self.assertRaisesRegex(
                        ticket_storage.ScopeOwnershipError,
                        r"owned by integration \(integration requiredForPaths\)",
                    ):
                        ticket_storage.scoped_paths(self.root, "application", [shared_path])
            self.assertEqual(
                ticket_storage.scoped_paths(self.root, "application", ["tests/test_other.py"]),
                ["tests/test_other.py"],
            )
            self.assertEqual(
                ticket_storage.scoped_paths(self.root, "application", ["tests/**"]),
                ["tests/**"],
            )
            self.assertEqual(
                ticket_storage.scoped_paths(self.root, "integration", ["tests/test_worker.py"]),
                ["tests/test_worker.py"],
            )
        finally:
            sys.path.remove(str(self.root / ".governance"))

        integration_ok = self.allocate(
            "--workstream", "integration",
            "--worktree-slug", "integration-worker-contract",
            "--path", "tests/test_worker.py",
        )
        self.assertEqual(integration_ok.returncode, 0, integration_ok.stdout + integration_ok.stderr)

    def test_refresh_remote_refuses_path_moved_to_integration_required_paths(self) -> None:
        def setup_remote_requirement(manifest: dict) -> None:
            manifest["coordination"]["workstreams"]["application"]["ownedPaths"] = ["src/**", "tests/**"]
            manifest["coordination"]["integration"]["requiredForPaths"] = ["tests/test_worker.py"]

        local, _ = self._prepare_refreshed_manifest_remote(setup_remote_requirement)
        result = self.allocate("--refresh-remote", "--path", "tests/test_worker.py")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("GOV-TICKET-ALLOCATION-003", result.stderr)
        self.assertIn("owned by integration", result.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(self.git("branch", "--list", "ticket/*").stdout, "")
        self.assertTrue(not (self.root / ".worktrees").exists() or list((self.root / ".worktrees").iterdir()) == [])
        self.assertTrue(
            not (self.root / ".subactor/leases").exists() or list((self.root / ".subactor/leases").iterdir()) == []
        )
        self.assertEqual(self.git("rev-parse", "refs/heads/main").stdout.strip(), local)


ALLOCATOR = ROOT / "project/new-ticket.sh"
SOURCE = ALLOCATOR.read_text()
LEASE_WRITER = SOURCE.split('from datetime import datetime, timedelta, timezone\n', 1)[1].split('\nPY\n', 1)[0]
LEASE_WRITER = 'from datetime import datetime, timedelta, timezone\n' + LEASE_WRITER


@unittest.skipUnless(hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY"),
                     "POSIX directory-descriptor fixture")
class LeaseRaceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='allocator-lease-race-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / 'repository'
        self.root.mkdir()
        self.intent = self.root / 'intent.json'
        self.intent.write_text(json.dumps({'allowedPaths': ['src/fix.py']}))
        self.lease = self.root / '.subactor/leases/ticket-001--fixture.json'
        self.outside = Path(temporary.name) / 'outside'
        self.outside.mkdir()
        self.arguments = ['allocator-lease-writer', str(self.intent), str(self.lease),
                          'ticket-001', 'application', 'ticket/001-fixture', 'fixture',
                          'fixture/repository', 'main', 'a' * 40, 'agent:fixture', 'session-fixture',
                          '2026-10-11T21:00:00Z']

    def execute(self):
        with patch.object(sys, 'argv', self.arguments):
            exec(compile(LEASE_WRITER, str(ALLOCATOR), 'exec'), {})

    def captured_execution(self):
        try:
            self.execute()
        except (OSError, SystemExit) as error:
            return error
        return None

    def test_normal_write_creates_private_valid_lease(self):
        self.execute()
        data = json.loads(self.lease.read_text())
        self.assertEqual(data['ticketId'], 'ticket-001')
        self.assertEqual(data['fencingToken'], 1)
        self.assertEqual(stat.S_IMODE(self.lease.stat().st_mode), 0o600)

    def test_existing_lease_is_never_overwritten(self):
        self.lease.parent.mkdir(parents=True)
        self.lease.write_bytes(b'original lease')
        self.assertIsNotNone(self.captured_execution())
        self.assertEqual(self.lease.read_bytes(), b'original lease')

    def test_existing_parent_symlink_creates_nothing_outside(self):
        (self.root / '.subactor').symlink_to(self.outside, target_is_directory=True)
        self.assertIsNotNone(self.captured_execution())
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_parent_replacement_before_final_open_cannot_redirect_write(self):
        self.lease.parent.mkdir(parents=True)
        saved = self.lease.parent.with_name('leases-original')
        original_open = os.open
        attacked = []

        def racing_open(path, flags, *args, **kwargs):
            if flags & os.O_CREAT:
                self.lease.parent.rename(saved)
                self.lease.parent.symlink_to(self.outside, target_is_directory=True)
                attacked.append(True)
            return original_open(path, flags, *args, **kwargs)

        supported = (os.supports_dir_fd - {original_open}) | {racing_open}
        with patch.object(os, 'open', racing_open), patch.object(os, 'supports_dir_fd', supported):
            self.execute()
        self.assertEqual(attacked, [True])
        self.assertFalse((self.outside / self.lease.name).exists())
        self.assertTrue((saved / self.lease.name).is_file())

    def test_new_directory_replaced_before_traversal_is_rejected(self):
        (self.root / '.subactor').mkdir()
        saved = self.lease.parent.with_name('leases-original')
        original_mkdir = os.mkdir
        attacked = []

        def racing_mkdir(path, *args, **kwargs):
            result = original_mkdir(path, *args, **kwargs)
            if os.fspath(path) in {'leases', str(self.lease.parent)}:
                self.lease.parent.rename(saved)
                self.lease.parent.symlink_to(self.outside, target_is_directory=True)
                attacked.append(True)
            return result

        supported = (os.supports_dir_fd - {original_mkdir}) | {racing_mkdir}
        with patch.object(os, 'mkdir', racing_mkdir), patch.object(os, 'supports_dir_fd', supported):
            self.assertIsNotNone(self.captured_execution())
        self.assertEqual(attacked, [True])
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_unsupported_host_fails_before_ticket_reservation(self):
        fixture = TicketAllocationWorktreeTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        shim = self.root / "shim"
        shim.mkdir()
        interpreter = shim / "python3"
        interpreter.write_text("#!" + sys.executable + "\n" + "\n".join([
            "import os, sys",
            "if sys.argv[1:] == ['-']:",
            "    code = sys.stdin.read()",
            "    if 'race-resistant lease creation is unsupported on this host' in code:",
            "        os.supports_dir_fd = set()",
            "    exec(compile(code, '<injected-host-capabilities>', 'exec'), {'__name__': '__main__'})",
            "else:",
            "    os.execv(sys.executable, [sys.executable, *sys.argv[1:]])",
        ]) + "\n")
        interpreter.chmod(0o755)
        before = fixture.git("status", "--porcelain").stdout
        with patch.dict(os.environ, {"PATH": str(shim) + os.pathsep + os.environ["PATH"]}):
            result = fixture.allocate()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("race-resistant lease creation is unsupported", result.stderr)
        self.assertFalse((fixture.root / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(fixture.git("branch", "--list", "ticket/*").stdout, "")
        self.assertFalse((fixture.root / ".subactor").exists())
        self.assertEqual(fixture.git("status", "--porcelain").stdout, before)

    def test_unsupported_directory_api_fails_before_lease_side_effects(self):
        with patch.object(os, 'supports_dir_fd', set()):
            self.assertIsNotNone(self.captured_execution())
        self.assertFalse((self.root / '.subactor').exists())



class SettledUpgradeAdmissionTest(AdoptionPlanFixture, unittest.TestCase):
    """Build two immutable fixture packages on either side of the settlement change."""

    missing_targets = {".cache", ".gitattributes"}

    @classmethod
    def configure_old_source(cls):
        # Model the stricter historical checker before the old package is committed
        # and installed. Never patch an adopter or adjust an installed hash.
        checker = cls.source / "scripts/work_start_check.py"
        code = checker.read_text()
        start = code.index("        if contribution and not entry[")
        end = code.index("        pending_paths =", start)
        code = code[:start] + code[end:]
        start = code.index("            if _settled_merged_branch(")
        end = code.index("            blockers.append(", start)
        checker.write_text(code[:start] + code[end:])

    def setUp(self):
        super().setUp()
        from work_start_test import WorkStartTest
        import ticket_activity

        # A previous governance PR legitimately changed its own concurrency limit.
        # The incoming package must retain it while adding the new seed.
        fixture = WorkStartTest()
        fixture.root = self.target
        self.peer = fixture.sibling(stream="governance", paths=[".governance/manifest.json"])
        manifest = self.peer / ".governance/manifest.json"
        doc = json.loads(manifest.read_text())
        doc["coordination"]["maxActiveTicketsPerWorkstream"] = 4
        manifest.write_text(json.dumps(doc, indent=2) + "\n")
        fixture.git(self.peer, "add", ".")
        fixture.git(self.peer, "commit", "-m", "Adjust concurrency")
        with (self.peer / "project/ticket-001/README.md").open("a") as notes:
            notes.write("Reviewed concurrency change.\n")
        fixture.git(self.peer, "commit", "-am", "Final review")
        self.tip = fixture.git(self.peer, "rev-parse", "HEAD")
        fixture.git(self.target, "merge", "--squash", "ticket/001-fixture")
        fixture.git(self.target, "commit", "-m", "Integrated fixture (#1)")
        fixture.git(self.target, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.registry = ticket_activity.record(self.target, {
            "receiptRef": "receipt:test/merged-001", "ticket": "ticket-001",
            "outcome": "merged", "headSha": self.tip, "targetBranch": "main",
            "terminalSha": fixture.git(self.target, "rev-parse", "HEAD"),
            "occurredAt": "2026-12-20T21:00:00Z",
        })
        self.lease = fixture._write_lease(
            fixture._released_lease_doc(head_sha=self.tip, stream="governance")
        )
        self.plan = self.export()
        self.assertIn(".cache", self.plan["ownershipAdditions"])
        self.assertIn(".governance/manifest.json", self.plan["allowedPaths"])
        self.env = self.publication_environment()

    def allocate(self, *args):
        return self.command(
            self.target, "bash", str(self.source / "project/new-ticket.sh"),
            "--title", "Upgrade settled installation", "--agent", "fixture",
            "--writer-actor", "agent:fixture", "--writer-session", "session-fixture",
            "--workstream", "governance", "--worktree-slug", "verified-upgrade",
            "--standard-adoption-plan", str(self.plan_path), *args, env=self.env, check=False,
        )

    def assert_refused(self, *args):
        result = self.allocate(*args)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.target / ".git/new-project-ticket-high-water").exists())
        self.assertEqual(self.command(self.target, "git", "branch", "--list",
                                      "ticket/*-verified-upgrade").stdout, "")

    def test_exact_upgrade_rechecks_installed_pending_delta_without_removing_peer(self):
        args = ["--root", ".", "--workstream", "governance", "--storage", "files",
                "--allocation-check", *("--path=" + p for p in self.plan["allowedPaths"])]
        before = self.command(self.target, sys.executable, ".governance/work_start_check.py",
                              *args, check=False)
        self.assertEqual(before.returncode, 3, before.stderr)
        self.assertEqual(json.loads(before.stdout)["blockers"][0]["reason"], "pending-delta")
        evidence = [self.lease, self.registry, self.plan_path, self.target / ".git/index"]
        original = [p.read_bytes() for p in evidence]
        result = self.allocate()
        self.assertEqual(result.returncode, 0, result.stderr[-1800:])
        allocated = next(json.loads(line) for line in result.stdout.splitlines()
                         if line.startswith("{") and "ticket-allocation-result" in line)
        self.assertFalse(allocated["executionAuthorized"])
        intent = json.loads((Path(allocated["worktreePath"]) / "project" / allocated["ticket"]
                             / "intent.json").read_text())
        self.assertEqual(intent["delivery"], self.plan["delivery"])
        self.assertTrue(set(self.plan["allowedPaths"]) <= set(intent["allowedPaths"]))
        self.assertEqual([p.read_bytes() for p in evidence], original)
        self.assertEqual(self.command(self.peer, "git", "rev-parse", "HEAD").stdout.strip(), self.tip)
        self.assertFalse((self.target / ".cache").exists())

    def test_retained_branch_without_worktree_requires_the_same_settlement(self):
        self.command(self.target, "git", "worktree", "remove", str(self.peer))
        result = self.allocate()
        self.assertEqual(result.returncode, 0, result.stderr[-1800:])
        self.assertIn("Verified settled history", result.stderr)
        self.assertEqual(self.command(self.target, "git", "rev-parse",
                                      "ticket/001-fixture").stdout.strip(), self.tip)

    def test_wrong_canonical_plan_cannot_be_substituted_for_an_external_one(self):
        correct = self.plan_path.read_bytes()
        self.plan_path.write_text(json.dumps({"schema": self.plan["schema"]}))
        self.plan_path = self.case / "other.json"
        self.plan_path.write_bytes(correct)
        self.assert_refused()

    def test_unrelated_allocation_cannot_consume_the_upgrade_plan(self):
        result = self.command(
            self.target, "bash", str(self.source / "project/new-ticket.sh"),
            "--title", "Unrelated work", "--agent", "fixture", "--workstream", "governance",
            "--writer-actor", "agent:fixture", "--writer-session", "session-unrelated",
            "--path", ".governance/manifest.json", "--worktree-slug", "unrelated",
            env=self.env, check=False,
        )
        self.assertEqual(result.returncode, 3, result.stderr[-900:])
        self.assertIn("pending-delta", result.stderr)
        self.assertNotIn("Verified settled history", result.stderr)
        self.assertFalse((self.target / ".git/new-project-ticket-high-water").exists())

    def test_malformed_or_mixed_blockers_do_not_start_the_second_check(self):
        blocker = {"active": False, "reason": "pending-delta", "branch": "refs/heads/ticket/001-peer"}
        prior = {"route": "HANDOFF_REQUIRED", "diagnostic": "GOV-WORK-START-001",
                 "requestedPaths": self.plan["allowedPaths"], "blockers": [blocker]}
        for invalid in ({"active": True}, {"branch": 1}, {"reason": []},
                        {"branch": "refs/heads/main"}, {"reason": "active-worktree"}):
            report = dict(prior, blockers=[blocker, {**blocker, **invalid}])
            with self.subTest(invalid=invalid), patch.object(self.adopter.subprocess, "run") as run:
                with self.assertRaisesRegex(SystemExit, "requires work-start reconciliation"):
                    self.adopter.reconcile_upgrade_admission(
                        self.plan, self.plan_path, self.target, json.dumps(report)
                    )
                run.assert_not_called()

    def test_changed_evidence_between_the_two_checks_is_not_a_settlement(self):
        args = ["--root", ".", "--workstream", "governance", "--storage", "files",
                "--allocation-check", *("--path=" + p for p in self.plan["allowedPaths"])]
        prior = self.command(self.target, sys.executable, ".governance/work_start_check.py",
                             *args, check=False)
        self.assertEqual(prior.returncode, 3)
        self.command(self.target, "git", "branch", "new-peer")
        with self.assertRaisesRegex(SystemExit, "evidence changed"):
            self.adopter.reconcile_upgrade_admission(
                self.plan, self.plan_path, self.target, prior.stdout
            )

    def test_dirty_retained_worktree_still_blocks(self):
        (self.peer / "uncommitted.txt").write_text("reserved")
        self.assert_refused()

    def test_unreleased_lease_still_blocks(self):
        self.lease.write_text(json.dumps({**json.loads(self.lease.read_text()), "phase": "editing"}))
        self.assert_refused()

    def test_missing_receipt_still_blocks(self):
        self.registry.unlink()
        self.assert_refused()

    def test_forged_or_incomplete_plan_cannot_enable_recheck(self):
        self.assert_refused("--path", "README.md")
        self.plan_path.write_text(json.dumps({"schema": self.plan["schema"]}))
        self.assert_refused()

    def test_helper_bytes_are_reverified(self):
        path = self.source / "scripts/work_start_check.py"
        original = path.read_bytes()
        try:
            path.write_bytes(original + b"\n")
            self.assert_refused()
        finally:
            path.write_bytes(original)


class NativeStandardAdoptionPlanTest(AdoptionPlanFixture, unittest.TestCase):
    def allocate_plan(self, *arguments):
        return self.command(self.target, "bash", str(self.source / "project/new-ticket.sh"),
            "--title", "Upgrade immutable standard", "--agent", "fixture",
            "--writer-actor", "agent:fixture", "--writer-session", "session-fixture",
            "--workstream", "governance", "--worktree-slug", "immutable-upgrade",
            "--standard-adoption-plan", str(self.plan_path), *arguments,
            env=self.publication_environment(), check=False)

    def test_published_plan_allocates_from_exact_primary_alias(self):
        self.command(self.target, "git", "checkout", "-b", "maintenance-alias")
        before = (self.target / ".git/index").read_bytes()
        self.test_exact_plan_allocates_complete_intent_before_reservation_hashes()
        self.assertEqual(self.command(self.target, "git", "branch", "--show-current").stdout.strip(),
                         "maintenance-alias")
        self.assertEqual((self.target / ".git/index").read_bytes(), before)

    def test_exact_plan_allocates_complete_intent_before_reservation_hashes(self):
        import hashlib

        from jsonschema import Draft202012Validator

        plan = self.export()
        before = self.command(self.target, "git", "status", "--porcelain").stdout
        result = self.allocate_plan()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        receipt = next(json.loads(line) for line in result.stdout.splitlines()
                       if line.startswith('{') and 'ticket-allocation-result' in line)
        self.assertFalse(receipt['executionAuthorized'])
        worktree = Path(receipt['worktreePath'])
        intent = json.loads((worktree / 'project/ticket-001/intent.json').read_text())
        self.assertEqual(intent['allowedPaths'][3:], plan['allowedPaths'])
        self.assertEqual(intent['delivery'], plan['delivery'])
        Draft202012Validator(json.loads((ROOT / 'governance/intent.schema.json').read_text())).validate(intent)
        lease = json.loads(Path(receipt['leasePath']).read_text())
        def canonical(value):
            return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(lease['planHash'], hashlib.sha256(canonical(intent)).hexdigest())
        self.assertEqual(lease['scopeHash'], hashlib.sha256(canonical(intent['allowedPaths'])).hexdigest())
        self.assertEqual(lease['phase'], 'claimed')
        self.assertEqual(self.command(self.target, 'git', 'status', '--porcelain').stdout, before)
        self.assertFalse((self.target / '.gitattributes').exists())
        self.assertFalse((worktree / '.gitattributes').exists())
        self.assertIn('.github/workflows/new-project-branch-hygiene.yml', intent['allowedPaths'])

    def historical_package_fixture(self, *, local_ownership=False):
        import contextlib
        import io

        # Actual historical adopter regression, distinct from synthetic gaps.
        revision = 'b6ba9c21a65a6a5648ecf904b64c3b75295e136f'
        self.target = self.case / 'historical-adopter'
        self.command(self.case, 'git', 'init', '--quiet', '-b', 'main', str(self.target))
        for key, value in (('user.name', 'Fixture'), ('user.email', 'fixture@example.invalid'),
                           ('core.excludesFile', os.devnull)):
            self.command(self.target, 'git', 'config', key, value)
        for name in ('README.md', 'VERSION', 'CHANGELOG.md', 'TODO.md', 'project/TICKETS.md'):
            path = self.target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('0.1.0\n' if name == 'VERSION' else '# Fixture\n')
        with patch.object(self.adopter, 'verify_publication_evidence'), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.adopter.main(['--target-root', str(self.target),
                '--source-revision', revision, '--upgrade']), 0)
        if local_ownership:
            # The real old adopter retains its independently configured,
            # orthogonal ownership. The package pin does not own these fields.
            template = json.loads((self.template / '.governance/manifest.json').read_text())
            path = self.target / '.governance/manifest.json'
            manifest = json.loads(path.read_text())
            manifest['coordination']['workstreams'] = template['coordination']['workstreams']
            manifest['coordination']['integration'] = template['coordination']['integration']
            path.write_text(json.dumps(manifest, indent=2) + '\n')
        self.command(self.target, 'git', 'config', 'core.hooksPath', os.devnull)
        self.command(self.target, 'git', 'add', '.')
        self.command(self.target, 'git', 'commit', '--quiet', '-m', 'Real historical package fixture')
        self.plan_path = self.target / '.subactor/receipts/allocation-plan.json'
        self.plan_path.parent.mkdir(parents=True, exist_ok=True)

    def test_real_published_02032_package_with_local_owners_allocates_full_upgrade(self):
        self.historical_package_fixture(local_ownership=True)
        self.test_exact_plan_allocates_complete_intent_before_reservation_hashes()

    def test_historical_explicit_integration_requirements_are_not_bypassed(self):
        self.historical_package_fixture()
        with self.assertRaisesRegex(SystemExit, 'cannot transfer target-owned path'):
            self.export()
        self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())

    def test_caller_cannot_expand_or_narrow_derived_scope(self):
        self.export()
        result = self.allocate_plan('--path', 'src/foreign.py')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('exact derived adoption scope', result.stderr)
        self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())
        self.assertEqual(self.command(self.target, 'git', 'branch', '--list', 'ticket/*').stdout, '')

    def test_native_rejects_stale_target_before_identity_effect(self):
        self.export()
        (self.target / 'foreign.txt').write_text('another writer\n')
        result = self.allocate_plan()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('target state is stale', result.stderr)
        self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())
        self.assertFalse((self.target / '.worktrees').exists())

    def test_sqlite_route_does_not_fall_back_to_file_allocation(self):
        self.export()
        result = self.allocate_plan('--storage', 'sqlite')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('exclusive local file allocation', result.stderr)
        self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())

    def test_damaged_modern_target_missing_locked_helper_does_not_fall_back(self):
        self.export()
        (self.target / '.governance/work_start_check.py').unlink()
        result = self.allocate_plan()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())
        self.assertFalse((self.target / '.worktrees').exists())


class Pre02030AdoptionPlanTest(AdoptionPlanFixture, unittest.TestCase):
    missing_targets = {
        ".gitattributes",
        ".github/workflows/new-project-branch-hygiene.yml",
        ".governance/work_start_check.py",
        ".governance/ticket_storage.py",
        ".governance/ticket_activity.py",
        ".governance/ticket_allocation.py",
        ".governance/worktree_path_check.py",
    }

    def allocate_plan(self, *arguments):
        if not hasattr(self, "_pub_env"):
            self._pub_env = self.publication_environment()
        return self.command(self.target, "bash", str(self.source / "project/new-ticket.sh"),
            "--title", "Upgrade pre-0.20.30 adopter", "--agent", "fixture",
            "--writer-actor", "agent:fixture", "--writer-session", "session-fixture",
            "--workstream", "governance", "--worktree-slug", "pre02030-upgrade",
            "--standard-adoption-plan", str(self.plan_path), *arguments,
            env=self._pub_env, check=False)

    def test_pre02030_target_allocates_using_verified_source_helpers(self):
        import hashlib
        from jsonschema import Draft202012Validator

        for missing in (".governance/work_start_check.py", ".governance/ticket_storage.py",
                        ".governance/ticket_activity.py", ".governance/ticket_allocation.py",
                        ".governance/worktree_path_check.py"):
            self.assertFalse((self.target / missing).exists(), missing)
        plan = self.export()
        before = self.command(self.target, "git", "status", "--porcelain").stdout
        result = self.allocate_plan()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        receipt = next(json.loads(line) for line in result.stdout.splitlines()
                       if line.startswith("{") and "ticket-allocation-result" in line)
        worktree = Path(receipt["worktreePath"])
        intent = json.loads((worktree / "project/ticket-001/intent.json").read_text())
        self.assertEqual(intent["delivery"], plan["delivery"])
        Draft202012Validator(json.loads((ROOT / "governance/intent.schema.json").read_text())).validate(intent)
        lease = json.loads(Path(receipt["leasePath"]).read_text())
        canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(lease["planHash"], hashlib.sha256(canonical(intent)).hexdigest())
        self.assertEqual(self.command(self.target, "git", "status", "--porcelain").stdout, before)

    def test_tampered_source_helper_refuses_before_identity_reservation(self):
        self.export()
        for helper in ("scripts/work_start_check.py", "scripts/ticket_storage.py",
                       "subprojects/worktrees/conformance.py"):
            path = self.source / helper
            original = path.read_bytes()
            try:
                path.write_bytes(original + b"\n# tampered helper\n")
                result = self.allocate_plan()
                self.assertNotEqual(result.returncode, 0, helper)
                self.assertFalse((self.target / ".git/new-project-ticket-high-water").exists())
                self.assertFalse((self.target / ".worktrees").exists())
            finally:
                path.write_bytes(original)


@unittest.skipUnless(os.name == "posix", "Explicit ownership inputs require no-follow descriptor operations")
class NativeExistingOwnershipPlanTest(ExistingOwnershipFixture, unittest.TestCase):
    def allocate_plan(self):
        return self.command(self.target, "bash", str(self.source / "project/new-ticket.sh"),
            "--title", "Adopt reviewed independent files", "--agent", "fixture",
            "--writer-actor", "agent:fixture", "--writer-session", "session-fixture",
            "--workstream", "governance", "--worktree-slug", "acknowledged-upgrade",
            "--standard-adoption-plan", str(self.plan_path),
            env=self.publication_environment(), check=False)

    def test_native_plan_preserves_acknowledgment_in_intent_and_lease(self):
        import hashlib
        from jsonschema import Draft202012Validator

        self.command(self.target, 'git', 'remote', 'set-url', 'origin', 'https://github.com/fixture/product.git')
        plan = self.export_ownership()
        self.ownership_path.unlink()  # Native replay relies on the bound plan, never a mutable input path.
        before = self.command(self.target, "git", "status", "--porcelain").stdout
        result = self.allocate_plan()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        receipt = next(json.loads(line) for line in result.stdout.splitlines()
                       if line.startswith('{') and 'ticket-allocation-result' in line)
        self.assertFalse(receipt['executionAuthorized'])
        worktree = Path(receipt['worktreePath'])
        intent = json.loads((worktree / 'project/ticket-001/intent.json').read_text())
        self.assertEqual(intent['delivery'], plan['delivery'])
        Draft202012Validator(json.loads((ROOT / 'governance/intent.schema.json').read_text())).validate(intent)
        lease = json.loads(Path(receipt['leasePath']).read_text())
        canonical = lambda value: json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(lease['planHash'], hashlib.sha256(canonical(intent)).hexdigest())
        self.assertEqual(self.command(self.target, "git", "status", "--porcelain").stdout, before)
        # The real incoming installer replaces the acknowledged data, and the
        # existing unchanged gate must consume every exact takeover binding.
        with patch.object(self.adopter, 'verify_publication_evidence'):
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(self.adopter.main(['--target-root', str(worktree),
                    '--source-revision', self.revision, '--upgrade', '--repository', 'fixture/product']), 0)
        # Construct an immutable fixture head without borrowing a production
        # controller or publication identity. The actual gate below is unchanged.
        self.command(worktree, 'git', 'config', 'core.hooksPath', os.devnull)
        self.command(worktree, 'git', 'add', '.')
        self.command(worktree, 'git', 'commit', '--quiet', '-m', 'Reviewed complete adoption fixture')
        self.command(worktree, 'git', 'config', 'core.hooksPath', '.githooks')
        head = self.command(worktree, 'git', 'rev-parse', 'HEAD').stdout.strip()
        gate = self.command(worktree, sys.executable, '.governance/governance_check.py', '--root', str(worktree),
            '--manifest', '.governance/manifest.json', '--lock', '.governance/manifest.lock.json',
            '--stack-profiles', '.governance/stack-profiles.json', '--base', plan['target']['head'],
            '--head', head, '--format', 'json', check=False)
        self.assertEqual(gate.returncode, 0, gate.stdout + gate.stderr)

    def test_native_rejects_changed_acknowledged_file_before_reservation(self):
        self.export_ownership()
        (self.target / self.ownership_paths[0]).write_text('changed after acknowledgment\n')
        result = self.allocate_plan()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())
        self.assertFalse((self.target / '.worktrees').exists())

    def test_native_rejects_forged_acknowledgment_before_reservation(self):
        plan = self.export_ownership()
        plan['delivery']['standardAdoption']['managedTargetTakeovers'][0]['baseDigest'] = 'a' * 64
        self.plan_path.write_text(json.dumps(plan))
        result = self.allocate_plan()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.target / '.git/new-project-ticket-high-water').exists())
        self.assertFalse((self.target / '.worktrees').exists())


class RepositoryAuthorityBindingTest(unittest.TestCase):
    def normalize(self, url):
        return subprocess.run([sys.executable, str(ROOT / 'scripts/ticket_allocation.py'),
                               'repository-ref', '--url', url], capture_output=True, text=True)

    def test_default_git_ssh_aliases_remain_stable(self):
        for url in ('git@EXAMPLE.com:owner/repo.git', 'ssh://git@example.com/owner/repo.git',
                    'ssh://git@example.com:22/owner/repo.git', 'git+ssh://git@example.com/owner/repo'):
            with self.subTest(url=url):
                result = self.normalize(url)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), 'git+ssh://example.com/owner/repo')

    def test_users_ports_and_ipv6_preserve_distinct_repository_authorities(self):
        cases = {
            'ssh://alice@example.com:2222/owner/repo.git': 'git+ssh://alice@example.com:2222/owner/repo',
            'ssh://bob@example.com:2222/owner/repo.git': 'git+ssh://bob@example.com:2222/owner/repo',
            'ssh://alice@example.com:2223/owner/repo.git': 'git+ssh://alice@example.com:2223/owner/repo',
            'ssh://git@[2001:db8::1]:2222/owner/repo.git': 'git+ssh://[2001:db8::1]:2222/owner/repo',
            'https://example.com:8443/owner/repo.git': 'https://example.com:8443/owner/repo',
        }
        observed = []
        for url, expected in cases.items():
            with self.subTest(url=url):
                result = self.normalize(url)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)
                observed.append(result.stdout.strip())
        self.assertEqual(len(set(observed)), len(cases))

    def test_ambiguous_or_credential_bearing_origins_refuse_without_echoing_secrets(self):
        for url in ('ssh://alice:synthetic-password@example.com/owner/repo',
                    'https://alice:synthetic-password@example.com/owner/repo',
                    'ssh://git@example.com:not-a-port/owner/repo',
                    'ssh://git@example.com:70000/owner/repo',
                    'ssh://git@example.com/owner/repo?ref=main',
                    'ssh://git@example.com/owner/repo#branch',
                    'ssh://git@example.com/owner/repo name', 'ssh://git@example.com/',
                    'ssh://example.com/owner/repo', 'git+ssh://example.com/owner/repo',
                    'ssh://@example.com/owner/repo'):
            with self.subTest(url=url):
                result = self.normalize(url)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')
                self.assertNotIn('Traceback', result.stderr)
                self.assertNotIn('synthetic-password', result.stderr)


if __name__ == "__main__":
    unittest.main()
