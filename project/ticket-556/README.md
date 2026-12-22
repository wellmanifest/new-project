# Ticket 556: Emit writerEnvironment in ticket allocation result JSON

- **ID**: ticket-556
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Emit canonical `writerEnvironment` (`NEW_PROJECT_WRITER_ACTOR`, `NEW_PROJECT_WRITER_SESSION`, `NEW_PROJECT_LEASE_REVISION`, `NEW_PROJECT_FENCING_TOKEN`) in `project/new-ticket.sh`'s `new-project.ticket-allocation-result/v1` JSON for delivery allocations with a local lease (`null` for non-Git `scaffold-only` allocations), matching `scripts/idle_takeover.py`, `scripts/bootstrap_packaging_scope.py`, and `scripts/owner_handoff.py` (Refs #659, Planfile `PLF-34033`).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Emit `writerEnvironment` in `new-project.ticket-allocation-result/v1` for both explicit and implicit delivery allocations (`null` for `scaffold-only`).
- [x] AC-02: Document `writerEnvironment` in `docs/information/local-ci-publication.md` and verify `git commit` continuity through `.githooks/pre-commit` without reading `.subactor/leases/*.json`.

## Ryzyka i Uwagi
- `writerEnvironment` reflects initial allocation lease revision/fencing (`1`/`1`); subsequent handoffs or takeovers return updated values from their respective controller commands.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-556/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 54 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
