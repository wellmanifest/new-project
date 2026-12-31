# Ticket 600: Spread daily governance checks across repositories during adoption

- **ID**: ticket-600
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2026-12-31

## Cel i zakres

SESSION_EXECUTION_AUTHORIZATION. The owner asked on 2026-12-31 to repair the approval queue in the responsible packages and submit the changes for independent merge. The shared Subactor runner started 97 scheduled jobs from 51 repositories in under 49 minutes. The 90 observed managed workflows all requested 03:17 UTC.

Assign each bound repository one stable daily time during standard adoption. Keep the two PR gates, manual runs and the approved workflow steps intact. A source change takes effect only after a published release and adoption. No live registration, policy changes or fleet rollout.

## Kryteria odbioru

- [x] AC-01: Resolve a stable off-hour minute from the canonical repository identity on both initial installation and upgrade. Retain one daily audit and unchanged PR and manual controls.
- [x] AC-02: Keep unbound and earlier published templates reproducible. Bind the installed bytes to the managed lock and replay the same projection during a bootstrap receipt refresh.
- [ ] AC-03: Exercise real adoption and drift detection, verify the distribution on the affected fleet offline and submit through protected validation.

## Ryzyka i uwagi

A different cron in a managed file must fail regular content verification. Only the pinned adopter renders the time. External consumers comparing exact template bytes must use the matching protected projection before adopting a changed pin.

## Verification

The implementation and adoption fixtures finished within 17 minutes of allocation. The initial estimate of 40 minutes exceeded the 30-minute hub budget. The revised 20-minute estimate reflects the observed work on the three implementation files. Independent publication is still pending.

The binding, branch hygiene and bootstrap suites passed 44 tests and 79 subtests. The adoption lock fixture also passed. Replaying 90 repository declarations offline produced 69 distinct times with at most three repositories at any one time. The projection has no effect on existing installs until they adopt a published release.
