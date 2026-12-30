# Ticket 598: Compare a pull request test with the base that GitHub merged

- **ID**: ticket-598
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-30

## Cel i Zakres
The pytest gate compared the test merge of a pull request with the base recorded in the event. GitHub builds the merge from the current target branch, so a pull request opened before another merge was blamed for files it did not change (semcod/planfile#705 failed with files of #706). The gate now uses the target commit that GitHub merged, when the checkout is exactly that merge.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: A pull request with an old event base is judged only by its own changes; the test fails on the previous code.
- [x] AC-02: Any other checkout, another head or an unrelated merge keeps the event base.

## Ryzyka i Uwagi
- A shallow checkout without parents keeps the previous behaviour.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-598/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
