# Ticket 528: Make continuity --pending failures actionable (GITHUB-660)

- **ID**: ticket-528
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-13

## Cel i Zakres
Usunąć trap `GOV-CONTINUITY-001` w `work_continuity.py --pending`: zamiast
komunikatu bez kontekstu pokazać liczbę pól, oczekiwany format i gotowy
przykład. Zachować CSV `kind,state,idempotencyKey[,effectRef]` i dodać
równoważny obiekt JSON, aby uniknąć kruchości cytowania i przecinków.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Błędny CSV/JSON `--pending` zwraca `GOV-CONTINUITY-001` z liczbą
  pól lub nazwą brakującego klucza, formatem i pełnym przykładem użycia.
- [x] AC-02: Poprawny obiekt JSON i poprawny CSV dają ten sam rekord efektu;
  testy pokrywają oba kształty oraz komunikaty błędów.

## Ryzyka i Uwagi
- Risk 1: JSON jest alternatywą wejścia CLI, nie zmianą schematu checkpointu;
  wynik nadal przechodzi przez `validate_pending_effect`.
- Risk 2: Puste pola i nie-stringi są odrzucane wcześnie, więc dalsza walidacja
  nie ukrywa przyczyny za ogólnym błędem enum/referencji.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-528/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
