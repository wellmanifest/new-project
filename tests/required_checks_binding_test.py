#!/usr/bin/env python3
"""Adoption binds required checks to the real repository on the first pass; disposable fixtures only."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


adopter = load("binding_adopter", ROOT / "scripts/create_adoption_lock.py")
SEED = (ROOT / "template/files/required-checks.template.json").read_bytes()
WORKFLOW = (ROOT / "template/files/new-project-governance.workflow.yml").read_bytes()


class RequiredChecksBindingTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def project(self, repository=None):
        payloads = {adopter.CHECKS_TARGET: SEED, ".github/workflows/new-project-governance.yml": WORKFLOW}
        output, diagnostics = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(diagnostics):
            adopter.project_inherited_required_checks(self.root, payloads, repository=repository)
        # Plan exports print JSON on stdout, so the projection must keep it clean.
        self.assertEqual(output.getvalue(), "")
        return json.loads(payloads[adopter.CHECKS_TARGET])["repository"], diagnostics.getvalue()

    def remote(self, url):
        subprocess.run(["git", "-C", str(self.root), "remote", "add", "origin", url], check=True)

    def test_existing_remote_binds_the_real_name_on_the_first_pass(self):
        self.remote("https://github.com/paxlet-com/willcore.git")
        self.assertEqual(self.project(), ("paxlet-com/willcore", ""))
        self.assertEqual(self.project("Paxlet-Com/WillCore")[0], "Paxlet-Com/WillCore")

    def test_explicit_repository_binds_before_the_remote_exists(self):
        self.assertEqual(self.project("paxlet-com/shellmux"), ("paxlet-com/shellmux", ""))

    def test_repository_disagreeing_with_origin_is_refused(self):
        self.remote("git@github.com:paxlet-com/willcore.git")
        with self.assertRaisesRegex(SystemExit, "disagrees with origin paxlet-com/willcore"):
            self.project("paxlet-com/other")

    def test_without_identity_the_placeholder_is_kept_and_reported(self):
        repository, output = self.project()
        self.assertEqual(repository, adopter.UNRESOLVED_ADOPTER)
        self.assertIn("UNBOUND .governance/required-checks.json keeps unresolved/adopter", output)
        self.assertIn("--repository OWNER/NAME", output)

    def test_daily_schedule_is_bound_on_install_and_upgrade(self):
        target = ".github/workflows/new-project-governance.yml"
        for repository, cron in (("example/alpha", b"5 4"), ("Example/BETA", b"50 4")):
            with self.subTest(repository=repository):
                payloads = {adopter.CHECKS_TARGET: SEED, target: WORKFLOW}
                adopter.project_inherited_required_checks(self.root, payloads, repository=repository)
                expected = WORKFLOW.replace(b'cron: "17 3 ', b'cron: "' + cron + b' ')
                self.assertNotEqual(expected, WORKFLOW)
                self.assertEqual(payloads[target], expected)
                self.assertEqual(expected.count(b"- cron:"), 1)
                # The next adoption starts with immutable source bytes and a
                # target-owned declaration. Only the cron may differ.
                declaration = payloads[adopter.CHECKS_TARGET]
                upgraded = {target: WORKFLOW, adopter.CHECKS_TARGET: declaration}
                adopter.project_inherited_required_checks(self.root, upgraded)
                self.assertEqual(upgraded, payloads)
                lock = json.loads(adopter.lock_content(
                    self.root, "1" * 40, "1.0.0", upgraded, {target}, "published"))
                self.assertEqual(lock["managedFiles"][target], hashlib.sha256(expected).hexdigest())

    def test_daily_schedule_preserves_legacy_and_unbound_sources(self):
        target = ".github/workflows/new-project-governance.yml"
        legacy = b"\n".join(line for line in WORKFLOW.split(b"\n") if b"spread-daily-v1" not in line)
        self.assertNotEqual(legacy, WORKFLOW)
        payloads = {target: legacy, adopter.CHECKS_TARGET: SEED}
        adopter.project_inherited_required_checks(self.root, payloads, repository="example/alpha")
        self.assertEqual(payloads[target], legacy)
        payloads = {target: WORKFLOW, adopter.CHECKS_TARGET: SEED}
        with redirect_stderr(io.StringIO()):
            adopter.project_inherited_required_checks(self.root, payloads)
        self.assertEqual(payloads[target], WORKFLOW)

    def test_daily_projection_rejects_an_ambiguous_marker_or_invalid_binding(self):
        project = adopter.governance_workflow_projection
        self.assertEqual(project(WORKFLOW, "EXAMPLE/alpha"), project(WORKFLOW, "example/ALPHA"))
        for broken in (WORKFLOW + WORKFLOW, WORKFLOW.replace(b"17 3 * * *", b"@daily")):
            with self.assertRaises(SystemExit):
                project(broken, "example/alpha")
        with self.assertRaises(SystemExit):
            project(WORKFLOW, "example/alpha\nother")

    def test_cli_rejects_a_malformed_or_placeholder_repository(self):
        for value in ("not-a-ref", "unresolved/adopter", "a/b/c"):
            with self.subTest(value=value), redirect_stdout(io.StringIO()), \
                    self.assertRaises(SystemExit) as raised, \
                    unittest.mock.patch("sys.stderr", io.StringIO()):
                adopter.main(["--target-root", str(self.root), "--source-revision", "0" * 40,
                              "--repository", value])
            self.assertEqual(raised.exception.code, 2)

    def test_compare_each_published_context_with_the_protected_profile(self):
        """Use explicit display names as an independent oracle for matrix jobs."""
        repository = "owner/product"
        self.remote(f"https://github.com/{repository}.git")
        versions = ("3.10", "3.11", "3.12", "3.13")
        tests = [f"test ({version})" for version in versions]
        governance = ["governance / enforce", "governance / remote lifecycle"]
        expected = tests + governance
        jobs = "".join(
            f"  py{index}:\n    name: {name}\n    runs-on: ubuntu-latest\n"
            "    steps:\n      - run: echo ok\n"
            for index, name in enumerate(tests)
        )
        payloads = {
            adopter.CHECKS_TARGET: SEED,
            ".github/workflows/ci.yml": ("on: pull_request\njobs:\n" + jobs).encode(),
            ".github/workflows/new-project-governance.yml": WORKFLOW,
        }
        adopter.project_inherited_required_checks(self.root, payloads, repository=repository)
        for path, body in payloads.items():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)

        registry = self.root / "registry.json"
        cases = [(expected, [], []), (["test", *governance], tests, ["test"]),
                 ([*expected, "build"], [], ["build"])]
        cases.extend(([job for job in expected if job != lost], [lost], []) for lost in expected)
        for directory in ("scripts", "packages/wellman/src/wellman/_bundled"):
            checker = load("profile_checker", ROOT / directory / "check_required_checks.py")
            for checks, missing, extra in cases:
                with self.subTest(directory=directory, missing=missing, extra=extra):
                    registry.write_text(json.dumps({
                        "repositories": {repository: {"required_checks": checks}},
                    }))
                    output = io.StringIO()
                    with redirect_stdout(output):
                        status = checker.main(["--root", str(self.root), "--registry", str(registry),
                                               "--format", "json"])
                    report = json.loads(output.getvalue())
                    self.assertEqual(report["workflowErrors"], [])
                    self.assertEqual(status, 1 if missing or extra else 0)
                    self.assertEqual(report["ok"], not (missing or extra))
                    pairs = {row["pair"] for row in report["drifts"]}
                    self.assertEqual(pairs, {"declaration->validator_registry",
                                             "workflow->validator_registry"} if missing or extra else set())
                    for row in report["drifts"]:
                        self.assertEqual(row["missingInRight"], missing)
                        self.assertEqual(row["extraInRight"], extra)
        for path, body in payloads.items():
            self.assertEqual((self.root / path).read_bytes(), body)

    def test_bind_each_static_matrix_job_and_exclude_push_only_build(self):
        ci = """name: CI
