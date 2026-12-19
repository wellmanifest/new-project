# Ticket 546: Derive required-check test fixtures from governance/required-checks.json

- **ID**: ticket-546
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-19

## Goal and scope

Required-check fixtures duplicated the canonical check names, so adding or
removing a required check forced edits to fixtures. Derive the hosted
workflow and external binding fixtures from `governance/required-checks.json`
and add a guard test that rejects a complete hardcoded list (PLF-37706).

## Acceptance criteria

- [x] AC-01: `tests/ci-pr-range.test.py` and `tests/required_checks_external_test.py`
  derive hosted checks and the external binding from the canonical declaration.
- [x] AC-02: A meta-test rejects Python/shell tests that hardcode the complete
  required-check or hosted-check list.
- [x] AC-03: Focused required-check tests and required-checks gate pass; suite
  count is unchanged.

## Tracking boundary

This directory records the ticket intent and verification result. Raw logs
remain outside tracked files.
