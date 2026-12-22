#!/usr/bin/env python3
"""Tests for pairwise required-checks drift detection across all 4 sources."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_required_checks as crc
from required_check_fixture import declaration, hosted_check_names, required_check_names


class RequiredChecksDriftTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="required-checks-drift-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        (self.root / "governance").mkdir(parents=True)
        (self.root / ".github" / "workflows").mkdir(parents=True)
        self.source = self.root / "governance" / "required-checks.json"
        self.workflow = self.root / ".github" / "workflows" / "ci.yml"
        self.registry = self.root / "direct-pr-registry.json"
        self.ruleset = self.root / "main-governance-protection.json"

        self.declared = required_check_names(ROOT)
        self.hosted = hosted_check_names(ROOT)
        self.external = [
            item["name"]
            for item in declaration(ROOT).get("externalChecks", [])
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        ]

        self.write_all(
            repo="owner/demo",
            declaration=list(self.declared),
            external=list(self.external),
            workflow_jobs=list(self.hosted),
            registry_checks=list(self.declared),
            ruleset_checks=list(self.declared),
        )

    def write_all(
        self,
        *,
        repo: str,
        declaration: list[str],
        external: list[str],
        workflow_jobs: list[str],
        registry_checks: list[str],
        ruleset_checks: list[str],
    ) -> None:
        self.source.write_text(json.dumps({
            "schema": crc.SCHEMA,
            "version": 1,
            "repository": repo,
            "workflowFile": ".github/workflows/ci.yml",
            "requiredCheckNames": declaration,
            "externalChecks": [{"name": name, "provider": "onedev"} for name in external],
        }), encoding="utf-8")
        wf_lines = ["name: ci", "on: pull_request", "jobs:"]
        for idx, name in enumerate(workflow_jobs):
            wf_lines.extend([f"  job_{idx}:", f"    name: {name}", "    runs-on: ubuntu-latest"])
        self.workflow.write_text("\n".join(wf_lines) + "\n", encoding="utf-8")
        self.registry.write_text(json.dumps({
            "repositories": {repo: {"required_checks": registry_checks}}
        }), encoding="utf-8")
        self.ruleset.write_text(json.dumps({
            "name": "main-governance-protection",
            "rules": [{
                "type": "required_status_checks",
                "parameters": {
                    "required_status_checks": [{"context": ctx} for ctx in ruleset_checks]
                },
            }],
        }), encoding="utf-8")

    def run_cli(self, *extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "check_required_checks.py"),
                "--root", str(self.root),
                "--registry", str(self.registry),
                "--ruleset", str(self.ruleset),
                *extra,
            ],
            capture_output=True, text=True, check=False,
        )

    def test_aligned_four_sources_pass(self) -> None:
        proc = self.run_cli("--format", "json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["schema"], crc.DRIFT_REPORT_SCHEMA)
        self.assertEqual(report["repository"], "owner/demo")
        self.assertTrue(report["ok"])
        self.assertEqual(report["drifts"], [])
        self.assertEqual(
            sorted(report["sources"]),
            ["declaration", "github_ruleset", "validator_registry", "workflow"],
        )

    def test_drift_between_any_pair_names_repository_checks_and_owners(self) -> None:
        missing_hosted = self.hosted[-1]
        missing_external = self.external[0]
        cases = [
            (
                "workflow_drift",
                dict(
                    declaration=list(self.declared),
                    workflow_jobs=self.hosted[:-1],
                    registry_checks=list(self.declared),
                    ruleset_checks=list(self.declared),
                ),
                "declaration->workflow",
                missing_hosted,
                "repository-ci",
            ),
            (
                "registry_drift",
                dict(
                    declaration=list(self.declared),
                    workflow_jobs=list(self.hosted),
                    registry_checks=[name for name in self.declared if name != missing_hosted],
                    ruleset_checks=list(self.declared),
                ),
                "declaration->validator_registry",
                missing_hosted,
                "subactor/validator-agent",
            ),
            (
                "ruleset_drift",
                dict(
                    declaration=list(self.declared),
                    workflow_jobs=list(self.hosted),
                    registry_checks=list(self.declared),
                    ruleset_checks=[name for name in self.declared if name != missing_external] + ["stale-check"],
                ),
                "declaration->github_ruleset",
                missing_external,
                "github-repository-admin",
            ),
        ]
        for label, cfg, expected_pair, expected_check, expected_owner in cases:
            with self.subTest(label=label):
                self.write_all(repo="owner/demo", external=list(self.external), **cfg)
                proc = self.run_cli("--format", "json")
                self.assertEqual(proc.returncode, 1)
                report = json.loads(proc.stdout)
                self.assertFalse(report["ok"])
                pair_hit = next(d for d in report["drifts"] if d["pair"] == expected_pair)
                self.assertEqual(pair_hit["repository"], "owner/demo")
                self.assertIn(expected_check, pair_hit["missingInRight"] + pair_hit["extraInRight"])
                self.assertIn(expected_owner, pair_hit["repairOwners"])
                self.assertEqual(pair_hit["runbook"], crc.RUNBOOK_PATH)

                text_proc = self.run_cli("--format", "text")
                self.assertEqual(text_proc.returncode, 1)
                self.assertIn("owner/demo", text_proc.stderr)
                self.assertIn(expected_owner, text_proc.stderr)

    def test_bundled_copy_matches_and_runbook_has_canonical_sections(self) -> None:
        bundled = ROOT / "packages" / "wellman" / "src" / "wellman" / "_bundled" / "check_required_checks.py"
        self.assertEqual(bundled.read_bytes(), (ROOT / "scripts" / "check_required_checks.py").read_bytes())
        runbook = (ROOT / "error" / "GOV-REQUIRED-CHECKS.md").read_text(encoding="utf-8")
        for section in ("## Situation", "## Meaning", "## Safe resolution", "## Verification", "## Do not", "## Related rules"):
            self.assertIn(section, runbook)


if __name__ == "__main__":
    unittest.main()
