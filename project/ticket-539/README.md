# Ticket 539: Prune worktrees of squash-merged tickets proven by a terminal receipt

- **ID**: ticket-539
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-18

## Cel i Zakres
`prune_merged_worktrees.py` uznawał worktree za scalony tylko przez
`git merge-base --is-ancestor`. Walidator scala PR-y metodą `squash`, więc
scalony head nigdy nie staje się przodkiem celu i worktree z lokalnym branchem
zostają z komunikatem `not merged into origin/main` (np. `autogrammar/nlp2cmd`
PR #151, #152, #117, #122, #132). Teraz worktree może zostać usunięty, gdy
zweryfikowany terminal receipt (`ticket_activity`) wiąże dokładnie ten head z
commitem terminalnym na celu; bez ważnego receipt zachowanie pozostaje
fail-closed jak dotąd.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Squash-scalony worktree ze zweryfikowanym terminal receipt jest
  usuwany bez `--force`.
- [x] AC-02: Squash-scalony worktree bez receipt, z receipt na inny head lub z
  terminalnym commitem poza celem pozostaje zachowany.

## Ryzyka i Uwagi
- Fail-closed: brak polityki, rejestru lub błędny receipt nie zmienia
  dotychczasowego zachowania (worktree zostaje).
- Poprawka wymaga `ticket_activity.py` obok skryptu; adopters mają oba pliki w
  `.governance/`.

## Weryfikacja
- `python3 -m pytest -q tests/prune_merged_worktrees_test.py` → 20 passed
  (4 nowe testy: receipt squash, brak receipt, zły head, terminal poza celem).
- `./project/governance-check.sh --actor agent --base origin/main --head HEAD`
  → GOV-PASS.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-539/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
