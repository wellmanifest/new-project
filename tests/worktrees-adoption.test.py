#!/usr/bin/env python3

from __future__ import annotations

import hashlib
import contextlib
import io
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "governance" / "worktrees.lock.json"
SOURCE_REVISION = "0be9ad1387bd416fd5c1c6ee68a7b7050d5f2a3e"


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_checker():
    path = ROOT / "subprojects" / "worktrees" / "conformance.py"
    spec = importlib.util.spec_from_file_location("worktrees_conformance", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def run(*args: str, cwd: pathlib.Path | None = None) -> str:
    result = subprocess.run(
        args,
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


class PackagingIgnoreTest(unittest.TestCase):
    python_rules = {b"*.egg-info/", b"*.egg", b"build/", b"dist/"}

    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "adoption_generator", ROOT / "scripts/create_adoption_lock.py")
        self.generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.generator)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.target = pathlib.Path(temporary.name) / "target"
        self.target.mkdir()
        self.ignore = self.target / ".gitignore"
        self.original = b"\r\n".join([
            b"# Local choices", b"!build/keep", b"/.worktrees/",
            b"/.subactor/leases/", b"/.subactor/sessions/", b"/.subactor/recovery/",
            b"/.subactor/receipts/", b"/.subactor/cache/", b"/.subactor/snapshots/",
            b"node_modules/",
        ])
        self.ignore.write_bytes(self.original)

    def put(self, name, content=""):
        path = self.target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def render(self):
        return self.generator.worktree_ignore_payload(self.target)

    def test_node_workspace_plan_and_install_preserve_target_bytes(self):
        run("git", "init", "--quiet", str(self.target))
        run("git", "remote", "add", "origin", "https://github.com/fixture/target.git",
            cwd=self.target)
        for name in ("README.md", "VERSION", "CHANGELOG.md", "TODO.md", "project/TICKETS.md"):
            self.put(name, "Target-owned prerequisite\n")
        revision = run("git", "rev-parse", "HEAD", cwd=ROOT)
        manifest = self.put("package.json", json.dumps({
            "name": "target", "private": True, "workspaces": ["packages/*"],
            "scripts": {"prepare": "bash ./scripts/install-agent-hosts.sh"},
            "wellmanifest": {
                "gate": "project/governance-check.sh", "revision": revision,
                "standard": run("git", "show", f"{revision}:VERSION", cwd=ROOT),
            },
        }))
        manifest_bytes = manifest.read_bytes()
        for name in ("api", "ui", "cli", "common"):
            self.put(f"packages/{name}/package.json", json.dumps({"name": name}))
        args = [sys.executable, str(ROOT / "scripts/create_adoption_lock.py"),
                "--target-root", str(self.target), "--source-revision",
                revision, "--allow-unpublished-for-testing"]
        plan = subprocess.run([*args, "--check"], capture_output=True, text=True)
        self.assertEqual(plan.returncode, 1, plan.stderr)
        self.assertIn("CREATE .governance/manifest.lock.json", plan.stdout.splitlines())
        self.assertNotIn("UPDATE .gitignore", plan.stdout.splitlines())
        self.assertFalse((self.target / ".governance").exists())
        self.assertEqual(self.ignore.read_bytes(), self.original)
        run(*args)
        self.assertEqual(self.ignore.read_bytes(), self.original)
        lock = json.loads((self.target / ".governance/manifest.lock.json").read_bytes())
        self.assertNotIn(".gitignore", lock["managedFiles"])
        self.assertEqual(lock["standard"]["publicationStatus"], "unpublished-test")
        recheck = subprocess.run([*args, "--check"], capture_output=True, text=True)
        self.assertEqual(recheck.returncode, 0, recheck.stdout + recheck.stderr)
        self.assertEqual(manifest.read_bytes(), manifest_bytes)

    def test_only_direct_python_metadata_adds_rules(self):
        self.put("package.json", "{}")
        for parent in ("", "packages/library/"):
            for name in ("pyproject.toml", "setup.py", "setup.cfg"):
                with self.subTest(parent=parent, name=name):
                    marker = self.put(parent + name)
                    result = self.render()
                    self.assertTrue(result.startswith(self.original + b"\n"))
                    self.assertEqual(set(result.splitlines()) & self.python_rules, self.python_rules)
                    self.ignore.write_bytes(result)
                    self.assertEqual(self.render(), result)
                    marker.unlink()
                    self.assertEqual(self.render(), result)
                    self.ignore.write_bytes(self.original)

    def test_empty_and_metadata_free_packages_do_not_mask_missing_operational_rules(self):
        packages = self.target / "packages"
        packages.mkdir()
        self.assertEqual(self.render(), self.original)
        self.put("packages/README.md")
        self.put("packages/ui/vendor/setup.py")
        self.put("packages/ui/pyproject.toml/not-a-marker")
        self.put("setup.cfg/not-a-marker")
        self.assertEqual(self.render(), self.original)
        self.ignore.write_bytes(b"# retain\n*.egg\n")
        self.put("package.json", "{}")
        self.put("Cargo.toml")
        result = self.render()
        self.assertTrue(result.startswith(b"# retain\n*.egg\n"))
        self.assertEqual(set(result.splitlines()) & self.python_rules, {b"*.egg"})
        self.assertTrue({b"node_modules/", b"/target/", b"/.worktrees/",
                         b"/.subactor/leases/", b"/.subactor/receipts/"}.issubset(result.splitlines()))

    @unittest.skipIf(os.name == "nt", "Creating symlinks may require elevated privileges")
    def test_python_detection_does_not_follow_foreign_trees_or_markers(self):
        foreign = self.target.parent / "foreign"
        (foreign / "pkg").mkdir(parents=True)
        marker = foreign / "pkg/setup.py"
        marker.write_bytes(b"untouched")
        packages = self.target / "packages"
        packages.symlink_to(foreign, target_is_directory=True)
        self.assertEqual(self.render(), self.original)
        packages.unlink()
        packages.mkdir()
        (packages / "library").symlink_to(foreign / "pkg", target_is_directory=True)
        (packages / "loop").symlink_to(packages / "loop", target_is_directory=True)
        (packages / "other").mkdir()
        (packages / "other/setup.cfg").symlink_to(marker)
        (self.target / "pyproject.toml").symlink_to(marker)
        self.assertEqual(self.render(), self.original)
        self.assertEqual(marker.read_bytes(), b"untouched")
        self.put("packages/local/pyproject.toml")
        self.assertTrue(self.python_rules.issubset(self.render().splitlines()))

    def test_portable_package_walk_requires_regular_metadata(self):
        self.put("packages/node/package.json", "{}")
        self.put("packages/node/setup.py/not-a-file")
        with mock.patch.object(os, "supports_dir_fd", set()):
            self.assertEqual(self.render(), self.original)
            self.put("packages/plugin/setup.cfg")
            self.assertTrue(self.python_rules.issubset(self.render().splitlines()))

    @unittest.skipUnless(os.open in os.supports_dir_fd and os.scandir in os.supports_fd,
                         "Requires directory descriptors")
    def test_replaced_packages_directory_cannot_redirect_lookup(self):
        packages = self.target / "packages"
        packages.mkdir()
        foreign = self.target.parent / "foreign"
        (foreign / "pkg").mkdir(parents=True)
        (foreign / "pkg/setup.cfg").touch()
        pin = self.generator._bootstrap_directory

        def replace_before_open(directory):
            packages.rmdir()
            packages.symlink_to(foreign, target_is_directory=True)
            return pin(directory)

        with mock.patch.object(self.generator, "_bootstrap_directory", replace_before_open):
            with self.assertRaises(OSError):
                self.render()
        self.assertEqual(self.ignore.read_bytes(), self.original)