"on": [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ['3.10', '3.11', '3.12', '3.13']  # preserve version text
    steps:
    - uses: actions/checkout@v4
    - name: Set up ${{ matrix.python-version }}
      if: github.event_name == 'push'
      run: echo ok
  build:
    needs: test
    if: github.event_name == 'push' && (github.ref == 'refs/heads/main' || startsWith(github.ref, 'refs/tags/v'))
    runs-on: ubuntu-latest
    steps:
      - run: echo ok
"""
        source = ".github/workflows/ci.yml"
        payloads = {adopter.CHECKS_TARGET: SEED, source: ci.encode(),
                    ".github/workflows/new-project-governance.yml": WORKFLOW}
        adopter.project_inherited_required_checks(self.root, payloads, repository="owner/product")
        self.assertEqual(payloads[source], ci.encode())
        versions = [f"test ({version})" for version in ("3.10", "3.11", "3.12", "3.13")]
        published = json.loads(payloads[adopter.CHECKS_TARGET])["requiredChecks"]
        self.assertEqual([job["name"] for job in published if job["workflowFile"] == source], versions)
        self.assertCountEqual([job["name"] for job in published],
                              versions + ["governance / enforce", "governance / remote lifecycle"])
        workflow = self.root / source
        workflow.parent.mkdir(parents=True)
        workflow.write_bytes(payloads[source])
        for directory in ("scripts", "packages/wellman/src/wellman/_bundled"):
            with self.subTest(directory=directory):
                checker = load("matrix_checker", ROOT / directory / "check_required_checks.py")
                self.assertEqual(checker.workflow_job_names(workflow, self.root), versions)

    def test_require_proof_before_dropping_a_push_only_job(self):
        push = "github.event_name == 'push'"
        conditions = [
            (push, False),
            ("${{ " + push + " }} # release", False),
            (push + " && (github.ref == 'refs/heads/main' || startsWith(github.ref, 'refs/tags/v'))", False),
            (push + " || github.event_name == 'pull_request'", True),
            (push + " && (true) || (github.event_name == 'pull_request')", True),
            (push + "\n      || github.event_name == 'pull_request'", True),
            ("${{ " + push + " }} || ${{ true }}", True),
            ("github.event.action != 'closed'", True),
            ("always()", True),
        ]
        for condition, keep in conditions:
            with self.subTest(condition=condition):
                self.assert_contexts("    if: " + condition, ["test"] if keep else [])
        self.assert_contexts("    steps:\n      - run: echo ok\n        if: " + push, ["test"])

    def assert_contexts(self, fields, expected):
        path = self.root / ".github/workflows/ci.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "on: pull_request\njobs:\n  test:\n" + fields + "\n"
        path.write_text(text)
        generator = load("matrix_generator", ROOT / "scripts/generate_required_checks.py")
        checker = load("matrix_checker", ROOT / "scripts/check_required_checks.py")
        for resolver in (lambda: generator.resolved_checks_text(text, {}, []),
                         lambda: checker.workflow_job_names(path, self.root)):
            if expected is None:
                with self.assertRaises(SystemExit):
                    resolver()
            else:
                self.assertEqual(resolver(), expected)

    def test_static_matrix_block_list_and_preserved_display_text(self):
        self.assert_contexts("    strategy:\n      fail-fast: false\n      matrix:\n"
                             "        os:\n          - linux\n          - 'windows-2025'",
                             ["test (linux)", "test (windows-2025)"])
        self.assert_contexts('    strategy:\n      matrix:\n        python: ["3.10", "3.1",]',
                             ["test (3.10)", "test (3.1)"])

    def test_matrix_explicit_display_name_must_reference_the_single_axis(self):
        strategy = "    strategy:\n      matrix:\n        python-version: ['3.10', '3.11']"
        self.assert_contexts("    name: Python ${{ matrix.python-version }} on Linux\n" + strategy,
                             ["Python 3.10 on Linux", "Python 3.11 on Linux"])
        for name in ("unit", "${{ matrix.unknown }}", "${{ matrix.python-version }} ${{ inputs.name }}"):
            with self.subTest(name=name):
                self.assert_contexts("    name: " + name + "\n" + strategy, None)

    def test_matrix_maximum_and_flow_mapping_refusal(self):
        values = [f"os{i}" for i in range(256)]
        self.assert_contexts("    strategy:\n      matrix:\n        os: [" + ", ".join(values) + "]",
                             [f"test ({value})" for value in values])
        self.assert_contexts("      strategy:\n        matrix:\n          os: [linux]", ["test (linux)"])
        self.assert_contexts("    runs-on: ubuntu-latest\n  build: {strategy: {matrix: {os: [linux]}}}", None)
        self.assert_contexts("    strategy:\n      matrix:\n        os: [linux]\n"
                             "  build:\n    name: test (linux)", None)

    def test_ambiguous_matrix_is_never_reduced_to_a_single_check(self):
        strategy = "    strategy:\n      matrix:\n        "
        for fields in (
            "    strategy: {matrix: {os: [linux]}}",
            "    strategy:\n      matrix: ${{ fromJSON(inputs.axes) }}",
            "    strategy:\n      matrix: *dynamic",
            "    'strategy': {matrix: {os: [linux]}}",
            strategy + "os: []", strategy + "os: ['linux', linux]",
            strategy + "os: [${{ inputs.os }}]", strategy + "os: [true, false]",
            strategy + "version: [3.10, 3.11]", strategy + "os: [a, *b]",
            strategy + "os: [a, b]\n        <<: *data",
            strategy + "os: [a, b]\n        version: ['3.10']",
            strategy + "os: [a]\n        os: [b]",
            strategy + "os: [a]\n        exclude: [{os: a}]",
            strategy + "include: [a, b]", strategy + "os: [\"foo\"#suffix]", strategy + "os: [a]\n      matrix:\n        os: [b]",
            strategy + "os: [a]\n    name: ${{ inputs.name }}",
            strategy + "os: [" + ", ".join(f"os{i}" for i in range(257)) + "]",
            "    if: github.event_name == 'push'\n    if: always()",
        ):
            with self.subTest(fields=fields[:90]):
                self.assert_contexts(fields, None)

    def test_refused_matrix_preserves_the_existing_declaration(self):
        self.remote("https://github.com/owner/product.git")
        generator = load("matrix_generator", ROOT / "scripts/generate_required_checks.py")
        source = self.root / ".github/workflows/product.yml"
        source.parent.mkdir(parents=True)
        source.write_text("on: pull_request\njobs:\n  test:\n    strategy:\n"
                          "      matrix:\n        os: [a, b]\n        exclude: [{os: b}]\n")
        target = self.root / adopter.CHECKS_TARGET
        target.parent.mkdir(parents=True)
        target.write_bytes(SEED)
        with self.assertRaises(SystemExit):
            generator.inspect_declaration(self.root, write=True)
        self.assertEqual(target.read_bytes(), SEED)

    def test_gate_states_the_deterministic_remedy(self):
        checkers = [load(f"binding_checker_{index}", ROOT / path) for index, path in enumerate((
            "scripts/check_required_checks.py", "packages/wellman/src/wellman/_bundled/check_required_checks.py"))]
        source = self.root / "required-checks.json"
        source.write_bytes(SEED)
        for remote, expected in ((None, "no origin remote detected; add it or pass --repository OWNER/NAME"),
                                 ("https://github.com/paxlet-com/willenvs.git",
                                  "detected 'paxlet-com/willenvs'; rerun the managed updater")):
            if remote:
                self.remote(remote)
            for checker in checkers:
                with self.subTest(remote=remote, checker=checker.__name__):
                    message = checker.check_instance_identity(self.root, json.loads(SEED), source)[0]
                    self.assertIn(expected, message)
                    self.assertIn("create_adoption_lock.py --target-root . --source-revision", message)


class WorkflowEventBindingTest(unittest.TestCase):
    def test_only_the_actual_pr_event_and_its_types_classify_checks(self):
        cases = [
            ('on: pull_request', True),
            ('on: [push, pull_request]', True),
            ("'on': ['push', 'pull_request'] # comment", True),
            ('on:\n  - push\n  - pull_request', True),
            ('on:\n- push\n- pull_request', True),
            ('on:\n  pull_request:\n  issues:\n    types: [closed]', True),
            ('on:\n  issues:\n    types: [closed]\n  pull_request:', True),
            ('on:\n  pull_request:\n    paths:\n      - "types: [closed]"', True),
            ('on: pull_request # types: [closed]', True),
            ('on: push\n# pull_request', False),
            ('name: pull_request\non: push', False),
            ('on: pull_request_target', False),
            ('on: [push, pull_request_review]', False),
            ('on:\n  pull_request:\n    types: [closed]', False),
            ('on:\n  pull_request:\n    types: ["closed"]', False),
            ("on:\n  pull_request:\n    types:\n      - 'closed'", False),
            ('on:\n  pull_request:\n    types:\n    - closed', False),
            ('on:\n  pull_request:\n    types: [closed]\n  issues:\n    types: [opened]', False),
            ('on:\n  pull_request:\n    types: [closed] # opened\n# types: [opened]', False),
            ('on:\n  pull_request:\n    types: [closed, synchronize]', True),
            ('on:\n  pull_request:\n    types:\n      - closed\n      - opened', True),
            ('on:\n  pull_request:\n    types: [closed, labeled]', True),
            ('env: {MESSAGE: "closed # payload"}\non: pull_request', True),
            ("name: 'PR workflow'\non: push", False),
        ]
        for location in ('scripts/generate_required_checks.py',
                         'packages/wellman/src/wellman/_bundled/generate_required_checks.py'):
            module = load('event_binding_' + location.split('/')[0], ROOT / location)
            for trigger, expected in cases:
                with self.subTest(module=location, trigger=trigger):
                    text = trigger + '\njobs:\n  test:\n    runs-on: ubuntu-latest\n'
                    self.assertIs(module.pull_request_gating(text), expected)
                    self.assertEqual(module.published_checks_text(text, []), ['test'] if expected else [])

    def test_ambiguous_or_unsupported_trigger_shapes_refuse(self):
        for location in ('scripts/generate_required_checks.py',
                         'packages/wellman/src/wellman/_bundled/generate_required_checks.py'):
            module = load('event_refusal_' + location.split('/')[0], ROOT / location)
            for trigger in ('on: {pull_request: {types: [closed]}}',
                            'on: *events', 'on: [pull_request',
                            'on: pull_request\non: push',
                            'on:\n  pull_request:\n  pull_request:',
                            'on:\n  pull_request:\n    types: closed',
                            'on:\n  pull_request:\n    types: []',
                            'on:\n  pull_request:\n    types: [closed]\n    types: [opened]'):
                with self.subTest(module=location, trigger=trigger), self.assertRaises(SystemExit):
                    module.pull_request_gating(trigger + '\njobs:\n  test:\n    runs-on: ubuntu-latest\n')

    def test_multiline_metadata_cannot_invent_a_trigger(self):
        # Each metadata payload is valid YAML. Its real event is push; the
        # literal reader must refuse the unsupported boundaries/key escape.
        cases = [
            "name: 'multi\non: pull_request\nfoo: end'\n\"\\u006fn\": push",
            "env: {MSG: 'multi\non: pull_request\nfoo: end'}\n\"\\u006fn\": push",
            '"\\u006fn": pull_request',
        ]
        for location in ('scripts/generate_required_checks.py',
                         'packages/wellman/src/wellman/_bundled/generate_required_checks.py'):
            module = load('metadata_refusal_' + location.split('/')[0], ROOT / location)
            for trigger in cases:
                with self.subTest(module=location, trigger=trigger), self.assertRaises(SystemExit):
                    module.pull_request_gating(trigger + '\njobs:\n  test:\n    runs-on: ubuntu-latest\n')

    def test_cli_refusal_preserves_the_existing_declaration(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin',
                            'https://github.com/owner/product.git'], check=True)
            workflow = root / '.github/workflows/ci.yml'
            workflow.parent.mkdir(parents=True)
            workflow.write_text('on: {pull_request: {types: [closed]}}\njobs:\n  test:\n    runs-on: ubuntu-latest\n')
            declaration = root / '.governance/required-checks.json'
            declaration.parent.mkdir()
            declaration.write_bytes(SEED)
            for location in ('scripts/generate_required_checks.py',
                             'packages/wellman/src/wellman/_bundled/generate_required_checks.py'):
                result = subprocess.run([sys.executable, str(ROOT / location), '--write',
                                         '--format', 'json', str(root)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('Traceback', result.stderr)
                self.assertEqual(declaration.read_bytes(), SEED)


if __name__ == "__main__":
    unittest.main()
