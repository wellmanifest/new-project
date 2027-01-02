#!/usr/bin/env python3
"""Exercise published delivery bases and stale proposals using real Git history."""

from dataclasses import replace
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE / "scripts"))
import governance_check as governance
import ticket_activity

spec = importlib.util.spec_from_file_location("ticket_fixture", SOURCE / "tests/ticket-input.test.py")
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class PublishedDeliveryBaseTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="delivery-base-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Delivery test")
        self.git("config", "user.email", "delivery@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.accepted = self.commit("src/base.py", "base\n")
        self.git("update-ref", "refs/remotes/origin/main", self.accepted)

    def git(self, *arguments):
        return subprocess.check_output(
            ["git", "-C", str(self.root), *arguments], stderr=subprocess.PIPE,
        ).decode().strip()

    def commit(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        self.git("add", name)
        self.git("commit", "-qm", name)
        return self.git("rev-parse", "HEAD")

    def publish(self):
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def findings(self, base):
        report = governance.Report(self.root)
        governance.check_delivery_base(
            self.root, {"targetBranches": ["main"]},
            {"targetBranch": "main", "acceptedBaseSha": self.accepted,
             "architecture": {"components": [{"paths": ["src/**"]}]}},
            SimpleNamespace(directory=Path("project/ticket-001")),
            "project/ticket-001/intent.json", base, report,
        )
        return report.findings

    def assert_overlap(self, base):
        self.assertIn("GOV-BASE-002", [finding.code for finding in self.findings(base)])

    def publish_then_detach(self, base):
        self.git("checkout", "-qb", "ticket-001", base)
        head = self.commit("src/feature.py", "feature\n")
        self.git("checkout", "-q", "main")
        self.git("merge", "--no-ff", "-qm", "Integrate ticket", head)
        self.publish()
        self.git("checkout", "-q", "--detach", head)
        return head

    def test_detached_pr_before_and_after_the_exact_merge(self):
        head = self.publish_then_detach(self.accepted)
        merge = self.git("rev-parse", "origin/main")
        self.git("update-ref", "refs/remotes/origin/main", self.accepted)
        self.assertEqual([], self.findings(self.accepted))
        self.git("update-ref", "refs/remotes/origin/main", merge)
        self.assertEqual([], self.findings(self.accepted))
        self.assertEqual(head, self.git("rev-parse", "HEAD"))
        self.git("checkout", "-q", "--detach", merge)
        self.assertEqual([], self.findings(self.accepted))

    def test_detached_pr_keeps_the_accepted_to_event_base_comparison(self):
        event_base = self.commit("src/target.py", "other delivery\n")
        self.publish_then_detach(event_base)
        findings = self.findings(event_base)
        self.assertEqual(["GOV-BASE-002"], [finding.code for finding in findings])
        self.assertEqual("suppliedBase", findings[0].evidence["source"])
        self.assertEqual(["src/target.py"], findings[0].evidence["overlappingPaths"])
        self.assert_overlap(self.accepted)
        self.assertIn("GOV-BASE-001", [item.code for item in self.findings("missing-base")])

    def test_detached_pr_requires_a_clean_checkout_and_remote_evidence(self):
        head = self.publish_then_detach(self.accepted)
        self.git("config", "status.showUntrackedFiles", "no")
        extra = self.root / "untracked"
        extra.write_text("pending\n")
        self.assert_overlap(self.accepted)
        extra.unlink()
        (self.root / "src/feature.py").write_text("dirty\n")
        self.assert_overlap(self.accepted)
        self.git("add", "src/feature.py")
        self.assert_overlap(self.accepted)
        self.git("restore", "--source=HEAD", "--staged", "--worktree", "src/feature.py")
        self.git("checkout", "-q", "ticket-001")
        self.assert_overlap(self.accepted)
        self.git("checkout", "-q", "--detach", head)
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        self.assert_overlap(self.accepted)

    def test_detached_pr_rejects_another_tree(self):
        before = self.merge_feature("docs/other.md")
        self.git("checkout", "-q", "--detach", "ticket-001")
        self.assert_overlap(before)

    def test_detached_pr_requires_the_merge_to_remain_the_target_tip(self):
        head = self.publish_then_detach(self.accepted)
        merge = self.git("rev-parse", "origin/main")
        later = self.git("commit-tree", "HEAD^{tree}", "-p", merge, "-m", "Later delivery")
        original = governance.git_output

        def advance_during_inspection(root, arguments):
            result = original(root, arguments)
            if arguments[0] == "status":
                self.git("update-ref", "refs/remotes/origin/main", later, merge)
            return result

        with patch.object(governance, "git_output", side_effect=advance_during_inspection):
            self.assert_overlap(self.accepted)
        self.assertEqual(later, self.git("rev-parse", "origin/main"))
        self.assertEqual(head, self.git("rev-parse", "HEAD"))
        self.assert_overlap(self.accepted)

    def test_detached_pr_requires_readable_git_evidence(self):
        self.publish_then_detach(self.accepted)
        original = governance.git_output

        def observe(root, arguments):
            if arguments[0] == command:
                raise subprocess.CalledProcessError(128, ["git", *arguments])
            return original(root, arguments)

        for command in ("branch", "rev-list", "status"):
            with self.subTest(command=command), patch.object(governance, "git_output", side_effect=observe):
                self.assert_overlap(self.accepted)

    def test_detached_pr_rejects_ambiguous_or_unrelated_parents(self):
        head = self.publish_then_detach(self.accepted)
        tree = self.git("rev-parse", "HEAD^{tree}")
        other = self.git("commit-tree", tree, "-m", "Unrelated")
        for parents in (
            (head, self.accepted), (self.accepted, head, other),
            (self.accepted, other), (self.accepted,),
        ):
            with self.subTest(parents=parents):
                args = [arg for parent in parents for arg in ("-p", parent)]
                target = self.git("commit-tree", tree, *args, "-m", "Different integration")
                self.git("update-ref", "refs/remotes/origin/main", target)
                self.assert_overlap(self.accepted)
        self.git("checkout", "-q", "--detach", other)
        target = self.git("commit-tree", tree, "-p", self.accepted, "-p", other, "-m", "Unrelated head")
        self.git("update-ref", "refs/remotes/origin/main", target)
        self.assert_overlap(self.accepted)

    def test_clean_published_single_commit_uses_its_preceding_base(self):
        self.commit("src/feature.py", "feature\n")
        self.publish()
        self.assertEqual([], self.findings(self.accepted))

    def merge_feature(self, target_path):
        self.git("checkout", "-qb", "ticket-001")
        self.commit("src/feature.py", "feature\n")
        self.git("checkout", "-q", "main")
        before = self.commit(target_path, "target advance\n")
        self.git("merge", "--no-ff", "-qm", "integrate feature", "ticket-001")
        self.publish()
        return before

    def test_clean_published_merge_preserves_unrelated_target_advance(self):
        before = self.merge_feature("docs/target.md")
        self.assertEqual([], self.findings(before))

    def test_published_merge_still_rejects_intervening_target_overlap(self):
        before = self.merge_feature("src/target.py")
        findings = self.findings(before)
        self.assertEqual(["GOV-BASE-002"], [finding.code for finding in findings])
        self.assertEqual(["src/target.py"], findings[0].evidence["overlappingPaths"])

    def test_unpublished_feature_against_accepted_target_passes(self):
        self.git("checkout", "-qb", "ticket-001")
        self.commit("src/feature.py", "feature\n")
        self.assertEqual([], self.findings(self.accepted))

    def test_unpublished_feature_cannot_hide_target_drift_with_old_supplied_base(self):
        target = self.commit("src/target.py", "target advance\n")
        self.git("update-ref", "refs/remotes/origin/main", target)
        self.git("checkout", "-qb", "ticket-001", self.accepted)
        self.commit("src/feature.py", "feature\n")
        self.assert_overlap(self.accepted)

    def test_dirty_published_tree_stays_conservative(self):
        self.commit("src/feature.py", "feature\n")
        self.publish()
        (self.root / "src/feature.py").write_text("unpublished edits\n")
        self.assert_overlap(self.accepted)

    def test_untracked_source_stays_conservative(self):
        self.commit("src/feature.py", "feature\n")
        self.publish()
        (self.root / "src/untracked.py").write_text("unpublished source\n")
        self.assert_overlap(self.accepted)

    def test_missing_or_self_base_stays_conservative(self):
        self.commit("src/feature.py", "feature\n")
        self.publish()
        for base in (None, "HEAD"):
            with self.subTest(base=base):
                self.assert_overlap(base)

    def test_older_supplied_base_cannot_hide_a_first_parent_advance(self):
        self.commit("src/target.py", "target advance\n")
        self.commit("src/feature.py", "feature\n")
        self.publish()
        self.assert_overlap(self.accepted)

    def test_unreadable_worktree_observation_stays_conservative(self):
        self.commit("src/feature.py", "feature\n")
        self.publish()
        original = governance.git_output

        def observe(root, arguments):
            if arguments[0] == "status":
                raise subprocess.CalledProcessError(128, ["git", *arguments])
            return original(root, arguments)

        with patch.object(governance, "git_output", side_effect=observe):
            self.assert_overlap(self.accepted)

    def implicit_base(self, supplied=None, count=1, head="HEAD", targets=None):
        records = [SimpleNamespace(intent={"delivery": {
            "acceptedBaseSha": self.accepted, "targetBranch": target,
            "standardAdoption": {},
        }}) for target in (targets if targets is not None else ["main"] * count)]
        with patch.object(governance, "active_ticket_records", return_value=records):
            return governance.resolve_validation_base(supplied, self.root, [], {}, head)

    def publish_after_historical_adoption(self):
        preceding = self.commit("src/intervening.py", "already delivered\n")
        self.commit("src/latest.py", "latest delivery\n")
        self.publish()
        return preceding

    def test_implicit_base_limits_clean_published_scope_to_latest_delivery(self):
        preceding = self.publish_after_historical_adoption()
        self.assertEqual(preceding, self.implicit_base())
        self.assertEqual(["src/latest.py"], governance.changed_paths(
            self.root, self.implicit_base(), "HEAD", [],
        ))

    def test_implicit_base_on_detached_published_checkout(self):
        preceding = self.publish_after_historical_adoption()
        self.git("checkout", "--detach", "-q", "HEAD")
        self.assertEqual(preceding, self.implicit_base())

    def test_implicit_base_of_published_merge_is_first_parent(self):
        preceding = self.merge_feature("docs/target.md")
        self.assertEqual(preceding, self.implicit_base())

    def test_explicit_base_is_never_replaced(self):
        self.publish_after_historical_adoption()
        self.assertEqual(self.accepted, self.implicit_base(self.accepted))
        self.assertEqual("missing-explicit-base", self.implicit_base("missing-explicit-base"))

    def test_implicit_base_does_not_narrow_a_different_or_unreadable_head(self):
        preceding = self.publish_after_historical_adoption()
        for head in (preceding, "missing-head"):
            with self.subTest(head=head):
                self.assertEqual(self.accepted, self.implicit_base(head=head))

    def test_implicit_base_retains_dirty_and_staged_adoption_scope(self):
        self.publish_after_historical_adoption()
        (self.root / "src/latest.py").write_text("pending\n")
        self.assertEqual(self.accepted, self.implicit_base())
        self.git("add", "src/latest.py")
        self.assertEqual(self.accepted, self.implicit_base())

    def test_implicit_base_retains_untracked_adoption_scope(self):
        self.publish_after_historical_adoption()
        (self.root / "src/untracked.py").write_text("pending\n")
        self.assertEqual(self.accepted, self.implicit_base())

    def test_implicit_base_retains_unpublished_adoption_scope(self):
        self.publish_after_historical_adoption()
        self.git("checkout", "-qb", "ticket-002")
        self.commit("src/pending.py", "pending\n")
        self.assertEqual(self.accepted, self.implicit_base())

    def test_implicit_base_requires_remote_target_not_local_branch(self):
        self.publish_after_historical_adoption()
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        self.assertEqual(self.accepted, self.implicit_base())

    def test_implicit_base_does_not_select_absent_adoptions(self):
        self.publish_after_historical_adoption()
        self.assertIsNone(self.implicit_base(count=0))

    def test_repeated_published_adoptions_select_the_latest_integration(self):
        preceding = self.publish_after_historical_adoption()
        for count in (2, 3, 20):
            with self.subTest(count=count):
                self.assertEqual(preceding, self.implicit_base(count=count))
                self.assertEqual(["src/latest.py"], governance.changed_paths(
                    self.root, self.implicit_base(count=count), "HEAD", [],
                ))

    def test_repeated_published_adoptions_on_detached_head(self):
        preceding = self.publish_after_historical_adoption()
        self.git("checkout", "--detach", "-q", "HEAD")
        self.assertEqual(preceding, self.implicit_base(count=3))

    def test_repeated_adoptions_preserve_explicit_base(self):
        self.publish_after_historical_adoption()
        self.assertEqual(self.accepted, self.implicit_base(self.accepted, count=3))

    def test_repeated_adoptions_cannot_hide_dirty_or_untracked_work(self):
        self.publish_after_historical_adoption()
        (self.root / "src/latest.py").write_text("pending\n")
        self.assertIsNone(self.implicit_base(count=3))
        self.git("add", "src/latest.py")
        self.assertIsNone(self.implicit_base(count=3))
        self.git("commit", "-qm", "pending")
        self.publish()
        (self.root / "src/untracked.py").write_text("pending\n")
        self.assertIsNone(self.implicit_base(count=3))

    def test_repeated_adoptions_require_the_exact_published_head(self):
        self.publish_after_historical_adoption()
        self.assertIsNone(self.implicit_base(count=3, head=self.accepted))
        self.git("checkout", "-qb", "ticket-002")
        self.commit("src/pending.py", "pending\n")
        self.assertIsNone(self.implicit_base(count=3))

    def test_repeated_adoptions_require_an_unambiguous_target(self):
        self.publish_after_historical_adoption()
        self.git("update-ref", "refs/remotes/origin/release", "HEAD")
        self.assertIsNone(self.implicit_base(targets=["main", "release"]))

    def test_repeated_adoptions_require_remote_and_readable_observations(self):
        self.publish_after_historical_adoption()
        original = governance.git_output

        def observe(root, arguments):
            if arguments[0] == "status":
                raise subprocess.CalledProcessError(128, ["git", *arguments])
            return original(root, arguments)

        with patch.object(governance, "git_output", side_effect=observe):
            self.assertIsNone(self.implicit_base(count=3))
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        self.assertIsNone(self.implicit_base(count=3))

    def test_implicit_base_requires_readable_first_parent(self):
        self.assertEqual(self.accepted, self.implicit_base())

    def test_implicit_base_requires_readable_clean_status(self):
        self.publish_after_historical_adoption()
        original = governance.git_output

        def observe(root, arguments):
            if arguments[0] == "status":
                raise subprocess.CalledProcessError(128, ["git", *arguments])
            return original(root, arguments)

        with patch.object(governance, "git_output", side_effect=observe):
            self.assertEqual(self.accepted, self.implicit_base())

    def test_implicit_base_ignores_adoption_if_delivery_already_landed(self):
        ticket_dir = self.root / "project" / "ticket-001"
        ticket_dir.mkdir(parents=True, exist_ok=True)
        (ticket_dir / "README.md").write_text("Status: IN_PROGRESS\n", encoding="utf-8")
        adoption_lock = self.root / ".governance" / "manifest.lock.json"
        adoption_lock.parent.mkdir(parents=True, exist_ok=True)
        adoption_lock.write_text("{}\n", encoding="utf-8")
        self.git("add", "project/ticket-001/README.md", ".governance/manifest.lock.json")
        self.git("commit", "-qm", "landed adoption commit")
        self.publish()
        record = SimpleNamespace(
            directory=ticket_dir,
            intent={
                "delivery": {
                    "acceptedBaseSha": self.accepted,
                    "targetBranch": "main",
                    "standardAdoption": {},
                }
            },
        )
        with patch.object(governance, "active_ticket_records", return_value=[record]):
            self.assertIsNone(governance.resolve_validation_base(None, self.root, [], {}, "HEAD"))

    def _commit_landed_adoption(self, ticket_name="ticket-001", from_rev="a" * 40, to_rev="b" * 40):
        ticket_dir = self.root / "project" / ticket_name
        ticket_dir.mkdir(parents=True, exist_ok=True)
        (ticket_dir / "README.md").write_text("Status: IN_PROGRESS\n", encoding="utf-8")
        adoption_lock = self.root / ".governance" / "manifest.lock.json"
        adoption_lock.parent.mkdir(parents=True, exist_ok=True)
        adoption_lock.write_text(f'{{"rev": "{to_rev}"}}\n', encoding="utf-8")
        self.git("add", f"project/{ticket_name}/README.md", ".governance/manifest.lock.json")
        self.git("commit", "-qm", f"{ticket_name}: landed standard adoption")
        self.publish()
        return SimpleNamespace(
            directory=ticket_dir,
            intent={
                "delivery": {
                    "acceptedBaseSha": self.accepted,
                    "targetBranch": "main",
                    "standardAdoption": {
                        "sourceRepository": "wellmanifest/new-project",
                        "fromRevision": from_rev,
                        "toRevision": to_rev,
                    },
                }
            },
        )

    def test_atomic_adoption_gate_ignores_single_and_multiple_landed_adoptions_on_clean_head(self):
        first = self._commit_landed_adoption("ticket-001", "1" * 40, "2" * 40)
        second = self._commit_landed_adoption("ticket-002", "2" * 40, "3" * 40)
        for active in ([first], [first, second]):
            with self.subTest(count=len(active)):
                report = governance.Report(self.root)
                exempt = governance.atomic_standard_adoption_paths(
                    self.root, None, [], active, report,
                )
                self.assertEqual(set(), exempt)
                self.assertEqual([], [finding.code for finding in report.findings])

    def test_atomic_adoption_gate_still_rejects_unlanded_adoption_on_clean_head(self):
        self.git("checkout", "-qb", "ticket/003-pending-adoption")
        ticket_dir = self.root / "project" / "ticket-003"
        ticket_dir.mkdir(parents=True, exist_ok=True)
        (ticket_dir / "README.md").write_text("Status: IN_PROGRESS\n", encoding="utf-8")
        adoption_lock = self.root / ".governance" / "manifest.lock.json"
        adoption_lock.parent.mkdir(parents=True, exist_ok=True)
        adoption_lock.write_text('{"rev": "pending"}\n', encoding="utf-8")
        self.git("add", "project/ticket-003/README.md", ".governance/manifest.lock.json")
        self.git("commit", "-qm", "ticket-003: unlanded adoption")
        unlanded = SimpleNamespace(
            directory=ticket_dir,
            intent={
                "delivery": {
                    "acceptedBaseSha": self.accepted,
                    "targetBranch": "main",
                    "standardAdoption": {
                        "sourceRepository": "wellmanifest/new-project",
                        "fromRevision": "1" * 40,
                        "toRevision": "2" * 40,
                    },
                }
            },
        )
        report = governance.Report(self.root)
        exempt = governance.atomic_standard_adoption_paths(
            self.root, None, [], [unlanded], report,
        )
        self.assertEqual(set(), exempt)
        self.assertEqual(["GOV-SYNC-001"], [finding.code for finding in report.findings])

    def test_atomic_adoption_gate_still_enforces_landed_adoption_when_its_carriers_are_in_changed(self):
        landed = self._commit_landed_adoption("ticket-001", "1" * 40, "2" * 40)
        report = governance.Report(self.root)
        exempt = governance.atomic_standard_adoption_paths(
            self.root, self.accepted, ["project/ticket-001/README.md"], [landed], report,
        )
        self.assertEqual(set(), exempt)
        self.assertEqual(["GOV-SYNC-001"], [finding.code for finding in report.findings])

    def test_atomic_adoption_gate_rejects_missing_base_on_detached_pr_head_ahead_of_origin_main(self):
        landed = self._commit_landed_adoption("ticket-001", "1" * 40, "2" * 40)
        self.git("checkout", "-qb", "ticket/002-product")
        pr_head = self.commit("src/product.py", "product\n")
        self.git("checkout", "--detach", "-q", pr_head)
        report = governance.Report(self.root)
        exempt = governance.atomic_standard_adoption_paths(
            self.root, None, [], [landed], report,
        )
        self.assertEqual(set(), exempt)
        self.assertEqual(["GOV-SYNC-001"], [finding.code for finding in report.findings])

    def _commit_landed_ticket_delivery(self, ticket_name="ticket-001", delivery_path="src/feature.py"):
        ticket_dir = self.root / "project" / ticket_name
        ticket_dir.mkdir(parents=True, exist_ok=True)
        (ticket_dir / "README.md").write_text("Status: IN_PROGRESS\n", encoding="utf-8")
        (ticket_dir / "intent.json").write_text('{"ticket": "' + ticket_name + '"}\n', encoding="utf-8")
        delivery = self.root / delivery_path
        delivery.parent.mkdir(parents=True, exist_ok=True)
        delivery.write_text("feature\n", encoding="utf-8")
        self.git("add", f"project/{ticket_name}/README.md", f"project/{ticket_name}/intent.json", delivery_path)
        self.git("commit", "-qm", f"{ticket_name}: deliver feature")
        self.publish()
        return ticket_dir

    def test_scheduled_clean_target_skips_gov_base_002_for_landed_delivery(self):
        ticket_dir = self._commit_landed_ticket_delivery()
        self.commit("src/other.py", "unrelated target advance\n")
        self.publish()
        report = governance.Report(self.root)
        governance.check_delivery_base(
            self.root,
            {"targetBranches": ["main"]},
            {"targetBranch": "main", "acceptedBaseSha": self.accepted,
             "architecture": {"components": [{"paths": ["src/**"]}]}},
            SimpleNamespace(directory=ticket_dir),
            "project/ticket-001/intent.json",
            None,
            report,
        )
        self.assertEqual([], report.findings)

    def test_scheduled_target_retains_gov_base_002_when_unmerged_ticket_branch_exists(self):
        ticket_dir = self._commit_landed_ticket_delivery()
        self.commit("src/other.py", "target advance\n")
        self.publish()
        self.git("checkout", "-qb", "ticket/001-follow-up")
        self.commit("src/follow_up.py", "pending follow-up\n")
        self.git("checkout", "-q", "main")
        report = governance.Report(self.root)
        governance.check_delivery_base(
            self.root,
            {"targetBranches": ["main"]},
            {"targetBranch": "main", "acceptedBaseSha": self.accepted,
             "architecture": {"components": [{"paths": ["src/**"]}]}},
            SimpleNamespace(directory=ticket_dir),
            "project/ticket-001/intent.json",
            None,
            report,
        )
        self.assertEqual(["GOV-BASE-002"], [finding.code for finding in report.findings])
        self.assertIn(".governance/ticket-activity.override.json", report.findings[0].remediation)
        self.assertIn("git-ancestry", report.findings[0].remediation)

    def test_scheduled_dirty_tree_retains_gov_base_002_for_landed_delivery(self):
        ticket_dir = self._commit_landed_ticket_delivery()
        self.commit("src/other.py", "target advance\n")
        self.publish()
        (self.root / "src/untracked.py").write_text("dirty\n", encoding="utf-8")
        report = governance.Report(self.root)
        governance.check_delivery_base(
            self.root,
            {"targetBranches": ["main"]},
            {"targetBranch": "main", "acceptedBaseSha": self.accepted,
             "architecture": {"components": [{"paths": ["src/**"]}]}},
            SimpleNamespace(directory=ticket_dir),
            "project/ticket-001/intent.json",
            None,
            report,
        )
        self.assertEqual(["GOV-BASE-002"], [finding.code for finding in report.findings])

    def test_explicit_base_retains_gov_base_002_for_landed_delivery(self):
        ticket_dir = self._commit_landed_ticket_delivery()
        self.commit("src/other.py", "target advance\n")
        self.publish()
        report = governance.Report(self.root)
        governance.check_delivery_base(
            self.root,
            {"targetBranches": ["main"]},
            {"targetBranch": "main", "acceptedBaseSha": self.accepted,
             "architecture": {"components": [{"paths": ["src/**"]}]}},
            SimpleNamespace(directory=ticket_dir),
            "project/ticket-001/intent.json",
            self.accepted,
            report,
        )
        self.assertEqual(["GOV-BASE-002"], [finding.code for finding in report.findings])

    def test_gov_material_001_remediation_mentions_ticket_activity_override(self):
        report = governance.Report(self.root)
        governance.check_change_gate(
            self.root,
            {"governancePaths": ["project/ticket-*/**"], "ticket": {"root": "project"}},
            [],
            ["project/ticket-001/README.md"],
            self.accepted,
            "HEAD",
            None,
            None,
            None,
            None,
            None,
            None,
            False,
            None,
            set(),
            report,
            active_records=[],
        )
        self.assertEqual(["GOV-MATERIAL-001"], [finding.code for finding in report.findings])
        self.assertIn(".governance/ticket-activity.override.json", report.findings[0].remediation)
        self.assertIn("git-ancestry", report.findings[0].remediation)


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

    def gate_report(self, *args):
        env = {k: v for k, v in os.environ.items()
               if k in {"HOME", "PATH", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "LANG", "USERPROFILE"}}
        result = subprocess.run([
            sys.executable, "-B", str(SOURCE / "scripts/governance_check.py"), "--root", str(self.root),
            "--manifest", "governance/manifest.hub.json", "--stack-profiles", "governance/stack-profiles.json",
            "--work-classification", "governance/work-classification.dsl.json",
            "--base", self.base, "--format", "json", *args,
        ], cwd=self.root, env={**env, **self.env}, text=True, capture_output=True)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return json.loads(result.stdout)

    def gate(self, *args):
        return [r["code"] for r in self.gate_report(*args)["findings"] if r["severity"] == "error"]

    def direct_squash(self, *, delivery=False):
        """Use an explicit detached head, a real disjoint parent and a single-parent squash."""
        if not delivery:
            del self.intent["delivery"]
            (self.ticket / "intent.json").write_text(json.dumps(self.intent))
            self.git("add", "project/ticket-001/intent.json")
        self.tree = self.git("write-tree").strip()
        self.head = self.commit_tree(self.tree, self.base, message="Direct feature ticket-001")
        self.synthetic = self.commit_tree(self.tree, self.base, self.head, message="Event only")
        self.git("checkout", "-q", "--detach", self.head)
        self.git("update-ref", "-d", "refs/heads/" + self.branch)
        blob = self.git("rev-parse", self.head + ":src/feature.txt").strip()

        def plus_other(tree):
            self.git("read-tree", tree)
            self.git("update-index", "--add", "--cacheinfo", "100644", blob, "parallel.txt")
            return self.git("write-tree").strip()

        self.prior = self.commit_tree(plus_other(self.base), self.base, message="Separate change")
        self.landed_tree = plus_other(self.head)
        self.published = self.commit_tree(self.landed_tree, self.prior, message="Squash ticket-001")
        self.git("read-tree", self.head)
        self.git("update-ref", self.remote, self.published)
        self.event["pull_request"]["head"]["sha"] = self.head
        self.event["pull_request"]["merge_commit_sha"] = self.env["GITHUB_SHA"] = self.synthetic
        self.event_file.write_text(json.dumps(self.event))
        self.assertEqual("", self.git("status", "--porcelain", "--untracked-files=all"))

    def direct_failure(self, *args):
        data = self.gate_report("--actor", "ci", "--head", self.head, *args)
        self.assertEqual("failed", data["status"])
        self.assertFalse(data["grants_execution_authority"])
        finding, = [f for f in data["findings"] if f["code"] == "GOV-TICKET-001"]
        self.assertEqual("error", finding["severity"])
        self.assertEqual(["src/feature.txt"], finding["paths"])
        return finding

    def test_direct_late_squash_explains_inactivity_without_changing_the_gate(self):
        self.direct_squash()
        for tip in (self.base, self.prior):
            self.git("update-ref", self.remote, tip)
            self.assertTrue(self.activity().active)
            self.assertNotIn("GOV-TICKET-001", self.gate("--actor", "ci", "--head", self.head))
        self.git("update-ref", self.remote, self.published)
        self.assertEqual("delivery-on-target", self.activity().reason)
        finding = self.direct_failure()
        self.assertEqual({
            "reason": "direct-head-squash-on-target", "ticket": "ticket-001",
            "baseSha": self.base, "headSha": self.head, "targetParentSha": self.prior,
            "targetSha": self.published, "grantsAuthority": False,
        }, finding["evidence"])
        self.assertNotIn("Create the next", finding["remediation"])
        self.assertIn("independent", finding["remediation"])
        self.assertFalse(self.activity().active)
        self.assertFalse(self.registry.exists())
        self.assertEqual("", self.git("status", "--porcelain", "--untracked-files=all"))

    def test_direct_head_with_delivery_cannot_become_historical_selection(self):
        self.direct_squash(delivery=True)
        self.assertFalse(self.activity().active)
        self.assertEqual("direct-head-squash-on-target", self.direct_failure()["evidence"].get("reason"))
        self.assertIsNone(self.evidence("--actor", "ci", "--head", self.head))
        output = self.root.parent / "subject"
        self.assertFalse(self.direct_failure("--resolved-ticket-output", str(output))["evidence"])
        self.assertFalse(output.exists())

    def test_ordinary_missing_ticket_still_requires_a_new_ticket(self):
        self.direct_squash()
        self.git("read-tree", self.head)
        self.git("rm", "-rq", "--cached", "project/ticket-001")
        no_ticket = self.commit_tree(self.git("write-tree").strip(), self.base, message="No carrier")
        self.git("read-tree", self.head)
        self.git("checkout", "-q", "--detach", no_ticket)
        self.head = self.event["pull_request"]["head"]["sha"] = no_ticket
        self.event_file.write_text(json.dumps(self.event))
        finding = self.direct_failure()
        self.assertFalse(finding["evidence"])
        self.assertIn("Create the next", finding["remediation"])

    def direct_diagnosis(self, *extra, changed=None, records=None):
        config = json.loads((self.root / "governance/manifest.hub.json").read_bytes())["ticket"]
        args = governance.parse_args(["--base", self.base, "--head", self.head, "--actor", "ci", *extra])
        if records is None:
            records = governance.load_ticket_records([self.ticket], config)
        if changed is None:
            changed = governance.changed_paths(self.root, self.base, self.head, [])
        finding = governance.Finding("GOV-TICKET-001", "error", "unchanged", "original", ["src/feature.txt"])
        with patch.dict(os.environ, self.env):
            governance.explain_direct_squash(args, self.root, config, records, changed, self.base, finding)
        self.assertEqual(("GOV-TICKET-001", "error", "unchanged", ["src/feature.txt"]),
                         (finding.code, finding.severity, finding.message, finding.paths))
        if not finding.evidence:
            self.assertEqual("original", finding.remediation)
        return finding.evidence

    def test_direct_diagnosis_requires_exact_input_event_and_carrier(self):
        self.direct_squash()
        self.assertTrue(self.direct_diagnosis())
        for args in (("--actor", "agent"), ("--actor", "human"), ("--enforce-approval",),
                     ("--approved-ticket", "ticket-001"), ("--expected-head", self.head),
                     ("--changed-file", "src/feature.txt"), ("--infer-ticket-base",),
                     ("--head", "HEAD"), ("--head", self.synthetic), ("--base", self.prior)):
            with self.subTest(args=args):
                self.assertFalse(self.direct_diagnosis(*args))
        for key, value in (("GITHUB_REF", "refs/pull/42/merge"), ("GITHUB_SHA", self.prior),
                           ("GITHUB_REPOSITORY", "other/repo"), ("GITHUB_HEAD_REF", "ticket/002-other"),
                           ("GITHUB_EVENT_NAME", "pull_request_target"), ("GITHUB_ACTIONS", "false")):
            with self.subTest(key=key), patch.dict(self.env, {key: value}):
                self.assertFalse(self.direct_diagnosis())
        event = json.dumps(self.event)
        for data in ("{}", event.replace(self.base, self.prior), event.replace(self.head, self.prior),
                     event.replace('"' + self.synthetic + '"', "null"), '{"number":42,' + event[1:]):
            with self.subTest(data=data[:60]):
                self.event_file.write_text(data)
                self.assertFalse(self.direct_diagnosis())
        self.event_file.write_text(event)
        config = json.loads((self.root / "governance/manifest.hub.json").read_bytes())["ticket"]
        record, = governance.load_ticket_records([self.ticket], config)
        changed = governance.changed_paths(self.root, self.base, self.head, [])
        self.assertFalse(self.direct_diagnosis(changed=changed[:-1]))
        self.assertFalse(self.direct_diagnosis(changed=changed + ["project/ticket-002/README.md"]))
        self.assertFalse(self.direct_diagnosis(records=[record, record]))
        for changes in ({"ticket": "ticket-002"}, {"delivery": None}, {"allowedPaths": ["other"]},
                        {"summary": "different"}, {"delivery": {"targetBranch": "main", "acceptedBaseSha": self.prior}}):
            with self.subTest(keys=changes.keys()):
                self.assertFalse(self.direct_diagnosis(records=[replace(record, intent={**record.intent, **changes})]))
        self.assertTrue(self.direct_diagnosis())
        self.git("remote", "set-url", "origin", "https://github.com/other/repo.git")
        self.assertFalse(self.direct_failure()["evidence"])

    def test_direct_diagnosis_rejects_similar_or_later_integrations(self):
        self.direct_squash()
        blob = self.git("rev-parse", self.head + ":src/feature.txt").strip()
        for mode, name in (("100755", "src/feature.txt"), ("100644", "project/ticket-001/intent.json"),
                           ("100644", "project/ticket-001/README.md"), ("100644", "extra.txt")):
            with self.subTest(name=name):
                self.git("read-tree", self.landed_tree)
                self.git("update-index", "--add", "--cacheinfo", mode, blob, name)
                changed = self.commit_tree(self.git("write-tree").strip(), self.prior, message="Different squash")
                self.git("read-tree", self.head)
                self.git("update-ref", self.remote, changed)
                self.assertFalse(self.direct_diagnosis())
        self.git("update-ref", self.remote, self.published)
        self.git("replace", self.synthetic, self.head)
        self.assertFalse(self.direct_diagnosis())
        self.git("replace", "-d", self.synthetic)
        self.assertTrue(self.direct_diagnosis())
        touched = self.commit_tree(self.landed_tree, self.prior, message="Earlier overlapping change")
        restored = self.commit_tree(self.prior + "^{tree}", touched, message="Restore")
        for parents in ((self.prior, self.head), (self.published,), (restored,)):
            tip = self.commit_tree(self.landed_tree, *parents, message="Not a unique first delivery")
            self.git("update-ref", self.remote, tip)
            self.assertFalse(self.direct_diagnosis())
        self.git("update-ref", "-d", self.remote)
        self.assertFalse(self.direct_diagnosis())
        self.git("update-ref", self.remote, self.published)
        self.assertTrue(self.direct_diagnosis())

    def test_direct_diagnosis_rejects_changed_or_unreliable_checkout(self):
        self.direct_squash()
        self.git("checkout", "-qb", "attached")
        self.assertFalse(self.direct_diagnosis())
        advanced = self.commit_tree(self.tree, self.head, message="Later identical checkout")
        self.git("checkout", "-q", "--detach", advanced)
        self.assertFalse(self.direct_diagnosis())
        self.git("checkout", "-q", "--detach", self.head)
        self.assertTrue(self.direct_diagnosis())
        self.git("update-index", "--assume-unchanged", "src/feature.txt")
        (self.root / "src/feature.txt").write_text("dirty")
        self.assertEqual("", self.git("status", "--porcelain"))
        self.assertFalse(self.direct_diagnosis())
        self.git("update-index", "--no-assume-unchanged", "src/feature.txt")
        self.assertFalse(self.direct_diagnosis())
        self.git("add", "src/feature.txt")
        self.assertFalse(self.direct_diagnosis())
        self.git("restore", "--source=HEAD", "--staged", "--worktree", "src/feature.txt")
        self.assertTrue(self.direct_diagnosis())
        self.registry.parent.mkdir(parents=True, exist_ok=True)
        self.registry.write_text(json.dumps({
            "schema": "new-project.terminal-receipt-registry/v1",
            "repositoryRef": ticket_activity.repository_ref(self.root), "receipts": [],
        }))
        before = self.registry.read_bytes()
        self.assertFalse(self.direct_diagnosis())
        self.assertEqual(before, self.registry.read_bytes())

    def test_direct_diagnosis_rechecks_the_event_and_target(self):
        self.direct_squash()
        original = governance.git_output

        def observing(root, args):
            result = original(root, args)
            if args[0] == "status":
                self.git("update-ref", self.remote, self.prior)
            return result

        with patch.object(governance, "git_output", side_effect=observing):
            self.assertFalse(self.direct_diagnosis())
        self.git("update-ref", self.remote, self.published)
        self.assertTrue(self.direct_diagnosis())
        original_event = governance._synthetic_pr_event

        def stale(*args, **kwargs):
            result = original_event(*args, **kwargs)
            self.event_file.write_text("{}")
            return result

        with patch.object(governance, "_synthetic_pr_event", side_effect=stale):
            self.assertFalse(self.direct_diagnosis())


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
