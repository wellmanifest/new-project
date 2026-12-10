"""Canonical standard Release workflow (ticket-501).

Adopters require a final GitHub Release on the annotated vX.Y.Z tag. These
tests pin the workflow triggers and execute its real tag-verification step
against throwaway Git repositories.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/standard-release.yml"


def load_workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def step(workflow: dict, step_id: str | None = None, name: str | None = None) -> dict:
    for item in workflow["jobs"]["release"]["steps"]:
        if (step_id and item.get("id") == step_id) or (name and item.get("name") == name):
            return item
    raise AssertionError(f"step {step_id or name} missing")


def git(cwd: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


class StandardReleaseWorkflowShapeTest(unittest.TestCase):
    def test_triggers_on_canonical_tags_and_manual_backfill(self) -> None:
        workflow = load_workflow()
        on = workflow.get("on", workflow.get(True))
        self.assertEqual(on["push"]["tags"], ["v[0-9]+.[0-9]+.[0-9]+"])
        self.assertTrue(on["workflow_dispatch"]["inputs"]["tag"]["required"])

    def test_least_privilege_and_no_tag_mutation(self) -> None:
        workflow = load_workflow()
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertEqual(workflow["jobs"]["release"]["permissions"], {"contents": "write"})
        text = WORKFLOW.read_text(encoding="utf-8")
        for forbidden in ("git tag", "git push", "--force", "make_latest"):
            self.assertNotIn(forbidden, text)
        publish = step(workflow, name="Publish canonical Release")["run"]
        self.assertIn("--verify-tag", publish)
        self.assertIn("releases/tags/$TAG", publish)

    def test_package_release_workflow_keeps_its_own_tag_namespace(self) -> None:
        publish = yaml.safe_load((ROOT / ".github/workflows/wellman-publish.yml").read_text(encoding="utf-8"))
        on = publish.get("on", publish.get(True))
        self.assertEqual(on["push"]["tags"], ["wellmanifest-governance-v*"])


class StandardReleaseVerifyStepTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        (self.repo / "VERSION").write_text("1.2.3\n", encoding="utf-8")
        git(self.repo, "add", "VERSION")
        git(self.repo, "commit", "-q", "-m", "release 1.2.3")
        self.head = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "update-ref", "refs/remotes/origin/main", self.head)
        self.script = step(load_workflow(), step_id="verify")["run"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_verify(self, tag: str) -> tuple[subprocess.CompletedProcess, dict]:
        output = Path(self.tmp.name) / "github_output"
        output.write_text("", encoding="utf-8")
        env = {**os.environ, "TAG": tag, "BASE_REF": "refs/remotes/origin/main",
               "GITHUB_OUTPUT": str(output), "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_CONFIG_NOSYSTEM": "1"}
        result = subprocess.run(["bash", "-c", self.script], cwd=self.repo, env=env,
                                capture_output=True, text=True)
        values = dict(line.split("=", 1) for line in output.read_text().splitlines() if "=" in line)
        return result, values

    def test_annotated_integrated_tag_matching_version_passes(self) -> None:
        git(self.repo, "tag", "-a", "v1.2.3", "-m", "Release 1.2.3")
        result, values = self.run_verify("v1.2.3")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(values, {"sha": self.head, "version": "1.2.3", "tag": "v1.2.3"})

    def test_lightweight_tag_is_refused(self) -> None:
        git(self.repo, "tag", "v1.2.3")
        result, values = self.run_verify("v1.2.3")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("annotated", result.stdout)
        self.assertEqual(values, {})

    def add_origin_with_tag(self, annotated: bool) -> None:
        origin = Path(self.tmp.name) / "origin.git"
        git(Path(self.tmp.name), "clone", "-q", "--bare", str(self.repo), str(origin))
        args = ["-a", "v1.2.3", "-m", "Release 1.2.3"] if annotated else ["v1.2.3"]
        git(origin, "tag", *args, self.head)
        git(self.repo, "remote", "add", "origin", str(origin))

    def test_checkout_flattened_annotated_tag_is_refetched_from_origin(self) -> None:
        # actions/checkout#290: on a tag push the local ref is lightweight.
        self.add_origin_with_tag(annotated=True)
        git(self.repo, "tag", "v1.2.3")
        result, values = self.run_verify("v1.2.3")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(values, {"sha": self.head, "version": "1.2.3", "tag": "v1.2.3"})

    def test_lightweight_tag_on_origin_is_still_refused(self) -> None:
        self.add_origin_with_tag(annotated=False)
        git(self.repo, "tag", "v1.2.3")
        result, values = self.run_verify("v1.2.3")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("annotated", result.stdout)
        self.assertEqual(values, {})

    def test_version_mismatch_is_refused(self) -> None:
        git(self.repo, "tag", "-a", "v1.2.4", "-m", "wrong")
        result, _ = self.run_verify("v1.2.4")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("VERSION is 1.2.3", result.stdout)

    def test_non_canonical_tag_names_are_refused(self) -> None:
        for tag in ("wellmanifest-governance-v1.2.3", "v1.2", "v01.2.3", "v1.2.3-rc1"):
            with self.subTest(tag=tag):
                result, _ = self.run_verify(tag)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("not a canonical standard tag", result.stdout)

    def test_tag_outside_main_is_refused(self) -> None:
        git(self.repo, "checkout", "-q", "-b", "side")
        (self.repo / "VERSION").write_text("1.2.5\n", encoding="utf-8")
        git(self.repo, "commit", "-q", "-am", "side 1.2.5")
        git(self.repo, "tag", "-a", "v1.2.5", "-m", "Release 1.2.5")
        result, _ = self.run_verify("v1.2.5")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not integrated into main", result.stdout)


if __name__ == "__main__":
    unittest.main()
