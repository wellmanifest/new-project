# Ticket 595: Cancel outdated governance runs of a pull request

- **ID**: ticket-595
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-30

## Cel i Zakres
On 2026-12-30, 9 of 17 queued runs in `subactor` belonged to merged pull requests or old
commits. One shared runner serves that queue, so new pull requests waited more than an hour
for `governance / enforce`. A new event of a pull request now cancels its older run.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: A new head, reopening or closing cancels the older run of the same pull request.
- [x] AC-02: Scheduled and manual runs are never cancelled.

## Ryzyka i Uwagi
- Repositories get this only when they adopt the next revision of the standard.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-595/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
