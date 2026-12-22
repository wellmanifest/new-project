# Ticket 574: Document free-plan branch protection limit and merge readiness guard (NP-064)

- **ID**: ticket-574
- **Planfile**: NP-064 (required-checks documentation follow-up to `#830` / `#831`)
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-22

## Goal and scope

Document the GitHub Free private-repository branch-protection limitation (`403 Upgrade to GitHub Pro`) and usage of the read-only fail-closed evaluator `scripts/merge_readiness_check.py` inside `docs/GOVERNANCE_ENFORCEMENT.md`, and remove the stale hardcoded check list (`test, windows-governance`) that omitted `onedev/local-verify`.

Note: `subactor-pr-controller` enforcement remains tracked separately under `NP-064`.

## Acceptance criteria

- [x] AC-01: `docs/GOVERNANCE_ENFORCEMENT.md` removes the stale hardcoded check list and points readers directly to `governance/required-checks.json`.
- [x] AC-02: `docs/GOVERNANCE_ENFORCEMENT.md` documents the free-plan branch-protection limit (`403 Upgrade to GitHub Pro`) and `scripts/merge_readiness_check.py` usage (`grantsAuthority: false`), passing `governance-check.sh`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-574/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
