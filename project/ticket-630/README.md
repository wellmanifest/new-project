# Ticket 630: Stabilize adoption fixture copying under parallel Python tests (PLF-44913)

- **ID**: ticket-630
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-02

## Cel i zakres

SESSION_EXECUTION_AUTHORIZATION under the 2027-01-02 owner request.
PLF-44913 covers the adoption-lock failure during verification of PR #930.
A parallel Python process can replace a temporary bytecode file between
directory enumeration and copying. Keep generated caches out of the fixture.

## Kryteria odbioru

- [x] AC-01: Nested cache churn cannot break the fixture or enter its Git snapshot.
- [x] AC-02: Keep real script sources and fail when a required source is missing.

## Ryzyka i uwagi

Keep copy errors visible. The explicit package manifest still controls all
required sources. No production, runner or publication policy changes.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-630/`.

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
