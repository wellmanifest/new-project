# Ticket 625: Preview one released delivery worktree for an owner handoff without pruning its peers

- **ID**: ticket-625
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-02

## Cel i Zakres
Seeded read-only from Planfile ticket `PLF-44746` (https://github.com/wellmanifest/new-project/issues/922).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Add an explicit single-worktree preview to the existing native CLI. Require dry-run and one exact canonical ticket worktree ID. Reject malformed, missing, ambiguous, locked, unregistered, or noncanonical selectors without falling through to a fleet operation. Do not inspect other checkout contents, act on guessed paths or create locks. Keep the existing unfiltered behavior intact.
- [x] AC-02: For a clean, inactive canonical checkout require a matching terminal lease and verified merged receipt. Bind the report to the ticket, exact branch and head, target ref and commit, lease digest and terminal evidence. Report whether separate owner review is possible. Keep dirty, busy, stale, changed, inconsistent or uncertain cases blocked. An observation never grants cleanup, write, handoff, or publication authority.
- [ ] AC-03: Exercise real isolated Git fixtures, including an independently verified squash followed by later edits, multiple eligible peers, hidden files, changed evidence and mismatched identity. Demonstrate unchanged refs, worktrees, lease and receipt data. Run the existing pruning and governance checks. No application of cleanup on live projects.

## Ryzyka i Uwagi
A fleet dry run included unrelated candidates and did not report their
observed revisions. An observation can become stale as soon as it returns.
It conveys no ownership, cleanup, handoff or publication permission.

## Verification

Run the following command at a registered primary checkout, replacing the
example ID with the complete basename of one linked ticket checkout.

    python3 scripts/prune_merged_worktrees.py --dry-run --json --preview-worktree ticket-001--example

The selector requires one canonical ID and dry run. Exit 0 means the owner
can inspect a stable local observation. Exit 1 retains a blocked subject.
Exit 2 indicates incorrect usage. The preview never fetches a remote.
Review remote freshness, any ignored runtime files, IDE use, recovery
evidence and the current owner independently before any later action.

The local suite reproduced the missing option with a squash followed by
another edit to the same file. All 30 pruning tests passed. The five-file
verification group passed 43 tests including those 30. Tests check refusal
on overlapping registration, busy processes, hidden changes, locked refs,
ambiguous receipts and changing evidence. Four separate read-only trials
matched the expected heads, targets and receipts with no filesystem writes.

The lifecycle, lease and ticket activity suites passed. The governance
suite used the three independently pinned Registry ticket modules.
Unfiltered cleanup behavior is unchanged. No adopter or service is updated.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-625/`.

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
