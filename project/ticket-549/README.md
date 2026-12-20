# Ticket 549: Admit verified legacy first-adoption scope corrections

- **ID**: ticket-549
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-20

## Cel i Zakres
SESSION_EXECUTION_AUTHORIZATION under NP-087 / issue #795, the technical dependency for Grapholog PLF-019. Permit explicit verified legacy-scaffold receipts through the existing first-adoption scope controller, with exact current owner, base, receipt, dirty digest, scope and fencing checks. Keep the existing closed control-path set.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Valid legacy scaffold first-adoption scope requests can plan, apply and replay with exact current fencing.
- [x] AC-02: Refuse tampered receipt, stale CAS, changed paths or expired owner and retain fresh-bootstrap behavior.

## Verification

Six focused real-Git tests passed. Fresh and legacy scaffold cases plan, apply and replay with exact current fencing. Legacy receipts with rehashed wrong kind, source revision or base are rejected. Stale lease/intent hashes, changed scope and expired owners are refused. Repository governance passed. The real Grapholog candidate was inspected read-only and currently refuses the expired prior owner lease (`live_owner_required`); no target changes occurred.

## Ryzyka i Uwagi
- Changing admission must preserve the existing verification of committed scaffold provenance and exact installer payload bytes.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-549/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 58 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
