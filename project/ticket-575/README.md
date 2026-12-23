# Ticket 575: chore(hooks): add versioned installer markers to githooks (NP-100)

- **ID**: ticket-575
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-23

## Cel i Zakres
Add the versioned installer marker `# new-project-installer: v1` right below the shebang in `.githooks/{commit-msg,pre-commit,pre-push}` and `template/files/{commit-msg,pre-commit,pre-push}.template.sh` to resolve `GOV-WORKTREE-TOOLING-005` findings reported in `wellmanifest/new-project#834` (`NP-100`).

Note: The companion `GOV-WORKTREE-OVERLAP-001` finding on `ticket-546` belongs to a foreign expired lease (`agent:opencode`) and is intentionally left untouched here.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: All 3 hooks under `.githooks/` and all 3 matching templates under `template/files/` carry `# new-project-installer: v1` matching `wellman.worktree_tooling_check._INSTALLER_MARKER_RE` and pass `bash -n`.
- [x] AC-02: `scripts/governance_check.py --actor ci` exits 0 (`GOV-PASS`) and `tests/agent-hosts.test.sh` passes without regression.

## Ryzyka i Uwagi
- Risk 1: Adding a comment line changes file hashes for future adopters that refresh managed copies; existing lockfiles remain valid until upgraded through normal adoption.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-575/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 63 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
