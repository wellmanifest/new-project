"""The default manifest must route every standard artifact to exactly one workstream.

Two governed findings demand files in paths that nobody owns, which makes them
unfixable: `GOV-LOGS-MISSING` wants `errors/README.md`, `GOV-PLANFILE-SYNC-002`
wants `integrations.github.sync.enqueue_on_done` in `.planfile/*.planfile.yaml`.
A ticket that tries to write either file dies on `GOV-WORKSTREAM-003` first.
"""

from __future__ import annotations

import fnmatch
import json
from pathlib import Path

DEFAULT_MANIFEST = Path(__file__).resolve().parents[1] / "governance" / "manifest.default.json"

STANDARD_ARTIFACTS = (
    "errors/README.md",
    ".planfile/github.planfile.yaml",
    ".planfile/config.yaml",
)


def _owned_paths() -> list[tuple[str, str]]:
    manifest = json.loads(DEFAULT_MANIFEST.read_text())
    workstreams = manifest["coordination"]["workstreams"]
    return [(name, pattern)
            for name, spec in workstreams.items()
            for pattern in spec.get("ownedPaths", [])]


def _owners(path: str) -> list[str]:
    return sorted({name for name, pattern in _owned_paths() if fnmatch.fnmatchcase(path, pattern)})


def test_every_standard_artifact_has_a_workstream_owner():
    for artifact in STANDARD_ARTIFACTS:
        assert _owners(artifact) == ["governance"], (
            f"{artifact} must be owned by governance alone, got {_owners(artifact)}")


def test_a_standard_artifact_is_never_claimed_twice():
    for artifact in STANDARD_ARTIFACTS:
        assert len(_owners(artifact)) == 1, f"{artifact} is owned by {_owners(artifact)}"


def test_sprint_files_stay_with_infrastructure():
    """A repository that declares sprints must still be able to route them away from governance."""
    manifest = json.loads(DEFAULT_MANIFEST.read_text())
    governance = manifest["coordination"]["workstreams"]["governance"]["ownedPaths"]
    # governance owns the integration documents, not the sprint state
    assert not any(pattern.startswith(".planfile/sprints") for pattern in governance)


def test_prune_remediation_names_the_command():
    """GOV-WORKTREE-OVERLAP-003 pointed at 'repository metadata' instead of the fix."""
    source = (DEFAULT_MANIFEST.parents[1] / "scripts" / "worktree_overlap_check.py").read_text()
    assert "git worktree prune" in source
    assert "Repair repository metadata or narrow --workspace-root." not in source
