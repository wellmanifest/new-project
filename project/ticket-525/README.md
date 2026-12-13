# Ticket 525: Do not count quarantine evidence as active work

- **ID**: ticket-525
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-12

## Cel i Zakres

Issue #756: `work_start_check` traktował checkouty w `.worktrees/.quarantine/**`
i `.subactor/recovery/**` jako aktywną, nieprzypisaną pracę. Kontroler sam
parkuje tam tickety jako dowód, więc zdrowa repozytorium blokowało nowe
alokacje. Te ścieżki muszą pozostać widoczne w raporcie, ale nie mogą zajmować
slotu workstreamu ani blokować dysjunktywnej pracy.

## Zmiana

1. `scripts/work_start_check.py` — nowy `preserved_evidence()` obejmuje
   `.worktrees/.quarantine/**` i `.subactor/recovery/**`; takie checkouty mają
   `active: false`, authority `preserved-evidence`, są pomijane w projekcji
   unassigned/pending blockers i nie zwiększają `activeTicketCount`.
2. `tests/work_start_test.py` — regresja dla czytelnego, ważnego ticketu w obu
   lokalizacjach: raport ma trasę `NEW_TICKET_CANDIDATE`, `activeTicketCount=0`,
   brak blockerów, a wpis pozostaje widoczny jako nieaktywny dowód.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: ważny ticket w quarantine/recovery nie jest aktywny i nie blokuje
  dysjunktywnej alokacji.
- [x] AC-02: raport nadal zawiera wpis dowodowy z `active:false`.
- [x] AC-03: `python3 -B tests/work_start_test.py` i
  `./project/governance-check.sh` przechodzą.

## Ryzyka i Uwagi
- Risk 1: quarantine/recovery nadal może zawierać prawdziwą, niebezpieczną
  pracę; jest widoczny w raporcie i nie jest usuwany, tylko nieaktywny.
- Risk 2: ścieżka recovery musi być pod primary; foreign katalogi pozostają
  fail-closed.

## Dowody

- Issue #756: `activeTicketCount: 2` i blocker `unassigned-ticket` dla
  `subactor/platform/.worktrees/.quarantine/PLF-34785-...`.
- Po zmianie: test quarantine/recovery → `NEW_TICKET_CANDIDATE`,
  `activeTicketCount: 0`, brak blockerów.
- `python3 -B tests/work_start_test.py` przez `uritask harness`: exit 0,
  ~150.8 s, 0 LLM.
- `./project/governance-check.sh` → `GOV-PASS: passed (0 errors, 0 warnings)`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-525/`.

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
