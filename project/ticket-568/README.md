# Ticket 568: Autonomy: add a required-checks drift runbook and pre-merge detection across declaration, registry, workflow, and ruleset

- **ID**: ticket-568
- **Origin**: Planfile `NP-086` (https://github.com/wellmanifest/new-project/issues/807)
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Dodanie deterministycznej, bezsieciowej detekcji dryfu wymaganych checków między czterema źródłami (`governance/required-checks.json`, workflow `.github/workflows/*.yml`, Validator `config/direct-pr-registry.json`, GitHub ruleset `main-governance-protection`) oraz runbooka `error/GOV-REQUIRED-CHECKS.md` z mapowaniem właścicieli i bezpieczną kolejnością aktualizacji.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `scripts/check_required_checks.py` (i zsynchronizowana kopia `packages/wellman/src/wellman/_bundled/check_required_checks.py`) obsługuje opcjonalne flagi `--registry`, `--ruleset`, `--repository` i `--format json`, zachowując pełną kompatybilność wsteczną.
- [x] AC-02: Dryf między dowolną parą źródeł zgłasza dokładne repozytorium, brakujące/nadmiarowe nazwy checków, właścicieli naprawy i ścieżkę do runbooka.
- [x] AC-03: `error/GOV-REQUIRED-CHECKS.md` dokumentuje 4 źródła prawdy, bezpieczną kolejność aktualizacji (dodawanie i usuwanie checków) oraz wszystkie 6 wymaganych sekcji `error/README.md`.
- [x] AC-04: `tests/required_checks_drift_test.py`, istniejące testy `required-checks` oraz `./project/governance-check.sh` przechodzą bez błędów.

## Ryzyka i Uwagi
- Risk 1: Zewnętrzne checki (`externalChecks`, np. `onedev/local-verify`) nie są jobami GitHub Actions — wyłączane wyłącznie przy porównaniu z `workflow`, pozostają weryfikowane między `declaration`, `validator_registry` i `github_ruleset`.
- Risk 2: Kopia `packages/wellman/src/wellman/_bundled/check_required_checks.py` musi pozostać identyczna bajtowo z `scripts/check_required_checks.py`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-568/`.
