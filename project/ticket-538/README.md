# Ticket 538: Release 0.20.177

- **ID**: ticket-538
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-18

## Cel i Zakres
Wydanie poprawkowe `0.20.177`. Repozytoria bez plików zależności Pythona,
między innymi `anonflow-com/anonflow-handoff`, mogą przyjąć poprawkę #775
dopiero z wydanej rewizji standardu.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `VERSION`, oba manifesty i `packages/wellman/pyproject.toml`
  wskazują `0.20.177`, a `CHANGELOG.md` opisuje zmiany od `0.20.176`.
- [x] AC-02: Bramka governance przechodzi na commicie tego ticketu.

## Ryzyka i Uwagi
- Tag `v0.20.177` tworzy właściciel na commicie scalenia, po przejściu CI.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-538/`.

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
