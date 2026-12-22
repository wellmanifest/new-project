"""Unit tests for scripts/merge_readiness_check.py (NP-064)."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import merge_readiness_check as mrc  # noqa: E402

HEAD_SHA = "a" * 40


class MergeReadinessCheckTest(unittest.TestCase):
    def test_all_passing_required_and_optional_checks(self) -> None:
        payload = {
            "state": "OPEN",
            "isDraft": False,
            "headRefOid": HEAD_SHA,
            "statusCheckRollup": [
                {"name": "governance / enforce", "status": "COMPLETED", "conclusion": "SUCCESS", "completedAt": "2026-12-22T17:00:00Z"},
                {"context": "onedev/local-verify", "state": "SUCCESS"},
                {"name": "preserve-unmerged-head", "status": "COMPLETED", "conclusion": "SKIPPED", "completedAt": "2026-12-22T17:00:01Z"},
            ],
        }
        report = mrc.evaluate_merge_readiness(
            payload,
            required_checks=["governance / enforce", "onedev/local-verify"],
            expected_head_sha=HEAD_SHA,
        )
        self.assertTrue(report["ready"])
        self.assertFalse(report["grantsAuthority"])
        self.assertEqual(report["findings"], [])

    def test_missing_or_empty_rollup_fails_closed(self) -> None:
        for payload in ({"state": "OPEN"}, {"state": "OPEN", "statusCheckRollup": []}):
            report = mrc.evaluate_merge_readiness(payload, required_checks=["test"])
            self.assertFalse(report["ready"])
            self.assertEqual(report["findings"][0]["code"], "GOV-MERGE-CHECKS-MISSING")

    def test_failed_pending_skipped_required_and_missing_required(self) -> None:
        payload = {
            "state": "OPEN",
            "headRefOid": HEAD_SHA,
            "statusCheckRollup": [
                {"name": "governance / enforce", "status": "COMPLETED", "conclusion": "FAILURE"},
                {"name": "test", "status": "IN_PROGRESS", "conclusion": ""},
                {"name": "req-skipped", "status": "COMPLETED", "conclusion": "SKIPPED"},
            ],
        }
        report = mrc.evaluate_merge_readiness(
            payload,
            required_checks=["governance / enforce", "req-skipped", "req-missing"],
        )
        codes = {f["code"] for f in report["findings"]}
        self.assertFalse(report["ready"])
        self.assertEqual(
            codes,
            {
                "GOV-MERGE-REQUIRED-NOT-SUCCESS",
                "GOV-MERGE-CHECK-PENDING",
                "GOV-MERGE-REQUIRED-MISSING",
            },
        )

    def test_head_moved_draft_and_closed_pr_rejected(self) -> None:
        payload = {
            "state": "CLOSED",
            "isDraft": True,
            "headRefOid": "b" * 40,
            "statusCheckRollup": [{"name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}],
        }
        report = mrc.evaluate_merge_readiness(payload, required_checks=["test"], expected_head_sha=HEAD_SHA)
        codes = {f["code"] for f in report["findings"]}
        self.assertEqual(codes, {"GOV-MERGE-HEAD-MOVED", "GOV-MERGE-PR-NOT-OPEN", "GOV-MERGE-PR-DRAFT"})

    def test_latest_completed_entry_wins_over_older_failure(self) -> None:
        payload = {
            "state": "OPEN",
            "headRefOid": HEAD_SHA,
            "statusCheckRollup": [
                {"name": "governance / enforce", "status": "COMPLETED", "conclusion": "FAILURE", "completedAt": "2026-12-22T17:00:00Z"},
                {"name": "governance / enforce", "status": "COMPLETED", "conclusion": "SUCCESS", "completedAt": "2026-12-22T17:05:00Z"},
            ],
        }
        report = mrc.evaluate_merge_readiness(payload, required_checks=["governance / enforce"])
        self.assertTrue(report["ready"])

    def test_non_required_failure_is_rejected(self) -> None:
        payload = {
            "state": "OPEN",
            "headRefOid": HEAD_SHA,
            "statusCheckRollup": [
                {"name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"},
                {"name": "optional-lint", "status": "COMPLETED", "conclusion": "FAILURE"},
            ],
        }
        report = mrc.evaluate_merge_readiness(payload, required_checks=["test"])
        self.assertFalse(report["ready"])
        self.assertEqual([f["code"] for f in report["findings"]], ["GOV-MERGE-CHECK-FAILED"])

    def test_load_required_checks_supports_hub_and_adopter_shapes_and_fails_closed(self) -> None:
        real_names = mrc.load_required_checks(ROOT / "governance" / "required-checks.json")
        self.assertIn("onedev/local-verify", real_names)
        self.assertIn("test", real_names)
        self.assertIn("windows-governance", real_names)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            adopter = tmp_path / "adopter.json"
            adopter.write_text(json.dumps({
                "schema": "new-project.required-checks/v1",
                "repository": "example/repo",
                "requiredChecks": [{"name": "ci", "workflowFile": ".github/workflows/ci.yml"}],
            }), encoding="utf-8")
            self.assertEqual(mrc.load_required_checks(adopter), ["ci"])

            for bad_name, bad_payload in (
                ("neither.json", {"schema": "new-project.required-checks/v1"}),
                ("both.json", {"requiredCheckNames": ["a"], "requiredChecks": [{"name": "b", "workflowFile": "ci.yml"}]}),
                ("empty.json", {"requiredCheckNames": []}),
                ("schema.json", {"schema": "wrong/v1", "requiredCheckNames": ["a"]}),
            ):
                bad_file = tmp_path / bad_name
                bad_file.write_text(json.dumps(bad_payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    mrc.load_required_checks(bad_file)

    def test_cli_reads_file_and_required_checks_declaration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pr_file = tmp_path / "pr.json"
            req_file = tmp_path / "required-checks.json"
            pr_file.write_text(json.dumps({
                "state": "OPEN",
                "headRefOid": HEAD_SHA,
                "statusCheckRollup": [
                    {"name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"},
                    {"name": "onedev/local-verify", "status": "COMPLETED", "conclusion": "FAILURE"},
                ],
            }), encoding="utf-8")
            req_file.write_text(json.dumps({
                "schema": "new-project.required-checks/v1",
                "repository": "wellmanifest/new-project",
                "workflowFile": ".github/workflows/ci.yml",
                "requiredCheckNames": ["test", "onedev/local-verify"],
            }), encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = mrc.main([
                    "--input", str(pr_file),
                    "--required-checks-file", str(req_file),
                    "--expected-head-sha", HEAD_SHA,
                ])
            self.assertEqual(rc, 1)
            out = json.loads(buf.getvalue())
            self.assertEqual(out["schema"], mrc.REPORT_SCHEMA)
            self.assertFalse(out["ready"])
            self.assertFalse(out["grantsAuthority"])


if __name__ == "__main__":
    unittest.main()
