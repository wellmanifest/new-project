# Ticket 515: Terminal owner release accepts a fast-forwarded merge-commit ticket branch

- **ID**: ticket-515
- **Owner**: agent:opencode
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-11

## Cel i Zakres

`terminal_lease_release.py` odrzuca release lease'a, gdy gałąź ticketu została
fast-forwardowana do zapisanego merge commita (`terminalSha`). Receipt już
weryfikuje `headSha` → `terminalSha` → target, ale `_verify_terminal` nadal
wymaga, by gałąź i worktree były dokładnie na `headSha`. Blokuje to release
lease'a po scaleniu przez ownera/validatora i uniemożliwia późniejszy cleanup.

Zmiana przyjmuje wyłącznie jeden z dwóch commitów z zweryfikowanego receiptu:
`headSha` (PR head) albo `terminalSha` (merge commit). Nadal wymagane są:
czysty worktree, dokładny `branchRef`, aktualny owner/session, CAS lease'a oraz
weryfikacja receiptu i ancestry. Żaden inny commit nie jest akceptowany.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Release plan/apply akceptuje gałąź i worktree na `receipt.terminalSha`, gdy receipt jest zweryfikowany i worktree jest czysty.
- [x] AC-02: Zachowanie dla `receipt.headSha` pozostaje bez zmian; gałąź zaawansowana poza receipt lub brudny worktree nadal jest odrzucana.
- [x] AC-03: Testy `tests/terminal_lease_release_test.py` przechodzą.
- [x] AC-04: `./project/governance-check.sh` przechodzi.

## Weryfikacja

- `python -m pytest -q tests/terminal_lease_release_test.py`: 36 passed, 37 subtests.
- `python -m pytest -q tests/terminal_lease_release_test.py tests/idle_takeover_test.py tests/legacy_terminal_retirement_test.py`: 105 passed, 81 subtests.
- `./project/governance-check.sh`: GOV-PASS.

## Ryzyka i Uwagi
- Risk 1: Zbyt szeroka akceptacja commitów osłabiłaby kontrolę. Mitygacja: akceptowane są wyłącznie `headSha` i `terminalSha` z zweryfikowanego receiptu, a worktree musi być na zaakceptowanym headzie.
- Risk 2: Zmiana nie może automatycznie usuwać worktree ani normalizować lease'a. Mitygacja: release pozostaje osobnym krokiem; cleanup jest osobną operacją kontrolera.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-515/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 59 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
