# Ticket 624: Validate a delayed synthetic PR checkout without reopening delivered ticket ownership

- **ID**: ticket-624
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-02

## Cel i Zakres
Seeded read-only from Planfile ticket `PLF-44642` (https://github.com/wellmanifest/new-project/issues/904).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Reproduce with a disposable repository using the real governance entry point, a detached synthetic PR commit, Git ancestry when the external registry is absent, exact event parents and a fetched target containing that same merge. Compare pre-merge and late checks. Resolve the cause before proposing a narrowly scoped change. No issue contents, network or credentials in fixtures.
- [x] AC-02: For a verified matching late CI check, validate the original intent and allowed paths without granting active ownership, altering terminal receipts or claiming current authority. Prove exact base, head, merge parents, equivalent trees and stable refs. Fail closed on missing or ambiguous identity, altered tree, shifted base, unrelated merge, dirty or attached workspace, stale event, invalid intent, policy violation and competing tickets. Preserve ordinary allocation, WIP and publication gates.
- [ ] AC-03: Test through the active-ticket selection and delivery checks. Keep the packaged and source implementations aligned using the governed process and version files if required. Verify regressions for PLF-44562 and existing ticket checks, run repository gates and request independent validation. No downstream adoption, release, host change, deployment or CI waiver.

## Ryzyka i Uwagi
A historical checkout must never grant a new reservation or supply an
approval subject. A missing, ambiguous or changed observation keeps the
ordinary refusal. Actual publication still needs the independent Validator.

## Reproduction and verification

With no external registry, the original CLI passed before the target
advanced. After a separate merge with the same two ordered parents and tree,
ancestry correctly retired the ticket. The CLI then lost its validation
subject and reported GOV-TICKET-001. The previous post-merge check covered
the PR head itself. Here the checkout is a distinct synthetic commit.

Revalidate the original file-backed ticket only for a matching clean detached
pull request, on an exact base, head, published pair, tree and complete diff.
Check the ticket, policy, coordination and delivery again and reread the
subject at the end. Leave activity and the registry untouched. Do not issue
a resolved ticket for historical evidence.

The combined delivery and selection suite passed 58 tests. Activity and
performance suites passed 32 and 15. The installed wheel passed its checks
and all ten SQLite allocation tests passed with the three independently
pinned Registry modules. The governed bundle matches the source byte for byte.
Downstream upgrades and release publication remain outside this change.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-624/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 80 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
