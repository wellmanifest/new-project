# Ticket 577: Release 0.20.184 with first adoption fixes

- **ID**: ticket-577
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-23

## Cel i Zakres

Prepare version 0.20.184 so that adopters can use the first-adoption fixes from
#838, together with everything merged since 0.20.183. Only the version carriers and the changelog change.

SESSION_EXECUTION_AUTHORIZATION: the owner approved this release and its tag on 2026-12-23.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: All version carriers state 0.20.184 and `./project/governance-check.sh` passes.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-577/`.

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
