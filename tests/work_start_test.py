#!/usr/bin/env python3
"""Real Git regression fixtures; no network, effect authority or real worktrees."""
import json
import importlib.util
import base64
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import work_start_check as start
import jsonschema


# The schema is immutable during this suite. Check its metaschema once, while
# still validating every report and malformed-report regression below.
REPORT_SCHEMA = json.loads((ROOT / "governance/work-start-report.schema.json").read_text())
REPORT_VALIDATOR_TYPE = jsonschema.validators.validator_for(REPORT_SCHEMA)
REPORT_VALIDATOR_TYPE.check_schema(REPORT_SCHEMA)
REPORT_VALIDATOR = REPORT_VALIDATOR_TYPE(REPORT_SCHEMA)


class WorkStartTest(unittest.TestCase):
    def test_work_registration_contract(self):
        # CI already invokes this suite: keep registration regressions covered
        # alongside admission without creating a second workflow test list.
        subprocess.run([sys.executable, str(ROOT / "tests/work-registration.test.py")],
                       check=True, capture_output=True, text=True)

    @unittest.skipUnless(sys.platform == "linux", "Local recovery controller uses POSIX flock and relative worktrees")
    def test_ticket_recovery_contract(self):
        subprocess.run([sys.executable, str(ROOT / "tests/ticket-recovery.test.py")],
                       check=True, capture_output=True, text=True)

    def git(self, root, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        return subprocess.run(["git", "-C", str(root), *args], env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.git(self.root, "init", "-b", "main")
        self.git(self.root, "config", "user.name", "Fixture")
        self.git(self.root, "config", "user.email", "fixture@example.invalid")
        (self.root / ".gitignore").write_text("/.worktrees/\n/.subactor/leases/\n/.subactor/receipts/\n")
        self.manifest = {
            "schema": "new-project.governance/v2",
            "ticket": {"activeStatuses": ["IN_PROGRESS"]},
            "coordination": {"maxActiveTicketsPerWorkstream": 1, "workstreams": {
                "api": {"ownedPaths": ["api/**"]}, "ui": {"ownedPaths": ["ui/**"]}}},
            "delivery": {"targetBranches": ["main"]},
        }
        for rel in ("api/a.txt", "ui/a.txt"):
            p = self.root / rel
            p.parent.mkdir(exist_ok=True)
            p.write_text("base\n")
        adopted = self.root / ".governance"
        adopted.mkdir()
        (adopted / "manifest.json").write_text(json.dumps(self.manifest))
        for filename in ("work_start_check.py", "ticket_activity.py", "worktree_overlap_check.py", "ticket_input.py",
                         "ticket_storage.py", "governance_check.py", "repository_policy.py"):
            shutil.copy2(ROOT / "scripts" / filename, adopted / filename)
        for filename in ("work-classification.dsl.json", "ticket-activity.json"):
            shutil.copy2(ROOT / "governance" / filename, adopted / filename)
        shutil.copy2(ROOT / "subprojects/worktrees/conformance.py",
                     adopted / "worktree_path_check.py")
        project = self.root / "project"
        project.mkdir()
        shutil.copy2(ROOT / "project/new-ticket.sh", project / "new-ticket.sh")
        self.git(self.root, "add", ".")
        self.git(self.root, "commit", "-m", "fixture")
        self.base = self.git(self.root, "rev-parse", "HEAD")

    def sibling(self, number=1, stream="api", paths=None, status="IN_PROGRESS"):
        ticket = f"ticket-{number:03d}"
        path = self.root / ".worktrees" / (ticket + "--fixture")
        self.git(self.root, "worktree", "add", "-b", f"ticket/{number:03d}-fixture", str(path))
        directory = path / "project" / ticket
        directory.mkdir()
        (directory / "README.md").write_text(f"- **Status**: {status}\n")
        intent = {"schema": "new-project.intent/v3", "ticket": ticket,
                  "workstream": stream, "allowedPaths": paths or [stream + "/**"]}
        (directory / "intent.json").write_text(json.dumps(intent))
        return path

    def report(self, root=None, stream="api", paths=(), ticket=None, publication=False, expected=None):
        result = start.inspect(root or self.root, stream, paths, ticket,
                               observe_publication=publication, expected_dirty_digest=expected)
        REPORT_VALIDATOR.validate(result)
        self.assertFalse(result["grantsAuthority"])
        self.assertFalse(result["createsWorktree"])
        return result

    def cli(self, *args):
        return subprocess.run([sys.executable, str(self.root / ".governance/work_start_check.py"),
                               "--root", str(self.root), "--workstream", "api", *args],
                              capture_output=True, text=True)

    def install_hub_manifests(self, origin="git@github.com:wellmanifest/new-project.git"):
        (self.root / "governance").mkdir()
        hub = {**self.manifest, "standard": {"id": "wellmanifest/new-project"}}
        (self.root / "governance/manifest.hub.json").write_text(json.dumps(hub))
        (self.root / ".governance/manifest.json").write_text(json.dumps({
            "schema": "wellmanifest.manifest/v1",
            "standard": {"id": "profile:baseline", "version": "0.24.0"},
        }))
        self.git(self.root, "remote", "add", "origin", origin)
        self.git(self.root, "add", ".")
        self.git(self.root, "commit", "-m", "committed hub manifests")
        return hub

    def test_committed_hub_manifest_wins_over_its_baseline_projection(self):
        hub = self.install_hub_manifests()
        self.assertEqual(start.selected_manifest(self.root),
                         (Path("governance/manifest.hub.json"), hub))
        self.assertEqual(self.report()["route"], "NEW_TICKET_CANDIDATE")

    def test_adopter_cannot_select_a_hub_manifest_by_copying_its_files(self):
        self.install_hub_manifests("https://github.com/example/adopter.git")
        with self.assertRaisesRegex(start.ObservationError, "Ambiguous"):
            start.manifest_at(self.root)

    def test_hub_manifest_override_requires_the_exact_baseline_registration(self):
        self.install_hub_manifests()
        path = self.root / ".governance/manifest.json"
        for standard in ({"id": "profile:baseline"},
                         {"id": "profile:baseline", "version": "latest"},
                         {"id": "profile:baseline", "version": "0.24.0", "extra": True},
                         {"id": "profile:other", "version": "0.24.0"}):
            with self.subTest(standard=standard):
                path.write_text(json.dumps({"schema": "wellmanifest.manifest/v1", "standard": standard}))
                self.git(self.root, "commit", "-am", "registration variant")
                with self.assertRaisesRegex(start.ObservationError, "Ambiguous"):
                    start.manifest_at(self.root)

    def test_hub_manifest_override_refuses_dirty_manifest_bytes(self):
        self.install_hub_manifests()
        path = self.root / "governance/manifest.hub.json"
        path.write_text(path.read_text() + "\n")
        with self.assertRaisesRegex(start.ObservationError, "committed snapshot"):
            start.manifest_at(self.root)

    def test_hub_manifest_override_refuses_ambiguous_adopter_base(self):
        self.install_hub_manifests()
        path = self.root / ".governance/manifest.base.json"
        path.write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(start.ObservationError, "Ambiguous"):
            start.manifest_at(self.root)

    @unittest.skipIf(sys.platform == "win32", "fixture needs symlink support")
    def test_hub_manifest_override_refuses_symlinked_hub_input(self):
        self.install_hub_manifests()
        path = self.root / "governance/manifest.hub.json"
        alias = path.with_suffix(".copy.json")
        alias.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(alias.name)
        with self.assertRaisesRegex(start.ObservationError, "Symlinked"):
            start.manifest_at(self.root)

    def test_allocator_selects_hub_without_allocating(self):
        self.install_hub_manifests()
        code = (ROOT / "project/new-ticket.sh").read_text()
        start_at = code.index("governance_manifest() {")
        end_at = code.index("\n}\n", start_at) + len("\n}\n")
        scripts = self.root / "scripts"
        scripts.mkdir()
        (scripts / "work_start_check.py").write_bytes(Path(start.__file__).read_bytes())
        for name in ("ticket_activity.py", "ticket_input.py", "worktree_overlap_check.py"):
            (scripts / name).write_bytes((ROOT / "scripts" / name).read_bytes())
        result = subprocess.run(
            ["bash"], cwd=self.root, input=code[start_at:end_at] + "governance_manifest\n",
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(result.stdout.strip(), "governance/manifest.hub.json")
        self.assertFalse(any((self.root / "project").glob("ticket-*")))

    def test_terminal_proof_is_not_inferred_from_clean_equal_heads(self):
        path = self.root / ".worktrees/ticket-025--release"
        self.git(self.root, "worktree", "add", "-b", "ticket/025-release", str(path))
        original = self.git(self.root, "worktree", "list", "--porcelain")
        with self.assertRaises(start.ObservationError):
            start.bootstrap_preserved_worktrees(self.root, self.base)
        with self.assertRaises(start.ObservationError):
            start.bootstrap_historical_refs(self.root, self.base)
        self.assertEqual(self.git(self.root, "worktree", "list", "--porcelain"), original)

    def test_terminal_record_requires_one_closed_legacy_shape_even_with_matching_digest(self):
        name = "ticket-025--release"
        rel = ".worktrees/" + name
        lease = self.root / ".subactor/leases" / (name + ".json")
        lease.parent.mkdir(parents=True)
        record = dict(ticketId="ticket-025", phase="released", owner="agent:fixture",
                      ownerSession="fixture-025", worktree=rel, createdAt="2026-01-01T00:00:00Z")
        cutoff = start.datetime.fromisoformat("2026-06-01T00:00:00+00:00")

        def verify(raw):
            lease.write_bytes(raw)
            entry = dict(branch="refs/heads/ticket/025-release", worktreePath=rel,
                         terminalTip={"releasedLeaseSha256": hashlib.sha256(raw).hexdigest()})
            start._released_tip_lease(self.root, entry, cutoff)

        valid = json.dumps(record).encode()
        verify(valid)
        for override in (dict(ticketId="ticket-024"), dict(phase="claimed"), dict(owner=" "),
                         dict(ownerSession="../other"), dict(worktree=rel + "/.."), dict(fencingToken=1),
                         dict(createdAt="2026-12-01T00:00:00Z"), dict(createdAt="2026-01-01"),
                         dict(expiresAt="2099-01-01T00:00:00Z"), dict(ownerSession=None)):
            with self.subTest(override=override), self.assertRaises(start.ObservationError):
                verify(json.dumps({**record, **override}).encode())
        for corrupt in (b'{', b'[]', b'{"phase":"active",' + valid[1:], b'{}'):
            with self.subTest(corrupt=corrupt), self.assertRaises(start.ObservationError):
                verify(corrupt)
        alias = lease.with_name("another.json")
        for extra in (dict(ticketId="ticket-025"), dict(branchRef="refs/heads/ticket/025-release"),
                      dict(worktreeId=name), dict(worktree=rel)):
            alias.write_text(json.dumps(extra))
            with self.subTest(extra=extra), self.assertRaises(start.ObservationError):
                verify(valid)
        alias.unlink()
        verify(valid)

    def test_clean_primary_is_candidate_not_authority(self):
        self.assertEqual(self.report()["route"], "NEW_TICKET_CANDIDATE")

    def test_out_of_stream_path_names_the_owning_workstream(self):
        with self.assertRaisesRegex(start.ScopeOwnershipError, r"ui/a\.txt.*owned by ui"):
            start.inspect(self.root, "api", ["ui/a.txt"])
        result = subprocess.run(
            [sys.executable, str(self.root / ".governance/work_start_check.py"),
             "--root", str(self.root), "--workstream", "api",
             "--path", "ui/a.txt", "--allocation-check"],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertIn("owned by ui", report["reason"])
        self.assertIn("--workstream", report["reason"])

    def test_unowned_path_is_not_silently_attributed_to_the_chosen_stream(self):
        with self.assertRaisesRegex(start.ScopeOwnershipError, "no declared workstream"):
            start.inspect(self.root, "api", ["docs/unowned.txt"])

    def remote(self, *, publish=True):
        remote = Path(self.temp.name) / "remote.git"
        self.git(self.root, "init", "--bare", str(remote))
        self.git(self.root, "remote", "add", "origin", str(remote))
        if publish:
            self.git(self.root, "push", "origin", "main")
        return remote

    def test_publication_is_opt_in_and_not_release_authority(self):
        with patch.object(start, "remote_heads", side_effect=AssertionError("network on default path")):
            self.assertNotIn("publication", self.report())
        self.remote()
        projection = self.report(publication=True)["publication"]
        self.assertEqual(projection["status"], "observed")
        self.assertFalse(projection["grantsAuthority"])
        entry = projection["worktrees"][0]
        self.assertEqual(entry["unpublishedCommitCount"], 0)
        self.assertTrue(entry["headReachableFromTarget"])
        self.assertEqual(entry["nextAction"], "observe-review-release-deployment")
        self.assertIn("protected-merge", projection["notObservedStages"])

    def test_published_on_other_branch_is_not_unpushed_code(self):
        self.remote()
        self.git(self.root, "switch", "-c", "refactor/phase")
        (self.root / "api/a.txt").write_text("already published\n")
        self.git(self.root, "commit", "-am", "material")
        self.git(self.root, "push", "origin", "HEAD:refs/heads/ticket/001-fixture")
        before = self.git(self.root, "show-ref")
        entry = self.report(publication=True)["publication"]["worktrees"][0]
        self.assertEqual(entry["unpublishedCommitCount"], 0)
        self.assertEqual(entry["remoteContainingRefs"], ["refs/heads/ticket/001-fixture"])
        self.assertFalse(entry["sameBranchContainsHead"])
        self.assertFalse(entry["headReachableFromTarget"])
        self.assertEqual(entry["nextAction"], "reconcile-branch-binding")
        self.assertEqual(self.git(self.root, "show-ref"), before)

    def test_unpublished_and_dirty_work_are_separate(self):
        self.remote()
        (self.root / "api/a.txt").write_text("local commit\n")
        self.git(self.root, "commit", "-am", "not yet published")
        entry = self.report(publication=True)["publication"]["worktrees"][0]
        self.assertEqual(entry["unpublishedCommitCount"], 1)
        self.assertEqual(entry["nextAction"], "review-push-preconditions")
        (self.root / "api/a.txt").write_text("staged\n")
        self.git(self.root, "add", "api/a.txt")
        (self.root / "ui/a.txt").write_text("unstaged\n")
        (self.root / "untracked.txt").write_text("not committed\n")
        index = (self.root / ".git/index").read_bytes()
        entry = self.report(publication=True)["publication"]["worktrees"][0]
        self.assertEqual(entry["uncommittedPathCount"], 3)
        self.assertEqual(entry["unpublishedCommitCount"], 1)
        self.assertEqual(entry["nextAction"], "preserve-local-work")
        self.assertEqual(index, (self.root / ".git/index").read_bytes())

    def test_unknown_remote_never_means_zero_unpublished(self):
        with patch.object(start, "remote_heads", side_effect=start.ObservationError("private://credential")):
            report = self.report(publication=True)
        self.assertEqual(report["route"], "NEW_TICKET_CANDIDATE")
        projection = report["publication"]
        self.assertEqual(projection["status"], "unavailable")
        self.assertIsNone(projection["worktrees"][0]["unpublishedCommitCount"])
        self.assertNotIn("credential", json.dumps(report))

    def test_missing_remote_object_is_partial_without_fetching(self):
        self.remote()
        unknown = {"refs/heads/main": "f" * 40}
        refs = self.git(self.root, "show-ref")
        with patch.object(start, "remote_heads", return_value=unknown):
            projection = self.report(publication=True)["publication"]
        self.assertEqual(projection["status"], "partial")
        self.assertIsNone(projection["worktrees"][0]["unpublishedCommitCount"])
        self.assertIsNone(projection["worktrees"][0]["headReachableFromTarget"])
        self.assertEqual(refs, self.git(self.root, "show-ref"))

    def test_exact_remote_head_is_proof_even_with_another_unknown_object(self):
        self.remote()
        advertised = {"refs/heads/main": self.base, "refs/heads/unknown": "f" * 40}
        with patch.object(start, "remote_heads", return_value=advertised):
            projection = self.report(publication=True)["publication"]
        self.assertEqual(projection["status"], "partial")
        self.assertEqual(projection["worktrees"][0]["unpublishedCommitCount"], 0)
        self.assertTrue(projection["worktrees"][0]["headReachableFromTarget"])

    def test_git_observation_disables_lazy_fetch_and_prompt(self):
        result = subprocess.CompletedProcess([], 0, stdout=b"", stderr=b"")
        with patch.object(start.subprocess, "run", return_value=result) as run:
            start.git(self.root, "cat-file", "-e", "f" * 40)
        self.assertEqual(run.call_args.kwargs["env"]["GIT_NO_LAZY_FETCH"], "1")
        self.assertEqual(run.call_args.kwargs["env"]["GIT_TERMINAL_PROMPT"], "0")

    def test_real_shallow_clone_does_not_claim_complete_unpublished_count(self):
        (self.root / "api/a.txt").write_text("second revision\n")
        self.git(self.root, "commit", "-am", "second")
        remote = self.remote()
        shallow = Path(self.temp.name) / "shallow"
        self.git(self.root, "clone", "--branch", "main", "--depth", "1", remote.as_uri(), str(shallow))
        self.assertEqual(self.git(shallow, "rev-parse", "--is-shallow-repository"), "true")
        # Exact advertised HEAD remains positive proof with incomplete history.
        projection = self.report(root=shallow, publication=True)["publication"]
        self.assertEqual(projection["status"], "partial")
        self.assertEqual(projection["worktrees"][0]["unpublishedCommitCount"], 0)
        self.git(shallow, "config", "user.name", "Fixture")
        self.git(shallow, "config", "user.email", "fixture@example.invalid")
        (shallow / "api/a.txt").write_text("local shallow change\n")
        self.git(shallow, "commit", "-am", "local")
        projection = self.report(root=shallow, publication=True)["publication"]
        self.assertEqual(projection["status"], "partial")
        self.assertIsNone(projection["worktrees"][0]["unpublishedCommitCount"])
        self.assertIsNone(projection["worktrees"][0]["sameBranchContainsHead"])

    def test_changed_remote_invalidates_positive_observation(self):
        self.remote()
        with patch.object(start, "remote_heads", side_effect=[{"refs/heads/main": self.base}, {}]):
            projection = self.report(publication=True)["publication"]
        self.assertEqual(projection["status"], "changed")
        self.assertIsNone(projection["remoteRefsDigest"])
        self.assertIsNone(projection["worktrees"][0]["unpublishedCommitCount"])
        self.assertEqual(projection["worktrees"][0]["remoteContainingRefs"], [])

    def test_empty_remote_is_known_not_unavailable(self):
        self.remote(publish=False)
        projection = self.report(publication=True)["publication"]
        self.assertEqual(projection["status"], "observed")
        self.assertGreater(projection["worktrees"][0]["unpublishedCommitCount"], 0)

    def test_malformed_remote_and_unknown_projection_fields_rejected(self):
        self.remote()
        real_git = start.git
        for raw in ("invalid", self.base + "\trefs/heads/main\n" + self.base + "\trefs/heads/main\n"):
            def observe(root, *args, **kwargs):
                return raw if args[:1] == ("ls-remote",) else real_git(root, *args, **kwargs)
            with patch.object(start, "git", side_effect=observe):
                self.assertEqual(self.report(publication=True)["publication"]["status"], "unavailable")
        report = self.report(publication=True)
        report["publication"]["mergeAuthorized"] = True
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(report, json.loads((ROOT / "governance/work-start-report.schema.json").read_text()))

    def allocate(self, *args):
        return subprocess.run(["bash", "project/new-ticket.sh", "--workstream", "api", *args],
                              cwd=self.root, capture_output=True, text=True)

    def assert_no_allocation(self):
        self.assertFalse((self.root / "project/ticket-001").exists())
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertFalse((self.root / ".git/new-project-ticket-allocation.lock").exists())

    def test_allocator_scope_preserves_disjoint_inactive_work(self):
        peer = self.sibling(status="BLOCKED")
        self.git(peer, "add", "project/ticket-001")
        self.git(peer, "commit", "-m", "Reserve peer identity")
        (peer / "api/a.txt").write_text("unpublished peer work\n")
        self.assertEqual(self.allocate().returncode, 3, "omitted scope must stay conservative")
        result = self.allocate("--path", "api/new/**", "--path", 'api/quoted "name".txt',
                               "--path", "api/new/**")
        self.assertEqual(result.returncode, 0, result.stderr)
        intent = json.loads((self.root / ".worktrees/ticket-002--new-task-ticket/project/ticket-002/intent.json").read_text())
        material = start.material(intent["allowedPaths"])
        self.assertEqual(material, ['api/new/**', 'api/quoted "name".txt'])
        self.assertEqual((peer / "api/a.txt").read_text(), "unpublished peer work\n")

    def test_allocator_rejects_invalid_unowned_and_empty_material_scope(self):
        for path in ("../api/a", "/api/a", "api/../ui/a", "api\\a", "api/./a", "api//a",
                     "ui/**", "**", "TODO.md", "project/ticket-001/**", "api/\nname", ""):
            with self.subTest(path=path):
                self.assertNotEqual(self.allocate("--path", path).returncode, 0)
                self.assert_no_allocation()

    def test_allocator_scoped_overlap_and_wip_still_reject(self):
        self.sibling(paths=["api/old/**"])
        for path in ("api/old/**", "api/new/**"):
            for extra in ((), ("--force-new",)):
                result = self.allocate("--path", path, *extra)
                self.assertEqual(result.returncode, 3, result.stderr)
                self.assert_no_allocation()

    def test_allocator_scope_requires_managed_bridge(self):
        (self.root / ".governance/ticket_storage.py").unlink()
        self.assertNotEqual(self.allocate("--path", "api/new/**").returncode, 0)
        self.assert_no_allocation()

    def test_sibling_active_scope_before_first_source_edit(self):
        peer = self.sibling()
        report = self.report()
        self.assertEqual(report["route"], "ASSIST_READ_ONLY")
        self.assertEqual(report["blockers"][0]["path"], str(peer))

    def test_resume_from_primary_resolves_existing_checkout(self):
        peer = self.sibling()
        report = self.report(ticket="ticket-001")
        self.assertEqual(report["route"], "REUSE_EXISTING")
        self.assertEqual(report, self.report(peer, ticket="ticket-001"))

    def test_resume_does_not_expand_existing_intent(self):
        self.sibling()
        with self.assertRaises(start.ObservationError):
            self.report(paths=["ui/**"], ticket="ticket-001")

    def test_blocked_dirty_peer_needs_handoff_not_second_writer(self):
        peer = self.sibling(status="BLOCKED")
        (peer / "api/a.txt").write_text("pending implementation\n")
        report = self.report()
        self.assertEqual(report["route"], "HANDOFF_REQUIRED")
        self.assertEqual(report["activeTicketCount"], 0)

    def test_blocked_peer_does_not_reserve_unrelated_work(self):
        peer = self.sibling(status="BLOCKED")
        (peer / "api/a.txt").write_text("pending\n")
        self.assertEqual(self.report(stream="ui")["route"], "NEW_TICKET_CANDIDATE")

    def test_same_workstream_disjoint_scope_respects_wip(self):
        self.sibling(paths=["api/old/**"])
        self.assertEqual(self.report(paths=["api/new/**"])["route"], "SERIALIZE")

    def test_disjoint_workstreams_can_progress(self):
        self.sibling()
        self.assertEqual(self.report(stream="ui")["route"], "NEW_TICKET_CANDIDATE")

    def test_two_pending_writers_cannot_claim_resume(self):
        self.sibling()
        self.sibling(number=2)
        self.assertEqual(self.report(ticket="ticket-001")["route"], "ASSIST_READ_ONLY")

    def carrier(self, root, number, paths, marker):
        directory = root / "project" / f"ticket-{number:03d}"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "README.md").write_text(f"- **Status**: IN_PROGRESS\n{marker}\n")
        (directory / "intent.json").write_text(json.dumps({
            "schema": "new-project.intent/v3", "ticket": f"ticket-{number:03d}",
            "workstream": "api", "allowedPaths": paths, "marker": marker}))

    def legacy_inactive_carrier(self, number=1, status="BACKLOG"):
        directory = self.root / "project" / f"ticket-{number:03d}"
        directory.mkdir(parents=True, exist_ok=True)
        readme = directory / "README.md"
        readme.write_text(f"- **Status**: {status}\nHistorical work; no intent.\n")
        self.git(self.root, "add", str(readme.relative_to(self.root)))
        self.git(self.root, "commit", "-m", "historical carrier")
        log = directory / "koru.log.md"
        log.write_text("Foreign diagnostic evidence; preserve.\n")
        return directory

    def test_inactive_historical_log_does_not_invent_scope_reservation(self):
        for number, status in enumerate(("BACKLOG", "PLAN", "BLOCKED"), start=1):
            with self.subTest(status=status):
                directory = self.legacy_inactive_carrier(number, status)
                before = self.git(self.root, "status", "--porcelain")
                report = self.report()
                self.assertEqual(report["route"], "NEW_TICKET_CANDIDATE")
                self.assertEqual(report["activeTicketCount"], 0)
                self.assertEqual(report["blockers"], [])
                self.assertIn(str((directory / "koru.log.md").relative_to(self.root)),
                              report["worktrees"][0]["allDirtyPaths"])
                self.assertFalse((directory / "intent.json").exists())
                self.assertEqual(self.git(self.root, "status", "--porcelain"), before)
                self.assertEqual((directory / "koru.log.md").read_text(),
                                 "Foreign diagnostic evidence; preserve.\n")

    def test_active_legacy_log_still_requires_intent(self):
        self.legacy_inactive_carrier(status="IN_PROGRESS")
        with self.assertRaises(start.ObservationError):
            self.report()

    def test_new_inactive_carrier_still_requires_intent(self):
        directory = self.root / "project/ticket-001"
        directory.mkdir()
        (directory / "README.md").write_text("- **Status**: BACKLOG\n")
        (directory / "koru.log.md").write_text("new allocation\n")
        with self.assertRaises(start.ObservationError):
            self.report()

    def test_modified_inactive_status_cannot_hide_missing_intent(self):
        directory = self.legacy_inactive_carrier(status="IN_PROGRESS")
        (directory / "README.md").write_text("- **Status**: BACKLOG\n")
        with self.assertRaises(start.ObservationError):
            self.report()

    def test_inactive_log_does_not_hide_invalid_existing_intent(self):
        directory = self.legacy_inactive_carrier()
        (directory / "intent.json").write_text("invalid JSON")
        with self.assertRaises(start.ObservationError):
            self.report()

    def test_unreadable_quarantined_intent_does_not_block_disjoint_work(self):
        quarantine = self.root / ".worktrees" / ".quarantine" / "PLF-1-fixture"
        quarantine.parent.mkdir(parents=True, exist_ok=True)
        self.git(self.root, "worktree", "add", "-b", "ticket/009-quarantined", str(quarantine))
        directory = quarantine / "project" / "ticket-009"
        directory.mkdir(parents=True)
        (directory / "README.md").write_text("- **Status**: IN_PROGRESS\n")
        (directory / "intent.json").write_text("{\n<<<<<<< HEAD\n")
        result = self.report(stream="ui")
        self.assertEqual(result["route"], "NEW_TICKET_CANDIDATE")
        entry = next(e for e in result["worktrees"] if e["ticket"] == "ticket-009")
        self.assertEqual(entry["status"], "QUARANTINED_UNREADABLE")
        self.assertFalse(entry["active"])

    def test_readable_quarantined_or_recovery_ticket_is_not_active_work(self):
        roots = (
            (self.root / ".worktrees" / ".quarantine" / "PLF-756-fixture", "ticket/008-quarantined", "ticket-008"),
            (self.root / ".subactor" / "recovery" / "ticket-756", "ticket/009-recovery", "ticket-009"),
        )
        for index, (path, branch, ticket) in enumerate(roots, start=8):
            with self.subTest(path=path):
                path.parent.mkdir(parents=True, exist_ok=True)
                self.git(self.root, "worktree", "add", "-b", branch, str(path))
                directory = path / "project" / ticket
                directory.mkdir()
                (directory / "README.md").write_text("- **Status**: IN_PROGRESS\n")
                (directory / "intent.json").write_text(json.dumps({
                    "schema": "new-project.intent/v3",
                    "ticket": ticket,
                    "workstream": "api",
                    "allowedPaths": ["api/**"],
                }))
                result = self.report(stream="ui")
                self.assertEqual(result["route"], "NEW_TICKET_CANDIDATE")
                self.assertEqual(result["activeTicketCount"], 0)
                self.assertEqual(result["blockers"], [])
                entry = next(e for e in result["worktrees"] if e["ticket"] == ticket)
                self.assertFalse(entry["active"])
                self.assertEqual(entry["activityAuthority"], "preserved-evidence")

    def test_unreadable_intent_outside_quarantine_still_fails_closed(self):
        path = self.sibling()
        (path / "project" / "ticket-001" / "intent.json").write_text("{\n<<<<<<< HEAD\n")
        with self.assertRaises(start.ObservationError):
            self.report(stream="ui")
        foreign = Path(self.temp.name) / ".quarantine" / "ticket-002--foreign"
        foreign.parent.mkdir(parents=True, exist_ok=True)
        self.git(self.root, "worktree", "add", "-b", "ticket/002-foreign", str(foreign))
        directory = foreign / "project" / "ticket-002"
        directory.mkdir(parents=True)
        (directory / "README.md").write_text("- **Status**: IN_PROGRESS\n")
        (directory / "intent.json").write_text("{\n<<<<<<< HEAD\n")
        self.assertFalse(start.quarantined(foreign, self.root))
        with self.assertRaises(start.ObservationError):
            self.report(stream="ui")

    def test_symlinked_inactive_legacy_readme_remains_conservative(self):
        directory = self.legacy_inactive_carrier()
        readme = directory / "README.md"
        target = Path(self.temp.name) / "foreign-readme.md"
        target.write_bytes(readme.read_bytes())
        readme.unlink()
        readme.symlink_to(target)
        with self.assertRaises(start.ObservationError):
            self.report()

    def test_symlinked_inactive_legacy_log_remains_conservative(self):
        directory = self.legacy_inactive_carrier()
        log = directory / "koru.log.md"
        target = Path(self.temp.name) / "foreign.log.md"
        target.write_bytes(log.read_bytes())
        log.unlink()
        log.symlink_to(target)
        with self.assertRaises(start.ObservationError):
            self.report()

    def test_non_log_legacy_carrier_delta_still_requires_intent(self):
        directory = self.legacy_inactive_carrier()
        (directory / "proposal.md").write_text("Unassigned proposed implementation.\n")
        with self.assertRaises(start.ObservationError):
            self.report()

    def test_inactive_legacy_log_does_not_hide_overlapping_material_delta(self):
        self.legacy_inactive_carrier()
        (self.root / "api/a.txt").write_text("foreign uncommitted implementation\n")
        report = self.report()
        self.assertNotEqual(report["route"], "NEW_TICKET_CANDIDATE")
        self.assertIn("pending-delta", [b["reason"] for b in report["blockers"]])

    def merged_ticket_behind_primary(self, number=5):
        """Deliver a ticket to origin/main while the primary checkout stays behind it."""
        self.remote()
        branch = f"ticket/{number:03d}-delivered"
        self.git(self.root, "switch", "-c", branch)
        self.carrier(self.root, number, ["api/old/**"], "delivered")
        (self.root / "api/old").mkdir()
        (self.root / "api/old/a.txt").write_text("delivered\n")
        self.git(self.root, "add", ".")
        self.git(self.root, "commit", "-m", "deliver")
        self.git(self.root, "push", "origin", f"{branch}:{branch}", f"{branch}:main")
        self.git(self.root, "switch", "main")
        self.git(self.root, "branch", "-D", branch)
        self.git(self.root, "fetch", "origin")

    def test_stale_carrier_of_integrated_ticket_is_named_not_silently_serialized(self):
        self.merged_ticket_behind_primary()
        # Allocation-time copy left in the primary checkout, older than the delivery.
        self.carrier(self.root, 5, ["api/old/**"], "allocation draft")
        report = self.report(paths=["api/new/**"])
        self.assertEqual(report["route"], "RECONCILE")
        self.assertEqual([(b["ticket"], b["reason"]) for b in report["blockers"]],
                         [("ticket-005", "integrated-ticket-carrier")])
        # The conservative status-projection activity is unchanged.
        self.assertEqual(report["activeTicketCount"], 1)

    def test_carrier_with_unintegrated_ticket_branch_still_holds_capacity(self):
        self.merged_ticket_behind_primary()
        self.git(self.root, "branch", "ticket/005-follow-up", "origin/main")
        self.git(self.root, "switch", "ticket/005-follow-up")
        (self.root / "api/old/a.txt").write_text("still in flight\n")
        self.git(self.root, "commit", "-am", "follow-up")
        self.git(self.root, "switch", "main")
        self.carrier(self.root, 5, ["api/old/**"], "allocation draft")
        report = self.report(paths=["api/new/**"])
        self.assertNotIn("integrated-ticket-carrier", [b["reason"] for b in report["blockers"]])
        self.assertEqual(report["activeTicketCount"], 1)

    def test_new_unassigned_carrier_keeps_serialization(self):
        self.remote()
        self.carrier(self.root, 6, ["api/old/**"], "fresh allocation")
        report = self.report(paths=["api/new/**"])
        self.assertEqual(report["route"], "SERIALIZE")
        self.assertEqual(report["blockers"], [])

    def test_selected_checkout_writes_are_visible_and_digest_cas_blocks_change(self):
        peer = self.sibling()
        (peer / "api/a.txt").write_text("uncommitted change by another writer\n")
        report = self.report(ticket="ticket-001")
        selected = next(w for w in report["worktrees"] if w["ticket"] == "ticket-001")
        self.assertEqual(report["route"], "REUSE_EXISTING")
        self.assertIsNotNone(selected["dirtyNewestModifiedAt"])
        self.assertTrue(any(selected["dirtyDigest"] in item for item in report["requiredBeforeWrite"]))
        confirmed = self.report(ticket="ticket-001", expected=selected["dirtyDigest"])
        self.assertEqual(confirmed["route"], "REUSE_EXISTING")
        self.assertEqual(len(confirmed["requiredBeforeWrite"]), 4)
        (peer / "api/a.txt").write_text("changed again since the observation\n")
        changed = self.report(ticket="ticket-001", expected=selected["dirtyDigest"])
        self.assertEqual(changed["route"], "ASSIST_READ_ONLY")
        self.assertEqual([b["reason"] for b in changed["blockers"]], ["selected-checkout-changed"])

    def test_disjoint_selected_checkout_writes_add_no_requirement(self):
        peer = self.sibling()
        (peer / "api/a.txt").write_text("unrelated uncommitted change\n")
        report = self.report(paths=["api/b/**"], ticket="ticket-001")
        self.assertEqual(report["route"], "REUSE_EXISTING")
        self.assertEqual(len(report["requiredBeforeWrite"]), 4)

    def test_expected_digest_requires_ticket_and_digest_shape(self):
        self.sibling()
        self.assertEqual(self.cli("--expect-dirty-digest", "0" * 64).returncode, 2)
        self.assertEqual(self.cli("--ticket", "ticket-001", "--expect-dirty-digest", "not-a-digest").returncode, 2)

    def test_phase_branch_with_dirty_primary_requires_reconciliation(self):
        self.git(self.root, "switch", "-c", "refactor/phase-a")
        peer = self.sibling()
        (self.root / "api/a.txt").write_text("primary staged content\n")
        self.git(self.root, "add", "api/a.txt")
        self.assertEqual(self.report(peer, ticket="ticket-001")["route"], "RECONCILE")

    def test_shared_committed_history_is_not_competing_delta(self):
        self.git(self.root, "switch", "-c", "refactor/phase-a")
        (self.root / "api/a.txt").write_text("shared history\n")
        self.git(self.root, "commit", "-am", "shared")
        peer = self.sibling()
        self.assertEqual(self.report(peer, ticket="ticket-001")["route"], "REUSE_EXISTING")

    def test_unchecked_branch_with_unique_delta_is_not_lost(self):
        self.git(self.root, "switch", "-c", "refactor/unassigned")
        (self.root / "api/a.txt").write_text("unique\n")
        self.git(self.root, "commit", "-am", "unique")
        self.git(self.root, "switch", "main")
        report = self.report()
        self.assertEqual(report["route"], "RECONCILE")
        self.assertEqual(report["blockers"][0]["reason"], "unassigned-branch-delta")

    def test_read_only_and_digest_invalidated_by_dirty_content(self):
        peer = self.sibling()
        before = (self.root / ".git/index").read_bytes()
        refs = self.git(self.root, "show-ref")
        one = self.report()
        two = self.report()
        self.assertEqual(one, two)
        self.assertEqual(before, (self.root / ".git/index").read_bytes())
        self.assertEqual(refs, self.git(self.root, "show-ref"))
        self.assertFalse(list(self.root.rglob("__pycache__")))
        (peer / "api/a.txt").write_text("one\n")
        first = self.report()["observationDigest"]
        (peer / "api/a.txt").write_text("two\n")
        self.assertNotEqual(first, self.report()["observationDigest"])

    def integrated_copy(self):
        self.git(self.root, "switch", "-c", "recovery/old-copy")
        (self.root / "api/a.txt").write_text("delivered content\n")
        self.git(self.root, "commit", "-am", "original identity")
        original = self.git(self.root, "rev-parse", "HEAD")
        self.git(self.root, "switch", "main")
        self.git(self.root, "cherry-pick", "--no-commit", original)
        self.git(self.root, "commit", "-m", "accepted identity")
        accepted = self.git(self.root, "rev-parse", "HEAD")
        self.assertNotEqual(original, accepted)
        self.assertEqual(self.git(self.root, "rev-parse", original + "^{tree}"),
                         self.git(self.root, "rev-parse", accepted + "^{tree}"))
        return original, accepted

    def test_integrated_tree_history_is_not_a_second_writer(self):
        original, _ = self.integrated_copy()
        (self.root / "ui/a.txt").write_text("later accepted work\n")
        self.git(self.root, "commit", "-am", "later target")
        refs = self.git(self.root, "show-ref")
        index = (self.root / ".git/index").read_bytes()
        report = self.report()
        self.assertEqual(report["route"], "NEW_TICKET_CANDIDATE")
        self.assertEqual(report["blockers"], [])
        self.assertIn(original, [b["headSha"] for b in report["uncheckedBranches"]])
        self.assertEqual(refs, self.git(self.root, "show-ref"))
        self.assertEqual(index, (self.root / ".git/index").read_bytes())

    def test_integrated_tree_does_not_hide_new_branch_work(self):
        self.integrated_copy()
        self.git(self.root, "switch", "recovery/old-copy")
        (self.root / "api/a.txt").write_text("still pending\n")
        self.git(self.root, "commit", "-am", "new unmerged work")
        self.git(self.root, "switch", "main")
        self.assertEqual(self.report()["route"], "RECONCILE")

    def test_equal_head_does_not_hide_unmatched_intermediate_commit(self):
        original, _ = self.integrated_copy()
        self.git(self.root, "switch", "recovery/old-copy")
        (self.root / "api/a.txt").write_text("unseen intermediate work\n")
        self.git(self.root, "commit", "-am", "intermediate")
        (self.root / "api/a.txt").write_text("delivered content\n")
        self.git(self.root, "commit", "-am", "back to delivered tree")
        self.assertEqual(self.git(self.root, "rev-parse", "HEAD^{tree}"),
                         self.git(self.root, "rev-parse", original + "^{tree}"))
        self.git(self.root, "switch", "main")
        self.assertEqual(self.report()["route"], "RECONCILE")

    def test_equivalence_uses_observed_target_not_another_local_branch(self):
        self.integrated_copy()
        # The preferred fetched target does not yet contain the local delivery.
        self.git(self.root, "update-ref", "refs/remotes/origin/main", self.base)
        self.assertEqual(self.report()["route"], "RECONCILE")

    def test_path_or_patch_equality_is_not_complete_tree_equality(self):
        original, _ = self.integrated_copy()
        self.git(self.root, "reset", "--hard", self.base)  # isolated fixture only
        (self.root / "ui/a.txt").write_text("different base\n")
        self.git(self.root, "commit", "-am", "unrelated target change")
        self.git(self.root, "cherry-pick", "--no-commit", original)
        self.git(self.root, "commit", "-m", "same api patch, different tree")
        self.assertEqual(self.report()["route"], "RECONCILE")

    def test_tree_equivalence_never_exempts_registered_dirty_worktree(self):
        self.integrated_copy()
        peer = self.root / ".worktrees/recovery-copy"
        self.git(self.root, "worktree", "add", str(peer), "recovery/old-copy")
        (peer / "api/a.txt").write_text("uncommitted work\n")
        self.assertEqual(self.report()["route"], "RECONCILE")

    def detached_staged_delivery(self):
        peer = self.root / ".worktrees/detached-copy"
        self.git(self.root, "worktree", "add", "--detach", str(peer), self.base)
        (self.root / "api/a.txt").write_bytes(b"accepted delivery\n")
        self.git(self.root, "commit", "-am", "accepted delivery")
        (peer / "api/a.txt").write_bytes((self.root / "api/a.txt").read_bytes())
        self.git(peer, "add", "api/a.txt")
        return peer

    def test_detached_staged_target_bytes_preserve_evidence_without_reserving_scope(self):
        peer = self.detached_staged_delivery()
        (peer / "ui/a.txt").write_text("unrelated pending work\n")
        index = Path(self.git(peer, "rev-parse", "--path-format=absolute", "--git-path", "index"))
        before = index.read_bytes(), self.git(self.root, "show-ref"), self.git(peer, "status", "--porcelain")
        report = self.report(paths=["api/a.txt"])
        self.assertEqual(report["route"], "NEW_TICKET_CANDIDATE")
        observed = next(e for e in report["worktrees"] if e["path"] == str(peer))
        self.assertIn("api/a.txt", observed["dirtyPaths"])
        self.assertTrue(observed["pending"])
        self.assertEqual(before, (index.read_bytes(), self.git(self.root, "show-ref"),
                                  self.git(peer, "status", "--porcelain")))
        self.assertEqual(self.report(stream="ui", paths=["ui/a.txt"])["route"], "RECONCILE")

    def test_detached_target_equality_cannot_hide_staged_or_raw_work(self):
        peer = self.detached_staged_delivery()
        (peer / "api/a.txt").write_text("not accepted\n")
        self.assertEqual(self.report()["route"], "RECONCILE")
        self.git(peer, "add", "api/a.txt")
        (peer / "api/a.txt").write_bytes((self.root / "api/a.txt").read_bytes())
        self.assertEqual(self.report()["route"], "RECONCILE")

    def test_detached_hidden_raw_work_is_not_accepted_from_index_equality(self):
        peer = self.detached_staged_delivery()
        self.git(peer, "update-index", "--assume-unchanged", "api/a.txt")
        (peer / "api/a.txt").write_text("hidden pending work\n")
        self.assertEqual(self.report()["route"], "RECONCILE")

    @unittest.skipUnless(os.name == "posix", "POSIX executable mode")
    def test_detached_mode_drift_is_pending_even_when_git_ignores_filemode(self):
        peer = self.detached_staged_delivery()
        self.git(peer, "config", "core.fileMode", "false")
        (peer / "api/a.txt").chmod(0o755)
        self.assertEqual(self.report()["route"], "RECONCILE")

    def test_detached_unique_commit_is_not_exempted_by_matching_staged_bytes(self):
        peer = self.detached_staged_delivery()
        self.git(peer, "commit", "-m", "unique unpublished identity")
        (peer / "api/a.txt").write_text("unique work\n")
        self.git(peer, "commit", "-am", "unique work")
        (peer / "api/a.txt").write_bytes((self.root / "api/a.txt").read_bytes())
        self.git(peer, "add", "api/a.txt")
        self.assertEqual(self.report()["route"], "RECONCILE")

    def test_named_active_ticket_still_reserves_integrated_staged_path(self):
        peer = self.sibling()
        (self.root / "api/a.txt").write_text("accepted delivery\n")
        self.git(self.root, "commit", "-am", "accepted delivery")
        (peer / "api/a.txt").write_bytes((self.root / "api/a.txt").read_bytes())
        self.git(peer, "add", "api/a.txt")
        self.assertEqual(self.report()["route"], "ASSIST_READ_ONLY")

    def test_index_only_change_invalidates_dirty_observation(self):
        peer = self.detached_staged_delivery()
        accepted = (peer / "api/a.txt").read_bytes()
        (peer / "api/a.txt").write_text("first staged content\n")
        self.git(peer, "add", "api/a.txt")
        (peer / "api/a.txt").write_bytes(accepted)
        before = start.dirty_observation(peer)
        status = self.git(peer, "status", "--porcelain")
        (peer / "api/a.txt").write_text("different staged content\n")
        self.git(peer, "add", "api/a.txt")
        (peer / "api/a.txt").write_bytes(accepted)
        changed = start.dirty_observation(peer)
        self.assertEqual(status, self.git(peer, "status", "--porcelain"))
        # Identical status letters and filesystem bytes must not hide index drift.
        self.assertNotEqual(before[1], changed[1])

    def test_target_tree_index_is_read_once_and_not_cached_across_observations(self):
        _, accepted = self.integrated_copy()
        self.git(self.root, "branch", "another-old-copy", "recovery/old-copy")
        with patch.object(start, "git", wraps=start.git) as observed:
            self.assertEqual(self.report()["route"], "NEW_TICKET_CANDIDATE")
        tree_logs = [c for c in observed.call_args_list
                     if c.args[1:3] == ("log", "--format=%T") and c.args[-1] == self.base + ".." + accepted]
        self.assertEqual(len(tree_logs), 1)
        self.git(self.root, "update-ref", "refs/remotes/origin/main", self.base)
        self.assertEqual(self.report()["route"], "RECONCILE")

    def test_unknown_or_empty_tree_history_fails_closed(self):
        self.integrated_copy()
        with patch.object(start, "commit_trees", side_effect=start.ObservationError("unavailable")):
            with self.assertRaises(start.ObservationError):
                self.report()
        for malformed in ("", "not-a-tree\n"):
            with patch.object(start, "git", return_value=malformed):
                with self.assertRaises(start.ObservationError):
                    start.commit_trees(self.root, self.base)

    def test_replace_ref_cannot_forge_integrated_content(self):
        self.git(self.root, "switch", "-c", "unmerged")
        (self.root / "api/a.txt").write_text("unique work\n")
        self.git(self.root, "commit", "-am", "unique")
        unique = self.git(self.root, "rev-parse", "HEAD")
        self.git(self.root, "switch", "main")
        fake = self.git(self.root, "commit-tree", self.base + "^{tree}",
                        "-p", self.base, "-m", "fake equivalent tree")
        self.git(self.root, "replace", unique, fake)
        self.assertEqual(self.report()["route"], "RECONCILE")

    def test_new_rollback_is_not_confused_with_an_old_integrated_tree(self):
        original, _ = self.integrated_copy()
        (self.root / "api/a.txt").write_text("new target behavior\n")
        self.git(self.root, "commit", "-am", "advance target")
        self.git(self.root, "switch", "-c", "intentional-rollback")
        (self.root / "api/a.txt").write_text("delivered content\n")
        self.git(self.root, "commit", "-am", "new intent to restore older behavior")
        self.assertEqual(self.git(self.root, "rev-parse", "HEAD^{tree}"),
                         self.git(self.root, "rev-parse", original + "^{tree}"))
        self.git(self.root, "switch", "main")
        report = self.report()
        self.assertEqual(report["route"], "RECONCILE")
        self.assertIn("refs/heads/intentional-rollback", [b["branch"] for b in report["blockers"]])

    def test_stale_hook_git_environment_does_not_hide_sibling(self):
        peer = self.sibling()
        with patch.dict(os.environ, {"GIT_DIR": str(self.root / ".git"),
                                     "GIT_WORK_TREE": str(self.root),
                                     "GIT_INDEX_FILE": str(self.root / ".git/index")}):
            self.assertEqual(self.report(peer)["route"], "ASSIST_READ_ONLY")

    def test_missing_target_fails_closed(self):
        self.git(self.root, "branch", "-m", "unrecognized")
        result = self.cli()
        self.assertEqual(result.returncode, 3)
        report = json.loads(result.stdout)
        jsonschema.validate(report, json.loads((ROOT / "governance/work-start-report.schema.json").read_text()))
        self.assertEqual(report["diagnostic"], start.CODE)

    def test_invalid_intent_fails_closed_without_content_disclosure(self):
        peer = self.sibling()
        (peer / "project/ticket-001/intent.json").write_text("PRIVATE-FIXTURE-MARKER")
        log_path = self.root / ".subactor/receipts/work-start/observation-failures.log"
        self.assertFalse(log_path.exists())
        result = self.cli()
        self.assertEqual(result.returncode, 3)
        self.assertNotIn("PRIVATE-FIXTURE-MARKER", result.stdout + result.stderr)
        # The real cause must still be discoverable locally — swallowing it
        # entirely is what turns a one-line bug into a full investigation.
        self.assertIn("read it before opening a new ticket", result.stdout)
        self.assertTrue(log_path.exists())
        log_text = log_path.read_text(encoding="utf-8")
        self.assertIn("ObservationError", log_text)
        self.assertIn("Missing or invalid governance input", log_text)
        # The log is a local debugging aid, not a disclosure channel for the
        # file's own content — the JSON parser error doesn't quote the
        # rejected text, only that it was invalid.
        self.assertNotIn("PRIVATE-FIXTURE-MARKER", log_text)
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")
        self.assertEqual(log_path.stat().st_mode & 0o777, 0o600)
        self.assertFalse((self.root / ".governance/.observation-failures.log").exists())

    def test_diagnostic_absent_without_git_ignore(self):
        (self.root / ".gitignore").write_text("/.worktrees/\n/.subactor/leases/\n")
        self.git(self.root, "add", ".gitignore")
        self.git(self.root, "commit", "-m", "fixture: receipt not ignored")
        peer = self.sibling()
        (peer / "project/ticket-001/intent.json").write_text("PRIVATE-FIXTURE-MARKER")
        result = self.cli()
        self.assertEqual(result.returncode, 3)
        self.assertIn("Local diagnostic was not written", result.stdout)
        self.assertNotIn("PRIVATE-FIXTURE-MARKER", result.stdout + result.stderr)
        self.assertFalse((self.root / start._OBSERVATION_LOG).exists())
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")

    def test_unknown_workstream_diagnostic_keeps_git_clean(self):
        result = self.cli("--workstream", "unknown-fixture")
        self.assertEqual(result.returncode, 3)
        report = json.loads(result.stdout)
        self.assertEqual(report["route"], "RECONCILE")
        jsonschema.validate(report, json.loads((ROOT / "governance/work-start-report.schema.json").read_text()))
        # The caller learns which workstreams exist instead of being told to reconcile local work.
        self.assertIn("GOV-WORKSTREAM-001", report["reason"])
        self.assertNotIn("preserve work and reconcile", report["reason"])
        for name in self.manifest["coordination"]["workstreams"]:
            self.assertIn(name, report["reason"])
        self.assertNotIn("unknown-fixture", report["reason"])
        self.assertNotIn("Traceback", result.stdout + result.stderr)
        self.assertFalse((self.root / start._OBSERVATION_LOG).exists())
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")

    def _diagnostic_log(self):
        log = self.root / start._OBSERVATION_LOG
        log.parent.mkdir(parents=True, mode=0o700)
        return log

    def test_diagnostic_rejects_symlinked_directory(self):
        outside = Path(self.temp.name) / "preserved"
        outside.mkdir()
        (self.root / ".subactor").symlink_to(outside, target_is_directory=True)
        self.assertFalse(start._record_observation_failure(self.root, ValueError("private")))
        self.assertEqual(list(outside.iterdir()), [])

    def test_diagnostic_rejects_symlinked_log(self):
        log = self._diagnostic_log()
        outside = Path(self.temp.name) / "preserved"
        outside.write_text("UNCHANGED")
        log.symlink_to(outside)
        self.assertFalse(start._record_observation_failure(self.root, ValueError("private")))
        self.assertEqual(outside.read_text(), "UNCHANGED")

    def test_diagnostic_rejects_hardlinked_log(self):
        log = self._diagnostic_log()
        outside = Path(self.temp.name) / "preserved"
        outside.write_text("UNCHANGED")
        outside.chmod(0o600)
        os.link(outside, log)
        self.assertFalse(start._record_observation_failure(self.root, ValueError("private")))
        self.assertEqual(outside.read_text(), "UNCHANGED")

    def test_diagnostic_preserves_nonprivate_log(self):
        log = self._diagnostic_log()
        log.write_text("UNCHANGED")
        log.chmod(0o644)
        self.assertFalse(start._record_observation_failure(self.root, ValueError("private")))
        self.assertEqual(log.read_text(), "UNCHANGED")

    def test_diagnostic_append_is_bounded(self):
        log = self._diagnostic_log()
        log.write_text("old line\n" * 1999)
        log.chmod(0o600)
        self.assertTrue(start._record_observation_failure(self.root, ValueError("new line")))
        self.assertLessEqual(len(log.read_text().splitlines()), 2000)
        self.assertLessEqual(log.stat().st_size, start._OBSERVATION_LOG_MAX_BYTES)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO host fixture")
    def test_diagnostic_fifo_keeps_cli_bounded_and_git_clean(self):
        log = self._diagnostic_log()
        os.mkfifo(log, 0o600)
        before = log.stat()
        (self.sibling() / "project/ticket-001/intent.json").write_text("not json")
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/work_start_check.py"),
             "--root", str(self.root), "--workstream", "api"],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 3)
        report = json.loads(result.stdout)
        self.assertEqual(report["route"], "RECONCILE")
        self.assertFalse(report["grantsAuthority"])
        self.assertIn("Local diagnostic was not written", report["reason"])
        self.assertEqual(log.stat().st_ino, before.st_ino)
        self.assertEqual(log.stat().st_mode, before.st_mode)
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")

    def test_unsupported_directory_api_preserves_structured_diagnostic(self):
        import io
        from contextlib import redirect_stdout
        original_open = os.open

        def unsupported_directory_open(path, flags, *args, **kwargs):
            if "dir_fd" in kwargs:
                raise NotImplementedError("directory-relative open unsupported")
            return original_open(path, flags, *args, **kwargs)

        with patch.object(start.os, "open", unsupported_directory_open):
            self.assertFalse(start._record_observation_failure(self.root, ValueError("fixture")))
            output = io.StringIO()
            with patch.object(start, "inspect", side_effect=start.ObservationError("fixture")), redirect_stdout(output):
                code = start.main(["--root", str(self.root), "--workstream", "application"])
        self.assertEqual(code, 3)
        report = json.loads(output.getvalue())
        self.assertEqual(report["route"], "RECONCILE")
        self.assertFalse(report["grantsAuthority"])
        self.assertIn("Local diagnostic was not written", report["reason"])
        self.assertFalse((self.root / start._OBSERVATION_LOG).exists())
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")

    def test_unknown_worktree_cannot_disappear_from_inventory(self):
        peer = self.sibling()
        peer.rename(peer.with_name("preserved-unregistered"))
        self.assertEqual(self.cli().returncode, 3)

    def test_allocator_force_new_cannot_bypass_or_reserve_number(self):
        self.sibling()
        before = self.git(self.root, "worktree", "list", "--porcelain")
        result = subprocess.run(["bash", "project/new-ticket.sh", "--workstream", "api", "--force-new"],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn(start.CODE, result.stderr)
        self.assertFalse((self.root / ".git/new-project-ticket-high-water").exists())
        self.assertFalse((self.root / ".git/new-project-ticket-allocation.lock").exists())
        self.assertFalse((self.root / "project/ticket-001").exists())
        self.assertEqual(before, self.git(self.root, "worktree", "list", "--porcelain"))

    def test_allocator_clean_clone_allocates_once(self):
        result = subprocess.run(["bash", "project/new-ticket.sh", "--workstream", "api"],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.root / ".worktrees/ticket-001--new-task-ticket/project/ticket-001/intent.json").exists())
        self.assertFalse((self.root / "project/ticket-001").exists())
        repeat = subprocess.run(["bash", "project/new-ticket.sh", "--workstream", "api"],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(repeat.returncode, 3)
        self.assertFalse((self.root / ".worktrees/ticket-002--new-task-ticket").exists())

    def test_closed_report_schema_and_package_binding(self):
        report = self.report()
        report["allowWrite"] = True
        with self.assertRaises(jsonschema.ValidationError):
            REPORT_VALIDATOR.validate(report)
        package = json.loads((ROOT / "governance/package-manifest.json").read_text())
        mapping = {entry["source"]: entry for entry in package["files"]}
        self.assertEqual(mapping["scripts/work_start_check.py"]["target"], ".governance/work_start_check.py")
        self.assertIn("governance/work-start-report.schema.json", mapping)
        self.assertIn("error/GOV-WORK-START.md", mapping)

    def test_sqlite_pending_ticket_without_files_is_not_ignored(self):
        import ticket_input
        self.git(self.root, "config", "new-project.ticketStorage", "sqlite")
        exclude = self.root / ".git/info/exclude"
        exclude.write_text(exclude.read_text() + "\n/project.sqlite*\n")
        database = self.root / "project.sqlite"
        database.touch(mode=0o600)
        intent = {"schema": "new-project.intent/v3", "ticket": "ticket-001",
                  "workstream": "api", "allowedPaths": ["api/**"]}
        files = {"README.md": b"- **Status**: IN_PROGRESS\n", "intent.json": json.dumps(intent).encode()}
        document = json.dumps({"schema": "registry.ticket-content/v1", "ticket": "ticket-001",
                               "execution_authorized": False, "merge_authorized": False,
                               "files": {name: {"encoding": "base64", "mode": "100644",
                                                "sha256": hashlib.sha256(raw).hexdigest(),
                                                "content": base64.b64encode(raw).decode()}
                                         for name, raw in files.items()}})
        with sqlite3.connect(database) as connection:
            connection.executescript(f"PRAGMA application_id={ticket_input.APPLICATION_ID}; PRAGMA user_version=1; CREATE TABLE ticket_versions(ticket TEXT,revision INTEGER,document_sha256 TEXT,document_json TEXT);")
            connection.execute("INSERT INTO ticket_versions VALUES(?,?,?,?)",
                               ("ticket-001", 1, hashlib.sha256(document.encode()).hexdigest(), document))
        before = database.read_bytes()
        report = self.report()
        self.assertEqual(report["route"], "RECONCILE")
        self.assertEqual(report["blockers"][0]["ticket"], "ticket-001")
        self.assertEqual(before, database.read_bytes())
        self.assertFalse((self.root / "project/ticket-001").exists())

    def test_state_change_during_observation_requires_retry(self):
        original = start.dirty_observation
        counter = 0
        def observe(path):
            nonlocal counter
            counter += 1
            if counter == 2:
                (self.root / "api/a.txt").write_text("concurrent change\n")
            return original(path)
        with patch.object(start, "dirty_observation", side_effect=observe):
            with self.assertRaises(start.ObservationError):
                self.report()

    def _released_lease_doc(self, ticket="ticket-001", worktree_id="ticket-001--fixture",
                            branch="refs/heads/ticket/001-fixture", head_sha=None,
                            phase="released", target_branch="main", stream="api",
                            repo_ref=None, expires_at="2026-12-20T22:58:41Z"):
        return {
            "schema": "wellmanifest.change-lease/v1",
            "leaseId": f"allocation-{worktree_id}",
            "repositoryRef": repo_ref or ("local/" + hashlib.sha256(str(self.root.resolve()).encode()).hexdigest()),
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
            "expiresAt": expires_at,
            "headSha": head_sha or self.base,
            "pullRequest": None,
            "validatorRunId": None,
            "publicationFrozen": phase in {"publication_frozen", "dispatching", "approved"},
            "planHash": "b" * 64,
            "previousReceiptRef": "receipt://change-lease/fixture/release",
            "eventSequence": 3,
        }

    def _write_lease(self, doc, filename="ticket-001--fixture.json"):
        leases = self.root / ".subactor/leases"
        leases.mkdir(parents=True, exist_ok=True)
        path = leases / filename
        path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
        return path

    def _squash_merged_released_peer(self, status="IN_PROGRESS", files=None, paths=None):
        import ticket_activity
        peer = self.sibling(status=status, paths=paths or ["api/**"])
        for rel, content in (files or {"api/a.txt": "delivered via squash\n"}).items():
            target = peer / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        self.git(peer, "add", ".")
        self.git(peer, "commit", "-m", "ticket-001 implementation")
        branch_head = self.git(peer, "rev-parse", "HEAD")
        self.git(self.root, "merge", "--squash", "ticket/001-fixture")
        self.git(self.root, "commit", "-m", "ticket-001: squashed delivery (#203)")
        terminal_sha = self.git(self.root, "rev-parse", "HEAD")
        self.assertNotEqual(branch_head, terminal_sha)
        receipt = {
            "receiptRef": "receipt:test/merged-001",
            "ticket": "ticket-001",
            "outcome": "merged",
            "headSha": branch_head,
            "terminalSha": terminal_sha,
            "targetBranch": "main",
            "occurredAt": "2026-12-20T21:00:00Z",
        }
        reg_path = ticket_activity.record(self.root, receipt)
        lease_path = self._write_lease(self._released_lease_doc(head_sha=branch_head))
        return peer, branch_head, terminal_sha, lease_path, reg_path

    def test_verified_terminal_receipt_and_released_lease_clears_covered_pending_path(self):
        for status in ("IN_PROGRESS", "DONE"):
            with self.subTest(status=status):
                self.setUp()
                peer, branch_head, _, lease_path, reg_path = self._squash_merged_released_peer(status=status)
                (self.root / "ui/a.txt").write_text("later unrelated main commit\n")
                self.git(self.root, "commit", "-am", "unrelated ui change on main")
                refs_before = self.git(self.root, "show-ref")
                peer_head_before = self.git(peer, "rev-parse", "HEAD")
                lease_bytes_before = lease_path.read_bytes()
                reg_bytes_before = reg_path.read_bytes()

                report = self.report(paths=["api/a.txt"])
                self.assertEqual(report["route"], "NEW_TICKET_CANDIDATE")
                self.assertEqual(report["blockers"], [])
                self.assertEqual(report["activeTicketCount"], 0)

                entry = next(item for item in report["worktrees"] if item["ticket"] == "ticket-001")
                self.assertTrue(entry["pending"])
                self.assertFalse(entry["active"])
                self.assertTrue(peer.exists())
                self.assertEqual(self.git(self.root, "show-ref"), refs_before)
                self.assertEqual(self.git(peer, "rev-parse", "HEAD"), peer_head_before)
                self.assertEqual(self.git(peer, "status", "--porcelain"), "")
                self.assertEqual(lease_path.read_bytes(), lease_bytes_before)
                self.assertEqual(reg_path.read_bytes(), reg_bytes_before)
                self.assertEqual(peer_head_before, branch_head)

                allocated = self.allocate("--path", "api/a.txt")
                self.assertEqual(allocated.returncode, 0, allocated.stdout + allocated.stderr)
                self.assertTrue(peer.exists())
                self.assertEqual(self.git(peer, "rev-parse", "HEAD"), branch_head)

    def test_verified_terminal_receipt_clears_only_covered_pending_paths(self):
        peer, _, _, _, _ = self._squash_merged_released_peer(
            status="IN_PROGRESS",
            paths=["api/**"],
            files={
                "api/a.txt": "covered change\n",
                "api/b.txt": "initial b\n",
                "ui/a.txt": "out of intent scope\n",
            },
        )
        (self.root / "api/b.txt").write_text("later target edit to b\n")
        self.git(self.root, "commit", "-am", "main advances b")

        clear_a = self.report(paths=["api/a.txt"])
        self.assertEqual(clear_a["route"], "NEW_TICKET_CANDIDATE")
        self.assertEqual(clear_a["blockers"], [])

        blocked_b = self.report(paths=["api/b.txt"])
        self.assertEqual(blocked_b["route"], "HANDOFF_REQUIRED")
        self.assertEqual([b["reason"] for b in blocked_b["blockers"]], ["pending-delta"])

        blocked_both = self.report(paths=["api/a.txt", "api/b.txt"])
        self.assertEqual(blocked_both["route"], "HANDOFF_REQUIRED")
        self.assertEqual([b["reason"] for b in blocked_both["blockers"]], ["pending-delta"])

        blocked_outside = self.report(stream="ui", paths=["ui/a.txt"])
        self.assertEqual(blocked_outside["route"], "HANDOFF_REQUIRED")
        self.assertEqual([b["reason"] for b in blocked_outside["blockers"]], ["pending-delta"])
        self.assertTrue(peer.exists())

    def test_terminal_receipt_exemption_rejects_new_dirty_and_committed_bytes(self):
        peer, branch_head, _, _, _ = self._squash_merged_released_peer(status="IN_PROGRESS")

        # 1. Unstaged dirty change in peer.
        (peer / "api/a.txt").write_text("new unstaged work\n")
        report = self.report(paths=["api/a.txt"])
        self.assertEqual(report["route"], "HANDOFF_REQUIRED")
        self.assertEqual([b["reason"] for b in report["blockers"]], ["pending-delta"])

        # 2. Staged edit still leaves index dirty -> rejected; restore clean index+working tree.
        (peer / "api/a.txt").write_text("extra\n")
        self.git(peer, "add", "api/a.txt")
        self.assertEqual(self.report(paths=["api/a.txt"])["route"], "HANDOFF_REQUIRED")
        self.git(peer, "checkout", "HEAD", "--", "api/a.txt")

        # 3. Untracked file in peer.
        (peer / "api/untracked.txt").write_text("untracked\n")
        self.assertEqual(self.report(paths=["api/a.txt"])["route"], "HANDOFF_REQUIRED")
        (peer / "api/untracked.txt").unlink()

        # 4. assume-unchanged hidden edit in peer.
        self.git(peer, "update-index", "--assume-unchanged", "api/a.txt")
        (peer / "api/a.txt").write_text("hidden raw modification\n")
        self.assertEqual(self.report(paths=["api/a.txt"])["route"], "HANDOFF_REQUIRED")
        self.git(peer, "update-index", "--no-assume-unchanged", "api/a.txt")
        self.git(peer, "checkout", "HEAD", "--", "api/a.txt")
        self.assertEqual(self.report(paths=["api/a.txt"])["route"], "NEW_TICKET_CANDIDATE")

        # 5. New commit advancing peer branch past receipt headSha (IN_PROGRESS -> re-activates).
        (peer / "api/a.txt").write_text("follow-up commit\n")
        self.git(peer, "commit", "-am", "follow-up work")
        re_active = self.report(paths=["api/a.txt"])
        self.assertEqual(re_active["route"], "ASSIST_READ_ONLY")
        self.assertEqual([b["reason"] for b in re_active["blockers"]], ["scope-reservation"])

        # 6. Even with DONE README and reverted content in a newer commit, headSha != receipt headSha -> blocked.
        (peer / "project/ticket-001/README.md").write_text("- **Status**: DONE\n")
        (peer / "api/a.txt").write_text("delivered via squash\n")
        self.git(peer, "commit", "-am", "new commit with same content")
        self.assertNotEqual(self.git(peer, "rev-parse", "HEAD"), branch_head)
        blocked_done = self.report(paths=["api/a.txt"])
        self.assertEqual(blocked_done["route"], "HANDOFF_REQUIRED")
        self.assertEqual([b["reason"] for b in blocked_done["blockers"]], ["pending-delta"])

    def _settled_branch_without_worktree(self):
        """Two commits, one squash merge, worktree removed, branch kept."""
        import ticket_activity
        peer = self.sibling(paths=["api/**"])
        for content in ("first try\n", "delivered via squash\n"):
            (peer / "api/a.txt").write_text(content)
            self.git(peer, "add", ".")
            self.git(peer, "commit", "-m", "ticket-001 step")
        head = self.git(peer, "rev-parse", "HEAD")
        self.git(self.root, "merge", "--squash", "ticket/001-fixture")
        self.git(self.root, "commit", "-m", "ticket-001: squashed delivery (#203)")
        terminal = self.git(self.root, "rev-parse", "HEAD")
        lease_path = self._write_lease(self._released_lease_doc(head_sha=head))
        self.git(self.root, "worktree", "remove", str(peer))
        receipt = {"receiptRef": "receipt:test/merged-001", "ticket": "ticket-001", "outcome": "merged",
                   "headSha": head, "terminalSha": terminal, "targetBranch": "main",
                   "occurredAt": "2026-12-31T20:45:10Z"}
        return lease_path, lambda: ticket_activity.record(self.root, receipt)

    def test_settled_squash_merge_without_worktree_does_not_block(self):
        lease_path, record = self._settled_branch_without_worktree()
        released = lease_path.read_text()
        blocked = self.report(paths=["api/a.txt"])
        self.assertEqual([b["reason"] for b in blocked["blockers"]], ["unassigned-branch-delta"])

        record()
        self.assertEqual(self.report(paths=["api/a.txt"])["route"], "NEW_TICKET_CANDIDATE")
        # Later work on the same file does not bring the merged branch back.
        (self.root / "api/a.txt").write_text("next delivery\n")
        self.git(self.root, "commit", "-am", "next delivery")
        refs = self.git(self.root, "show-ref")
        self.assertEqual(self.report(paths=["api/a.txt"])["blockers"], [])
        self.assertEqual(self.git(self.root, "show-ref"), refs)

        for content in (released.replace('"released"', '"claimed"'), "not json"):
            with self.subTest(lease=content[:8]):
                lease_path.write_text(content)
                self.assertEqual(self.report(paths=["api/a.txt"])["route"], "RECONCILE")

    def test_commit_after_the_settled_head_still_blocks(self):
        _, record = self._settled_branch_without_worktree()
        record()
        self.git(self.root, "switch", "ticket/001-fixture")
        (self.root / "api/a.txt").write_text("not merged\n")
        self.git(self.root, "commit", "-am", "ticket-001 later work")
        self.git(self.root, "switch", "main")
        self.assertEqual(self.report(paths=["api/a.txt"])["route"], "RECONCILE")

    def test_terminal_receipt_exemption_rejects_unreleased_or_mismatched_lease(self):
        _, branch_head, _, lease_path, _ = self._squash_merged_released_peer(status="IN_PROGRESS")
        valid_lease = json.loads(lease_path.read_text())

        for phase in ("claimed", "editing", "merged", "closed", "expired"):
            with self.subTest(phase=phase):
                bad = dict(valid_lease, phase=phase, publicationFrozen=False, expiresAt="2020-01-01T00:00:00Z")
                lease_path.write_text(json.dumps(bad))
                report = self.report(paths=["api/a.txt"])
                self.assertEqual(report["route"], "HANDOFF_REQUIRED")
                self.assertEqual([b["reason"] for b in report["blockers"]], ["pending-delta"])

        mismatches = [
            {"ticketId": "ticket-999"},
            {"branchRef": "refs/heads/ticket/001-other"},
            {"worktreeId": "ticket-001--other"},
            {"targetBranch": "release"},
            {"repositoryRef": "example/wrong"},
            {"workstream": "ui"},
            {"headSha": "0" * 40},
        ]
        for patch_fields in mismatches:
            with self.subTest(mismatch=patch_fields):
                lease_path.write_text(json.dumps({**valid_lease, **patch_fields}))
                report = self.report(paths=["api/a.txt"])
                self.assertEqual(report["route"], "HANDOFF_REQUIRED")
                self.assertEqual([b["reason"] for b in report["blockers"]], ["pending-delta"])

        # Duplicate non-released lease file for the same ticket rejects cleanly.
        lease_path.write_text(json.dumps(valid_lease))
        dup_path = self._write_lease(
            self._released_lease_doc(head_sha=branch_head, phase="claimed"),
            filename="ticket-001--duplicate.json",
        )
        self.assertEqual(self.report(paths=["api/a.txt"])["route"], "HANDOFF_REQUIRED")
        dup_path.unlink()

        # Missing lease file rejects cleanly.
        lease_path.unlink()
        report = self.report(paths=["api/a.txt"])
        self.assertEqual(report["route"], "HANDOFF_REQUIRED")
        self.assertEqual([b["reason"] for b in report["blockers"]], ["pending-delta"])

    def test_terminal_receipt_exemption_rejects_mismatched_or_cancelled_receipt(self):
        _, branch_head, terminal_sha, lease_path, reg_path = self._squash_merged_released_peer(status="DONE")

        # 1. Receipt naming a terminalSha not on the observed target fails closed.
        reg_doc = json.loads(reg_path.read_text())
        off_target = dict(reg_doc)
        off_target["receipts"] = [dict(reg_doc["receipts"][0], terminalSha=branch_head)]
        reg_path.write_text(json.dumps(off_target))
        report = self.report(paths=["api/a.txt"])
        self.assertEqual(report["route"], "HANDOFF_REQUIRED")
        self.assertEqual([b["reason"] for b in report["blockers"]], ["pending-delta"])

        # 2. Receipt naming the wrong headSha fails closed.
        wrong_head = dict(reg_doc)
        wrong_head["receipts"] = [dict(reg_doc["receipts"][0], headSha=self.base)]
        reg_path.write_text(json.dumps(wrong_head))
        report = self.report(paths=["api/a.txt"])
        self.assertEqual(report["route"], "HANDOFF_REQUIRED")
        self.assertEqual([b["reason"] for b in report["blockers"]], ["pending-delta"])

        # 3. Cancelled owner-decision receipt never clears pending-delta.
        cancelled = {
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
        }
        reg_path.write_text(json.dumps(cancelled))
        report = self.report(paths=["api/a.txt"])
        self.assertEqual(report["route"], "HANDOFF_REQUIRED")
        self.assertEqual([b["reason"] for b in report["blockers"]], ["pending-delta"])

        # 4. Mismatched repositoryRef in registry fails closed (restore valid receipt afterwards to isolate lease symlink).
        reg_path.write_text(json.dumps({
            "schema": "new-project.terminal-receipt-registry/v1",
            "repositoryRef": "foreign/repo",
            "receipts": reg_doc["receipts"],
        }))
        self.assertEqual(self.report(paths=["api/a.txt"])["route"], "HANDOFF_REQUIRED")

        # 5. Symlinked lease file rejects on POSIX even with a valid receipt.
        reg_path.write_text(json.dumps(reg_doc))
        if sys.platform != "win32":
            target = Path(self.temp.name) / "symlinked-lease.json"
            target.write_bytes(lease_path.read_bytes())
            lease_path.unlink()
            lease_path.symlink_to(target)
            self.assertEqual(self.report(paths=["api/a.txt"])["route"], "HANDOFF_REQUIRED")


# The existing protected work-admission job also owns the first-adoption
# end-to-end regression; no parallel check with weaker coverage is introduced.
bootstrap_spec = importlib.util.spec_from_file_location(
    "scaffold_bootstrap_regression", ROOT / "tests/scaffold_bootstrap_test.py")
bootstrap_module = importlib.util.module_from_spec(bootstrap_spec)
bootstrap_spec.loader.exec_module(bootstrap_module)
BootstrapAdoptionTest = bootstrap_module.BootstrapTest


if __name__ == "__main__":
    unittest.main()
