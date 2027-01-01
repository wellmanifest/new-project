# Ticket 619: Respect bracket and single-character path patterns during ticket allocation (PLF-44671)

- **ID**: ticket-619
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-01

## Cel i Zakres
Observed a deterministic work-start refusal while handling the owner's authorized URI process dependency work. A concrete path such as scripts/12-export.py is covered by scripts/[0-9][0-9]-* under governance_check.matches, but work_start_check.intersects via worktree_overlap_check.globs_may_overlap treats the bracket ranges as literal text. The same issue affects every numbered script with this policy. Verify the current hub before changing it. Keep the existing control boundary and reject actual overlaps.

SESSION_EXECUTION_AUTHORIZATION under the owner request to repair ServiceRadar URI dependencies and submit the scoped revision for independent validation. PLF-44671 owns only the governance and release paths listed in this ticket. No deployment or consumer adoption.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Reproduce a concrete matching path with bracket ranges, a nonmatching path, an unrelated prefix, and a nested path. Compare governance, work-start and overlap results.
- [x] AC-02: Use the existing segment-aware semantics for exact paths. Preserve fail-closed behavior for uncertain wildcard pairs, double-star handling, tracked ownership and protected leases.
- [x] AC-03: Run the actual hub tests and a representative adopted fixture. Follow the published hub delivery procedure for generated artifacts and independent review. No manual edits to downstream managed hashes or protected controls.

## Ryzyka i Uwagi
- Risk 1: Overlapping wildcard scopes can be broader than a single named path. Compare both argument orders and distinguish a possible collision from permission to write.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-619/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 74 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
