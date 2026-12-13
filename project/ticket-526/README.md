# Ticket 526: Emit a structured pytest exit for governance failures (GITHUB-660)

- **ID**: ticket-526
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-13

## Cel i Zakres
Zamienić odrzucenie governance w hooku `pytest_sessionstart` na ustrukturyzowane
zakończenie pytest (`pytest.exit`, kod 1) zamiast nieobsłużonego wyjątku, który
pytest raportuje jako `INTERNALERROR` (exit 3). Zachować wewnętrzny
`GovernanceGateError` w `_run_governance_gate` i `_resolve_base` dla testów
jednostkowych oraz wszystkie istniejące ścieżki rozwiązywania bazy Git.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Publiczny hook `pytest_sessionstart` konwertuje
  `GovernanceGateError` na `pytest.exit(..., returncode=1)`; komunikat zawiera
  `GOV-PACKAGING-003`, a pytest nie wypisuje `INTERNALERROR`.
- [x] AC-02: Test regresyjny uruchamia prawdziwy pytest na fixture z odrzuceniem
  gate'a i sprawdza exit 1, brak `INTERNALERROR` oraz zachowanie komunikatu;
  testy jednostkowe nadal sprawdzają wewnętrzny wyjątek.

## Ryzyka i Uwagi
- Risk 1: `pytest.exit` kończy sesję przed zebraniem testów; to zamierzone dla
  odrzucenia governance. Nie zmieniać istniejących, udanych ścieżek gate'a.
- Risk 2: Kod 1 jest używany również dla niepowodzenia testów; komunikat
  `GOV-PACKAGING-003` pozostaje jednoznacznym identyfikatorem przyczyny.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-526/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 54 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
