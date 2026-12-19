# Ticket 545: Run each hosted test once and share its fixture

- **ID**: ticket-545
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-19

## Cel i Zakres
Trzy grupy hostowanych testów biegły po dwa razy. Uruchamiać każdą raz i podzielić
najdłuższy zestaw (352 s), żeby nie blokował pozostałych.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Każda klasa testów `scaffold_bootstrap_test.py` biegnie dokładnie raz i pilnuje tego test.
- [x] AC-02: Wszystkie zestawy `tests/*.test.sh` nadal biegną w CI.

## Ryzyka i Uwagi
- Próba z drugim zadaniem `shell-suites` (2 min 18 s i 2 min 47 s) została wycofana:
  Validator wymaga tej samej listy w rulesecie, swoim rejestrze i tym repozytorium.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-545/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 64 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
