# Ticket 527: Map REPAIR to BUG with an actionable classification hint (GITHUB-660)

- **ID**: ticket-527
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-13

## Cel i Zakres
Usunąć powtarzalną barierę `GOV-CLASS-001` przy alokacji ticketu: gdy agent
przekaże `--kind REPAIR`, CLI ma wypisać jednoznaczny hint i zmapować wartość
na `BUG`, zamiast kończyć się ogólnym komunikatem o zamkniętym słowniku.
Zakres obejmuje zarówno `project/new-ticket.sh` (tryb plikowy), jak i
`scripts/ticket_allocation.py` (żądanie rejestrowane).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `new-ticket.sh` przyjmuje `REPAIR`/`repair` jako alias `BUG`,
  wypisuje hint z propozycją jawnego `--kind BUG` i zapisuje w intencji `BUG`.
- [x] AC-02: `ticket_allocation.py request` normalizuje `REPAIR` przed walidacją
  i nie traktuje aliasu jako wartości spoza słownika; testy pokrywają oba CLI.

## Ryzyka i Uwagi
- Risk 1: Alias jest wyłącznie granicą CLI; kontrakt klasyfikacji pozostaje
  zamknięty na `BUG`, `FEATURE`, `SERVICE`. Hint jest na stderr, więc JSON na
  stdout pozostaje czysty.
- Risk 2: Literówki inne niż `REPAIR` nadal kończą się `GOV-CLASS-001` z listą
  akceptowanych wartości.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-527/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 54 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
