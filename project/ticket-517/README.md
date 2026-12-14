# Ticket 517: adopt the wellmanifest baseline files that fleet adoption cannot write on main

- **ID**: ticket-517
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-11

## Cel i Zakres
Adopt the baseline Wellmanifest governance files that fleet adoption cannot
write directly on `main`: `.governance/manifest.json`,
`.governance/standard-packs.json`, `.governance/standard-requirements.json`
and `.governance/local-ci-publication.json`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Baseline files are present and valid JSON.
- [x] AC-02: `./project/governance-check.sh --base HEAD` returns `GOV-PASS`.

## Ryzyka i Uwagi
- Risk 1: {Opis ryzyka i mitygacja}

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-517/`.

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
