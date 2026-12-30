# Ticket 596: Retire a leftover ticket branch after a reviewed owner decision

- **ID**: ticket-596
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-30

## Cel i Zakres
Two managed rules contradicted each other for a leftover ticket branch: one blocked every pull
request until the branch was gone, the other refused to delete it (issue #863). This adds one
controlled operation that needs an owner decision merged through independent review.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: One exact ref and tip is retired only with a verified archive, a resolved report and a merged owner decision.
- [x] AC-02: The tip, pull requests, worktree and lease are checked again immediately before the deletion.
- [x] AC-03: The pre-push check accepts the same merged record and refuses a deletion without it.
- [x] AC-04: Tests cover a moved tip, undelivered content, a missing or foreign decision, a live lease and the accepted case.

## Ryzyka i Uwagi
- The record proves review, not the identity of the owner. The reviewer must check the cited decision.
- Not included: refusing a push that recreates the branch of a released ticket.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-596/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 88 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
