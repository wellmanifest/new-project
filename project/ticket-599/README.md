# Ticket 599: Prepare standard release 0.20.190

- **ID**: ticket-599
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-30

## Cel i Zakres
Przygotowanie wydania 0.20.190. Jedyna nowa zmiana od 0.20.189 to poprawka #866: bramka pytest porównuje PR
z bazą, którą GitHub naprawdę scalił, więc cudze pliki nie wywołują już `GOV-SCOPE-001`. Właściciel zgodził się
2026-12-30 na wydanie po niezależnym scaleniu oraz na PR-y przyjmujące w `subactor/validator-agent`
i `semcod/planfile`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Wszystkie pliki z numerem wersji podają 0.20.190.
- [x] AC-02: Od tagu v0.20.189 doszła tylko zmiana #866 i ten ticket.

## Ryzyka i Uwagi
- Wydanie niczego samo nie zmienia w repozytoriach; każde przyjmuje je osobnym PR-em.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-599/`.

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
