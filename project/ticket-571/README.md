# Ticket 571: Add fail-closed read-only merge readiness check over statusCheckRollup (NP-064)

- **ID**: ticket-571
- **Planfile**: NP-064 (upstream `#739`)
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-22

## Goal and scope

Private repositories on GitHub free plans refuse branch protection, which allowed PRs to merge while `governance / enforce` or other checks were failing/pending.

This ticket adds a dependency-free, **read-only** evaluator `scripts/merge_readiness_check.py` (never executes `gh pr merge` or `gh pr review`; always emits `grantsAuthority: false`) that checks `statusCheckRollup`, `state`, `isDraft`, optional `expectedHeadSha`, and required check names (`--require` / `--required-checks-file`), failing closed on missing, pending, skipped-required, or non-passing checks.

Note: integration with `subactor-pr-controller`, upstream required-checks documentation, and wiring this test suite into `.github/workflows/ci.yml` as `tests/merge_readiness_check_test.py` remain separate follow-up steps outside this script-only PR (preserving the allocated lease `scopeHash`).

## Acceptance criteria

- [x] AC-01: Missing/empty `statusCheckRollup`, draft PRs, non-`OPEN` PRs, and moved heads fail closed (exit code 1).
- [x] AC-02: Required checks must be present and end with `SUCCESS` (`SKIPPED` is rejected for required checks; allowed for non-required checks alongside `SUCCESS`/`NEUTRAL`).
- [x] AC-03: Latest timestamped check run wins when checks are rerun.
- [x] AC-04: Output JSON carries `grantsAuthority: false`, and unit tests + `governance-check.sh` pass.
