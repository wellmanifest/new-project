#!/usr/bin/env python3
"""Tests for deterministic governance preflight cache and phase timing."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
IMPLEMENTATION_SOURCE = Path(__file__).resolve().parents[1]
SOURCE = IMPLEMENTATION_SOURCE
sys.path.insert(0, str(IMPLEMENTATION_SOURCE / "scripts"))
import governance_check


def setUpModule():
    """Own an isolated checkout; protected output stays outside that fixture."""
    global SOURCE
    cache = IMPLEMENTATION_SOURCE
    for component in (".subactor", "cache"):
        cache = cache / component
        if cache.is_symlink():
            raise RuntimeError("Preflight fixture cache must not be symlinked")
        cache.mkdir(exist_ok=True)
    temporary = tempfile.TemporaryDirectory(prefix="preflight-cache-", dir=cache)
    unittest.addModuleCleanup(temporary.cleanup)
    parent = Path(temporary.name)
    SOURCE = parent / "checkout"
    # Python control/output fixtures are siblings of the tested checkout,
    # inside the owning repository cache even when the host TMPDIR is external.
    previous_tempdir = tempfile.tempdir
    tempfile.tempdir = str(parent)
    unittest.addModuleCleanup(setattr, tempfile, "tempdir", previous_tempdir)

    def source_git(*arguments):
        return subprocess.check_output(
            ["git", "-C", str(IMPLEMENTATION_SOURCE), *arguments], text=True,
        ).strip()

    head = source_git("rev-parse", "HEAD")
    base = source_git("rev-parse", "--verify", "origin/main^{commit}")
    remote = source_git("remote", "get-url", "origin")
    subprocess.run(
        ["git", "clone", "--no-hardlinks", "--no-checkout", "--quiet",
         "--", str(IMPLEMENTATION_SOURCE), str(SOURCE)], check=True,
    )
    subprocess.run(["git", "-C", str(SOURCE), "checkout", "--quiet", "--detach", head], check=True)
    subprocess.run(["git", "-C", str(SOURCE), "update-ref", "refs/remotes/origin/main", base], check=True)
    subprocess.run(["git", "-C", str(SOURCE), "remote", "set-url", "origin", remote], check=True)
    subprocess.run(["git", "-C", str(SOURCE), "config", "core.hooksPath", ".githooks"], check=True)
    # The cache regression owns an isolated checkout. Historical ticket records
    # from the live repository would otherwise activate unrelated workstream
    # overlap checks and make this fixture depend on fleet ticket state. Exclude
    # them through sparse checkout, keeping only ticket records introduced by
    # this delivery diff; that avoids a dirty deletion diff in the fixture.
    changed = subprocess.check_output(
        ["git", "-C", str(SOURCE), "diff", "--name-only", f"{base}..HEAD"], text=True,
    ).splitlines()
    introduced = {
        parts[1] for path in changed
        if len(parts := path.split("/")) >= 3 and parts[0] == "project"
        and parts[1].startswith("ticket-")
    }
    sparse = ["git", "-C", str(SOURCE), "sparse-checkout", "set", "--no-cone", "/*",
              "!/project/ticket-*"]
    sparse.extend(f"/project/{ticket}/" for ticket in sorted(introduced))
    subprocess.run(sparse, check=True)


class PreflightCacheTests(unittest.TestCase):
    def local_cli(self, *arguments):
        env = os.environ.copy()
        env.pop("CI", None)
        env.pop("GITHUB_ACTIONS", None)
        command = [sys.executable, str(IMPLEMENTATION_SOURCE / "scripts/governance_check.py"),
                   "--root", str(SOURCE), "--manifest", "governance/manifest.hub.json",
                   "--stack-profiles", "governance/stack-profiles.json",
                   "--work-classification", "governance/work-classification.dsl.json",
                   "--head", "HEAD", "--actor", "agent", "--cache-file", str(self.cache_file),
                   "--format", "json", *arguments]
        result = subprocess.run(command, cwd=SOURCE, env=env, capture_output=True, text=True)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return result.returncode, json.loads(result.stdout)

    def test_omitted_base_cannot_read_or_write_a_cached_result(self):
        for _ in range(2):
            code, report = self.local_cli()
            self.assertEqual(code, 0, report)
            self.assertFalse(report.get("cached", False))
            self.assertFalse(self.cache_file.exists())

    def test_unknown_storage_cannot_reuse_a_file_ticket_cache_hit(self):
        code, report = self.local_cli("--base", "origin/main")
        self.assertEqual(code, 0, report)
        self.assertTrue(self.cache_file.is_file())
        try:
            subprocess.run(["git", "-C", str(SOURCE), "config", "new-project.ticketStorage", "invalid"], check=True)
            code, report = self.local_cli("--base", "origin/main")
            self.assertEqual(code, 1, report)
            self.assertFalse(report.get("cached", False))
            self.assertIn("GOV-INTENT-002", {finding["code"] for finding in report["findings"]})
        finally:
            subprocess.run(["git", "-C", str(SOURCE), "config", "--unset", "new-project.ticketStorage"], check=False)

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="preflight-cache-test-")
        self.addCleanup(self.temp_dir.cleanup)
        self.cache_file = Path(self.temp_dir.name) / "cache.json"
        self.old_hooks = subprocess.run(
            ["git", "-C", str(SOURCE), "config", "--get", "core.hooksPath"],
            capture_output=True, text=True, check=False,
        ).stdout.strip()
        if self.old_hooks != ".githooks":
            subprocess.run(["git", "-C", str(SOURCE), "config", "core.hooksPath", ".githooks"], check=False)

    def tearDown(self):
        if self.old_hooks:
            subprocess.run(["git", "-C", str(SOURCE), "config", "core.hooksPath", self.old_hooks], check=False)
        else:
            subprocess.run(["git", "-C", str(SOURCE), "config", "--unset", "core.hooksPath"], check=False)

    def test_timing_payload_and_render_text(self):
        """AC-01: Report phase timings and repeated work."""
        report = governance_check.Report(SOURCE, timing=True)
        report.record_timing("step_one", 0.01234)
        report.record_timing("step_two", 0.05678)
        payload = report.payload()
        self.assertIn("timings", payload)
        self.assertEqual(payload["timings"]["step_one"], 0.0123)
        self.assertEqual(payload["timings"]["step_two"], 0.0568)

        text = governance_check.render_text(payload)
        self.assertIn("Phase timings:", text)
        self.assertIn("step_one: 0.0123s", text)
        self.assertIn("step_two: 0.0568s", text)

    def test_cache_allowed_predicate(self):
        """AC-03: Cache allowed locally, disabled in CI and with --no-cache."""
        args = argparse.Namespace(no_cache=False, actor="agent", enforce_approval=False)
        old_ci = os.environ.get("CI")
        old_gh = os.environ.get("GITHUB_ACTIONS")
        try:
            os.environ.pop("CI", None)
            os.environ.pop("GITHUB_ACTIONS", None)
            self.assertTrue(governance_check.is_preflight_cache_allowed(args))

            # Disallowed by --no-cache
            args.no_cache = True
            self.assertFalse(governance_check.is_preflight_cache_allowed(args))
            args.no_cache = False

            # Disallowed by CI actor
            args.actor = "ci"
            self.assertFalse(governance_check.is_preflight_cache_allowed(args))
            args.actor = "agent"

            # Disallowed by enforce-approval
            args.enforce_approval = True
            self.assertFalse(governance_check.is_preflight_cache_allowed(args))
            args.enforce_approval = False

            # Disallowed by CI environment variable
            os.environ["CI"] = "true"
            self.assertFalse(governance_check.is_preflight_cache_allowed(args))
            os.environ.pop("CI", None)

            os.environ["GITHUB_ACTIONS"] = "true"
            self.assertFalse(governance_check.is_preflight_cache_allowed(args))
        finally:
            if old_ci is not None:
                os.environ["CI"] = old_ci
            else:
                os.environ.pop("CI", None)
            if old_gh is not None:
                os.environ["GITHUB_ACTIONS"] = old_gh
            else:
                os.environ.pop("GITHUB_ACTIONS", None)

    def test_save_and_load_preflight_cache(self):
        """AC-02: Deterministic reuse of cached results."""
        cache_key = "test-sha-12345"
        payload = {
            "schema": "new-project.governance-report/v1",
            "runtimeVersion": governance_check.RUNTIME_VERSION,
            "root": ".",
            "status": "passed",
            "summary": {"errors": 0, "warnings": 0, "findings": 0},
            "findings": [],
        }
        governance_check.save_preflight_cache(self.cache_file, cache_key, payload, "ticket-243")

        loaded = governance_check.load_preflight_cache(self.cache_file, cache_key)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["selected_ticket"], "ticket-243")
        self.assertEqual(loaded["payload"]["status"], "passed")

        miss = governance_check.load_preflight_cache(self.cache_file, "different-key")
        self.assertIsNone(miss)

    def test_cache_cli_hit_and_invalidation(self):
        """Integration test: CLI invocation, hit, and invalidation."""
        cmd_base = [
            sys.executable,
            str(IMPLEMENTATION_SOURCE / "scripts" / "governance_check.py"),
            "--root", str(SOURCE),
            "--manifest", "governance/manifest.hub.json",
            "--stack-profiles", "governance/stack-profiles.json",
            "--work-classification", "governance/work-classification.dsl.json",
            "--base", "origin/main",
            "--head", "HEAD",
            "--actor", "agent",
            "--cache-file", str(self.cache_file),
            "--timing",
            "--format", "json",
        ]

        # 1st run: Cache miss, writes cache
        env = os.environ.copy()
        env.pop("CI", None)
        env.pop("GITHUB_ACTIONS", None)
        out1 = subprocess.check_output(cmd_base, cwd=SOURCE, env=env)
        data1 = json.loads(out1)
        self.assertEqual(data1["status"], "passed")
        self.assertNotIn("cached", data1)
        self.assertTrue(self.cache_file.exists())

        # 2nd run: Cache hit
        out2 = subprocess.check_output(cmd_base, cwd=SOURCE, env=env)
        data2 = json.loads(out2)
        self.assertEqual(data2["status"], "passed")
        self.assertTrue(data2.get("cached"))
        self.assertIn("preflight_cache", data2.get("timings", {}))

        # 3rd run with --no-cache: Bypass cache
        cmd_no_cache = cmd_base + ["--no-cache"]
        out3 = subprocess.check_output(cmd_no_cache, cwd=SOURCE, env=env)
        data3 = json.loads(out3)
        self.assertEqual(data3["status"], "passed")
        self.assertNotIn("cached", data3)

        # 4th run with CI=true: Bypass cache
        env_ci = env.copy()
        env_ci["CI"] = "true"
        out4 = subprocess.check_output(cmd_base, cwd=SOURCE, env=env_ci)
        data4 = json.loads(out4)
        self.assertEqual(data4["status"], "passed")
        self.assertNotIn("cached", data4)


class CachedOutputTests(unittest.TestCase):
    def test_current_output_errors_are_combined_with_cached_results(self):
        import hashlib
        env = dict(os.environ)
        env.pop("CI", None)
        env.pop("GITHUB_ACTIONS", None)
        # The fixture models a local agent preflight on clean CI checkouts.
        # Activate the actual managed hook only for these child processes.
        # Repository configuration is untouched and existing Git settings stay.
        cached_config_count = int(env.get("GIT_CONFIG_COUNT", "0"))
        self.assertTrue(0 <= cached_config_count <= 256)
        env[f"GIT_CONFIG_KEY_{cached_config_count}"] = "core.hooksPath"
        env[f"GIT_CONFIG_VALUE_{cached_config_count}"] = ".githooks"
        env["GIT_CONFIG_COUNT"] = str(cached_config_count + 1)
        target = subprocess.run(
            ["git", "rev-parse", "--verify", "origin/main^{commit}"], cwd=SOURCE,
            env=env, capture_output=True, text=True)
        self.assertEqual(target.returncode, 0,
                         "Cache CLI fixture needs the fetched origin/main base")
        base = target.stdout.strip()
        for relative in ("scripts/governance_check.py", "packages/wellman/src/wellman/_bundled/governance_check.py"):
            with self.subTest(checker=relative), tempfile.TemporaryDirectory(prefix="cached-output-test-") as temporary:
                control = Path(temporary)
                cache = control / "cache.json"
                directory = control / "existing-directory"
                directory.mkdir()
                cmd = [sys.executable, str(IMPLEMENTATION_SOURCE / relative), "--root", str(SOURCE),
                       "--manifest", "governance/manifest.hub.json", "--base", base, "--head", "HEAD",
                       "--actor", "agent", "--cache-file", str(cache), "--timing", "--format", "json"]
                def invoke(*extra):
                    run = subprocess.run(cmd + list(extra), cwd=SOURCE, env=env,
                                         capture_output=True, text=True, encoding="utf-8")
                    self.assertTrue(run.stdout.strip(), run.stderr)
                    return run, json.loads(run.stdout)
                run, payload = invoke()
                self.assertEqual(run.returncode, 0, run.stderr + run.stdout)
                self.assertNotIn("cached", payload)
                envelope = json.loads(cache.read_text(encoding="utf-8"))
                self.assertEqual(len(envelope["entries"]), 1)
                entry = next(iter(envelope["entries"].values()))
                # A controlled advisory cached selector exercises writer errors
                # even on an already-merged main with no selected pending ticket.
                # It is fixture data and supplies no ticket or approval authority.
                entry["selected_ticket"] = entry.get("selected_ticket") or "ticket-001"
                warning = governance_check.Report(SOURCE)
                warning.add("GOV-PATH-001", "Controlled cached warning", "Controlled fixture", severity="warning")
                entry["payload"]["findings"].extend(warning.payload()["findings"])
                entry["payload"]["summary"]["warnings"] += 1
                entry["payload"]["summary"]["findings"] += 1
                cache.write_text(json.dumps(envelope), encoding="utf-8")
                digest = hashlib.sha256(cache.read_bytes()).hexdigest()
                denied = SOURCE / "never-created-cached-output-fixture.txt"
                self.assertFalse(denied.exists())
                for extra in (("--output", "../never-created-cached-output-fixture.json"),
                              ("--resolved-ticket-output", str(denied)),
                              ("--resolved-ticket-output", str(directory))):
                    with self.subTest(arguments=extra):
                        run, payload = invoke(*extra)
                        self.assertEqual(run.returncode, 1, run.stderr)
                        self.assertTrue(payload["cached"])
                        self.assertEqual(payload["status"], "failed")
                        self.assertEqual(payload["summary"], {"errors": 1, "warnings": 1, "findings": 2})
                        self.assertEqual(len(payload["findings"]), 2)
                        self.assertTrue(any(item["severity"] == "error" and item["code"] == "GOV-PATH-001"
                                            for item in payload["findings"]))
                        self.assertTrue(any(item["message"] == "Controlled cached warning" for item in payload["findings"]))
                        self.assertIn("preflight_cache", payload["timings"])
                        self.assertEqual(hashlib.sha256(cache.read_bytes()).hexdigest(), digest)
                        self.assertFalse(denied.exists())
                resolved = control / "resolved-ticket.txt"
                run, payload = invoke("--resolved-ticket-output", str(resolved))
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertTrue(payload["cached"])
                self.assertEqual(payload["status"], "passed")
                self.assertEqual(payload["summary"], {"errors": 0, "warnings": 1, "findings": 1})
                self.assertEqual(resolved.read_text(encoding="utf-8"), entry["selected_ticket"] + "\n")
                self.assertEqual(hashlib.sha256(cache.read_bytes()).hexdigest(), digest)
                # Cache-disabled output validation must reject the same path
                # without inheriting the controlled advisory cache warning.
                run, payload = invoke("--no-cache", "--output",
                                      "../never-created-cached-output-fixture.json")
                self.assertEqual(run.returncode, 1, run.stderr)
                self.assertNotIn("cached", payload)
                self.assertEqual(payload["status"], "failed")
                self.assertEqual(payload["summary"], {"errors": 1, "warnings": 0, "findings": 1})
                self.assertEqual(payload["findings"][0]["code"], "GOV-PATH-001")
                self.assertEqual(hashlib.sha256(cache.read_bytes()).hexdigest(), digest)





class DirtyPathRecordTests(unittest.TestCase):
    """Synthetic files/status records grant no lease or review authority."""
    def readers(self):
        import importlib.util
        for number, relative in enumerate(('scripts/governance_check.py',
                'packages/wellman/src/wellman/_bundled/governance_check.py')):
            name = 'dirty_path_fixture_' + str(number)
            spec = importlib.util.spec_from_file_location(name, IMPLEMENTATION_SOURCE / relative)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            yield relative, module

    def git(self, root, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('GIT_', 'NEW_PROJECT_'))}
        env.update(GIT_AUTHOR_NAME='Fixture', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                   GIT_COMMITTER_NAME='Fixture', GIT_COMMITTER_EMAIL='fixture@example.invalid')
        return subprocess.check_output(['git', '-C', str(root), *args], env=env, stderr=subprocess.DEVNULL)

    def test_actual_staged_rename_with_unstaged_edit_never_reads_external_source(self):
        for reader, module in self.readers():
            with self.subTest(reader=reader), tempfile.TemporaryDirectory() as td:
                parent = Path(td); root = parent / 'repo'; root.mkdir()
                outside = parent / 'outside.txt'; outside.write_text('outside first')
                self.git(root, 'init', '-q')
                old = root / ('old' + outside.as_posix()[len(outside.drive):]); old.parent.mkdir(parents=True)
                old.write_text('fixture base\n' * 200)
                self.git(root, 'add', '.'); self.git(root, 'commit', '-qm', 'fixture base')
                self.git(root, 'mv', str(old.relative_to(root)), 'renamed.txt')
                (root / 'renamed.txt').write_text('fixture base\n' * 200 + 'unstaged edit\n')
                self.assertTrue(self.git(root, 'status', '--porcelain=v1', '-z').startswith(b'RM '))
                first = module.compute_git_dirty_digest(root)
                outside.write_text('outside changed')
                self.assertEqual(module.compute_git_dirty_digest(root), first)
                (root / 'renamed.txt').write_text('actual content changed')
                self.assertNotEqual(module.compute_git_dirty_digest(root), first)

    def test_rename_and_copy_in_either_column_consume_one_exact_source_record(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        for reader, module in self.readers():
            for status in (b'R ', b'RM', b' R', b'MR', b'C ', b'CM', b' C', b'MC'):
                with self.subTest(reader=reader, status=status), tempfile.TemporaryDirectory() as td:
                    parent = Path(td); root = parent / 'repo'; root.mkdir()
                    outside = parent / 'outside.txt'; outside.write_text('outside first')
                    old = root / ('old' + outside.as_posix()[len(outside.drive):]); old.parent.mkdir(parents=True); old.write_text('source first')
                    (root / 'new.txt').write_text('destination')
                    raw = status + b' new.txt\0' + os.fsencode(old.relative_to(root).as_posix()) + b'\0'
                    with patch.object(module.subprocess, 'run', return_value=SimpleNamespace(stdout=raw)):
                        first = module.compute_git_dirty_digest(root)
                        outside.write_text('outside changed')
                        self.assertEqual(module.compute_git_dirty_digest(root), first)
                        old.write_text('source changed')
                        self.assertNotEqual(module.compute_git_dirty_digest(root), first)

    @unittest.skipUnless(os.name == 'posix', 'invalid UTF-8 filenames are a POSIX filesystem case')
    def test_non_utf8_path_bytes_still_bind_actual_content(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        for reader, module in self.readers():
            with self.subTest(reader=reader), tempfile.TemporaryDirectory() as td:
                root = Path(td); name = b'fixture-\xff.txt'; path = root / os.fsdecode(name); path.write_bytes(b'first')
                with patch.object(module.subprocess, 'run', return_value=SimpleNamespace(stdout=b'?? ' + name + b'\0')):
                    first = module.compute_git_dirty_digest(root); path.write_bytes(b'second')
                    self.assertNotEqual(module.compute_git_dirty_digest(root), first)

    def test_malformed_and_unsafe_records_disable_cache(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        for reader, module in self.readers():
            for raw in (b'RM file\0', b' M /outside\0', b' M ../outside\0', b'malformed\0', b'\0', b' M file', b' M file\0\0', b' M .\0'):
                with self.subTest(reader=reader, raw=raw), tempfile.TemporaryDirectory() as td:
                    with patch.object(module.subprocess, 'run', return_value=SimpleNamespace(stdout=raw)):
                        self.assertEqual(module.compute_git_dirty_digest(Path(td)), 'git-status-failed')

    def test_parent_symlink_disables_cache_without_hashing_external_bytes(self):
        for reader, module in self.readers():
            with self.subTest(reader=reader), tempfile.TemporaryDirectory() as td:
                parent = Path(td); root = parent / 'repo'; root.mkdir(); self.git(root, 'init', '-q')
                directory = root / 'linked'; directory.mkdir(); (directory / 'file.txt').write_text('tracked')
                self.git(root, 'add', '.'); self.git(root, 'commit', '-qm', 'fixture base')
                (directory / 'file.txt').unlink(); directory.rmdir()
                outside = parent / 'outside'; outside.mkdir(); (outside / 'file.txt').write_text('external fixture')
                directory.symlink_to(outside, target_is_directory=True)
                self.assertEqual(module.compute_git_dirty_digest(root), 'git-status-failed')

    def test_leaf_symlink_and_literal_pathnames_keep_content_invalidation(self):
        for reader, module in self.readers():
            with self.subTest(reader=reader), tempfile.TemporaryDirectory() as td:
                parent = Path(td); root = parent / 'repo'; root.mkdir(); self.git(root, 'init', '-q')
                path = root / 'space [literal]\nżółć.txt'; path.write_text('first')
                first = module.compute_git_dirty_digest(root); path.write_text('second')
                self.assertNotEqual(module.compute_git_dirty_digest(root), first)
                outside = parent / 'outside.txt'; outside.write_text('outside first')
                link = root / 'leaf'; link.symlink_to(outside); first = module.compute_git_dirty_digest(root)
                outside.write_text('outside second'); self.assertEqual(module.compute_git_dirty_digest(root), first)
                link.unlink(); link.symlink_to(parent / 'different-target')
                self.assertNotEqual(module.compute_git_dirty_digest(root), first)


if __name__ == "__main__":
    unittest.main()
