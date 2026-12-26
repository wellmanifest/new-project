#!/usr/bin/env python3

from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "governance" / "semver.lock.json"
STANDARD_PACKS_PATH = ROOT / "governance" / "standard-packs.json"


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SemVerAdoptionTest(unittest.TestCase):
    def test_semver_lock_binds_published_artifacts(self):
        self.assertTrue(LOCK_PATH.is_file(), f"missing {LOCK_PATH}")
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        self.assertEqual(lock["schema"], "new-project.semver-lock/v1")
        self.assertEqual(lock["dependency"]["id"], "wellmanifest/semver")
        self.assertEqual(lock["dependency"]["version"], "0.2.1")

        for artifact in lock["artifacts"]:
            path = ROOT / artifact["packageSourcePath"]
            self.assertTrue(path.is_file(), f"missing artifact: {path}")
            expected = artifact["sourceSha256"]
            self.assertEqual(
                sha256(path),
                expected,
                f"digest mismatch for {artifact['packageSourcePath']}",
            )

    def test_vendored_copy_is_complete_and_uses_the_canonical_host(self):
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        locked = {artifact["packageSourcePath"] for artifact in lock["artifacts"]}
        vendored = [p for p in (ROOT / "subprojects/semver").rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts]
        self.assertEqual({p.relative_to(ROOT).as_posix() for p in vendored}, locked)
        for path in vendored:
            self.assertNotIn("wellmanifest.dev", path.read_text(encoding="utf-8"), path.name)

    def test_standard_packs_declares_semver_and_embedded_fleet_profile(self):
        self.assertTrue(STANDARD_PACKS_PATH.is_file(), f"missing {STANDARD_PACKS_PATH}")
        packs_data = json.loads(STANDARD_PACKS_PATH.read_text(encoding="utf-8"))
        pack_ids = {p["id"] for p in packs_data["packs"]}
        self.assertIn("wellmanifest/semver", pack_ids)

        self.assertIn("embedded-fleet", packs_data["profiles"])
        fleet_reqs = {r["id"] for r in packs_data["profiles"]["embedded-fleet"]["requirements"]}
        self.assertIn("wellmanifest/semver", fleet_reqs)

    def test_conformance_script_runs(self):
        conformance_script = ROOT / "subprojects" / "semver" / "operations" / "conformance.py"
        self.assertTrue(conformance_script.is_file())
        result = subprocess.run(
            [sys.executable, str(conformance_script), "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Wellmanifest SemVer offline conformance checker", result.stdout)

    def test_vendored_dsl_manifest_has_pinned_schema_and_real_digests(self):
        manifest = json.loads((ROOT / "subprojects/semver/dsl-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "wellmanifest.dsl/manifest/v1")
        self.assertEqual(
            manifest["$schema"],
            "https://raw.githubusercontent.com/wellmanifest/dsl/c9b44856168e80a0738342d0551c0f2ff64012c2/schemas/dsl-manifest.schema.json",
        )
        self.assertEqual(manifest["status"], "stable")
        for artifact in manifest["artifacts"]:
            digest = artifact["digest"]
            self.assertTrue(digest.startswith("sha256:") and len(digest) == 71, artifact["path"])

    def test_vendored_files_keep_their_source_paths(self):
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        for artifact in lock["artifacts"]:
            self.assertEqual(artifact["packageSourcePath"], "subprojects/semver/" + artifact["sourcePath"])

    def test_vendored_dsl_manifest_names_only_vendored_files(self):
        vendored = ROOT / "subprojects/semver"
        manifest = json.loads((vendored / "dsl-manifest.json").read_text(encoding="utf-8"))
        self.assertTrue((vendored / manifest["source"]["path"]).is_file())
        for artifact in manifest["artifacts"]:
            self.assertEqual("sha256:" + sha256(vendored / artifact["path"]), artifact["digest"], artifact["path"])
        for example in manifest["conformance"]["validExamples"] + manifest["conformance"]["invalidExamples"]:
            self.assertTrue((vendored / example).is_file(), example)


if __name__ == "__main__":
    unittest.main()
