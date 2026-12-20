# Ticket 552: Exempt verified primary bootstrap adoption bytes in worktree overlap check

- **ID**: ticket-552
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-20

## Cel i Zakres
Fix false-positive `GOV-WORKTREE-OVERLAP-001` in `scripts/worktree_overlap_check.py` during first native governance adoption when the registered primary checkout retains its verified published `.subactor/receipts/bootstrap-adoption.json` installer delta while the allocated canonical `ticket-NNN--slug` worktree applies and commits the same published standard. Preserve full fail-closed overlap checks for modified, staged, unpublished, foreign, symlinked, moved-HEAD, or non-adoption states, update `docs/STANDARD_UPGRADE.md` and `error/GOV-WORKTREE-OVERLAP.md`, add real-Git regressions in `tests/worktree-bootstrap-overlap.test.py` wired into `tests/worktree-overlap.test.sh`, and prepare release `0.20.180`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `pending_bootstrap_adoption_paths` in `scripts/worktree_overlap_check.py` exempts exact, un-staged, unmodified installer-owned bytes in `primary` only when paired with a canonical first-adoption `ticket-NNN--slug` checkout carrying a published `manifest.lock.json` and `delivery.standardAdoption.fromRevision = null` matching `baseSha` and `commonGitDir`, while failing closed on tampering, foreign dirty overlap, non-adoption peers, unpublished locks, moved `HEAD`, or symlinks.
- [x] AC-02: Real-Git regression suite `tests/worktree-bootstrap-overlap.test.py` (wired into `tests/worktree-overlap.test.sh`) and existing overlap/adoption/parity suites pass without skips.
- [x] AC-03: Standard docs (`docs/STANDARD_UPGRADE.md`, `error/GOV-WORKTREE-OVERLAP.md`), `0.20.180` version parity (`VERSION`, `CHANGELOG.md`, `governance/manifest.default.json`, `governance/manifest.hub.json`, `packages/wellman/pyproject.toml`), and `./project/governance-check.sh --base main` pass.

## Ryzyka i Uwagi
- Risk 1: Importing `work_start_check.py` from `worktree_overlap_check.py` would create a circular import and break standalone workspace guard copies (`install-worktree-guard.sh`). Mitigation: keep verification logic self-contained using stdlib + existing `run_git` / `nul_records` / `is_ancestor` helpers.
- Risk 2: Calling `registered_worktrees` or adding extra `git status` calls per checkout would regress the performance invariants tested in `tests/worktree-overlap.test.sh`. Mitigation: perform verification strictly inside pair comparison only when fast zero-subprocess preconditions match.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-552/`.
