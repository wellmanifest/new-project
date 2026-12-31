# Ticket 603: Document where tests of an integration change belong

- **ID**: ticket-603
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-31

## Cel i Zakres

Allocator i lokalna bramka egzekwują już `integration.requiredForPaths` (ticket-566).
Przewodnik nie mówi, gdzie umieścić testy takiej zmiany (PLF-37136). Ticket to uzupełnia.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: Przewodnik opisuje istniejące i nowe pliki testów zmiany integracyjnej.

## Ryzyka i Uwagi
- Zmiana dotyczy tylko dokumentacji; reguła i jej kontrola pozostają bez zmian.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-603/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
