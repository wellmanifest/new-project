# Ticket 562: Recheck explicit ticket scope against refreshed target before reserving identity

- **ID**: ticket-562
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Recheck explicit `--path` scope against the resolved governance manifest at the refreshed remote target `base_sha` (when `base_sha != local_base` under `--refresh-remote`) in `project/new-ticket.sh` BEFORE reserving the ticket number, creating the branch/worktree, or writing a lease (Fixes #778).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Resolve the ownership manifest directly from exact Git commit `base_sha` (supporting both `.governance/manifest.json`, `.governance/manifest.base.json`, and canonical hub `governance/manifest.hub.json` resolution) and validate explicit `--path` ownership before `reserve_ticket_number` or `git worktree add`.
- [x] AC-02: Add real-Git regressions in `tests/ticket-allocation-worktree.test.py` confirming refusal with zero reserved high-water, branch, worktree, or lease side effects when `origin/main` removes ownership or workstream, and confirming valid refreshed-target scope binds `HEAD` and `acceptedBaseSha` to `refreshed`.

## Ryzyka i Uwagi
- Seed, SQLite, bootstrap adoption, and `--standard-adoption-plan` flows remain unchanged outside this pre-reservation guard.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-562/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 47 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
