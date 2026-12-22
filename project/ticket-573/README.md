# Ticket 573: Pass push commit range in reusable governance gate (NP-066)

- **ID**: ticket-573
- **Planfile**: NP-066 (upstream `#733`, direction 3 in hub reusable workflow)
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-22

## Goal and scope

When `.github/workflows/governance-gate-reusable.yml` runs on a `push` event (e.g., merge commit onto a default branch), `github.event.pull_request.*` is empty, so `range_arguments` stayed empty and the gate could fail `GOV-MATERIAL-001` on carrier-only commits like `project/TICKETS.md`.

Pass `EVENT_NAME`, `PUSH_BEFORE_SHA` (`github.event.before`), and `PUSH_HEAD_SHA` (`github.sha`), and derive `--base "$PUSH_BEFORE_SHA" --head "$PUSH_HEAD_SHA"` when `EVENT_NAME == "push"`, both SHAs are valid 40-hex commits (`PUSH_BEFORE_SHA` non-zero), both exist in `GOVERNANCE_ROOT`, and `PUSH_BEFORE_SHA` is an ancestor of `PUSH_HEAD_SHA`. PR events, scheduled runs, and partial-range failures remain unchanged.

Note: older adopter workflows (e.g., vendored `new-project-governance.yml` in `semcod/goal`) and actor-specific carrier exemptions remain separate follow-ups outside this hub workflow fix.

## Acceptance criteria

- [x] AC-01: Valid fast-forward `push` events pass `--base <before> --head <sha>` to the governance runtime (including paths with spaces).
- [x] AC-02: Zero SHA, missing commits, non-ancestor force-pushes, malformed SHAs, and non-`push` events fall back cleanly to no range; PR range and partial-range rejection stay unchanged.
- [x] AC-03: `tests/ci_push_range_test.py` is wired into `.github/workflows/ci.yml` and passes alongside `tests/ci-pr-range.test.py` and `governance-check.sh`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-573/`.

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
