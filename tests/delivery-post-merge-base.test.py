#!/usr/bin/env python3
"""Exercise published delivery bases and stale proposals using real Git history."""

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import governance_check as governance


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


def load_tests(loader, tests, _pattern):
    """Include selection and whole-gate tests in governance-validator.test.sh."""
    path = Path(__file__).with_name("post-merge-ticket-selection.test.py")
    spec = importlib.util.spec_from_file_location("post_merge_selection", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tests.addTests(loader.loadTestsFromModule(module))
    return tests


if __name__ == "__main__":
    unittest.main()
