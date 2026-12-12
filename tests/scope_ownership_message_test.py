#!/usr/bin/env python3
"""GOV-WORK-START-001 scope rejections name unowned paths and their owners (ticket-324)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
SOURCE = Path(__file__).resolve().parents[1]
STORAGE = SOURCE / "scripts" / "ticket_storage.py"


class ScopeOwnershipMessageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="scope-message-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        manifest = json.loads((SOURCE / "governance" / "manifest.default.json").read_text(encoding="utf-8"))
        manifest["coordination"]["workstreams"] = {
            "application": {"ownedPaths": ["src/**", "tests/**"]},
            "governance": {"ownedPaths": ["README.md", "project/**"]},
            "integration": {"ownedPaths": ["docs/**"]},
        }
        (self.root / ".governance").mkdir()
        (self.root / ".governance" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def scope(self, workstream, *paths):
        arguments = [sys.executable, str(STORAGE), "scope", "--root", str(self.root), "--workstream", workstream]
        for path in paths:
            arguments += ["--path", path]
        return subprocess.run(arguments, capture_output=True, text=True, check=False)

    def test_owned_scope_is_accepted(self):
        result = self.scope("application", "src/app.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), ["src/app.py"])

    def test_unowned_paths_name_their_owning_workstreams(self):
        result = self.scope("application", "src/app.py", "README.md", "docs/**")
        self.assertEqual(result.returncode, 3)
        self.assertIn("not owned by workstream 'application'", result.stderr)
        self.assertIn("README.md (owned by governance)", result.stderr)
        self.assertIn("docs/** (owned by integration)", result.stderr)

    def test_path_owned_by_nobody_is_named(self):
        result = self.scope("application", "infra/main.tf")
        self.assertEqual(result.returncode, 3)
        self.assertIn("infra/main.tf (owned by no workstream)", result.stderr)

    def test_unknown_workstream_lists_declared_ones(self):
        result = self.scope("frontend", "src/app.py")
        self.assertEqual(result.returncode, 3)
        self.assertIn("unknown workstream 'frontend'; declared: application, governance, integration", result.stderr)

    def test_unsafe_characters_are_redacted(self):
        result = self.scope("application", "docs/$(id)`x`")
        self.assertEqual(result.returncode, 3)
        self.assertIn("<redacted> (owned by integration)", result.stderr)
        self.assertNotIn("$(id)", result.stderr)


class DefaultWorkflowOwnershipTests(unittest.TestCase):
    """The published default lets a ticket change project CI (issue #521)."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="scope-default-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / ".governance").mkdir()
        (self.root / ".governance" / "manifest.json").write_bytes(
            (SOURCE / "governance" / "manifest.default.json").read_bytes())

    scope = ScopeOwnershipMessageTests.scope

    def test_project_ci_workflows_are_owned_by_infrastructure(self):
        result = self.scope("infrastructure", ".github/workflows/ci.yml", ".github/workflows/release.yaml")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_governance_workflows_stay_owned_by_governance(self):
        for workflow in (".github/workflows/new-project-governance.yml", ".github/workflows/new-project-branch-hygiene.yml"):
            with self.subTest(workflow=workflow):
                result = self.scope("governance", workflow)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_workflows_are_not_application_scope(self):
        result = self.scope("application", ".github/workflows/ci.yml")
        self.assertEqual(result.returncode, 3)
        self.assertIn(".github/workflows/ci.yml (owned by infrastructure)", result.stderr)


class DefaultManifestOwnershipTests(unittest.TestCase):
    """Every standard artifact must be routable, or its remediation is a dead end (ticket-520).

    `GOV-LOGS-MISSING` asks for `errors/README.md` and `GOV-PLANFILE-SYNC-002` for a
    declaration in `.planfile/*.planfile.yaml`. While neither path belonged to a
    workstream, the first write died on `GOV-WORKSTREAM-003`, so both findings were
    permanent no matter how correct the remediation text was.
    """

    STANDARD_ARTIFACTS = (
        "errors/README.md",
        ".planfile/github.planfile.yaml",
        ".planfile/config.yaml",
    )

    @staticmethod
    def owned_paths() -> list[tuple[str, str]]:
        manifest = json.loads((SOURCE / "governance" / "manifest.default.json").read_text(encoding="utf-8"))
        return [(name, pattern)
                for name, spec in manifest["coordination"]["workstreams"].items()
                for pattern in spec.get("ownedPaths", [])]

    def owners(self, artifact: str) -> list[str]:
        import fnmatch
        return sorted({name for name, pattern in self.owned_paths()
                       if fnmatch.fnmatchcase(artifact, pattern)})

    def test_every_standard_artifact_is_owned_by_governance_alone(self):
        for artifact in self.STANDARD_ARTIFACTS:
            with self.subTest(artifact=artifact):
                self.assertEqual(self.owners(artifact), ["governance"])

    def test_sprint_state_stays_out_of_governance(self):
        manifest = json.loads((SOURCE / "governance" / "manifest.default.json").read_text(encoding="utf-8"))
        governance = manifest["coordination"]["workstreams"]["governance"]["ownedPaths"]
        self.assertFalse([pattern for pattern in governance if pattern.startswith(".planfile/sprints")])

    def test_the_overlap_fallback_names_the_prune_command(self):
        source = (SOURCE / "scripts" / "worktree_overlap_check.py").read_text(encoding="utf-8")
        self.assertIn("git worktree prune", source)
        self.assertNotIn("Repair repository metadata or narrow --workspace-root.", source)


if __name__ == "__main__":
    unittest.main()

