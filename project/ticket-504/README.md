# Ticket 504: Release new-project 0.20.172 with fresh-adoption scope fixes and canonical Release workflow

- **ID**: ticket-504
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-10

## Cel i Zakres
Przygotowanie źródeł wydania 0.20.172: spójne deklaracje wersji (VERSION, manifest.default/hub, pakiet wellman) i wpis CHANGELOG dla ticket-501..503. Tag `v0.20.172` i kanoniczny Release powstają osobnym krokiem po zaufanym merge'u (workflow `standard-release.yml`); ten PR niczego nie publikuje.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Wszystkie cztery deklaracje wersji wskazują 0.20.172, a pakiet wellman przechodzi kontrolę.
- [x] AC-02: Testy uwierzytelnienia wydania i bramka governance przechodzą.

## Ryzyka i Uwagi
- Publikacja taga i Release jest poza tym PR; tag musi być adnotowany i wskazywać merge commit na `main`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-504/`.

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
