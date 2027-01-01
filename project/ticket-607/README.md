# Ticket 607: Record the terminal receipt of a merged pull request with one command

- **ID**: ticket-607
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-01

## Cel i Zakres
Po każdym scaleniu agent przepisywał ręcznie siedem pól potwierdzenia. Zgłoszenie #886.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: One command records the terminal receipt of a merged pull request from its number.
- [x] AC-02: An unmerged pull request, a foreign merge commit or a branch without a ticket leaves no receipt.

## Ryzyka i Uwagi
- Risk 1: Polecenie wymaga klienta `gh`; bez niego zostaje `--receipt`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-607/`.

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
