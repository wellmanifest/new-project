# Ticket 560: Accept committed legacy ticket carrier in native bootstrap checks

- **ID**: ticket-560
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Align `bootstrap_scaffold_at_head()` in `scripts/work_start_check.py` and `initial_adoption_seed_paths()` in `scripts/governance_check.py` (plus its bundled mirror `packages/wellman/src/wellman/_bundled/governance_check.py`) with the exact closed `{schema, standard, ticket}` committed legacy scaffold carrier already accepted by `scripts/create_adoption_lock.py` and `scripts/worktree_overlap_check.py` (Fixes #779).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Admit exact closed `{schema, standard, ticket}` committed `.governance/manifest.json` carriers in `work_start_check.py`, `governance_check.py`, and the bundled `_bundled/governance_check.py` mirror while preserving HEAD, receipt, lease, and publication checks.
- [x] AC-02: Add real-Git regression coverage in `tests/scaffold_bootstrap_test.py` verifying migration + native bootstrap allocation + `initial_adoption_seed_paths()` pass for valid carriers and reject malformed, duplicate-key, or extra-key carriers.

## Ryzyka i Uwagi
- Carrier key validation enforces strict equality against `LEGACY_TICKET_CARRIER_KEYS` (`root`, `directoryPattern`, `intentFile` strings; the 6 list fields of strings) and duplicate-key JSON rejection (`object_pairs_hook`), failing closed on any unknown or malformed input.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-560/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 61 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
