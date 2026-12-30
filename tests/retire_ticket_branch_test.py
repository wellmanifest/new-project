"""A leftover ticket branch goes away only after a merged owner decision for its exact tip."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF, REPOSITORY = "refs/heads/ticket/001-leftover", "example/product"
WRITER = {"NEW_PROJECT_WRITER_ACTOR": "agent:fixture", "NEW_PROJECT_WRITER_SESSION": "retire",
          "NEW_PROJECT_LEASE_REVISION": "1", "NEW_PROJECT_FENCING_TOKEN": "1"}


@unittest.skipIf(os.name == "nt", "uses a POSIX gh stub")
class RetireTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.top = Path(temp.name).resolve()
        self.root, self.remote, self.proof = self.top / "work", self.top / "host/example/product.git", self.top / "proof"
        self.proof.mkdir()
        (self.top / "bin").mkdir()
        self.pulls = self.top / "pulls.json"
        self.pulls.write_text("[]")
        gh = self.top / "bin/gh"
        gh.write_text(f"#!/bin/sh\ncat '{self.pulls}'\n")
        gh.chmod(0o755)
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "NEW_PROJECT_"))}, **WRITER,
                    "PATH": f"{self.top / 'bin'}:{os.environ['PATH']}"}
        subprocess.run(["git", "init", "-q", "--bare", str(self.remote)], check=True, env=self.env)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.root)], check=True, env=self.env)
        # The origin URL carries owner/name, as on GitHub, while Git talks to a local folder.
        for key, value in ((f"url.file://{self.remote}.insteadOf", "https://github.com/example/product"),
                           ("user.name", "Fixture"), ("user.email", "fixture@example.invalid")):
            self.git("config", key, value)
        self.git("remote", "add", "origin", "https://github.com/example/product")
        for name in ("retire_ticket_branch.py", "change_lease_check.py", "branch_intent_reconciliation.py"):
            (self.root / ".governance").mkdir(exist_ok=True)
            shutil.copy(ROOT / "scripts" / name, self.root / ".governance" / name)
        shutil.copy(ROOT / "subprojects/change-lease/change-lease.schema.json", self.root / ".governance/change-lease.schema.json")
        self.commit("base.txt", "base")
        self.git("checkout", "-q", "-b", "ticket/001-leftover")
        self.sha = self.commit("old.json", "same content")
        self.git("push", "-q", "origin", "HEAD")
        self.git("checkout", "-q", "main")
        self.target = self.commit("new.json", "same content")
        self.archive = self.top / "leftover.bundle"
        self.git("bundle", "create", "-q", str(self.archive), "main..ticket/001-leftover")
        self.git("branch", "-q", "-D", "ticket/001-leftover")
        hook = self.root / ".git/hooks/pre-push"
        shutil.copy(ROOT / "template/files/pre-push.template.sh", hook)
        hook.chmod(0o755)
        self.write_report()
        self.record()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True, env=self.env).stdout.strip()

    def commit(self, name, text):
        (self.root / name).write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", name)
        return self.git("rev-parse", "HEAD")

    def write_report(self, text="same content", outcome="implemented"):
        bindings = {"repository": REPOSITORY, "sourceRef": REF, "sourceHeadSha": self.sha, "targetRef": "refs/heads/main",
                    "targetHeadSha": self.target, "intentSha256": "3" * 64}
        receipts = {}

        def receipt(kind, facts):
            raw = json.dumps({"schema": "new-project.branch-intent-evidence/v1", "receiptRef": "receipt:" + kind, "kind": kind,
                              "bindings": bindings, "criterionIds": ["AC-01"], "facts": facts}).encode()
            digest = hashlib.sha256(raw).hexdigest()
            (self.proof / (digest + ".json")).write_bytes(raw)
            receipts["receipt:" + kind] = digest
            return {"receiptRef": "receipt:" + kind, "sha256": digest}

        digest = hashlib.sha256(text.encode()).hexdigest()
        saved = receipt("preservation", {"archiveRef": "archive:1", "restoreVerified": True,
                                         "archiveSha256": hashlib.sha256(self.archive.read_bytes()).hexdigest()})
        same = receipt("content-equivalence", {"sourcePath": "old.json", "targetPath": "new.json",
                                               "sourceSha256": digest, "targetSha256": digest})
        (self.top / "report.json").write_text(json.dumps({
            "schema": "new-project.branch-intent-reconciliation/v1", "bindings": bindings, "preservation": saved,
            "criteria": [{"id": "AC-01", "outcome": outcome, "evidence": [same], "followUp": None, "decision": None}]}))
        (self.top / "observation.json").write_text(json.dumps({
            "schema": "new-project.branch-intent-observation/v1", "bindings": bindings,
            "criteria": [{"id": "AC-01", "requiredProof": "content"}], "receipts": receipts}))

    def record(self, push=True, **changes):
        row = {"ref": REF, "sha": self.sha, "archiveSha256": hashlib.sha256(self.archive.read_bytes()).hexdigest(),
               "reportSha256": hashlib.sha256((self.top / "report.json").read_bytes()).hexdigest(),
               "decision": {"actor": "owner:fixture", "disposition": "discard", "reference": "decision:1", "decidedAt": "2026-12-30T09:00:00Z"}}
        row.update(changes)
        self.commit(".governance/branch-retirements.json", json.dumps(
            {"schema": "new-project.branch-retirements/v1", "repository": REPOSITORY, "retirements": [row]}))
        if push:  # stands for the merge through independent review
            self.env["NEW_PROJECT_ALLOW_TARGET_PUSH"] = "1"
            self.git("push", "-q", "--no-verify", "origin", "main")

    def tool(self, *extra):
        result = subprocess.run([sys.executable, "-B", str(self.root / ".governance/retire_ticket_branch.py"), "--root", str(self.root),
                                 "--ref", REF, "--sha", self.sha, "--archive", str(self.archive), "--report", str(self.top / "report.json"),
                                 "--observation", str(self.top / "observation.json"), "--evidence-root", str(self.proof), *extra],
                                capture_output=True, text=True, env=self.env)
        self.assertTrue(result.stdout, result.stderr)
        return result.returncode, json.loads(result.stdout)

    def remote_tip(self):
        return self.git("ls-remote", "origin", REF).split("\t")[0]

    def refused(self, message):
        code, value = self.tool("--execute", "--receipt", str(self.top / "receipt.json"))
        self.assertEqual((code, value["status"]), (1, "refused"), value)
        self.assertIn(message, value["message"])
        self.assertTrue(self.remote_tip())

    def test_accepted_decision_retires_the_exact_ref_through_the_hook(self):
        self.assertEqual(self.tool()[1]["status"], "ready")
        self.assertEqual(self.remote_tip(), self.sha)
        receipt = self.top / "receipt.json"
        code, value = self.tool("--execute", "--receipt", str(receipt))
        self.assertEqual((code, value["status"]), (0, "retired"), value)
        self.assertEqual(self.remote_tip(), "")
        self.assertEqual(json.loads(receipt.read_text())["sha"], self.sha)

    def test_moved_tip_is_refused(self):
        self.git("push", "-q", "--no-verify", "--force", "origin", f"main:{REF}")
        self.refused("moved")

    def test_missing_foreign_or_unmerged_decision_is_refused(self):
        good = {"actor": "owner:fixture", "disposition": "discard", "reference": "decision:1", "decidedAt": "2026-12-30T09:00:00Z"}
        for changes in ({"sha": "9" * 40}, {"ref": "refs/heads/ticket/002-other"}, {"decision": {**good, "actor": "agent:claude"}},
                        {"decision": {**good, "disposition": "keep"}}, {"decision": None}):
            with self.subTest(changes=changes):
                self.record(**changes)
                self.refused("GOV-CHANGE-LEASE-004")
        self.record(push=False)  # a correct record that exists only locally
        self.refused("GOV-CHANGE-LEASE-004")

    def test_plain_deletion_without_a_decision_is_refused_by_the_hook(self):
        self.record(sha="9" * 40)
        result = subprocess.run(["git", "-C", str(self.root), "push", "origin", ":" + REF], capture_output=True, text=True, env=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("GOV-CHANGE-LEASE-004", result.stdout + result.stderr)

    def test_content_that_is_not_in_the_target_is_refused(self):
        self.write_report(text="never delivered")
        self.record()
        self.refused("content evidence differs")

    def test_unresolved_report_is_refused(self):
        self.write_report(outcome="unknown")
        self.record()
        self.refused("unresolved")

    def test_changed_report_or_archive_is_refused(self):
        (self.top / "report.json").write_text((self.top / "report.json").read_text() + " ")
        self.refused("not the one that the owner decided on")
        self.archive.write_bytes(self.archive.read_bytes() + b"x")
        self.refused("not the one in the decision")

    def test_archive_of_another_commit_is_refused(self):
        self.git("bundle", "create", "-q", str(self.archive), "main")
        self.write_report()
        self.record()
        self.refused("git failed")

    def test_live_lease_worktree_and_open_pull_request_are_refused(self):
        self.pulls.write_text('[{"number": 7}]')
        self.refused("open pull requests")
        self.pulls.write_text("[]")
        lease = self.root / ".subactor/leases/ticket-001--leftover.json"
        lease.parent.mkdir(parents=True)
        lease.write_text('{"phase": "claimed"}')  # unreadable ownership is never a free branch
        self.refused("GOV-CHANGE-LEASE-004")
        lease.unlink()
        self.git("fetch", "-q", "origin", REF)
        self.git("worktree", "add", "-q", str(self.root / ".worktrees/ticket-001--leftover"), "-b", "ticket/001-leftover", self.sha)
        self.refused("worktree")


if __name__ == "__main__":
    unittest.main()
