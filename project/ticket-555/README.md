# Ticket 555: Batch parent verification in ticket activity linear series checks

- **ID**: ticket-555
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Replace per-commit `git show -s --format=%P` subprocesses inside `scripts/ticket_activity.py:_linear_series` (and its byte-identical bundled copy `packages/wellman/src/wellman/_bundled/ticket_activity.py`) with a single `git rev-list --reverse --ancestry-path --parents <base>..<head> --` query per range, preserving strict 40-hex SHA validation, fail-closed rejection of merges/empty/disconnected/malformed chains, `ActivityReadBatch` exit revalidation, and patch-ID checks (Refs #776, Planfile `PLF-36578`).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Single raw parent query per linear range (`--reverse --ancestry-path --parents`), failing closed on merges, empty, disconnected, non-SHA, duplicate, and malformed chains while preserving `ActivityReadBatch` revalidation and patch-ID checks.
- [x] AC-02: Bundled module synced (`packages/wellman/sync_bundled.py --check`) and regressions added in `tests/ticket_activity_batch_test.py` (`ticket_activity_*`, `governance_activity_performance_test.py`, `ticket-activity.test.sh`, `worktree-overlap.test.sh`, `wellman-package.test.sh` PASS).
- [x] AC-03: Read-only parity benchmark on `subactor/autonom` (`HEAD 6b87db6`): identical `ticket_scopes` (`scopes_equal=True`, `errors_equal=True`, `errors=()`), `_run_git` calls reduced from `430` to `294` (`git show -s --format=%P` from `138` to `2`), and distinct batch queries before revalidation reduced from `213` to `145`.

## Ryzyka i Uwagi
- Non-SHA inputs are rejected via `SHA_RE.fullmatch` before calling Git, preventing rev-list argument confusion or extra subprocesses.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-555/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 58 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
