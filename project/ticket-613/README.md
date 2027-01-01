# Ticket 613: Reconcile retained first adoption output after an exact merge (PLF-44613)

- **ID**: ticket-613
- **Planfile**: PLF-44613
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-01

## Goal and scope

The first governance merge can leave the original installer files in the
primary checkout. A new allocation must still stop until a controller has
matched those files to the accepted tree. Provide that reconciliation step
separately from work admission.

## Acceptance criteria

- [ ] AC-01: Identify only the retained installer output of the exact published adoption, including original base, ticket, lease, repository, merge, modes and hashes.
- [ ] AC-02: Let the owner controller apply its independently admitted operation to that plan only. Refuse drift and preserve existing branches, worktrees, local edits and installed bytes.
- [ ] AC-03: Verify isolated handoff, replay, refusals, recovery, work admission, overlap and version checks. Submit for independent review.

## Authorization and risk

SESSION_EXECUTION_AUTHORIZATION covers the PLF-44613 source and isolated
verification. The command must preserve the evidence for recovery if the
checkout changes or an operation stops. No live adopter, deployment, merge
approval or independent publication is authorized by this ticket.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 81 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
