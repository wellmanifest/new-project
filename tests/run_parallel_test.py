#!/usr/bin/env python3
"""The parallel runner reports every failure and really overlaps commands."""
import subprocess
import sys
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

    def test_empty_and_duplicate_lists_are_refused(self):
        self.assertEqual(run("# nothing\n").returncode, 2)
        self.assertEqual(run("true\ntrue\n").returncode, 2)


if __name__ == "__main__":
    unittest.main()
