"""Derive repository required-check fixtures from the canonical declaration."""
from __future__ import annotations

import json
from pathlib import Path


def declaration(root: Path) -> dict:
    return json.loads((root / "governance/required-checks.json").read_text(encoding="utf-8"))


def external_check_names(root: Path) -> set[str]:
    return {
        item["name"]
        for item in declaration(root).get("externalChecks", [])
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }


def required_check_names(root: Path) -> list[str]:
    return list(declaration(root)["requiredCheckNames"])


def hosted_check_names(root: Path) -> list[str]:
    external = external_check_names(root)
    return [name for name in required_check_names(root) if name not in external]


def workflow_yaml(names: list[str], *, trigger: str = "on: push") -> str:
    jobs = []
    for index, name in enumerate(names):
        runner = "windows-latest" if "windows" in name else "ubuntu-latest"
        jobs.append(
            f"  required_{index}:\n"
            f"    name: {json.dumps(name)}\n"
            f"    runs-on: {runner}\n"
            "    steps:\n"
            "      - run: 'true'\n"
        )
    return f"name: verification\n{trigger}\njobs:\n" + "".join(jobs)
