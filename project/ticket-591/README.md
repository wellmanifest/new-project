# Ticket 591: Release 0.20.187 with the JavaScript secret scanner fix

- **ID**: ticket-591
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-28

## Cel i Zakres
Prepare version `0.20.187`, so that adopters receive the `GOV-SECRET-001` fix from `#857` (`ticket-590`). Only the version carriers and `CHANGELOG.md` change. The tag `v0.20.187` follows owner approval after the merge.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: All version carriers state `0.20.187`, `bash tests/version-parity.test.sh` and `./project/governance-check.sh` pass.

## Ryzyka i Uwagi
- The tag must be set on the merged commit that carries this version.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-591/`.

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
