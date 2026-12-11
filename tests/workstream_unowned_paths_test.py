#!/usr/bin/env python3
"""Repository paths no workstream owns are reported before a ticket hits them."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


GOVERNANCE = load('workstream_unowned_paths_governance', 'scripts/governance_check.py')
WORKSTREAMS = {
    'application': {'ownedPaths': ['src/**', 'tests/**']},
    'infrastructure': {'ownedPaths': ['Dockerfile*', '.github/workflows/**']},
}
GOVERNANCE_PATHS = ['project/**', '.governance/**', 'AGENTS.md']


class UnownedRepositoryPathTests(unittest.TestCase):
    def run_check(self, files):
        report = GOVERNANCE.Report(Path(tempfile.gettempdir()))
        GOVERNANCE.check_unowned_repository_paths(files, WORKSTREAMS, GOVERNANCE_PATHS, report)
        return report

    def test_fully_owned_repository_is_silent(self):
        report = self.run_check(['src/app.py', 'tests/test_app.py', 'Dockerfile',
                                 '.github/workflows/ci.yml', 'project/ticket-001/intent.json',
                                 'AGENTS.md'])
        self.assertEqual(report.findings, [])

    def test_unowned_paths_warn_without_failing(self):
        report = self.run_check(['src/app.py', 'crates/core/lib.rs', 'schemas/a.json'])
        self.assertEqual([f.code for f in report.findings], ['GOV-WORKSTREAM-005'])
        finding = report.findings[0]
        self.assertEqual(finding.severity, 'warning')
        self.assertEqual(report.errors, 0)
        self.assertEqual(finding.paths, ['crates/core/lib.rs', 'schemas/a.json'])
        self.assertEqual(finding.evidence, {'unownedCount': 2})

    def test_paths_listed_are_bounded(self):
        report = self.run_check([f'examples/{index:03}.json' for index in range(50)])
        self.assertEqual(len(report.findings[0].paths), 20)
        self.assertEqual(report.findings[0].evidence, {'unownedCount': 50})


if __name__ == '__main__':
    unittest.main()