class WorktreesAdoptionTest(unittest.TestCase):
    def test_inventory_cli_selects_native_path_style(self):
        checker = load_checker()
        for host, style, primary in (
            ("posix", "posix", "/Code Projects/new-project"),
            ("nt", "windows", "C:/Code Projects/new-project"),
        ):
            with self.subTest(host=host):
                output = io.StringIO()
                with (
                    mock.patch.object(checker, "os", SimpleNamespace(name=host)),
                    mock.patch.object(checker, "resolve_primary_checkout", return_value=primary),
                    mock.patch.object(checker, "registered_worktrees", return_value=[
                        {"path": primary, "branch": "main"},
                    ]),
                    mock.patch.object(sys, "argv", [
                        "conformance.py", "inventory", "--repository", "example/new-project",
                        "--repository-name", "new-project", "--from-worktree", ".",
                    ]),
                    contextlib.redirect_stdout(output),
                ):
                    result = checker.main()
                self.assertEqual(result, 0)
                record = json.loads(output.getvalue())
                self.assertEqual(record["pathStyle"], style)
                self.assertTrue(record["readOnly"])
                self.assertEqual(record["entries"][0]["classification"], "primary")
                self.assertEqual(checker.validate(record), [])

    def test_lifecycle_audits_observed_repository_basenames(self):
        with tempfile.TemporaryDirectory(prefix="observed-repositories-") as directory:
            workspace = pathlib.Path(directory)
            for name in (".github", "Repo_Name.v2"):
                primary = workspace / name
                run("git", "init", "--quiet", "--initial-branch=main", str(primary))
                run("git", "config", "user.email", "inventory@example.invalid", cwd=primary)
                run("git", "config", "user.name", "inventory-test", cwd=primary)
                (primary / "README.md").write_text("fixture\n", encoding="utf-8")
                run("git", "add", "README.md", cwd=primary)
                run("git", "commit", "--quiet", "-m", "fixture", cwd=primary)
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/workspace_lifecycle_check.py"),
                 "--workspace-root", str(workspace), "--format", "json"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "passed")
            self.assertEqual(len(report["inventory"]["entries"]), 2)

    def test_adoption_preserves_root_rules_and_ignores_hidden_worktrees(self):
        spec = importlib.util.spec_from_file_location(
            "adoption_generator", ROOT / "scripts/create_adoption_lock.py")
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        with tempfile.TemporaryDirectory() as directory:
            target = pathlib.Path(directory)
            run("git", "init", "--quiet", str(target))
            original = b"# Target-owned rules\n/private-data/\n/worktrees/"
            (target / ".gitignore").write_bytes(original)
            rendered = generator.worktree_ignore_payload(target)
            self.assertTrue(rendered.startswith(original))
            (target / ".gitignore").write_bytes(rendered)
            self.assertEqual(generator.worktree_ignore_payload(target), rendered)
            for path in (".worktrees/ticket-190--sample/file", ".subactor/leases/a.json"):
                self.assertEqual(subprocess.run(
                    ["git", "check-ignore", "--quiet", path], cwd=target).returncode, 0)
            self.assertEqual(subprocess.run(
                ["git", "check-ignore", "--quiet", ".subactor/manifest.json"],
                cwd=target).returncode, 1)
            if os.name != "nt":
                (target / ".gitignore").unlink()
                outside = target / "outside"
                outside.write_bytes(original)
                (target / ".gitignore").symlink_to(outside)
                with self.assertRaises(SystemExit):
                    generator.worktree_ignore_payload(target)
                self.assertEqual(outside.read_bytes(), original)

    def test_adoption_adds_packaging_rules_for_python_and_node(self):
        spec = importlib.util.spec_from_file_location(
            "adoption_generator", ROOT / "scripts/create_adoption_lock.py")
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        with tempfile.TemporaryDirectory() as directory:
            target = pathlib.Path(directory)
            run("git", "init", "--quiet", str(target))
            (target / "pyproject.toml").write_text("[project]\nname='test'\n", encoding="utf-8")
            (target / "package.json").write_text('{"name": "test"}', encoding="utf-8")
            rendered = generator.worktree_ignore_payload(target)
            (target / ".gitignore").write_bytes(rendered)
            for path in ("sample.egg-info/SOURCES.txt", "dist/bundle.tar.gz", "build/lib", "node_modules/pkg"):
                self.assertEqual(subprocess.run(
                    ["git", "check-ignore", "--quiet", path], cwd=target).returncode, 0, f"Expected {path} to be ignored")

    def test_published_probe_accepts_explicit_repository_from_another_cwd(self):
        with tempfile.TemporaryDirectory() as directory:
            output = run(sys.executable, str(ROOT / "subprojects/worktrees/conformance.py"),
                         "feature-probe", "--from-worktree", str(ROOT), cwd=pathlib.Path(directory))
            result = json.loads(output)
            self.assertTrue(result["repositoryContextValid"])
            self.assertIsNone(result["probeError"])
            self.assertTrue(result["supported"])
            self.assertEqual(list(pathlib.Path(directory).iterdir()), [])

    def test_distributed_planner_preserves_existing_repository_basenames(self):
        checker = load_checker()
        for name in (".github", "Repo_Name.v2", "my repo"):
            for style, root in (("posix", "/workspace"), ("windows", "C:/workspace")):
                with self.subTest(name=name, style=style):
                    layout = checker.plan(repository=f"org/{name}", repository_name=name,
                                          ticket="ticket-198", slug="basename-support",
                                          primary_checkout=f"{root}/{name}", path_style=style)
                    self.assertEqual(layout["repositoryName"], name)
                    self.assertEqual(layout["branch"], "ticket/198-basename-support")
                    self.assertEqual(checker.validate(layout), [])

    def test_lock_binds_published_artifacts(self):
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        self.assertEqual(lock["schema"], "new-project.worktrees-lock/v1")
        self.assertEqual(lock["dependency"]["id"], "wellmanifest/worktrees")
        self.assertEqual(lock["dependency"]["version"], "0.5.4")
        self.assertEqual(lock["dependency"]["sourceRevision"], SOURCE_REVISION)
        expected = {
            "subprojects/worktrees/worktrees.schema.json":
                "6b57184758bdceda5cd5ea98889427af1a762dd0afe801ac8e1279d26ccb2cb8",
            "subprojects/worktrees/conformance.py":
                "106f91e6398564b96d5487dbd981ebb2078d7d366b327400b7d08467fa04c1fd",
        }
        self.assertEqual(
            {artifact["packageSourcePath"] for artifact in lock["artifacts"]},
            set(expected),
        )
        for artifact in lock["artifacts"]:
            path = artifact["packageSourcePath"]
            self.assertEqual(artifact["sourceSha256"], expected[path])
            self.assertEqual(sha256(ROOT / path), expected[path])

    def test_package_distributes_managed_contract(self):
        package = json.loads(
            (ROOT / "governance" / "package-manifest.json").read_text(encoding="utf-8")
        )
        entries = {item["target"]: item for item in package["files"]}
        expected = {
            ".governance/worktrees.schema.json": False,
            ".governance/worktree_path_check.py": True,
            ".governance/worktrees.lock.json": False,
            ".governance/workspace_lifecycle_check.py": True,
            ".governance/worktree_overlap_check.py": True,
            "worktree-guard.yaml": False,
        }
        for target, executable in expected.items():
            self.assertEqual(entries[target]["strategy"], "managed")
            self.assertEqual(entries[target]["executable"], executable)

    def test_planner_enforces_repository_local_relative_layout_on_both_platforms(self):
        checker = load_checker()
        record = checker.plan(
            repository="wellmanifest/new-project",
            repository_name="new-project",
            ticket="ticket-178",
            slug="adopt-worktrees-v4",
            primary_checkout="/workspace/new-project",
        )
        self.assertEqual(record["schema"], "wellmanifest.worktrees/v5")
        self.assertEqual(record["kind"], "layout-record")
        self.assertEqual(
            record["worktreePath"],
            "/workspace/new-project/.worktrees/ticket-178--adopt-worktrees-v4",
        )
        self.assertEqual(
            record["leasePath"],
            "/workspace/new-project/.subactor/leases/"
            "ticket-178--adopt-worktrees-v4.json",
        )
        self.assertEqual(record["linkMode"], "relative")
        self.assertEqual(record["minimumGitVersion"], "2.51.0")
        self.assertEqual(checker.validate(record), [])
        record["worktreePath"] = (
            "/workspace/.worktrees/.branches/new-project/"
            "ticket-178--adopt-worktrees-v4"
        )
        self.assertIn("noncanonical:worktreePath", checker.validate(record))

        windows = checker.plan(
            repository="wellmanifest/new-project",
            repository_name="new-project",
            ticket="ticket-178",
            slug="adopt-worktrees-v4",
            primary_checkout=r"C:\workspace\new-project",
            path_style="windows",
        )
        self.assertEqual(
            windows["worktreePath"],
            r"C:\workspace\new-project\.worktrees\ticket-178--adopt-worktrees-v4",
        )
        self.assertEqual(
            windows["leasePath"],
            r"C:\workspace\new-project\.subactor\leases\ticket-178--adopt-worktrees-v4.json",
        )

    def test_inventory_classifies_every_recovery_layout_without_effects(self):
        checker = load_checker()
        primary = "/workspace/new-project"
        registered = [
            {"path": primary, "head": "a" * 40, "branch": "refs/heads/main"},
            {
                "path": f"{primary}/.worktrees/ticket-178--adopt-worktrees-v4",
                "head": "b" * 40,
                "branch": "refs/heads/ticket/178-adopt-worktrees-v4",
            },
            {
                "path": (
                    "/workspace/.worktrees/.branches/new-project/"
                    "ticket-179--legacy-v3"
                ),
                "head": "c" * 40,
                "branch": "refs/heads/ticket/179-legacy-v3",
            },
            {
                "path": "/workspace/.worktrees/new-project/ticket-180--legacy-v2",
                "head": "d" * 40,
                "branch": "refs/heads/ticket/180-legacy-v2",
            },
            {
                "path": "/workspace/.worktrees/new-project--ticket-181--legacy-v1",
                "head": "e" * 40,
                "branch": "refs/heads/ticket/181-legacy-v1",
            },
            {
                "path": "/tmp/new-project-ticket-182",
                "head": "f" * 40,
                "branch": "refs/heads/ticket/182-system-temp",
            },
            {
                "path": "/workspace/elsewhere/new-project-ticket-183",
                "head": "1" * 40,
                "branch": "refs/heads/ticket/183-unknown",
            },
            {
                "path": "/workspace/duplicate-ticket-178",
                "head": "2" * 40,
                "branch": "refs/heads/ticket/178-adopt-worktrees-v4",
            },
        ]
        before = json.dumps(registered, sort_keys=True)
        inventory = checker.inventory(
            repository="wellmanifest/new-project",
            repository_name="new-project",
            primary_checkout=primary,
            registered=registered,
        )
        self.assertTrue(inventory["readOnly"])
        self.assertEqual(checker.validate(inventory), [])
        self.assertEqual(json.dumps(registered, sort_keys=True), before)
        classifications = {
            entry["path"]: entry["classification"] for entry in inventory["entries"]
        }
        self.assertEqual(classifications[primary], "primary")
        self.assertEqual(
            classifications[f"{primary}/.worktrees/ticket-178--adopt-worktrees-v4"],
            "canonical-v5",
        )
        self.assertIn("legacy-v3", classifications.values())
        self.assertIn("legacy-v2", classifications.values())
        self.assertIn("legacy-v1", classifications.values())
        self.assertIn("system-temp", classifications.values())
        self.assertIn("unknown", classifications.values())
        duplicates = [
            entry
            for entry in inventory["entries"]
            if "duplicate-delivery" in entry["anomalies"]
        ]
        self.assertEqual(len(duplicates), 2)

    def test_agent_templates_and_ignores_declare_v4_boundary(self):
        agents_path = ROOT / "template" / "files" / "AGENTS.template.md"
        agents = agents_path.read_text(encoding="utf-8")
        self.assertIn(
            "<primaryCheckout>/.worktrees/<ticket-NNN>--<slug>", agents
        )
        self.assertIn(".subactor/leases/<ticket-NNN>--<slug>.json", agents)
        self.assertIn("linkMode=relative", agents)
        self.assertIn("minimum Git 2.51.0", agents)
        self.assertIn("Never automatically move, repair,", agents)
        for pointer in (
            "CLAUDE.template.md", "GEMINI.template.md", "cursor-rule.template.mdc"
        ):
            text = (ROOT / "template" / "files" / pointer).read_text(encoding="utf-8")
            self.assertIn("AGENTS.md", text, pointer)
        ignores = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("/.worktrees/", ignores)
        for directory in (
            "leases", "sessions", "recovery", "receipts", "cache", "snapshots"
        ):
            self.assertIn(f"/.subactor/{directory}/", ignores)
        self.assertNotIn("/.subactor/", ignores)
        manifest = ROOT / ".subactor" / "manifest.json"
        self.assertTrue(manifest.is_file())
        self.assertFalse(
            subprocess.run(
                ["git", "-C", str(ROOT), "check-ignore", "--quiet", str(manifest)],
                check=False,
            ).returncode == 0
        )

    def test_feature_probe_requires_version_and_both_options(self):
        checker = load_checker()

        def runner(arguments, **_kwargs):
            if arguments == ["git", "--version"]:
                output = b"git version 2.51.0\n"
            elif "rev-parse" in arguments:
                output = b".git\n"
            elif arguments[-2:] == ["add", "-h"]:
                output = b"usage: git worktree add --relative-paths\n"
            elif arguments[-2:] == ["repair", "-h"]:
                output = b"usage: git worktree repair --relative-paths\n"
            else:
                raise AssertionError(arguments)
            return subprocess.CompletedProcess(arguments, 0, output, b"")

        self.assertTrue(checker.feature_probe(runner=runner)["supported"])

        def missing_repair(arguments, **kwargs):
            result = runner(arguments, **kwargs)
            if arguments[-2:] == ["repair", "-h"]:
                return subprocess.CompletedProcess(arguments, 0, b"usage: repair\n", b"")
            return result

        self.assertFalse(checker.feature_probe(runner=missing_repair)["supported"])

    def test_relative_scratch_worktree_survives_primary_rename_and_exact_repair(self):
        checker = load_checker()
        probe = checker.feature_probe()
        if not probe["supported"]:
            self.skipTest(f"Git lacks Worktrees v4 relative feature: {probe}")

        with tempfile.TemporaryDirectory(prefix="new-project-v4-") as temporary:
            root = pathlib.Path(temporary)
            primary = root / "sample"
            renamed = root / "renamed-sample"
            run("git", "init", "--quiet", "--initial-branch=main", str(primary))
            run("git", "-C", str(primary), "config", "user.email", "v4@example.invalid")
            run("git", "-C", str(primary), "config", "user.name", "v4-test")
            (primary / ".gitignore").write_text("/.worktrees/\n/.subactor/\n", encoding="utf-8")
            (primary / "README.md").write_text("sample\n", encoding="utf-8")
            run("git", "-C", str(primary), "add", ".gitignore", "README.md")
            run("git", "-C", str(primary), "commit", "--quiet", "-m", "initial")
            linked = primary / ".worktrees" / "ticket-201--rename-safe"
            run(
                "git", "-C", str(primary), "worktree", "add", "--relative-paths",
                "--quiet", "-b", "ticket/201-rename-safe", str(linked),
            )
            pointer = (linked / ".git").read_text(encoding="utf-8").strip()
            self.assertFalse(os.path.isabs(pointer.removeprefix("gitdir: ")), pointer)
            primary.rename(renamed)
            moved_linked = renamed / ".worktrees" / "ticket-201--rename-safe"
            self.assertEqual(run("git", "-C", str(moved_linked), "rev-parse", "HEAD"),
                             run("git", "-C", str(renamed), "rev-parse", "HEAD"))
            run(
                "git", "-C", str(renamed), "worktree", "repair", "--relative-paths",
                str(moved_linked),
            )
            self.assertEqual(
                pathlib.Path(checker.resolve_primary_checkout(str(moved_linked))),
                renamed,
            )
            record = checker.plan(
                repository="example/sample",
                repository_name="sample",
                ticket="ticket-201",
                slug="rename-safe",
                primary_checkout=str(renamed),
                path_style="windows" if os.name == "nt" else "posix",
            )
            self.assertEqual(pathlib.Path(record["worktreePath"]), moved_linked)
            self.assertEqual(checker.validate_filesystem(record), [])


if __name__ == "__main__":
    unittest.main()
