# Ticket 592: Allow named local Compose builds with pulls disabled

- **ID**: ticket-592
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-28

## Cel i Zakres
Allow a named image for an explicit local root Dockerfile build when Compose is configured to prevent an image pull. This preserves tagged rollback while retaining the external image digest gate.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Named local builds pass only with a literal never pull policy and the checked root Dockerfile.
- [x] AC-02: External or cached images still require a digest. The bundled checker matches the canonical source.

## Ryzyka i Uwagi
- Risk 1: {Opis ryzyka i mitygacja}

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-592/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 65 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
