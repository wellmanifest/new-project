# Ticket 541: Run the hosted governance suites in parallel

- **ID**: ticket-541
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-18

## Cel i Zakres
Wymagany hostowany check `test` trwa około 15 minut, bo uruchamia kolejno 77
niezależnych poleceń. Ticket uruchamia je po cztery naraz w tym samym jobie.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Każdy wynik jest raportowany, a pojedyncza porażka daje czerwony check.
- [x] AC-02: Nazwy jobów i zestaw testów pozostają bez zmian; podwójnie uruchamiany `ticket-activity` działa raz.

## Ryzyka i Uwagi
- Suity muszą używać prywatnych fixture'ów. Kolizja ujawni się jako czerwony check, a nie pominięty test.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-541/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 54 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
