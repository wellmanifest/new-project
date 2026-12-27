# Ticket 588: Prefer allocator ticket_activity.py during adoption plan

- **ID**: ticket-588
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-27

## Cel i Zakres
Fix the `ticket-581` regression in `terminal_receipts_highest()` in
`project/new-ticket.sh`: when `STANDARD_ADOPTION_PLAN` is set, check
`$ALLOCATOR_PACKAGE_ROOT/scripts/ticket_activity.py` before the target
checkout's older `.governance/ticket_activity.py` (which in `0.20.35` lacks
`_registry_receipts_by_ticket`, causing `AttributeError` on every adopter with
`.git/new-project/terminal-receipts.json`).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `bash -n project/new-ticket.sh` and `python3 tests/ticket-allocation-receipt-floor.test.py` pass (including the new legacy-target regression test).
- [x] AC-02: `./project/governance-check.sh --actor ci` passes cleanly.

## Ryzyka i Uwagi
- Risk 1: If `ALLOCATOR_PACKAGE_ROOT` is unset when `STANDARD_ADOPTION_PLAN` is set, guard with `-n "${ALLOCATOR_PACKAGE_ROOT:-}"` so `set -u` never fails.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-588/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 47 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
