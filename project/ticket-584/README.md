# Ticket 584: Add read-only propagation request consumer with unknown/race/revoke checks

- **ID**: ticket-584
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-25

## Cel i Zakres
Scope task `wellmanifest/new-project/propagation-adoption-review`. Readback confirmed
`scripts/standard_propagation_request.py` emits closed read-only requests (`targets: []`,
`executionAuthorized: false`) and neither `goal`, `koru`, nor `planfile` ships a consumer.
Add the minimal read-only consumer `scripts/standard_propagation_consumer.py` without
changing the closed producer schema or executing any adopter write:
- Validates bounded request bytes strictly against `governance/standard-propagation-request.schema.json`.
- Independently re-verifies source release status, revocation list, `VERSION`, and Git SHA-256 digests.
- Classifies explicit adopter repos read-only: `current`, `candidate`, `unknown` (missing/invalid/incomplete lock), or `refused` (revoked release, pin mismatch, expected/live race).
- Emits deterministic hash-bound `new-project.standard-propagation-review/v1` receipt with `executionAuthorized: false`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Closed producer schema `governance/standard-propagation-request.schema.json` and `scripts/standard_propagation_request.py` remain unchanged (`targets: []`, `executionAuthorized: false`).
- [x] AC-02: Missing/invalid/incomplete adopter lockfiles map to `unknown`; tampered source digests, revoked releases, pin mismatches, and head/lock races map to refusal.
- [x] AC-03: Deterministic `receiptSha256` receipt emitted read-only; tests and `./project/governance-check.sh --actor agent` pass.

## Ryzyka i Uwagi
- Risk 1: Consumer receipt is advisory and does not grant execution or merge authority. Mitigation: `executionAuthorized: false` is fixed and no Git/PR writes exist; rollback is reverting the merge commit.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-584/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
