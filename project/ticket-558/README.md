# Ticket 558: Prepare immutable release 0.20.181 for verified merged pending-delta clearing

- **ID**: ticket-558
- **Owner**: antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-22

## Goal and scope

Tracking Planfile ticket: `NP-095` (deduplicated consumer dependency for `semcod/gitev:PLF-009` and `subactor/onedev-agent` `PLF-36328`/`PLF-36331`/`PLF-36335`/`PLF-36336`).

Prepare immutable patch release `0.20.181` across `VERSION`, `CHANGELOG.md`, `docs/STANDARD_UPGRADE.md`, `governance/manifest.default.json`, `governance/manifest.hub.json`, and `packages/wellman/pyproject.toml`, bundling merged fixes `#810` (`ticket-553`), `#811` (`ticket-554`), `#812` (`ticket-555`), and `#813` (`ticket-556`).

## Acceptance criteria

- [x] AC-01: `VERSION`, both governance manifests, and `packages/wellman/pyproject.toml` expose `0.20.181`, and `CHANGELOG.md` plus `docs/STANDARD_UPGRADE.md` document `#810`–`#813`.
- [x] AC-02: `tests/version-parity.test.sh`, `tests/standard_release_workflow_test.py`, `tests/work_start_test.py`, and `./project/governance-check.sh --base main` pass cleanly.

## Tracking boundary

This directory stores only the bounded intent and acceptance criteria for `ticket-558`.
