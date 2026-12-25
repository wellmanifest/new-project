# Ticket 582: Release 0.20.185 with terminal receipt allocator floor

- **ID**: ticket-582
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-25

## Cel i Zakres

Prepare version 0.20.185 so that adopters (including `maskservice/oql-store`) can adopt the terminal receipt allocator floor fix from `#845` (`ticket-581`), together with `#841`, `#842`, and `#843` merged since `v0.20.184`. Only the version carriers and `CHANGELOG.md` change.

No release tag is created or pushed by this pull request; tagging `v0.20.185` follows explicit owner action after merge so `.github/workflows/standard-release.yml` can publish the canonical GitHub Release.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: All version carriers state `0.20.185`, `CHANGELOG.md` records `0.20.185`, `bash tests/version-parity.test.sh` passes, and `./project/governance-check.sh` passes.

## Ryzyka i Uwagi

- Risk 1: Annotated tag `v0.20.185` must be pushed on the merged commit carrying `VERSION=0.20.185` so `standard-release.yml` verifies and publishes the canonical Release. Mitigation: keep tagging out of this PR and hand off exact tag instructions after merge.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-582/`.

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
