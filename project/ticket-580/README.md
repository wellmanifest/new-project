# Ticket 580: Accept baseline registration lock in bootstrap overlap check (#840)

- **ID**: ticket-580
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-24

## Cel i Zakres
Fix #840: allow `pending_bootstrap_adoption_paths` / `_verify_bootstrap_base_governance` in `scripts/worktree_overlap_check.py` to accept a committed baseline registration `.governance/manifest.lock.json` using the exact same closed seven-file (and six-file without `GEMINI.md`) inventory, `published` lock metadata, regular-blob mode, and raw-byte SHA-256 digest verification as `validate_wellman_scaffold`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `_verify_bootstrap_base_governance` accepts committed 7-file and 6-file (committed unlisted `GEMINI.md`, including raw CRLF bytes) baseline registration locks while failing closed on digest mismatch, extra managed paths, unpublished lock status, missing `GEMINI.md`, symlinks, and native adoption files (`manifest.base.json`, `package-manifest.json`).
- [x] AC-02: `tests/worktree-bootstrap-overlap.test.py` and `./project/governance-check.sh` pass.

## Ryzyka i Uwagi
- Risk 1: Using `run_git` would strip trailing `\r\n` bytes before hashing; mitigated via `_run_git_bytes` returning unmodified stdout bytes.
- Risk 2: A symlinked file committed in the baseline lock could pass content checks; mitigated by asserting `git ls-tree -z` reports mode `100644`/`100755` and type `blob`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-580/`.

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
