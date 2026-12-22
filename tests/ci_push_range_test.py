#!/usr/bin/env python3
"""Verify push commit-range derivation in .github/workflows/governance-gate-reusable.yml (NP-066)."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "governance-gate-reusable.yml"
ZERO_SHA = "0" * 40


def _extract_range_block() -> str:
    text = WORKFLOW_PATH.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == "- name: Run governance gate")
    env_block = "\n".join(lines[start : start + 15])
    if (
        "EVENT_NAME: ${{ github.event_name }}" not in env_block
        or "PUSH_BEFORE_SHA: ${{ github.event.before }}" not in env_block
        or "PUSH_HEAD_SHA: ${{ github.sha }}" not in env_block
    ):
        raise AssertionError("Run governance gate step must expose EVENT_NAME, PUSH_BEFORE_SHA, and PUSH_HEAD_SHA")
    run_start = next(i for i in range(start, len(lines)) if lines[i].strip() == "run: |") + 1
    body: list[str] = []
    for line in lines[run_start:]:
        if line.strip() == "# Resolve only the runtime installed from the independently selected pin.":
            break
        body.append(line[10:])
    if not body:
        raise AssertionError("Failed to extract range_arguments block from workflow")
    return "\n".join(body) + '\nprintf "RANGE=%s\\n" "${range_arguments[*]-}"\n'


class ReusableGovernancePushRangeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="wellman-push-range-")
        self.addCleanup(self.temp.cleanup)
        # Include spaces to exercise quoting of GOVERNANCE_ROOT.
        self.root = Path(self.temp.name) / "governed repo"
        self.root.mkdir()
        self._git("init", "-q", "-b", "main")
        self._git("config", "user.name", "CI fixture")
        self._git("config", "user.email", "ci@example.invalid")
        self._git("config", "commit.gpgsign", "false")
        (self.root / "README.md").write_text("base\n", encoding="utf-8")
        self.base = self._commit("base commit")
        (self.root / "src.txt").write_text("feature\n", encoding="utf-8")
        self.head = self._commit("feature commit")
        self._git("checkout", "-qb", "side", self.base)
        (self.root / "side.txt").write_text("side\n", encoding="utf-8")
        self.side = self._commit("divergent commit")
        self._git("checkout", "-q", "main")
        self.script = _extract_range_block()

    def _git(self, *args: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(self.root), *args],
            stderr=subprocess.PIPE,
            text=True,
        ).strip()

    def _commit(self, msg: str) -> str:
        self._git("add", ".")
        self._git("commit", "-qm", msg)
        return self._git("rev-parse", "HEAD")

    def _run_range(self, **overrides: str) -> subprocess.CompletedProcess[str]:
        env = {k: v for k, v in os.environ.items() if k not in {
            "BASE_SHA", "HEAD_SHA", "EVENT_NAME", "PUSH_BEFORE_SHA", "PUSH_HEAD_SHA",
        }}
        env["GOVERNANCE_ROOT"] = str(self.root)
        env.update(overrides)
        return subprocess.run(
            ["bash", "-c", self.script],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_push_with_valid_ancestor_before_passes_range(self) -> None:
        proc = self._run_range(
            EVENT_NAME="push",
            PUSH_BEFORE_SHA=self.base,
            PUSH_HEAD_SHA=self.head,
        )
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertEqual(f"RANGE=--base {self.base} --head {self.head}", proc.stdout.strip())

    def test_push_zero_missing_non_ancestor_and_invalid_before_fall_back_empty(self) -> None:
        cases = (
            ("zero-sha", ZERO_SHA, self.head),
            ("missing-commit", "f" * 40, self.head),
            ("non-ancestor", self.side, self.head),
            ("malformed-before", "not-a-sha", self.head),
        )
        for label, before, head in cases:
            with self.subTest(case=label):
                proc = self._run_range(
                    EVENT_NAME="push",
                    PUSH_BEFORE_SHA=before,
                    PUSH_HEAD_SHA=head,
                )
                self.assertEqual(0, proc.returncode, proc.stderr)
                self.assertEqual("RANGE=", proc.stdout.strip())

    def test_non_push_events_keep_no_range(self) -> None:
        for event in ("schedule", "workflow_dispatch", ""):
            with self.subTest(event=event):
                proc = self._run_range(
                    EVENT_NAME=event,
                    PUSH_BEFORE_SHA=self.base,
                    PUSH_HEAD_SHA=self.head,
                )
                self.assertEqual(0, proc.returncode, proc.stderr)
                self.assertEqual("RANGE=", proc.stdout.strip())

    def test_pull_request_range_wins_and_partial_range_fails(self) -> None:
        proc = self._run_range(
            EVENT_NAME="push",
            BASE_SHA=self.base,
            HEAD_SHA=self.head,
            PUSH_BEFORE_SHA=self.side,
            PUSH_HEAD_SHA=self.head,
        )
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertEqual(f"RANGE=--base {self.base} --head {self.head}", proc.stdout.strip())

        partial = self._run_range(BASE_SHA=self.base)
        self.assertNotEqual(0, partial.returncode)
        self.assertIn("Both BASE_SHA and HEAD_SHA are required", partial.stderr)


if __name__ == "__main__":
    unittest.main()
