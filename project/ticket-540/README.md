# Ticket 540: Set a five minute delivery cycle budget with stage metrics and test reduction rules

- **ID**: ticket-540
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-18

## Cel i Zakres
Pull request ma być scalony w ciągu 5 minut od otwarcia. Ticket ustala budżet
całości i każdego etapu, opisuje zmierzone przyczyny opóźnień oraz zasady
ograniczania testów z `semcod/testless`. Pomiar wykonuje `wellman delivery`
(wellmanifest/wellman, ticket-194).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Budżet ma schemat, a test pilnuje zgodności z dokumentacją.
- [x] AC-02: Najwolniejszy skrypt adopcji uruchamia niezależne pliki równolegle, bez usuwania testów.

## Ryzyka i Uwagi
- Budżet jest celem pomiaru. Nie zwalnia z wymaganych testów ani z niezależnego Validatora.
- Runner OneDev nadal uruchamia skrypty po kolei; jego zmiana należy do `subactor/onedev-agent`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-540/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 74 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
