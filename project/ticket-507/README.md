# Ticket 507: Shorten the governance feedback loop: local gate sees uncommitted work, CI runs once per PR commit

- **ID**: ticket-507
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-10

## Cel i Zakres
PR #720 needed two extra CI rounds (~15 minutes each) before it could merge:
- The bare local gate (`./project/governance-check.sh`) on a ticket branch
  infers `--base` and then checks only the committed range. An uncommitted
  intent edit (here an XS estimate above the 10-minute class limit) was
  invisible locally. It was committed afterwards and failed in CI as
  `GOV-DELIVERY-001`.
- `ci.yml` runs on every `push` and every `pull_request`, so each ticket-branch
  commit ran the ~13-minute `test` job twice, competing for runners.

The scope is:
- a bare inferred-base run on `HEAD` also includes tracked edits and
  untracked files;
- the preflight cache key records that mode;
- `push` CI runs only on `main`, and pull requests are validated by the
  `pull_request` run.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: an inferred-base local run sees uncommitted and untracked work;
  explicit `--base`/`--head` and `--changed-file` runs are unchanged
  (`tests/ticket_branch_base_test.py`).
- [x] AC-02: ticket-branch pushes no longer start a duplicate `push` run;
  required checks (`test`, `windows-governance`) still come from
  `pull_request`.

## Ryzyka i Uwagi
- Risk 1: direct pushes to non-main branches without a PR get no CI. Merges
  happen only through PRs, and `main` keeps push CI.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-507/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 72 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
