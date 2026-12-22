# Ticket 554: test(adoption): ignore bytecode caches when copying packaging plan fixtures

- **ID**: ticket-554
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Usunięcie błędu wyścigu (`FileNotFoundError` / `shutil.Error`) w `tests/adoption_packaging_plan_test.py` podczas równoległego uruchamiania testów (zaobserwowane w biegu OneDev dla PR `#810` na tymczasowym pliku `scripts/__pycache__/ticket_activity.cpython-313.pyc.<pid>`). `shutil.copytree` w `HistoricalPythonAdopterTest.setUpClass` kopiuje teraz `governance`, `scripts` i `error` z `ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", "*.pyc.*")`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `HistoricalPythonAdopterTest.setUpClass` ignoruje `__pycache__`, `*.pyc`, `*.pyo` oraz pliki tymczasowe `*.pyc.*` podczas kopiowania drzew `governance`, `scripts` i `error` do fixture `cls.source`.
- [x] AC-02: Regresja `test_source_fixture_excludes_bytecode_caches` potwierdza brak plików bytecode w `self.source/scripts` oraz filtrowanie syntetycznych plików `*.pyc`, `*.pyo` i `__pycache__/*.pyc.*`, a cały zestaw `bash tests/adoption-packaging-plan.test.sh` i `./project/governance-check.sh` przechodzi bez błędów.

## Ryzyka i Uwagi
- Risk 1: Pominięcie wymaganego pliku źródłowego przez zbyt szeroki wzorzec ignorowania. Mitygacja: wzorzec obejmuje wyłącznie katalogi `__pycache__` oraz rozszerzenia skompilowanego bytecode'u Pythona (`*.pyc`, `*.pyo`, `*.pyc.*`).

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-554/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
