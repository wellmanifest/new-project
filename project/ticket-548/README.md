# Ticket 548: Support exact managed GitHub and Cursor leaves under legacy ignored parents

- **ID**: ticket-548
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-20

## Cel i Zakres
SESSION_EXECUTION_AUTHORIZATION under NP-089 and wellmanifest/new-project#797, technical dependency of GitEv PLF-012. Allow a reviewed exact native bootstrap ignore plan for managed GitHub and Cursor leaves under literal committed parent directory exclusions. Preserve root ignore bytes, tracked paths, unrelated ignored children and existing Subactor behavior. Refuse nested/global sources, symlinks, case-insensitive Git matching, unsupported parents and stale plans.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Exact .github and .cursor managed leaves become trackable in legacy layouts while unrelated siblings stay ignored.
- [x] AC-02: Existing tracked leaves, stale or unsafe ignore plans and Subactor rules retain their protections.
- [x] AC-03: Verify check-only and apply behavior with real Git and published adopter tests.

## Verification

95 tests passed in the bootstrap ignore, reusable bootstrap, reusable checks and required-check binding suites. The real Git fixture reproduced the legacy tracked-workflow layout, kept unrelated private workflows hidden, preserved existing tracked bytes, completed read-only planning and installation and allocated a canonical ticket. Case-insensitive, wildcard, nested/local ignore rules and stale or symlinked plans are covered. Repository governance passed.

## Ryzyka i Uwagi
- A parent exception could expose unrelated files or alter check derivation. Constrain the reopened directory chain, exclude its children immediately and verify the exact reviewed leaf exceptions and tracked workflow evidence.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-548/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 58 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
