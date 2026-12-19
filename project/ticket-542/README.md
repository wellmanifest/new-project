# Ticket 542: Hold the hosted suites to a time budget

- **ID**: ticket-542
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-19

## Cel i Zakres
CI ma samo pokazywać, że testy przekraczają budżet czasu. Ticket dodaje porównanie
z `testBudget`, uruchamia najdłuższy zestaw jako pierwszy i poprawia błędną
przyczynę opóźnień Validatora w dokumencie `delivery-cycle`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Przekroczenie budżetu daje ostrzeżenie, a w trybie `enforce` także porażkę.
- [x] AC-02: Dokument podaje poprawioną przyczynę i zmierzone wyniki.

## Ryzyka i Uwagi
- Budżet wynosi 150 s, a zestaw trwa około 400 s, więc ostrzeżenie będzie widoczne od razu.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-542/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 61 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
