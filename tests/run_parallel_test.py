#!/usr/bin/env python3
"""The parallel runner reports every failure and really overlaps commands."""
import json
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

RUNNER = Path(__file__).with_name("run_parallel.py")


def run(text, *options):
    return subprocess.run([sys.executable, str(RUNNER), *options], input=text,
                          capture_output=True, text=True, timeout=60)


def python(code):
    return f'{sys.executable} -c "{code}"'


class RunParallelTest(unittest.TestCase):
    def test_every_command_runs_and_failures_are_named(self):
        result = run("\n".join([python("raise SystemExit(3)"), "# comment", "", python("print(41+1)"),
                                "missing-command-for-this-test"]), "-j", "1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("42\n", result.stdout)
        self.assertIn("::error::exit 3:", result.stdout)
        self.assertIn("::error::exit 127: missing-command-for-this-test", result.stdout)

    def test_success_and_overlap(self):
        started = time.monotonic()
        result = run("\n".join(python(f"import time; time.sleep(1.5); print({n})") for n in range(4)), "-j", "4")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertLess(time.monotonic() - started, 5)

    def test_time_budget_is_reported_and_enforced_only_on_request(self):
        slow = python("import time; time.sleep(1.5)")
        for seconds, enforcement, code, warned in ((1, "report", 0, True), (1, "enforce", 1, True),
                                                   (50, "enforce", 0, False)):
            with self.subTest(seconds=seconds, enforcement=enforcement), tempfile.NamedTemporaryFile("w") as policy:
                json.dump({"testBudget": {"seconds": seconds, "enforcement": enforcement}}, policy)
                policy.flush()
                result = run(slow, "--policy", policy.name)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                self.assertEqual("over the 1s budget" in result.stdout, warned)

    def test_empty_and_duplicate_lists_are_refused(self):
        self.assertEqual(run("# nothing\n").returncode, 2)
        self.assertEqual(run("true\ntrue\n").returncode, 2)


class HostedSuiteListTest(unittest.TestCase):
    def test_every_bootstrap_test_class_runs_exactly_once(self):
        tests = RUNNER.parent
        name = "scaffold_bootstrap_test"
        declared = re.findall(r"^class (\w+)\(", (tests / f"{name}.py").read_text(), re.M)
        commands = [(tests.parent / ".github/workflows/ci.yml").read_text(),
                    (tests / "adoption-fresh-bootstrap.test.sh").read_text()]
        started = [word for text in commands
                   for line in re.findall(rf"^.*tests/{name}\.py\"?(.*)$", text, re.M)
                   for word in line.split() or ["<whole file>"]]
        started += re.findall(r"= bootstrap_module\.(\w+)", (tests / "work_start_test.py").read_text())
        self.assertGreater(len(declared), 1)
        self.assertEqual(sorted(started), sorted(declared))


if __name__ == "__main__":
    unittest.main()
