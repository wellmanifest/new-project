# Ticket 559: Allow untracked Wellman scaffold with committed docs policy on first allocation

- **ID**: ticket-559
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Allow `bootstrap_scaffold_at_head` in `scripts/work_start_check.py` to admit an untracked minimal `wellmanifest.manifest/v1` scaffold when `.governance/docs.json` is the sole committed file under `.governance/` at `HEAD` and is a strictly unmodified `wellmanifest.docs/adoption/v1` documentation policy matching the repository's `origin` (preserving its bytes and ownership without a preliminary carrier commit), while continuing to reject all other, malformed, modified, symlinked, or foreign `.governance/` entries (Fixes #662, Planfile `PLF-34429`, Refs `semcod/testwins#25`).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Admit exact unchanged `wellmanifest.docs/adoption/v1` `.governance/docs.json` alongside an untracked minimal Wellman scaffold during first native allocation, preserving its exact bytes in primary and allocated worktree.
- [x] AC-02: Fail closed on schema/standard/digest/extra-key/duplicate-key errors, foreign `origin`, extra committed `.governance/*` files, or working-tree/staged/symlink drift, verified via `tests/scaffold_bootstrap_test.py` and `tests/work_start_test.py`.

## Ryzyka i Uwagi
- `docs.json` remains owned by `wellmanifest/docs` and excluded from `.subactor/receipts/bootstrap-adoption.json`; any non-conforming `.governance/` entry still blocks with `ObservationError`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-559/`.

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
