# Ticket 551: Support exact preserved terminal noncanonical checkout during first native adoption

- **ID**: ticket-551
- **Owner**: agent:antigravity / new-project-np093-20261220
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-20

## Cel i Zakres

Refs #803 (NP-093 / central PLF-38215 / GitEv PLF-028).

Enable bounded, fail-closed first native adoption on repositories retaining an
exact terminal noncanonical legacy worktree whose PR is verified merged into the
adopted base, while preserving all ignored local files, branch recoverability,
and existing writer/publication boundaries.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Bounded, fail-closed admission of an exact preserved terminal
  noncanonical legacy checkout via `--bootstrap-preserved-worktree-plan`
  (`new-project.bootstrap-preserved-worktrees-plan/v1`) and
  `bootstrap-adoption.json` binding (base/HEAD/ref/path/dirtyDigest/repository,
  merge commit ancestry/tree parity/patch-id, clean tracked/index state, no
  symlinks or active/unclosed lease; zero mutation or deletion of preserved
  checkouts and ignored caches).
- [x] AC-02: Real-Git regression tests covering exact terminal admission,
  bootstrap-scoped overlap, single-parent squash and merge commits, plus
  rejection of stale receipts, active/unmerged owners, unknown/dirty/locked/
  detached/symlinked checkouts, canonical bypass, and concurrent TOCTOU drift.
- [ ] AC-03: Standard docs update, `0.20.179` release preparation, governance
  and parity verification, independent OneDev/Validator publication, and
  read-only verification on `semcod/algitex`.

## Ryzyka i Uwagi
- Risk 1: Preserved noncanonical admission could weaken canonical or unmerged
  checkout isolation if checks fail open. Mitigation: closed schemas, strict
  base/repository/HEAD/ref/dirtyDigest/lease bindings, no symlinks, and double
  observation before/after admission.
- Risk 2: Squash-merged PRs lack linear ancestry from legacy branch HEAD to
  main. Mitigation: verify `mergeCommitSha` is reachable from `baseSha` and
  matches either exact tree parity (`sha^{tree} == mergeCommitSha^{tree}`) or
  single-parent range `patch-id`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-551/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 90 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
