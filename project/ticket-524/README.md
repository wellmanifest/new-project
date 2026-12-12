# Ticket 524: Base refresh-remote allocations on origin main

- **ID**: ticket-524
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-12

## Cel i Zakres

Issue #751: `new-ticket.sh --refresh-remote` fetchuje origin, ale tworzy
worktree z lokalnego `refs/heads/main`. Gdy lokalny main pozostaje w tyle za
świeżo zmergowanym `origin/main`, nowy ticket startuje bez tych commitów. Ten
ticket naprawia wybór bazy i dodaje regresję na odświeżony origin.

## Zmiana

1. `project/new-ticket.sh` — przy jawnym `--refresh-remote` baza nowego
   worktree pochodzi z odświeżonego `refs/remotes/origin/<target>` tylko gdy
   lokalny target jest jego przodkiem (stale local main). Gdy lokalny main ma
   własne commity (ahead/diverged), pozostaje bazą, więc fixture'y i commity
   lokalne nie znikają. Bez flagi zachowanie jest bez zmian; pusty remote
   zachowuje fallback.
2. `tests/ticket-allocation-worktree.test.py` — dwie regresje: lokalny main i
   tracking ref są starsze od bare origin (worktree ma startować z origin), oraz
   lokalny main ma własny commit ahead (worktree ma zachować lokalny commit, a
   nie cofać się do origin).

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: `--refresh-remote` tworzy worktree z odświeżonego `origin/main`.
- [x] AC-02: bez `--refresh-remote` baza pozostaje lokalnym targetem;
  lokalne ahead/diverged przy `--refresh-remote` również nie jest tracone.
- [x] AC-03: nowa regresja i pełny `tests/ticket-allocation-worktree.test.py`
  przechodzą; `./project/governance-check.sh` przechodzi.

## Ryzyka i Uwagi
- Risk 1: zmiana wyłącznie dla jawnego `--refresh-remote`; domyślna ścieżka
  zachowuje lokalne refs i nie zmienia zachowania adopterów.
- Risk 2: remote może być niedostępny; fetch już fail-closed, a brak remote
  zachowuje fallback do lokalnego targetu.

## Dowody

- Przed: issue #751 i repro w `.subactor/recovery/uritask-ticket751`:
  local main `2ab8…`, origin/main `f537…`, worktree `2ab8…`, exit 1.
- Po: candidate z `base_sha` z odświeżonego origin/main: worktree `f537…`,
  exit 0.
- Regresje: `test_refresh_remote_allocates_from_refreshed_origin_main` oraz
  `test_refresh_remote_preserves_an_ahead_local_target`.
- Targeted bieg obu testów → 2 tests OK.
- Pełny `tests/ticket-allocation-worktree.test.py` przez `uritask harness`:
  exit 0, ~176.7 s, 0 LLM.
- `bash tests/governance-scripts.test.sh` → `governance scripts: PASS`.
- `./project/governance-check.sh` → `GOV-PASS: passed (0 errors, 0 warnings)`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-524/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 50 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
