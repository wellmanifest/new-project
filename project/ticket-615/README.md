# Ticket 615: Run the retained migration suite in legacy scaffold CI (PLF-44633)

- **ID**: ticket-615
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2027-01-01

## Goal and scope

The CI inventory stopped PR #903 (ticket-613): no suite runs its new test file
`tests/bootstrap_primary_reconciliation_test.py`. The legacy scaffold runner now
runs that suite when the controller and its tests are present. If only one of the
two files exists, the runner fails. Without both files nothing changes.

The change was written by agent:codex as ticket-614 (commit 3c0380fa), which was
never published. This ticket replaces ticket-614. A verified copy of its commit
and lease is in the primary checkout under
`.subactor/recovery/ticket-614-takeover-20270101`.

## Acceptance criteria

- [x] AC-01: The suite runs when both files exist, an incomplete pair fails, and a tree without them passes as before.

## Authorization

SESSION_EXECUTION_AUTHORIZATION: on 2027-01-01 the owner asked to merge #903 and
approved this takeover. Review and merge stay with the independent Validator.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 52 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
