# Ticket 550: Prepare immutable release 0.20.178 for native adoption fixes

- **ID**: ticket-550
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-20

## Cel i Zakres
SESSION_EXECUTION_AUTHORIZATION under NP-091. Prepare patch version 0.20.178 across the standard version carrier, default/hub manifests and governance package metadata. The baseline includes independently merged source fixes #799, #800 and #801. Obtain independent protected approval of the release-preparation PR and verify the resulting merge SHA before requesting canonical immutable publication through the documented release operation.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: VERSION, both manifests and governance package expose the same 0.20.178 version and changelog covers the changes since 0.20.177.
- [ ] AC-02: Governance and focused release/adoption tests pass; source PR receives independent verification.

## Verification

Version parity across VERSION, hub/default manifests and the governance package was verified. 24 focused tests and 23 subtests passed (release workflow, adoption authentication, editor and first-adoption scope cases); repository governance passed. The preparation PR must independently pass the exact required checks before canonical release publication.

## Ryzyka i Uwagi
- The release tag must identify the verified merged revision and final canonical GitHub Release. Check exact source ancestry and tag absence before publication.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-550/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 64/100 |
| Complexity | L |
| Estimated effort | 68 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
