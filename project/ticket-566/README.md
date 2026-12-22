# Ticket 566: Enforce integration requiredForPaths in scope admission and warn when --base excludes uncommitted changes

- **ID**: ticket-566
- **Origin issue**: wellmanifest/new-project#721 (`GITHUB-721`)
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Zamknięcie dwóch niespójności między alokatorem a bramką (`#721`):
1. Egzekwowanie `coordination.integration.requiredForPaths` podczas przyjmowania zakresu w `scripts/ticket_storage.py` oraz odświeżonym sprawdzeniu celu w `project/new-ticket.sh`, ze wskazaniem workstreamu `integration` (`integration requiredForPaths`) w komunikacie błędu zanim zostanie zarezerwowany numer ticketu.
2. Jawne ostrzeganie na `stderr` w `scripts/governance_check.py` (oraz kopii `packages/wellman/src/wellman/_bundled/governance_check.py`), gdy jawne `--base` pomija niezacommitowane lub nieśledzone zmiany w drzewie roboczym, oraz doprecyzowanie zalecanego wywołania pre-commit (`./project/governance-check.sh` bez `--base`) w `error/GOV-INTENT.md`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `scripts/ticket_storage.py` (`integration_required_violations`, `ownership_hint`, `scoped_paths`) oraz `project/new-ticket.sh` (`PYREFRESHEDSCOPE`) odrzucają przed rezerwacją ticketu ścieżki z `coordination.integration.requiredForPaths` żądane w innym workstreamie niż `coordination.integration.workstream` i wskazują właściciela `integration`.
- [x] AC-02: `scripts/governance_check.py` (i `packages/wellman/src/wellman/_bundled/governance_check.py`) wypisuje ostrzeżenie na `stderr`, gdy jawne `--base` pomija niezacommitowane zmiany w drzewie roboczym (z wyłączeniem `--actor ci`, `--changed-file` oraz trybu `--infer-ticket-base`), bez zmiany domyślnego zakresu `--base...HEAD`.
- [x] AC-03: `error/GOV-INTENT.md` dokumentuje, że przed commitem na gałęzi `ticket/NNN-*` należy uruchamiać `./project/governance-check.sh` bez `--base`.
- [x] AC-04: Testy regresyjne w `tests/ticket-allocation-worktree.test.py`, `tests/ticket_branch_base_test.py` oraz zestawy weryfikacyjne i `./project/governance-check.sh` przechodzą bez błędów.

## Ryzyka i Uwagi
- Risk 1: Kopia `packages/wellman/src/wellman/_bundled/governance_check.py` musi być identyczna bajtowo z `scripts/governance_check.py` — weryfikowane przez `tests/ticket_branch_base_test.py::test_bundled_copy_is_identical`.
- Risk 2: Puste `requiredForPaths` w `governance/manifest.hub.json` nie może wywoływać `patterns([])` — zabezpieczone w `integration_required_violations` i `ownership_hint`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-566/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 72/100 |
| Complexity | L |
| Estimated effort | 74 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
