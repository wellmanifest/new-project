#!/usr/bin/env python3
"""Controller availability and known causes of errors at work start; disposable fixtures only."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import work_start_check as start
import change_lease_check as leases
import jsonschema

spec = importlib.util.spec_from_file_location("start_fixtures", ROOT / "tests/work_start_test.py")
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
SCHEMA = json.loads((ROOT / "governance/work-start-report.schema.json").read_text())


class ControllerObservationTest(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.WorkStartTest()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.store = Path(self.fixture.temp.name) / "controller"
        self.store.mkdir()
        self.resource = start.digest({"repositoryRef": "example/project", "targetBranch": "main"})
        self.lease = {"leaseId": "lease-1", "ticketId": "ticket-001", "phase": "editing",
                      "ownerActor": "agent:other", "ownerSession": "private-session", "planHash": "0" * 64,
                      "expiresAt": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()}
        self.write({"lease-1": self.lease}, {self.resource: "lease-1"})

    def write(self, leases, active, schema="subactor.repository-change-lease-store/v1"):
        (self.store / "state.json").write_text(json.dumps(
            {"schema": schema, "nextFencingToken": 1, "leases": leases, "active": active,
             "acquisitions": {}, "requests": {}, "evidence": {}, "identities": {}}))

    def observe(self, stream="ui", ticket=None):
        report = start.inspect(self.fixture.root, stream, (), ticket,
                               controller=(self.store, "example/project"))
        jsonschema.validate(report, SCHEMA)
        self.assertFalse(report["grantsAuthority"] or report["editingResource"]["grantsAuthority"])
        return report

    def test_disjoint_scope_is_still_serialized_by_the_resource(self):
        self.fixture.sibling(1, "api")
        before = sorted(p.name for p in self.store.iterdir())
        report = self.observe("ui")
        self.assertEqual(report["route"], "NEW_TICKET_CANDIDATE")
        resource = report["editingResource"]
        self.assertEqual((resource["state"], resource["holder"]["ticketId"]), ("HELD_BY_OTHER", "ticket-001"))
        self.assertNotIn("private-session", json.dumps(report))
        self.assertNotIn("agent:other", json.dumps(report))
        self.assertEqual(sorted(p.name for p in self.store.iterdir()), before)

    def test_holder_states(self):
        self.fixture.sibling(1, "api")
        self.assertEqual(self.observe("api", "ticket-001")["editingResource"]["state"], "HELD_BY_TICKET")
        past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        for change, expected in (({"expiresAt": past}, "HELD_EXPIRED"), ({"phase": "expired"}, "HELD_EXPIRED"),
                                 ({"phase": "released"}, "AVAILABLE"), ({"phase": "claimed"}, "HELD_BY_OTHER")):
            with self.subTest(change=change):
                self.write({"lease-1": {**self.lease, **change}}, {self.resource: "lease-1"})
                self.assertEqual(self.observe()["editingResource"]["state"], expected)
        self.write({}, {})
        resource = self.observe()["editingResource"]
        self.assertEqual((resource["state"], resource["holder"], resource["reason"]), ("AVAILABLE", None, None))
        self.assertRegex(resource["stateDigest"], "^[0-9a-f]{64}$")

    def test_unavailable_reasons_never_report_availability(self):
        self.write({}, {self.resource: "missing-lease"})
        self.assertEqual(self.observe()["editingResource"]["reason"], "controller-state-invalid")
        self.write({}, {}, schema="other/v1")
        self.assertEqual(self.observe()["editingResource"]["reason"], "controller-state-invalid")
        original = start._controller_bytes
        calls = []
        def racing(store):
            calls.append(True)
            return original(store) + (b" " if len(calls) > 1 else b"")
        self.write({}, {})
        with patch.object(start, "_controller_bytes", side_effect=racing):
            self.assertEqual(self.observe()["editingResource"]["reason"], "controller-state-changed")
        (self.store / "state.json").unlink()
        (self.store / "state.json").symlink_to(self.store / "elsewhere.json")
        self.assertEqual(self.observe()["editingResource"]["reason"], "controller-state-unreadable")
        (self.store / "state.json").unlink()
        resource = self.observe()["editingResource"]
        self.assertEqual((resource["state"], resource["reason"]), ("UNAVAILABLE", "controller-store-missing"))
        self.assertIn("do not infer availability", resource["nextAction"])

    def test_cli_requires_exact_repository_binding(self):
        script = str(self.fixture.root / ".governance/work_start_check.py")
        base = [sys.executable, script, "--root", str(self.fixture.root), "--workstream", "ui"]
        for extra in (["--controller-store", str(self.store)],
                      ["--controller-store", str(self.store), "--controller-repository", "not a ref"]):
            self.assertEqual(subprocess.run(base + extra, capture_output=True).returncode, 2)
        result = subprocess.run(base + ["--controller-store", str(self.store),
                                        "--controller-repository", "example/project"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["editingResource"]["state"], "HELD_BY_OTHER")


class KnownCausesTest(unittest.TestCase):
    MUST = {"level": "must", "code": "VERSION_CONFLICT", "message": "needs base>=2, but 1 is installed",
            "fix": "pip install 'base>=2'"}
    SHOULD = {"level": "should", "code": "BEHIND_SOURCE", "message": "base 1 is older than its source", "fix": "upgrade"}

    def setUp(self):
        self.fixture = fixtures.WorkStartTest()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.bin = Path(self.fixture.temp.name) / "bin"
        self.bin.mkdir()

    def tool(self, body):
        path = self.bin / "benefit"
        path.write_text(f"#!{sys.executable}\n{body}\n")
        path.chmod(0o755)

    def answer(self, *findings, blocked=False, schema="semcod.benefit/check/v1"):
        report = {"schema": schema, "blocked": blocked, "findings": findings}
        self.tool(f"print({json.dumps(json.dumps(report))}); raise SystemExit({int(blocked)})")

    def start(self, *extra, **env):
        environment = {k: v for k, v in os.environ.items() if k != start.ACCEPT_KNOWN_CAUSES}
        path = str(self.bin) + os.pathsep + "/usr/bin" + os.pathsep + "/bin"
        # Called through the module, so that a slow tool can have a short time limit.
        output, errors = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, {**environment, "PATH": path, **env}, clear=True), \
                redirect_stdout(output), redirect_stderr(errors):
            code = start.main(["--root", str(self.fixture.root), "--workstream", "ui", *extra])
        report = json.loads(output.getvalue())
        jsonschema.validate(report, SCHEMA)
        return code, report, errors.getvalue()

    def test_a_known_cause_refuses_new_work_and_names_its_fix(self):
        self.answer(self.MUST, self.SHOULD, blocked=True)
        code, report, errors = self.start("--allocation-check")
        self.assertEqual((code, report["route"], report["diagnostic"]), (3, "RECONCILE", start.CODE))
        self.assertIn("pip install 'base>=2'", report["reason"])
        self.assertIn("older than its source", errors)

    def test_an_accepted_cause_stays_visible(self):
        self.answer(self.MUST, blocked=True)
        code, report, errors = self.start("--allocation-check", NEW_PROJECT_ACCEPT_KNOWN_CAUSES="this ticket upgrades base")
        self.assertEqual((code, report["route"]), (0, "NEW_TICKET_CANDIDATE"))
        self.assertIn("this ticket upgrades base", errors)
        self.assertIn("needs base>=2", errors)
        self.assertEqual(self.start("--allocation-check", NEW_PROJECT_ACCEPT_KNOWN_CAUSES=" ")[0], 3)

    def test_warnings_do_not_refuse_and_stay_short(self):
        self.answer(*[self.SHOULD] * 8)
        code, _, errors = self.start("--allocation-check")
        self.assertEqual((code, errors.count("older than its source")), (0, start.KNOWN_CAUSES_SHOWN))
        self.assertIn("3 more", errors)

    def test_only_allocation_asks(self):
        self.answer(self.MUST, blocked=True)
        self.assertEqual(self.start()[0], 0)

    def test_missing_or_unusable_evidence_never_refuses(self):
        self.assertEqual(self.start("--allocation-check")[0], 0)
        for body in ("raise SystemExit(2)", "raise RuntimeError()", "print('[]')", "print('{}')", "print('blocked')"):
            with self.subTest(body=body):
                self.tool(body)
                self.assertEqual(self.start("--allocation-check")[0], 0)
        self.answer(self.MUST, blocked=True, schema="other/v1")
        self.assertEqual(self.start("--allocation-check")[0], 0)
        self.tool("import time; time.sleep(30)")
        with patch.object(start, "KNOWN_CAUSES_SECONDS", 0.2):
            self.assertEqual(self.start("--allocation-check")[0], 0)


class ScopeReconciliationContractTest(unittest.TestCase):
    """Synthetic contract checks for reconciling a mandatory docs/README.md link (PLF-44487)."""

    @staticmethod
    def _synthetic_lease(scope_hash: str) -> dict:
        return {
            "schema": leases.LEASE_SCHEMA,
            "leaseId": "lease-synth-docs",
            "repositoryRef": "example/project",
            "targetBranch": "main",
            "ticketId": "ticket-010",
            "workstream": "integration",
            "scopeHash": scope_hash,
            "branchRef": "refs/heads/ticket/010-analysis-doc",
            "worktreeId": "ticket-010--analysis-doc",
            "ownerActor": "agent:owner-a",
            "ownerSession": "session-owner-a",
            "phase": "editing",
            "leaseRevision": 2,
            "fencingToken": 3,
            "issuedAt": "2026-12-31T20:00:00Z",
            "expiresAt": "2026-12-31T22:00:00Z",
            "heartbeatAt": "2026-12-31T20:30:00Z",
            "headSha": None,
            "pullRequest": None,
            "validatorRunId": None,
            "publicationFrozen": False,
            "planHash": "1" * 64,
            "previousReceiptRef": "receipt://change-lease/lease-synth-docs/req-001",
            "eventSequence": 2,
        }

    @staticmethod
    def _accepted_replacement_receipt(receipt_ref: str = "receipt://change-lease/lease-synth-new/req-001") -> dict:
        return {
            "schema": leases.RECEIPT_SCHEMA,
            "requestId": "req-001",
            "leaseId": "lease-synth-new",
            "previousRevision": 1,
            "leaseRevision": 2,
            "previousFencingToken": 1,
            "fencingToken": 2,
            "action": "release",
            "outcome": "accepted",
            "code": None,
            "phaseBefore": "closed",
            "phaseAfter": "released",
            "headSha": "a" * 40,
            "pullRequest": 12,
            "receiptRef": receipt_ref,
            "occurredAt": "2026-12-31T20:45:00Z",
        }

    @staticmethod
    def _supersede_request(**overrides) -> dict:
        req = {
            "schema": leases.REQUEST_SCHEMA,
            "requestId": "req-supersede-1",
            "leaseId": "lease-synth-docs",
            "action": "supersede",
            "expectedRevision": 2,
            "expectedFencingToken": 3,
            "expectedPhase": "editing",
            "requestedBy": "agent:owner-a",
            "idempotencyKey": "idem-supersede-1",
            "targetHeadSha": None,
            "replacementReceiptRef": "receipt://change-lease/lease-synth-new/req-001",
            "authorityRef": "grant://synthetic/docs-readme-reconcile",
            "requestedAt": "2026-12-31T20:46:00Z",
        }
        req.update(overrides)
        return req

    def test_no_in_place_amend_scope_transition_exists(self):
        self.assertNotIn("amend-scope", leases.TRANSITIONS)
        self.assertNotIn("expand-scope", leases.TRANSITIONS)
        self.assertIn("supersede", leases.TRANSITIONS)

    def test_docs_readme_overlap_is_read_only_and_detects_active_reservation(self):
        fixture = fixtures.WorkStartTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        # An unowned workstream cannot claim docs/README.md.
        with self.assertRaises(start.ScopeOwnershipError):
            start.inspect(fixture.root, "ui", ("docs/README.md",), None)

        # Declare integration ownership over docs/** in the synthetic fixture repo.
        fixture.manifest["coordination"]["maxActiveTicketsPerWorkstream"] = 2
        fixture.manifest["coordination"]["workstreams"]["integration"] = {"ownedPaths": ["docs/**"]}
        (fixture.root / ".governance/manifest.json").write_text(json.dumps(fixture.manifest))
        (fixture.root / "docs").mkdir(exist_ok=True)
        (fixture.root / "docs/README.md").write_text("# Docs\n")
        fixture.git(fixture.root, "add", ".governance/manifest.json", "docs/README.md")
        fixture.git(fixture.root, "commit", "-m", "add integration docs ownership")

        free = start.inspect(fixture.root, "integration", ("docs/README.md",), None)
        jsonschema.validate(free, SCHEMA)
        self.assertFalse(free["grantsAuthority"])
        self.assertEqual(free["route"], "NEW_TICKET_CANDIDATE")

        # Active sibling reserving docs/README.md blocks silent concurrent edits.
        fixture.sibling(1, "integration", paths=["docs/README.md"])
        blocked = start.inspect(fixture.root, "integration", ("docs/README.md",), None)
        jsonschema.validate(blocked, SCHEMA)
        self.assertFalse(blocked["grantsAuthority"])
        self.assertNotEqual(blocked["route"], "NEW_TICKET_CANDIDATE")

    def test_supersede_rejects_stale_cas_and_missing_or_mismatched_receipt(self):
        lease = self._synthetic_lease("2" * 64)
        good_receipt = self._accepted_replacement_receipt()

        stale_rev_receipt, stale_rev_errors = leases.evaluate_transition(
            lease,
            self._supersede_request(expectedRevision=1),
            good_receipt,
        )
        self.assertEqual(stale_rev_receipt["outcome"], "rejected")
        self.assertEqual(stale_rev_errors[0]["code"], "GOV-CHANGE-LEASE-002")

        stale_fence_receipt, stale_fence_errors = leases.evaluate_transition(
            lease,
            self._supersede_request(expectedFencingToken=2),
            good_receipt,
        )
        self.assertEqual(stale_fence_receipt["outcome"], "rejected")
        self.assertEqual(stale_fence_errors[0]["code"], "GOV-CHANGE-LEASE-002")

        missing_receipt, missing_errors = leases.evaluate_transition(
            lease,
            self._supersede_request(),
            None,
        )
        self.assertEqual(missing_receipt["outcome"], "rejected")
        self.assertEqual(missing_errors[0]["code"], "GOV-CHANGE-LEASE-004")

        mismatch_receipt, mismatch_errors = leases.evaluate_transition(
            lease,
            self._supersede_request(replacementReceiptRef="receipt://change-lease/other/req-999"),
            good_receipt,
        )
        self.assertEqual(mismatch_receipt["outcome"], "rejected")
        self.assertEqual(mismatch_errors[0]["code"], "GOV-CHANGE-LEASE-004")

    def test_supersede_accepts_exact_cas_and_terminal_receipt_without_mutating_scope(self):
        original_scope = "2" * 64
        lease = self._synthetic_lease(original_scope)
        receipt, errors = leases.evaluate_transition(
            lease,
            self._supersede_request(),
            self._accepted_replacement_receipt(),
        )
        self.assertEqual(errors, [])
        self.assertEqual(receipt["outcome"], "accepted")
        self.assertEqual(receipt["phaseAfter"], "cancelled")
        self.assertEqual(receipt["leaseRevision"], 3)
        self.assertEqual(receipt["fencingToken"], 4)
        self.assertEqual(lease["scopeHash"], original_scope)


if __name__ == "__main__":
    unittest.main()
