#!/usr/bin/env python3
"""Run independent test commands side by side and report every result.

Reads one command per line from standard input; blank lines and lines starting
with # are ignored. Output is kept per command and printed when it finishes, so
logs do not mix. All commands run even after a failure, and the exit code is 1
when any of them failed. No command is retried or skipped.
"""
from __future__ import annotations

import argparse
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
    jobs = max(1, parser.parse_args(argv).jobs)
    commands = [line.strip() for line in sys.stdin if line.strip() and not line.lstrip().startswith("#")]
    if not commands:
        print("no test commands were given", file=sys.stderr)
        return 2
    if len(set(commands)) != len(commands):
        print("a test command is listed twice", file=sys.stderr)
        return 2
    results = []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for future in as_completed([pool.submit(run, command) for command in commands]):
            command, code, seconds, output = future.result()
            results.append((seconds, code, command))
            print(f"::group::{'ok' if code == 0 else f'FAILED ({code})'} {seconds:.0f}s {command}")
            print(output, end="" if output.endswith("\n") else "\n")
            print("::endgroup::", flush=True)
    print(f"{len(results)} commands, {jobs} at a time; slowest:")
    for seconds, _, command in sorted(results, reverse=True)[:10]:
        print(f"  {seconds:6.0f}s  {command}")
    failed = [(code, command) for _, code, command in results if code]
    for code, command in failed:
        print(f"::error::exit {code}: {command}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
