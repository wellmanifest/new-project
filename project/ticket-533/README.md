# Ticket 533: Allow initial empty-remote seed-baseline push in pre-push hook

- **ID**: ticket-533
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-13

## Cel i Zakres

Zlikwidowanie ślepej blokady bootstrapowej w `template/files/pre-push.template.sh`, przez którą nowo zainicjowane repozytorium z pustym zdalnym `origin` i ważnym paragonem `.subactor/receipts/seed-baseline.json` (`seed-profile:new-project-native`) nie mogło jednorazowo wypchnąć pierwszego bazowego commitu na `refs/heads/main`, mimo że wszystkie późniejsze zmiany idą przez gałęzie ticketów i PR-y.

Zmiany:
- `template/files/pre-push.template.sh` i `.githooks/pre-push` (identyczne bajt po bajcie): funkcja `is_initial_seed_baseline_push` w trybie fail-closed dopuszcza push na gałąź docelową wyłącznie wtedy, gdy `remote_sha == 0000...`, `local_ref == remote_ref == refs/heads/<target>`, historia zawiera dokładnie jeden root-commit bez rodziców, paragon `.subactor/receipts/seed-baseline.json` (niebędący symlinkiem) wskazuje na `local_sha`, a w drzewie commitu nie ma ani jednego pliku spoza dozwolonego profilu `seed-profile:new-project-native`.
- `tests/pre_push_hook_test.py`: pozytywny test pierwszego pusha seedowego + 4 testy negatywne (drugi push na `main`, sfałszowany paragon z plikiem `src/app.py`, symlink na paragonie lub refspec `branch:main`, historia 2-commitowa).
- `error/GOV-PUSH.md`: dokumentacja wyjątku bootstrapowego.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: Pierwszy push pojedynczego root-commitu bazowego na puste zdalne `refs/heads/main` z ważnym `.subactor/receipts/seed-baseline.json` kończy się kodem 0 dla `.githooks/pre-push` i `template/files/pre-push.template.sh`.
- [x] AC-02: Kolejny push na `main`, push z plikiem produktowym (`src/app.py`), symlinkowanym paragonem, obcym refspekiem `ticket/...:main` lub 2-commitową historią nadal kończy się `GOV-PUSH-001`.
- [x] AC-03: `pytest tests/pre_push_hook_test.py tests/seed_baseline_test.py`, `bash tests/agent-hosts.test.sh` oraz `./project/governance-check.sh --actor agent --base origin/main --head HEAD` przechodzą czysto.

## Ryzyka i Uwagi

- Każda próba obejścia przez dopisanie plików produktowych w commicie bazowym lub użycie istniejącego remote brancha jest odrzucana przez weryfikację `git ls-tree` i `remote_sha == 0000...`.
