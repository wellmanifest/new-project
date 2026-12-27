# Ticket 589: Release 0.20.186 with adoption resolver fix

- **ID**: ticket-589
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-27

## Cel i Zakres

Prepare version `0.20.186` so that adopters upgrading from `0.20.35` receive the `terminal_receipts_highest()` resolver fix from `#854` (`ticket-588`), together with `#847`, `#848`, `#849`, `#850`, and `#853` merged since `v0.20.185`. Only the version carriers and `CHANGELOG.md` change.

No release tag is created or pushed by this pull request; tagging `v0.20.186` follows explicit owner action after merge so `.github/workflows/standard-release.yml` can publish the canonical GitHub Release.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: All version carriers state `0.20.186`, `CHANGELOG.md` records `0.20.186`, `bash tests/version-parity.test.sh` passes, and `./project/governance-check.sh` passes.

## Ryzyka i Uwagi

- Risk 1: Annotated tag `v0.20.186` must be pushed on the merged commit carrying `VERSION=0.20.186` so `standard-release.yml` verifies and publishes the canonical Release. Mitigation: keep tagging out of this PR and hand off exact tag instructions after merge.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-589/`.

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
