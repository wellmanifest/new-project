"""#715: a first adoption binds pre-existing container files it must pin."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import governance_check as gate  # noqa: E402

REVISION = "b7d2de9ad8d1e993262d99cd92d89dfede23a116"


class InitialAdoptionContainerBindingsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="container-bindings-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "fixture")
        for name, text in (("Dockerfile", "FROM python:3.13-slim\n"),
                           ("compose.yml", "services:\n  app:\n    build: .\n"),
                           ("setup.py", "print('product')\n"),
                           (".governance/delivery-events.jsonl", '{"event":"published"}\n')):
            self.write(name, text)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")
        self.manifest = {"docker": {"required": False,
                                    "dockerfiles": ["Dockerfile", "Dockerfile.e2e", "setup.py"],
                                    "composeFiles": ["compose.yml", "compose.e2e.yml", "../compose.yml"]}}

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.root, check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def intent(self, workstream: str = "governance", from_revision=None) -> dict:
        return {"workstream": workstream, "delivery": {
            "acceptedBaseSha": self.base,
            "standardAdoption": {"sourceRepository": "wellmanifest/new-project",
                                 "fromRevision": from_revision, "toRevision": REVISION}}}

    def test_committed_declared_container_files_are_bound_without_docker_required(self) -> None:
        self.assertEqual(gate.initial_adoption_container_paths(self.root, self.base, self.manifest),
                         {"Dockerfile", "compose.yml"})

    def test_product_source_uncommitted_and_unsafe_names_are_not_bound(self) -> None:
        self.write("Dockerfile.e2e", "FROM busybox\n")  # declared but not in the base
        paths = gate.initial_adoption_container_paths(self.root, self.base, self.manifest)
        self.assertNotIn("setup.py", paths)
        self.assertNotIn("Dockerfile.e2e", paths)
        self.assertNotIn("../compose.yml", paths)

    def test_base_with_native_governance_binds_nothing(self) -> None:
        self.write(".governance/manifest.lock.json", "{}\n")
        self.git("add", ".governance/manifest.lock.json")
        self.git("commit", "-q", "-m", "native lock")
        base = self.git("rev-parse", "HEAD")
        self.assertEqual(gate.initial_adoption_container_paths(self.root, base, self.manifest), set())
        with self.assertRaises(subprocess.CalledProcessError):
            gate.initial_adoption_container_paths(self.root, "f" * 40, self.manifest)
        intent = self.intent()
        intent["delivery"]["acceptedBaseSha"] = "f" * 40
        self.assertNotIn("Dockerfile", gate.atomic_adoption_binding_paths(self.root, self.manifest, intent))

    def test_only_an_initial_governance_adoption_receives_the_bindings(self) -> None:
        self.assertTrue({"Dockerfile", "compose.yml"}
                        <= gate.atomic_adoption_binding_paths(self.root, self.manifest, self.intent()))
        for intent in (self.intent(workstream="application"), self.intent(from_revision="a" * 40)):
            with self.subTest(intent=intent["workstream"]):
                self.assertNotIn("Dockerfile",
                                 gate.atomic_adoption_binding_paths(self.root, self.manifest, intent))


if __name__ == "__main__":
    unittest.main()
