# Ticket 535: Bump local-ci-publication metadata to v7

- **ID**: ticket-535
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-14

## Cel i Zakres
Bump `local-ci-publication.md` metadata to v7 and document that the
`refresh-direct-pr-registry.sh` hook runs after required-checks generation.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Document metadata is v7 with current updated/review/source fields.
- [x] AC-02: The post-CI-generation ordering contract is explicit.

## Ryzyka i Uwagi
- Risk 1: {Opis ryzyka i mitygacja}

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-535/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
