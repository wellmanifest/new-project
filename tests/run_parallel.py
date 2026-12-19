#!/usr/bin/env python3
"""Run independent test commands side by side and report every result.

Reads one command per line from standard input; blank lines and lines starting
with # are ignored. Output is kept per command and printed when it finishes, so
logs do not mix. All commands run even after a failure, and the exit code is 1
when any of them failed. No command is retried or skipped.

With --policy the total time is compared with testBudget in that delivery-cycle
file. `report` prints a warning; `enforce` also fails the run.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed


def run(command: str) -> tuple[str, int, float, str]:
    started = time.monotonic()
    with tempfile.TemporaryFile() as log:
        try:
            code = subprocess.run(shlex.split(command), stdin=subprocess.DEVNULL,
                                  stdout=log, stderr=subprocess.STDOUT, check=False).returncode
        except (OSError, ValueError) as error:
            log.write(f"cannot start: {error}\n".encode())
            code = 127
        log.seek(0)
        output = log.read().decode("utf-8", "replace")
    return command, code, time.monotonic() - started, output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--jobs", "-j", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--policy", help="Delivery-cycle policy file that holds testBudget")
    args = parser.parse_args(argv)
    jobs = max(1, args.jobs)
    budget = None
    if args.policy:
        with open(args.policy, encoding="utf-8") as policy:
            budget = json.load(policy)["testBudget"]
    commands = [line.strip() for line in sys.stdin if line.strip() and not line.lstrip().startswith("#")]
    if not commands:
        print("no test commands were given", file=sys.stderr)
        return 2
    if len(set(commands)) != len(commands):
        print("a test command is listed twice", file=sys.stderr)
        return 2
    results = []
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for future in as_completed([pool.submit(run, command) for command in commands]):
            command, code, seconds, output = future.result()
            results.append((seconds, code, command))
            print(f"::group::{'ok' if code == 0 else f'FAILED ({code})'} {seconds:.0f}s {command}")
            print(output, end="" if output.endswith("\n") else "\n")
            print("::endgroup::", flush=True)
    total = time.monotonic() - started
    print(f"{len(results)} commands, {jobs} at a time, {total:.0f}s; slowest:")
    for seconds, _, command in sorted(results, reverse=True)[:10]:
        print(f"  {seconds:6.0f}s  {command}")
    failed = [(code, command) for _, code, command in results if code]
    for code, command in failed:
        print(f"::error::exit {code}: {command}")
    over = budget is not None and total > budget["seconds"]
    if over:
        print(f"::warning::tests took {total:.0f}s, over the {budget['seconds']}s budget ({budget['enforcement']})")
    return 1 if failed or (over and budget["enforcement"] == "enforce") else 0


if __name__ == "__main__":
    raise SystemExit(main())
