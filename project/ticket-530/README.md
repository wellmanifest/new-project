# Ticket 530: Name the owning workstream for out-of-stream paths (GITHUB-660)

- **ID**: ticket-530
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-13

## Cel i Zakres
Usunąć trap `GOV-WORK-START-001`/`GOV-WORKSTREAM-003`: gdy wybrane `--path`
należą do innego workstreamu, admission ma przed alokacją wskazać właściciela
ścieżki i zasugerować poprawne `--workstream`, zamiast ogólnego komunikatu o
niekompletnej obserwacji.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `inspect` odrzuca ścieżkę spoza wybranego workstreamu z nazwą
  właściciela (lub „no declared workstream”), a CLI zwraca to w `reason` z
  kodem `GOV-WORKSTREAM-003` przed utworzeniem worktree.
- [x] AC-02: Testy pokrywają ścieżkę należącą do innego workstreamu, ścieżkę
  nieposiadaną oraz zachowanie poprawnej alokacji w wybranym streamie.

## Ryzyka i Uwagi
- Risk 1: Właściciel jest wyliczany przez przecięcie wzorców; ścieżka może
  należeć do wielu workstreamów (np. `pyproject.toml`). Wybrany stream ma
  pierwszeństwo, a konflikt pozostaje do rozstrzygnięcia przez gate.
- Risk 2: Komunikat ujawnia tylko ścieżki i nazwy workstreamów z manifestu;
  nie ujawnia argumentów spoza repo ani danych remote.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-530/`.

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
