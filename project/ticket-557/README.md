# Ticket 557: Preserve branch-only ticket numbers during first native allocation

- **ID**: ticket-557
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Include canonical ticket numbers from preserved branch-only historical ticket refs (`refs/heads/ticket/NNN-<slug>` and `refs/remotes/<remote>/ticket/NNN-<slug>`) inside `refs_highest()` in `project/new-ticket.sh` during exact first native adoption (`--bootstrap-adoption-digest`), while preserving committed `project/ticket-*` ticket-number floors, retaining rejection of unintegrated or actively leased historical refs, and keeping normal file-backed follow-up allocation unchanged (Fixes #712, Planfile `PLF-33817`, Refs `oqllm/docs#4`).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Preserve branch-only tickets `001` and `002` and reserve `ticket-003` on exact first native allocation (`--bootstrap-adoption-digest`), followed by `ticket-004` on the normal file-backed path.
- [x] AC-02: Preserve committed `project/ticket-*` floors above branch-only refs, count remote branch-only refs, and reject nonintegrated or actively leased historical refs via real-Git regressions in `tests/adoption_legacy_scaffold_test.py`.

## Ryzyka i Uwagi
- Branch-only ref counting in `refs_highest()` activates strictly under explicit `--bootstrap-adoption-digest` (after `work_start_check.py` verifies exact first adoption, strict integration into `HEAD`, clean state, and zero live leases on those refs).
- Test-scope extension after #816 retired: added `tests/scaffold_bootstrap_test.py` and `tests/bootstrap_upgrade_receipt_test.py` so pre-existing fixtures with integrated `ticket/003-historical` expect `ticket-004` rather than `ticket-001` per #712.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-557/`.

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
