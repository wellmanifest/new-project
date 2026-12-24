#!/usr/bin/env python3
"""Real-Git regressions for primary first-adoption bootstrap overlap checks."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/worktree_overlap_check.py"
SPEC = importlib.util.spec_from_file_location("overlap_bootstrap", CHECKER)
overlap = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = overlap
SPEC.loader.exec_module(overlap)

SOURCE_REV_A = "1" * 40
SOURCE_REV_B = "2" * 40


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class BootstrapOverlapTest(unittest.TestCase):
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

    def _init_repo(self, *, fresh: bool = False) -> None:
        self.git(self.primary, "init", "-b", "main")
        self.git(self.primary, "config", "user.email", "overlap-test@example.invalid")
        self.git(self.primary, "config", "user.name", "Overlap Test")
        self.git(self.primary, "remote", "add", "origin", "git@github.com:example/app.git")
        (self.primary / ".gitignore").write_text("/.worktrees/\n/.subactor/\n", encoding="utf-8")
        (self.primary / "pyproject.toml").write_text(
            '[project]\nname = "app"\nversion = "0.1.0"\n',
            encoding="utf-8",
        )
        (self.primary / "notes.txt").write_text("base\n", encoding="utf-8")
        if not fresh:
            (self.primary / ".governance").mkdir(exist_ok=True)
            (self.primary / ".governance/manifest.json").write_text(
                json.dumps(
                    {
                        "schema": "wellmanifest.manifest/v1",
                        "standard": {"id": "profile:baseline", "version": "0.24.0"},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
        self.git(self.primary, "add", ".")
        self.git(self.primary, "commit", "-m", "initial base")
        self.base_sha = self.git(self.primary, "rev-parse", "HEAD").stdout.strip()
        self.git(self.primary, "update-ref", "refs/remotes/origin/main", self.base_sha)
        self.git(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")

    def _install_bootstrap_payload(
        self,
        root: Path,
        *,
        source_revision: str = SOURCE_REV_A,
        publication_status: str = "published",
        write_receipt: bool = False,
        bootstrap_kind: str = "legacy-scaffold",
        include_version_seed: bool = False,
    ) -> dict[str, str]:
        hook_bytes = (
            b"#!/usr/bin/env bash\n"
            b"set -euo pipefail\n"
            b'root="$(git rev-parse --show-toplevel)"\n'
            b'exec python3 "$root/.governance/worktree_guard.py" --root "$root" --once\n'
        )
        managed_payloads = {
            ".githooks/pre-commit": hook_bytes,
            ".governance/manifest.base.json": json.dumps(
                {
                    "schema": "new-project.governance/v2",
                    "standard": {"id": "wellmanifest/new-project", "version": "0.20.179"},
                }
            ).encode("utf-8")
            + b"\n",
            ".governance/package-manifest.json": json.dumps(
                {
                    "schema": "new-project.package-manifest/v1",
                    "files": [
                        {"source": "template/files/pre-commit.template.sh", "target": ".githooks/pre-commit", "strategy": "managed"},
                        {"source": "AGENTS.md", "target": "AGENTS.md", "strategy": "managed"},
                        {"source": "worktree-guard.yaml", "target": "worktree-guard.yaml", "strategy": "managed"},
                        {
                            "source": "governance/manifest.default.json",
                            "target": ".governance/manifest.base.json",
                            "strategy": "managed",
                        },
                        {
                            "source": "governance/package-manifest.json",
                            "target": ".governance/package-manifest.json",
                            "strategy": "managed",
                        },
                        {
                            "source": "scripts/worktree_guard.py",
                            "target": ".governance/worktree_guard.py",
                            "strategy": "managed",
                        },
                        {
                            "source": "scripts/worktree_overlap_check.py",
                            "target": ".governance/worktree_overlap_check.py",
                            "strategy": "managed",
                        },
                        {
                            "source": "scripts/ticket_activity.py",
                            "target": ".governance/ticket_activity.py",
                            "strategy": "managed",
                        },
                        {
                            "source": "subprojects/worktrees/conformance.py",
                            "target": ".governance/worktree_path_check.py",
                            "strategy": "managed",
                        },
                        {
                            "source": "governance/manifest.default.json",
                            "target": ".governance/manifest.json",
                            "strategy": "extendable",
                        },
                    ],
                }
            ).encode("utf-8")
            + b"\n",
            ".governance/worktree_guard.py": (ROOT / "scripts/worktree_guard.py").read_bytes(),
            ".governance/worktree_overlap_check.py": CHECKER.read_bytes(),
            ".governance/ticket_activity.py": (ROOT / "scripts/ticket_activity.py").read_bytes(),
            ".governance/worktree_path_check.py": (ROOT / "subprojects/worktrees/conformance.py").read_bytes(),
            "AGENTS.md": f"# Managed agents ({source_revision[:7]})\n".encode("utf-8"),
            "worktree-guard.yaml": (ROOT / "worktree-guard.yaml").read_bytes(),
        }
        manifest_doc = json.loads((ROOT / "governance/manifest.hub.json").read_text(encoding="utf-8"))
        manifest_doc["requiredFiles"] = ["VERSION"] if include_version_seed else []
        manifest_bytes = (json.dumps(manifest_doc, indent=2) + "\n").encode("utf-8")

        all_payloads: dict[str, bytes] = dict(managed_payloads)
        all_payloads[".governance/manifest.json"] = manifest_bytes
        all_payloads[".gitignore"] = b"/.worktrees/\n/.subactor/\n"
        if include_version_seed:
            all_payloads["VERSION"] = b"0.1.0\n"

        for rel, data in all_payloads.items():
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            if rel == ".githooks/pre-commit":
                dest.chmod(0o755)

        managed_hashes = {
            rel: sha256_bytes(data) for rel, data in sorted(managed_payloads.items())
        }
        lock_doc = {
            "schema": "new-project.lock/v1",
            "standard": {
                "id": "wellmanifest/new-project",
                "sourceRepository": "wellmanifest/new-project",
                "sourceRevision": source_revision,
                "version": "0.20.179" if source_revision == SOURCE_REV_A else "0.20.180",
                "publicationStatus": publication_status,
            },
            "managedFiles": managed_hashes,
        }
        lock_bytes = (json.dumps(lock_doc, indent=2, sort_keys=True) + "\n").encode("utf-8")
        (root / ".governance/manifest.lock.json").write_bytes(lock_bytes)
        all_payloads[".governance/manifest.lock.json"] = lock_bytes

        file_hashes = {rel: sha256_bytes(data) for rel, data in sorted(all_payloads.items())}
        if write_receipt:
            common_dir = self.git(
                root, "rev-parse", "--path-format=absolute", "--git-common-dir"
            ).stdout.strip()
            receipt_doc = {
                "schema": "new-project.bootstrap-adoption/v1",
                "baseSha": self.base_sha,
                "commonGitDir": common_dir,
                "sourceRevision": source_revision,
                "bootstrapKind": bootstrap_kind,
                "files": file_hashes,
                "grantsWriterAuthority": False,
                "grantsPublicationAuthority": False,
            }
            receipt_path = root / ".subactor/receipts/bootstrap-adoption.json"
            receipt_path.parent.mkdir(parents=True, exist_ok=True)
            receipt_path.write_text(json.dumps(receipt_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return file_hashes

    def _allocate_canonical_peer(
        self,
        *,
        ticket: str = "ticket-003",
        slug: str = "adopt-native-governance",
        from_revision: str | None = None,
        to_revision: str = SOURCE_REV_A,
        accepted_base: str | None = None,
        peer_publication_status: str = "published",
        install_peer_payload: bool = True,
    ) -> Path:
        num = ticket.split("-", 1)[1]
        wt = self.primary / ".worktrees" / f"{ticket}--{slug}"
        branch = f"ticket/{num}-{slug}"
        self.git(self.primary, "worktree", "add", "--quiet", "-b", branch, str(wt), self.base_sha)
        ticket_dir = wt / "project" / ticket
        ticket_dir.mkdir(parents=True, exist_ok=True)
        (ticket_dir / "README.md").write_text(f"# {ticket}\n- **Status**: IN_PROGRESS\n", encoding="utf-8")
        intent = {
            "schema": "new-project.intent/v3",
            "ticket": ticket,
            "summary": "Adopt native governance",
            "workstream": "governance",
            "allowedPaths": [f"project/{ticket}/**", ".governance/**", "AGENTS.md", "pyproject.toml"],
            "forbiddenPaths": [],
            "stacks": [],
            "dependsOn": [],
            "conflictsWith": [],
            "integrationTicket": None,
            "delivery": {
                "acceptedBaseSha": accepted_base or self.base_sha,
                "targetBranch": "main",
                "standardAdoption": {
                    "sourceRepository": "wellmanifest/new-project",
                    "fromRevision": from_revision,
                    "toRevision": to_revision,
                },
            },
        }
        (ticket_dir / "intent.json").write_text(json.dumps(intent, indent=2) + "\n", encoding="utf-8")
        if install_peer_payload:
            self._install_bootstrap_payload(
                wt,
                source_revision=to_revision,
                publication_status=peer_publication_status,
                write_receipt=False,
            )
            (wt / "pyproject.toml").write_text(
                '[project]\nname = "app"\nversion = "0.1.0"\n\n[tool.wellmanifest]\nversion = "0.20.179"\n',
                encoding="utf-8",
            )
        return wt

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

    def test_legacy_scaffold_first_adoption_passes_and_keeps_primary_dirty_in_inventory(self) -> None:
        self._install_bootstrap_payload(self.primary, write_receipt=True, include_version_seed=True)
        wt = self._allocate_canonical_peer()
        self._install_bootstrap_payload(wt, write_receipt=False, include_version_seed=True)

        code, report = self._run_checker(focus=wt)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["findings"], [])
        by_path = {entry["path"]: entry for entry in report["inventory"]["entries"]}
        self.assertTrue(by_path[str(self.primary)]["dirty"])

        primary_co = overlap.inspect_checkout(self.primary, overlap.DEFAULT_IGNORE)
        peer_co = overlap.inspect_checkout(wt, overlap.DEFAULT_IGNORE)
        self.assertEqual(overlap.contested_paths(primary_co, peer_co, overlap.DEFAULT_IGNORE), ())
        self.assertEqual(overlap.contested_paths(peer_co, primary_co, overlap.DEFAULT_IGNORE), ())

    def test_fresh_bootstrap_and_upgraded_peer_and_followup_commit_pass(self) -> None:
        # Re-initialize cleanly without committed .governance/manifest.json in its own workspace
        fresh_workspace = Path(self.tmp.name).resolve() / "fresh-workspace"
        fresh_workspace.mkdir()
        fresh_root = fresh_workspace / "fresh-app"
        fresh_root.mkdir()
        saved_primary = self.primary
        saved_workspace = self.workspace
        try:
            self.workspace = fresh_workspace
            self.primary = fresh_root
            self._init_repo(fresh=True)
            self._install_bootstrap_payload(
                self.primary,
                source_revision=SOURCE_REV_A,
                write_receipt=True,
                bootstrap_kind="fresh",
                include_version_seed=True,
            )
            wt = self._allocate_canonical_peer(to_revision=SOURCE_REV_B)
            self._install_bootstrap_payload(
                wt,
                source_revision=SOURCE_REV_B,
                write_receipt=False,
                include_version_seed=True,
            )
            self.git(wt, "add", "-A")
            self.git(wt, "commit", "-m", "feat: adopt governance (ticket-003)")
            (wt / "pyproject.toml").write_text(
                '[project]\nname = "app"\nversion = "0.1.0"\n# follow-up\n',
                encoding="utf-8",
            )
            code, report = self._run_checker(focus=wt)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["status"], "passed")
        finally:
            self.primary = saved_primary
            self.workspace = saved_workspace

    def test_real_pre_commit_hook_with_worktree_guard_passes_and_blocks_drift(self) -> None:
        self._install_bootstrap_payload(self.primary, write_receipt=True)
        wt = self._allocate_canonical_peer()
        self.git(self.primary, "config", "core.hooksPath", ".githooks")

        self.git(wt, "add", "-A")
        commit = self.git(wt, "commit", "-m", "feat: adopt governance (ticket-003)", check=False)
        self.assertEqual(commit.returncode, 0, commit.stdout + commit.stderr)
        self.assertIn("GOV-WORKTREE-OVERLAP-PASS", commit.stdout + commit.stderr)

        # Primary drift breaks bootstrap parity and must fail the real pre-commit hook.
        (self.primary / "AGENTS.md").write_text("# drifted\n", encoding="utf-8")
        (wt / "pyproject.toml").write_text(
            '[project]\nname = "app"\nversion = "0.1.0"\n# second\n',
            encoding="utf-8",
        )
        self.git(wt, "add", "pyproject.toml")
        blocked = self.git(wt, "commit", "-m", "fix: blocked (ticket-003)", check=False)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("GOV-WORKTREE-OVERLAP-FAIL", blocked.stdout + blocked.stderr)

    def test_overlapping_foreign_edit_fails_while_unrelated_foreign_file_is_allowed(self) -> None:
        self._install_bootstrap_payload(self.primary, write_receipt=True)
        wt = self._allocate_canonical_peer()

        (self.primary / "notes.txt").write_text("unrelated primary note\n", encoding="utf-8")
        code, report = self._run_checker(focus=wt)
        self.assertEqual(code, 0, report)

        (self.primary / "pyproject.toml").write_text('[project]\nname = "conflict"\n', encoding="utf-8")
        code, report = self._run_checker(focus=wt)
        self.assertEqual(code, 1, report)
        finding = next(f for f in report["findings"] if f["code"] == "GOV-WORKTREE-OVERLAP-001")
        self.assertEqual(finding["evidence"]["overlappingPaths"], ["pyproject.toml"])

    def test_modified_or_staged_primary_bootstrap_file_fails_closed(self) -> None:
        self._install_bootstrap_payload(self.primary, write_receipt=True)
        wt = self._allocate_canonical_peer()

        agents = self.primary / "AGENTS.md"
        original = agents.read_bytes()
        agents.write_bytes(original + b"# modified after receipt\n")
        code, report = self._run_checker(focus=wt)
        self.assertEqual(code, 1, report)
        self.assertEqual(report["findings"][0]["code"], "GOV-WORKTREE-OVERLAP-001")

        agents.write_bytes(original)
        self.git(self.primary, "add", "AGENTS.md")
        code, report = self._run_checker(focus=wt)
        self.assertEqual(code, 1, report)
        self.assertEqual(report["findings"][0]["code"], "GOV-WORKTREE-OVERLAP-001")

    def test_unpublished_locks_fail_closed(self) -> None:
        self._install_bootstrap_payload(
            self.primary, publication_status="unpublished-test", write_receipt=True
        )
        wt = self._allocate_canonical_peer()
        code, _ = self._run_checker(focus=wt)
        self.assertEqual(code, 1)

        self._install_bootstrap_payload(
            self.primary, publication_status="published", write_receipt=True
        )
        wt_lock_path = wt / ".governance/manifest.lock.json"
        wt_lock = json.loads(wt_lock_path.read_text(encoding="utf-8"))
        wt_lock["standard"]["publicationStatus"] = "unpublished-test"
        wt_lock_path.write_text(json.dumps(wt_lock), encoding="utf-8")
        code, _ = self._run_checker(focus=wt)
        self.assertEqual(code, 1)

    def test_tampered_receipt_or_moved_head_fails_closed(self) -> None:
        self._install_bootstrap_payload(self.primary, write_receipt=True)
        wt = self._allocate_canonical_peer()
        receipt_path = self.primary / ".subactor/receipts/bootstrap-adoption.json"
        original = receipt_path.read_text(encoding="utf-8")

        cases = []
        r1 = json.loads(original)
        r1["grantsWriterAuthority"] = True
        cases.append(json.dumps(r1))

        r2 = json.loads(original)
        r2["files"]["foreign.txt"] = sha256_bytes(b"foreign\n")
        (self.primary / "foreign.txt").write_text("foreign\n", encoding="utf-8")
        (wt / "foreign.txt").write_text("peer\n", encoding="utf-8")
        cases.append(json.dumps(r2))

        r3 = json.loads(original)
        r3["commonGitDir"] = str(self.workspace / "other/.git")
        cases.append(json.dumps(r3))

        r4 = json.loads(original)
        r4["extraField"] = "unexpected"
        cases.append(json.dumps(r4))

        cases.append(original.replace('"schema":', '"schema": "other", "schema":', 1))

        for bad in cases:
            receipt_path.write_text(bad, encoding="utf-8")
            code, _ = self._run_checker(focus=wt)
            self.assertEqual(code, 1)

        receipt_path.write_text(original, encoding="utf-8")
        (self.primary / "notes.txt").write_text("advance main\n", encoding="utf-8")
        self.git(self.primary, "add", "notes.txt")
        self.git(self.primary, "commit", "-m", "move primary HEAD")
        code, _ = self._run_checker(focus=wt)
        self.assertEqual(code, 1)

    def test_non_adoption_peer_and_noncanonical_worktree_fail_closed(self) -> None:
        self._install_bootstrap_payload(self.primary, write_receipt=True)
        wt = self._allocate_canonical_peer(from_revision=SOURCE_REV_A)
        code, _ = self._run_checker(focus=wt)
        self.assertEqual(code, 1)

        # Missing standardAdoption
        intent_path = wt / "project/ticket-003/intent.json"
        intent = json.loads(intent_path.read_text(encoding="utf-8"))
        del intent["delivery"]["standardAdoption"]
        intent_path.write_text(json.dumps(intent), encoding="utf-8")
        code, _ = self._run_checker(focus=wt)
        self.assertEqual(code, 1)

        # Noncanonical checkout path/branch
        legacy = self.primary / ".worktrees/feature-manual"
        self.git(self.primary, "worktree", "add", "--quiet", "-b", "feature/manual", str(legacy), self.base_sha)
        self._install_bootstrap_payload(legacy, write_receipt=False)
        code, _ = self._run_checker(focus=legacy)
        self.assertEqual(code, 1)

    def _commit_baseline_registration(
        self,
        *,
        include_gemini_in_lock: bool = True,
        commit_gemini: bool = True,
        publication_status: str = "published",
        agents_bytes: bytes = b"# baseline agents\n",
        symlink_agents: bool = False,
        extra_managed: dict[str, str] | None = None,
        digest_override: dict[str, str] | None = None,
        extra_governance_file: tuple[str, bytes] | None = None,
    ) -> None:
        files: dict[str, bytes] = {
            "AGENTS.md": agents_bytes,
            ".governance/manifest.json": (
                json.dumps(
                    {
                        "schema": "wellmanifest.manifest/v1",
                        "standard": {"id": "profile:baseline", "version": "0.24.0"},
                    }
                )
                + "\n"
            ).encode("utf-8"),
            ".governance/standard-requirements.json": b'{"schema":"wellmanifest.requirements/v1"}\n',
            ".governance/standard-packs.json": b'{"schema":"wellmanifest.packs/v1"}\n',
            ".governance/docs.json": b'{"schema":"wellmanifest.docs/v1"}\n',
            ".governance/local-ci-publication.json": b'{"schema":"wellmanifest.local-ci/v1"}\n',
        }
        if commit_gemini:
            files["GEMINI.md"] = b"# baseline gemini\n"
        if b"\r\n" in agents_bytes:
            self.git(self.primary, "config", "core.autocrlf", "false")
        for rel, data in files.items():
            dest = self.primary / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        if symlink_agents and sys.platform != "win32":
            agents_path = self.primary / "AGENTS.md"
            target = self.primary / "AGENTS-target.md"
            target.write_bytes(agents_bytes)
            agents_path.unlink()
            agents_path.symlink_to("AGENTS-target.md")
        managed = {
            rel: sha256_bytes(data)
            for rel, data in sorted(files.items())
            if include_gemini_in_lock or rel != "GEMINI.md"
        }
        if extra_managed:
            managed.update(extra_managed)
        if digest_override:
            managed.update(digest_override)
        lock = {
            "schema": "new-project.lock/v1",
            "standard": {
                "id": "wellmanifest/new-project",
                "sourceRepository": "wellmanifest/new-project",
                "sourceRevision": SOURCE_REV_A,
                "version": "0.20.37",
                "publicationStatus": publication_status,
            },
            "managedFiles": managed,
        }
        (self.primary / ".governance/manifest.lock.json").write_text(
            json.dumps(lock, indent=2) + "\n", encoding="utf-8"
        )
        if extra_governance_file is not None:
            rel, data = extra_governance_file
            dest = self.primary / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        self.git(self.primary, "add", "-A")
        self.git(self.primary, "commit", "-m", "commit baseline registration")
        self.base_sha = self.git(self.primary, "rev-parse", "HEAD").stdout.strip()
        self.git(self.primary, "update-ref", "refs/remotes/origin/main", self.base_sha)

    def test_committed_baseline_registration_lock_seven_and_six_files_pass(self) -> None:
        for label, include_gemini_in_lock, agents_bytes in (
            ("seven_files", True, b"# baseline agents\n"),
            ("six_files_without_gemini", False, b"# baseline agents\n"),
            ("six_files_crlf_raw_bytes", False, b"# baseline agents\r\n"),
        ):
            with self.subTest(case=label):
                self.setUp()
                self._commit_baseline_registration(
                    include_gemini_in_lock=include_gemini_in_lock,
                    agents_bytes=agents_bytes,
                )
                self.assertEqual(
                    overlap._run_git_bytes(self.primary, "show", f"{self.base_sha}:AGENTS.md"),
                    agents_bytes,
                )
                self._install_bootstrap_payload(self.primary, write_receipt=True)
                wt = self._allocate_canonical_peer()
                code, report = self._run_checker(focus=wt)
                self.assertEqual(code, 0, report)
                self.assertEqual(report["status"], "passed")
                self.assertEqual(report["findings"], [])

    def test_invalid_baseline_registration_lock_at_base_fails_closed(self) -> None:
        bad_cases: list[tuple[str, dict[str, object]]] = [
            ("digest_mismatch", {"digest_override": {"AGENTS.md": "0" * 64}}),
            ("extra_managed_path", {"extra_managed": {"extra.md": sha256_bytes(b"x")}}),
            ("unpublished_lock", {"publication_status": "unpublished-test"}),
            ("missing_unlisted_gemini", {"include_gemini_in_lock": False, "commit_gemini": False}),
            ("native_package_manifest_present", {"extra_governance_file": (".governance/package-manifest.json", b"{}\n")}),
            ("native_manifest_base_present", {"extra_governance_file": (".governance/manifest.base.json", b"{}\n")}),
        ]
        if sys.platform != "win32":
            bad_cases.append(("symlinked_registered_file", {"symlink_agents": True}))
        for label, kwargs in bad_cases:
            with self.subTest(case=label):
                self.setUp()
                self._commit_baseline_registration(**kwargs)  # type: ignore[arg-type]
                self._install_bootstrap_payload(self.primary, write_receipt=True)
                wt = self._allocate_canonical_peer()
                code, report = self._run_checker(focus=wt)
                self.assertEqual(code, 1, report)
                self.assertEqual(report["findings"][0]["code"], "GOV-WORKTREE-OVERLAP-001")

    def test_committed_native_lock_at_base_fails_closed(self) -> None:
        self._install_bootstrap_payload(self.primary, write_receipt=True)
        (self.primary / ".governance/manifest.lock.json").write_text("{}\n", encoding="utf-8")
        self.git(self.primary, "add", ".governance/manifest.lock.json")
        self.git(self.primary, "commit", "-m", "partial native governance")
        self.base_sha = self.git(self.primary, "rev-parse", "HEAD").stdout.strip()
        self._install_bootstrap_payload(self.primary, write_receipt=True)
        wt = self._allocate_canonical_peer()
        code, _ = self._run_checker(focus=wt)
        self.assertEqual(code, 1)

    def test_symlinks_on_receipt_or_payload_fail_closed(self) -> None:
        if sys.platform == "win32":
            return
        self._install_bootstrap_payload(self.primary, write_receipt=True)
        wt = self._allocate_canonical_peer()
        agents = self.primary / "AGENTS.md"
        outside = self.workspace / "outside.md"
        outside.write_bytes(agents.read_bytes())
        agents.unlink()
        agents.symlink_to(outside)
        code, _ = self._run_checker(focus=wt)
        self.assertEqual(code, 1)

        agents.unlink()
        agents.write_bytes(outside.read_bytes())
        receipt = self.primary / ".subactor/receipts/bootstrap-adoption.json"
        outside_receipt = self.workspace / "receipt.json"
        outside_receipt.write_bytes(receipt.read_bytes())
        receipt.unlink()
        receipt.symlink_to(outside_receipt)
        code, _ = self._run_checker(focus=wt)
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
