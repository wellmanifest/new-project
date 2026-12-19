#!/usr/bin/env python3
"""Public CLI checks for the existing protected OneDev context and hosted jobs."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from required_check_fixture import (
    declaration,
    external_check_names,
    hosted_check_names,
    workflow_yaml,
)

ROOT = Path(__file__).resolve().parents[1]
CHECKERS = [ROOT / 'scripts/check_required_checks.py',
            ROOT / 'packages/wellman/src/wellman/_bundled/check_required_checks.py']
DECLARATION = declaration(ROOT)
EXTERNAL_NAMES = external_check_names(ROOT)
EXTERNAL_NAME = next(iter(EXTERNAL_NAMES))
EXTERNAL = next(
    copy.deepcopy(item)
    for item in DECLARATION['externalChecks']
    if item['name'] == EXTERNAL_NAME
)
HOSTED_CHECKS = hosted_check_names(ROOT)
BASE_DOCUMENT = {
    key: copy.deepcopy(DECLARATION[key])
    for key in (
        'schema',
        'version',
        'repository',
        'workflowFile',
        'requiredCheckNames',
        'externalChecks',
    )
}
WORKFLOW = workflow_yaml(HOSTED_CHECKS, trigger='on: [push]')


class ExternalCheckTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        subprocess.run(['git', '-C', str(self.root), 'remote', 'add', 'origin',
                        'git@github.com:wellmanifest/new-project.git'], check=True)
        self.source = self.root / 'governance/required-checks.json'
        self.source.parent.mkdir()
        self.workflow = self.root / '.github/workflows/ci.yml'
        self.workflow.parent.mkdir(parents=True)
        self.workflow.write_text(WORKFLOW)
        self.document = copy.deepcopy(BASE_DOCUMENT)

    def run_checker(self, checker, *extra):
        self.source.write_text(json.dumps(self.document))
        return subprocess.run([sys.executable, str(checker), '--root', str(self.root),
                               '--source', str(self.source), *extra], cwd=self.root,
                              env=os.environ.copy(), capture_output=True, text=True)

    def assert_result(self, success, *extra):
        for checker in CHECKERS:
            with self.subTest(checker=checker.relative_to(ROOT).as_posix()):
                result = self.run_checker(checker, *extra)
                if success:
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                else:
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_explicit_onedev_and_both_hosted_jobs_are_valid(self):
        self.assert_result(True)

    def test_single_workflow_override_keeps_external_binding(self):
        self.assert_result(True, '--workflow', str(self.workflow))

    def test_existing_hosted_only_declaration_is_unchanged(self):
        self.document.pop('externalChecks')
        self.document['requiredCheckNames'].remove(EXTERNAL_NAME)
        self.assert_result(True)

    def test_missing_external_binding_is_not_inferred(self):
        self.document.pop('externalChecks')
        self.assert_result(False)

    def test_missing_windows_job_is_still_refused(self):
        self.workflow.write_text(workflow_yaml(HOSTED_CHECKS[:-1], trigger='on: [push]'))
        self.assert_result(False)

    def test_omitted_hosted_requirement_is_still_refused(self):
        self.document['requiredCheckNames'].remove(HOSTED_CHECKS[-1])
        self.assert_result(False)

    def test_a_hosted_job_cannot_masquerade_as_external(self):
        self.document['externalChecks'] = [{'name': HOSTED_CHECKS[-1], 'provider': 'onedev'}]
        self.assert_result(False)

    def test_unknown_provider_is_refused(self):
        self.document['externalChecks'][0]['provider'] = 'untrusted'
        self.assert_result(False)

    def test_external_context_must_remain_a_required_check(self):
        self.document['requiredCheckNames'].remove(EXTERNAL_NAME)
        self.assert_result(False)

    def test_duplicate_external_bindings_are_refused(self):
        self.document['externalChecks'].append(copy.deepcopy(EXTERNAL))
        self.assert_result(False)

    def test_duplicate_required_external_names_are_refused(self):
        self.document['requiredCheckNames'].append(EXTERNAL_NAME)
        self.assert_result(False)

    def test_malformed_or_open_ended_bindings_are_refused(self):
        for value in [None, {}, 'onedev', [None], [EXTERNAL_NAME],
                      [{'name': EXTERNAL_NAME}],
                      [{**EXTERNAL, 'workflowFile': '.github/workflows/ci.yml'}]]:
            with self.subTest(value=value):
                self.document['externalChecks'] = value
                self.assert_result(False)

    def test_external_declaration_does_not_hide_undeclared_hosted_jobs(self):
        self.document['requiredCheckNames'] = [EXTERNAL_NAME]
        self.assert_result(False)

    def test_a_workflow_cannot_publish_the_external_context(self):
        self.workflow.write_text(WORKFLOW + f'''  bridge:
    name: {EXTERNAL_NAME}
    runs-on: ubuntu-latest
    steps:
      - run: true
''')
        self.assert_result(False)

    def host_findings(self):
        self.source.write_text(json.dumps(self.document))
        contract = {'hosts': [], 'anomalyChecks': {'maxInstructionBytes': 1024, 'requiredTerms': [],
                    'contradictions': [], 'ci': {'requiredChecksCandidates':
                                                ['governance/required-checks.json']}}}
        for index, checker in enumerate(CHECKERS):
            path = checker.with_name('agent_host_check.py')
            spec = importlib.util.spec_from_file_location(f'external_host_{index}', path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            yield module.check_guidance_anomalies(self.root, contract)

    def test_host_anomaly_audit_accepts_the_same_closed_binding(self):
        for findings in self.host_findings():
            self.assertEqual(findings, [])

    def test_host_anomaly_audit_refuses_unknown_external_producer(self):
        self.document['externalChecks'][0]['provider'] = 'untrusted'
        for findings in self.host_findings():
            self.assertTrue(any(f.code == 'GOV-AGENT-HOST-004' for f in findings))

    def test_host_anomaly_audit_still_requires_the_windows_job(self):
        self.workflow.write_text(workflow_yaml(HOSTED_CHECKS[:-1], trigger='on: [push]'))
        for findings in self.host_findings():
            self.assertTrue(any(f.code == 'GOV-AGENT-HOST-004' for f in findings))

    def test_schema_accepts_the_supported_external_declaration(self):
        import jsonschema
        schema = json.loads((ROOT / 'governance/required-checks.schema.json').read_text())
        jsonschema.validate(self.document, schema)

    def test_schema_keeps_external_producer_and_shape_closed(self):
        import jsonschema
        schema = json.loads((ROOT / 'governance/required-checks.schema.json').read_text())
        for bindings in [[{**EXTERNAL, 'provider': 'untrusted'}],
                         [{**EXTERNAL, 'name': HOSTED_CHECKS[-1]}],
                         [{**EXTERNAL, 'extra': True}], [EXTERNAL, EXTERNAL]]:
            with self.subTest(bindings=bindings):
                self.document['externalChecks'] = bindings
                with self.assertRaises(jsonschema.ValidationError):
                    jsonschema.validate(self.document, schema)


if __name__ == '__main__':
    unittest.main()
