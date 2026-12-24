# Ticket 581: Include terminal receipts in new-ticket high-water floor

- **ID**: ticket-581
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-24

## Goal and scope

Prevent `project/new-ticket.sh` from re-allocating historical terminal ticket numbers (e.g. `maskservice/oql-store` `ticket-29461`/`ticket-29462` recorded in `.git/new-project/terminal-receipts.json` before `project/ticket-29460` adoption) by including the validated terminal receipt registry high-water mark in `highest` (Fixes #844).

## Acceptance criteria

- [x] AC-01: `bash -n project/new-ticket.sh` and `python3 tests/ticket-allocation-receipt-floor.test.py` pass (highest receipt extracted, absent registry returns `0`, corrupt/foreign registries fail closed with exit `4` and `GOV-TICKET-LOCK-002`).
- [x] AC-02: `./project/governance-check.sh` and `wellman check` pass.
