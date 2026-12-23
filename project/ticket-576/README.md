# Ticket 576: Continue first adoption after old local allocations and accept registration locks without GEMINI.md

- **ID**: ticket-576
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-23

## Cel i Zakres

Two repositories that keep committed historical tickets cannot start their first
native adoption (issues #836 and #837):

- An old ticket counter in the clone refuses the first allocation, even when the
  committed tickets are already above it.
- A baseline registration made before `GEMINI.md` was listed is refused, although
  the file is committed and unchanged.

Both checks accept only these exact cases, and each refusal names its cause.
A preview of the counter check in the installer is out of scope.

SESSION_EXECUTION_AUTHORIZATION: the owner asked on 2026-12-23 to continue the
adoption rollout after both blockers and this ticket were presented.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: A counter at or below the highest ticket committed at HEAD allows the first allocation; a higher, malformed or linked counter is refused with its cause and without writes.
- [x] AC-02: A registration without `GEMINI.md` migrates when the file is committed and unchanged; every other tampering case is still refused.

## Ryzyka i Uwagi

- A counter written by a native allocation must never be accepted. It is always above every ticket committed at the receipt-bound HEAD, so the comparison refuses it; the existing test of a second allocation covers this.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-576/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 60 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
