#!/usr/bin/env python3
"""A late CI job must validate the landed PR without reopening its ticket."""
from dataclasses import replace
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch


SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE / "scripts"))
import governance_check as governance
import ticket_activity

spec = importlib.util.spec_from_file_location("ticket_fixture", SOURCE / "tests/ticket-input.test.py")
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class LatePrCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.TicketInputTests.setUpClass.__func__(cls)
        cls.addClassCleanup(cls.seed_temp.cleanup)
        (cls.seed / "governance/ticket-activity.override.json").write_text(json.dumps({
            "$schema": "./ticket-activity-override.schema.json",
            "schema": "new-project.ticket-activity-override/v1",
            "missingPolicy": "git-ancestry",
        }))

    git = fixture.TicketInputTests.git
    connection = fixture.TicketInputTests.connection
    save = fixture.TicketInputTests.save

    def commit_tree(self, tree, *parents, message):
        args = [arg for oid in parents for arg in ("-p", oid)]
        return self.git("commit-tree", tree, *args, "-m", message).strip()

    def setUp(self):
        fixture.TicketInputTests.setUp(self)
        self.git("remote", "add", "origin", "https://github.com/wellmanifest/new-project.git")
        self.ticket = self.root / "project/ticket-001"
        self.ticket.mkdir()
        for filename, data in self.files.items():
            (self.ticket / filename).write_bytes(data)
        self.git("add", "project/ticket-001")
        self.tree = self.git("write-tree").strip()
        self.head = self.commit_tree(self.tree, self.base, message="Deliver ticket-001")
        self.branch = "ticket/001-database"
        self.git("update-ref", "refs/heads/" + self.branch, self.head)
        self.synthetic = self.commit_tree(self.tree, self.base, self.head, message="Test merge")
        self.published = self.commit_tree(self.tree, self.base, self.head, message="Publish ticket-001")
        self.git("checkout", "-q", "--detach", self.synthetic)
        self.remote = "refs/remotes/origin/main"
        self.git("update-ref", self.remote, self.published)
        self.repository = "wellmanifest/new-project"
        self.event_file = self.root.parent / "event.json"
        repo = {"full_name": self.repository}
        self.event = {"number": 7, "repository": repo, "action": "synchronize", "pull_request": {
            "number": 7, "state": "open", "merge_commit_sha": self.synthetic,
            "base": {"sha": self.base, "ref": "main", "repo": repo},
            "head": {"sha": self.head, "ref": self.branch, "repo": repo},
        }}
        self.event_file.write_text(json.dumps(self.event))
        self.env = dict(CI="true", GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="pull_request",
                        GITHUB_EVENT_PATH=str(self.event_file), GITHUB_SHA=self.synthetic,
                        GITHUB_REF="refs/pull/7/merge", GITHUB_REPOSITORY=self.repository,
                        GITHUB_BASE_REF="main", GITHUB_HEAD_REF=self.branch, GIT_ALLOW_PROTOCOL="file")
        self.registry = ticket_activity.registry_path(self.root)
        self.assertFalse(self.registry.exists())
        self.assertEqual("", self.git("status", "--porcelain", "--untracked-files=all"))

    def activity(self):
        return ticket_activity.resolve(self.root, self.ticket, {"IN_PROGRESS"})

    def gate(self, *args):
        env = {k: v for k, v in os.environ.items()
               if k in {"HOME", "PATH", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "LANG", "USERPROFILE"}}
        result = subprocess.run([
            sys.executable, "-B", str(SOURCE / "scripts/governance_check.py"), "--root", str(self.root),
            "--manifest", "governance/manifest.hub.json", "--stack-profiles", "governance/stack-profiles.json",
            "--work-classification", "governance/work-classification.dsl.json",
            "--base", self.base, "--format", "json", *args,
        ], cwd=self.root, env={**env, **self.env}, text=True, capture_output=True)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return [r["code"] for r in json.loads(result.stdout)["findings"] if r["severity"] == "error"]

    def test_exact_published_synthetic_checkout_validates_without_restoring_ownership(self):
        self.git("update-ref", self.remote, self.base)
        self.assertTrue(self.activity().active)
        self.assertEqual([], self.gate())
        self.git("update-ref", self.remote, self.published)
        before = self.activity()
        self.assertEqual((False, "git-ancestry", "delivery-on-target"),
                         (before.active, before.authority, before.reason))
        self.assertEqual([], self.gate())
        self.assertEqual(before, self.activity())
        self.assertFalse(self.registry.exists())


    def evidence(self, *args, changed=None, records=None):
        config = json.loads((self.root / "governance/manifest.hub.json").read_bytes())["ticket"]
        parsed = governance.parse_args(["--base", self.base, *args])
        if records is None:
            records = governance.load_ticket_records([self.ticket], config)
        if changed is None:
            changed = governance.changed_paths(self.root, self.base, "HEAD", [])
        with patch.dict(os.environ, self.env):
            return governance.published_pr_check(parsed, self.root, config, records, changed, self.base)

    def test_require_the_original_subject_and_all_paths(self):
        self.assertEqual(self.published, self.evidence().published)
        changed = governance.changed_paths(self.root, self.base, "HEAD", [])
        explicit = [arg for path in changed for arg in ("--changed-file", path)]
        self.assertEqual([], self.gate(*explicit))
        self.assertEqual([], self.gate("--actor", "ci"))
        self.assertIsNone(self.evidence(changed=changed[:-1]))
        self.assertIsNone(self.evidence(changed=changed + ["project/ticket-002/README.md"]))
        for key, value in (
            ("GITHUB_SHA", self.published), ("GITHUB_REF", "refs/pull/42/merge"),
            ("GITHUB_BASE_REF", "release"), ("GITHUB_HEAD_REF", "ticket/002-other"),
            ("GITHUB_REPOSITORY", "other/repo"), ("GITHUB_EVENT_NAME", "pull_request_target"),
            ("GITHUB_EVENT_PATH", ""), ("GITHUB_ACTIONS", "false"), ("CI", "false"),
        ):
            with self.subTest(key=key), patch.dict(self.env, {key: value}):
                self.assertIsNone(self.evidence())
        for data in ("{}", "[]", "invalid", '{"number":7,"number":7}',
                     json.dumps(self.event).replace(self.head, self.base),
                     json.dumps(self.event).replace(self.base, self.head),
                     json.dumps(self.event).replace(self.synthetic, self.published)):
            with self.subTest(event=data[:20]):
                self.event_file.write_text(data)
                self.assertIsNone(self.evidence())
        self.event_file.write_text(json.dumps(self.event))
        self.git("config", "--add", "remote.origin.url", "https://github.com/other/repo")
        self.assertIsNone(self.evidence())

    def test_history_is_not_an_authority_or_receipt(self):
        output = self.root.parent / "subject"
        self.assertIn("GOV-TICKET-001", self.gate("--resolved-ticket-output", str(output)))
        self.assertFalse(output.exists())
        self.assertIn("GOV-TICKET-001", self.gate("--enforce-approval"))
        for args in (("--approved-ticket", "ticket-001"), ("--actor", "human"),
                     ("--head", self.head), ("--expected-head", self.head), ("--trusted-human-change",)):
            with self.subTest(args=args):
                self.assertIsNone(self.evidence(*args))
        self.registry.parent.mkdir(parents=True, exist_ok=True)
        self.registry.write_text(json.dumps({
            "schema": "new-project.terminal-receipt-registry/v1",
            "repositoryRef": ticket_activity.repository_ref(self.root), "receipts": [],
        }))
        before = self.registry.read_bytes()
        self.assertIsNone(self.evidence())
        self.assertEqual(before, self.registry.read_bytes())

    def test_changed_tree_parents_or_checkout_fail_closed(self):
        base_tree = self.git("rev-parse", self.base + "^{tree}").strip()
        other = self.commit_tree(self.tree, self.base, message="Unrelated")
        for tree, parents in (
            (base_tree, [self.base, self.head]), (self.tree, [other, self.head]),
            (self.tree, [self.base, other]), (self.tree, [self.head, self.base]),
            (self.tree, [self.base]), (self.tree, [self.base, self.head, other]),
        ):
            with self.subTest(tree=tree, parents=parents):
                target = self.commit_tree(tree, *parents, message="Changed target")
                self.git("update-ref", self.remote, target)
                self.assertIsNone(self.evidence())
        self.git("update-ref", "-d", self.remote)
        self.assertIsNone(self.evidence())
        self.git("update-ref", self.remote, self.published)
        self.git("config", "status.showUntrackedFiles", "no")
        extra = self.root / "extra"
        extra.write_text("pending")
        self.assertIsNone(self.evidence())
        extra.unlink()
        self.assertIsNotNone(self.evidence())
        self.git("checkout", "-qb", "attached")
        self.assertIsNone(self.evidence())
        self.git("checkout", "-q", "--detach", self.synthetic)
        (self.root / "src/feature.txt").write_text("dirty")
        self.assertIsNone(self.evidence())
        self.git("add", "src/feature.txt")
        self.assertIsNone(self.evidence())

    def run_checks(self, **overrides):
        args = governance.parse_args(["--root", str(self.root), "--base", self.base,
                                      "--manifest", "governance/manifest.hub.json",
                                      "--stack-profiles", "governance/stack-profiles.json",
                                      "--work-classification", "governance/work-classification.dsl.json"])
        report = governance.Report(self.root)
        manifest = governance.load_manifest(self.root, args.manifest, report)
        with patch.dict(os.environ, self.env), patch.multiple(governance, **overrides):
            selected = governance.run_governance_checks(args, self.root, manifest, report)
        return selected, report

    def test_competing_reservation_prevents_historical_selection(self):
        def competing(root, config, records, report):
            original = next(item for item in records if item.directory == self.ticket)
            return [replace(original, directory=root / "project/ticket-002",
                            intent={**original.intent, "ticket": "ticket-002"})]

        _, report = self.run_checks(active_ticket_records=competing)
        self.assertIn("GOV-TICKET-005", [item.code for item in report.findings])
        self.assertIsNone(report.published_pr)
        self.assertFalse(self.activity().active)
        self.assertFalse(self.registry.exists())

    def test_ambiguous_or_incomplete_carriers_cannot_supply_history(self):
        config = json.loads((self.root / "governance/manifest.hub.json").read_bytes())["ticket"]
        record, = governance.load_ticket_records([self.ticket], config)
        self.assertIsNone(self.evidence(records=[]))
        self.assertIsNone(self.evidence(records=[record, record]))
        for changes in (dict(status="DONE"), dict(external=True), dict(files={}),
                        dict(intent_error="incomplete"), dict(intent=None),
                        dict(intent={**record.intent, "delivery": {}}),
                        dict(intent={**record.intent, "summary": "other"})):
            with self.subTest(keys=changes.keys()):
                self.assertIsNone(self.evidence(records=[replace(record, **changes)]))
        self.intent.pop("allowedPaths")
        self.commit_intent()
        self.assertIsNone(self.evidence())
        self.assertIn("GOV-TICKET-001", self.gate())

    def test_checkout_tree_must_match_head_even_with_both_expected_parents(self):
        wrong = self.commit_tree(self.git("rev-parse", self.base + "^{tree}").strip(),
                                 self.base, self.head, message="Changed test tree")
        self.git("checkout", "-q", "--detach", wrong)
        self.event["pull_request"]["merge_commit_sha"] = wrong
        self.event_file.write_text(json.dumps(self.event))
        self.env["GITHUB_SHA"] = wrong
        self.assertIsNone(self.evidence())

    def test_adjacent_activity_helper_when_loaded_outside_script_path(self):
        path = SOURCE / "scripts/governance_check.py"
        isolated = importlib.util.spec_from_file_location("isolated_governance", path)
        module = importlib.util.module_from_spec(isolated)
        with patch.dict(sys.modules, {"ticket_activity": None, isolated.name: module}):
            isolated.loader.exec_module(module)
            self.assertEqual(self.registry, module.activity_registry_path(self.root))
            self.assertEqual(ticket_activity.__file__, sys.modules["ticket_activity"].__file__)

    def test_a_ticket_already_present_in_the_base_is_not_a_new_reservation(self):
        self.git("rm", "-q", "src/feature.txt")
        prior_tree = self.git("write-tree").strip()
        self.base = self.commit_tree(prior_tree, self.base, message="Prior ticket")
        self.git("restore", "--source=HEAD", "--staged", "--worktree", "src/feature.txt")
        self.intent["delivery"]["acceptedBaseSha"] = self.base
        self.event["pull_request"]["base"]["sha"] = self.base
        self.commit_intent()
        self.assertIsNone(self.evidence())

    def test_changed_carrier_or_distinct_identical_checkout_invalidates_event(self):
        readme = self.ticket / "README.md"
        original = readme.read_bytes()
        readme.write_bytes(original + b"\nChanged after publication.\n")
        self.assertIsNone(self.evidence())
        readme.write_bytes(original)
        self.assertIsNotNone(self.evidence())
        self.git("checkout", "-q", "--detach", self.published)
        self.assertIsNone(self.evidence())

    def test_moving_target_during_the_gate_discards_the_proof(self):
        later = self.commit_tree(self.tree, self.base, self.head, message="Another target")
        check = governance.check_change_gate

        def change(*args):
            name = check(*args)
            self.assertEqual("ticket-001", name)
            self.git("update-ref", self.remote, later)
            return name

        selected, report = self.run_checks(check_change_gate=change)
        self.assertIsNone(selected)
        self.assertIn("GOV-TICKET-005", [item.code for item in report.findings])

    def commit_intent(self):
        (self.ticket / "intent.json").write_text(json.dumps(self.intent))
        self.git("add", "project/ticket-001/intent.json")
        self.tree = self.git("write-tree").strip()
        self.head = self.commit_tree(self.tree, self.base, message="Change ticket-001")
        self.git("update-ref", "refs/heads/" + self.branch, self.head)
        self.synthetic = self.commit_tree(self.tree, self.base, self.head, message="Test merge")
        self.published = self.commit_tree(self.tree, self.base, self.head, message="Land ticket-001")
        self.git("checkout", "-q", "--detach", self.synthetic)
        self.git("update-ref", self.remote, self.published)
        self.event["pull_request"]["head"]["sha"] = self.head
        self.event["pull_request"]["merge_commit_sha"] = self.synthetic
        self.event_file.write_text(json.dumps(self.event))
        self.env["GITHUB_SHA"] = self.synthetic

    def test_landed_intent_still_enforces_scope_and_delivery(self):
        self.intent["allowedPaths"] = ["src/other.txt"]
        self.intent["delivery"]["targetBranch"] = "main"
        self.intent["delivery"]["architecture"]["components"][0]["paths"] = ["src/other.txt"]
        self.commit_intent()
        self.assertIsNotNone(self.evidence())
        self.assertIn("GOV-SCOPE-001", self.gate())
        (self.ticket / "intent.json").write_text("{}")
        self.assertIsNone(self.evidence())


if __name__ == "__main__":
    unittest.main()
