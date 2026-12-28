# Ticket 593: Prepare WellManifest new-project 0.20.188

- **ID**: ticket-593
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-28

## Cel i Zakres
Prepare the immutable WellManifest new-project release containing the local Compose image rule from #859.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Synchronize the package, version file and both governance manifests with 0.20.188.
- [x] AC-02: Record the Compose gate change in the changelog and submit the release preparation for independent validation.

## Ryzyka i Uwagi
- The canonical release must bind the independently reviewed and retested main commit.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-593/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 60 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
