# Ticket 561: Clear verified merged released overlap paths and prepare 0.20.182

- **ID**: ticket-561
- **Owner**: antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-22

## Goal and scope

Tracking Planfile ticket: `NP-096` (`dedupe:new-project-worktree-overlap-merged-released-parity`).

Port fail-closed verified-merged-released path clearing from `scripts/work_start_check.py` (`ticket-553`) into `scripts/worktree_overlap_check.py` without circular imports, add full regression coverage in `tests/worktree-overlap-merged-released.test.py`, wire into `tests/worktree-overlap.test.sh`, update `error/GOV-WORKTREE-OVERLAP.md` and `docs/STANDARD_UPGRADE.md`, and atomically bump release carriers to `0.20.182` (bundling `#815` and `#816`).

## Acceptance criteria

- [x] AC-01: `scripts/worktree_overlap_check.py` clears covered paths for clean canonical linked worktrees with a canonical released lease, verified non-cancelled merged terminal receipt, and identical tree/index/filesystem bytes inside `allowedPaths`, with TOCTOU revalidation, and still fails closed on any drift or mismatch.
- [x] AC-02: `tests/worktree-overlap-merged-released.test.py` and `bash tests/worktree-overlap.test.sh` pass, and live read-only smoke verification on `subactor/onedev-agent:ticket-1219` clears `config/repositories.toml`.
- [x] AC-03: `VERSION`, `governance/manifest.default.json`, `governance/manifest.hub.json`, `packages/wellman/pyproject.toml`, `CHANGELOG.md`, `docs/STANDARD_UPGRADE.md`, and `error/GOV-WORKTREE-OVERLAP.md` reflect `0.20.182` and pass version parity, release workflow, and governance gates.

## Tracking boundary

This directory stores only the bounded intent and acceptance criteria for `ticket-561`.
