# Ticket 606: Repeat a ticket activity inspection when Git changed during it

- **ID**: ticket-606
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-31

## Cel i Zakres
Zatwierdzenie w innym worktree tego samego repozytorium w trakcie kontroli kończyło bramkę błędem GOV-TICKET-ACTIVITY-001, choć sam komunikat kazał powtórzyć. Zgłoszenie #885.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: The policy gate repeats a ticket activity inspection up to three times when another worktree changed Git during it.
- [x] AC-02: A permanent change still blocks, and nothing from an invalidated inspection retires a ticket.

## Ryzyka i Uwagi
- Risk 1: Trzy próby wydłużają kontrolę tylko wtedy, gdy Git zmienił się w jej trakcie.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-606/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 58 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
