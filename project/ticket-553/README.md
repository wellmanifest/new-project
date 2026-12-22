# Ticket 553: work_start_check: clear verified merged released pending-delta paths

- **ID**: ticket-553
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-21

## Cel i Zakres
Usunięcie fałszywego blokowania `HANDOFF_REQUIRED` (`pending-delta`) w `scripts/work_start_check.py` (Planfile `PLF-31546`, Fixes #673), gdy zachowany kanoniczny worktree posiada zweryfikowany terminalny receipt typu `merged` dla dokładnego `headSha`, kanonicznie zwolniony lease (`phase == "released"`), czysty stan working tree / indeksu oraz identyczną treść drzewa dla pokrytych ścieżek w `allowedPaths` względem docelowej gałęzi (`target_sha`). Checkout oraz refy pozostają w pełni zachowane read-only.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Zweryfikowany terminalny receipt `merged` + niezmieniony `headSha` gałęzi + czysty indeks/working tree + kanoniczny lease w fazie `released` zwalniają wyłącznie pokryte ścieżki `allowedPaths` o identycznej zawartości i trybie względem `terminalSha` oraz `target_sha`, zachowując checkout i pozwalając na nową alokację (`NEW_TICKET_CANDIDATE`).
- [x] AC-02: Każda nieścisłość lub rozbieżność — brudne/ukryte (`assume-unchanged`) bajty, nowe commity na gałęzi, niewydany/niezweryfikowany/anulowany (`owner-decision`) receipt, brakujący/niezwolniony/błędny lease lub ścieżka zmieniona poza zakresem albo rozbieżna z `target_sha` — pozostaje zablokowana fail-closed (`HANDOFF_REQUIRED` / `ASSIST_READ_ONLY`).

## Ryzyka i Uwagi
- Risk 1: Regresja istniejących testów `work_start`, kontrolera lub hashy raportu `observationDigest`. Mitygacja: brak zmian schematu raportu, brak nowych bezwarunkowych importów poza `ticket_activity`, ponowna weryfikacja skrótów lease/registry/czystości przed zwróceniem raportu oraz pełny zestaw testów regresyjnych.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-553/`.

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
