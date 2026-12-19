#!/usr/bin/env python3
"""Guard required-check test fixtures against hardcoded repository check lists."""
from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path

from required_check_fixture import (
    declaration,
    hosted_check_names,
    required_check_names,
)

ROOT = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
GUARD = Path(__file__).resolve()


def literal_sequences(text: str) -> list[list[str]]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    sequences: list[list[str]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            values = [
                element.value
                for element in node.elts
                if isinstance(element, ast.Constant) and isinstance(element.value, str)
            ]
            if values:
                sequences.append(values)
    return sequences


class RequiredCheckFixtureGuard(unittest.TestCase):
    def test_fixtures_derive_from_the_canonical_declaration(self):
        document = declaration(ROOT)
        self.assertEqual(required_check_names(ROOT), document["requiredCheckNames"])
        external = {
            item["name"]
            for item in document.get("externalChecks", [])
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        }
        self.assertEqual(
            hosted_check_names(ROOT),
            [name for name in document["requiredCheckNames"] if name not in external],
        )

    def test_no_python_test_hardcodes_the_complete_required_check_list(self):
        required = set(required_check_names(ROOT))
        hosted = set(hosted_check_names(ROOT))
        offenders: list[str] = []
        for path in sorted(TESTS.glob("*.py")):
            if path.resolve() == GUARD:
                continue
            for values in literal_sequences(path.read_text(encoding="utf-8")):
                value_set = set(values)
                if required.issubset(value_set) or hosted.issubset(value_set):
                    offenders.append(f"{path.name}: {sorted(value_set & (required | hosted))}")
                    break
        self.assertEqual(offenders, [], "derive required-check fixtures from governance/required-checks.json")

    def test_no_shell_test_hardcodes_the_complete_required_check_list(self):
        required = required_check_names(ROOT)
        offenders: list[str] = []
        for path in sorted(TESTS.glob("*.sh")):
            text = path.read_text(encoding="utf-8")
            for match in re.finditer(r"\[(?P<body>[^\[\]]*)\]", text):
                body = match.group("body")
                if body.count('"') + body.count("'") < len(required) * 2:
                    continue
                tokens = set(re.findall(r"[\"']([^\"']+)[\"']", body))
                if set(required).issubset(tokens):
                    offenders.append(path.name)
                    break
        self.assertEqual(offenders, [], "derive required-check fixtures from governance/required-checks.json")


if __name__ == "__main__":
    unittest.main()
