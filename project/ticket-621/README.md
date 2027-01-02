# Ticket 621: Bound Git subprocesses for repeated squash receipt checks in a single activity inspection

- **ID**: ticket-621
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-01

## Scope
SESSION_EXECUTION_AUTHORIZATION under the owner request to resolve recurring delivery stalls. Planfile ticket `PLF-44661` (https://github.com/wellmanifest/new-project/issues/909).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Build a deterministic offline fixture with a substantial mix of single-commit squash receipts, multi-commit rewrites, ordinary merges and invalid subjects. Compare the full decisions and reasons against the existing uncached path and count child Git calls for both. Identify the dominant repeated operation in the real inspection path. Do not rely on wall time or on the number of receipts alone.
- [x] AC-02: Reduce redundant Git work for the measured case inside a single trusted inspection. Preserve all exact head, ancestry, patch, branch advancement, root, ref and freshness checks and the second observation before accepting inactivity. Never share decisions between repositories, worktrees, operations or runs. Fail closed on missing objects, query failures and changed evidence. No persistent cache, time-limit increase or bypass.
- [x] AC-03: Verify unchanged verdicts for negative and race fixtures, enforce a measurable subprocess bound, and include the existing activity, overlap and governance suites. Keep the bundled copy byte-identical by the supported process. No changes to live installations, leases, approvals or production.

## Local validation

The eighteen mixed receipts took 267 Git processes individually and 222 in
the original batch. The new batch took 122, including the final observation.
It preserved all decisions and reasons. The most frequent operation in the old
batch was rev-list (62 calls, now 42). Both merge-base and rev-parse dropped
by 26 calls. The ordinary 40-ticket case retained its 17-call batch.

Activity, overlap and the default governance suites passed. The focused run
passed 58 tests and 19 subtests, covering all 45 changed executable lines in
the primary module. The bundled copy is byte-identical. The optional Registry
writer suite needs a separate fixture repair in PLF-44724. With its pinned
inputs, the same four tests failed on the parent and candidate during hub
identification, before a receipt could be checked.

## Evidence boundary
Measure actual Git invocations with both complete and invalid rewrite receipts.
Use the normal resolver and its final observation. Keep checkouts, inspection
lifetimes and repositories isolated. Recheck exact heads and retained branches.
No distribution, activation or controller policy changes are in scope.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-621/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 61 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
