# Ticket 585: Report bootstrap ticket high-water counter in installer preview (Fixes #837)

- **ID**: ticket-585
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-25

## Cel i Zakres
Fixes #837: report `.git/new-project-ticket-high-water` status during installer preview (`--check --migrate-wellman-scaffold` / `--check --bootstrap-native-adoption`) by reusing `work_start_check.bootstrap_prior_reservation`, and refuse `--upgrade` before writing any files when the counter is blocking or invalid.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `--check` reports `BLOCKED ticket counter: ...` (exit `1`) when the counter exceeds committed tickets or is invalid/non-regular, and `NOTE ticket counter: ...` when covered by committed tickets at `HEAD`.
- [x] AC-02: `--upgrade` refuses with the exact cause before writing any files when the counter is blocking or invalid.

## Ryzyka i Uwagi
- Risk 1: Unborn repositories without `HEAD` return `(None, None)` so fresh unborn initialization is unaffected.
- Risk 2: Existing `bootstrap_prior_reservation` logic is reused directly without duplicating validation rules.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-585/`.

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
