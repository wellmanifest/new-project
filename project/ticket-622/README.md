# Ticket 622: Recheck a worktree overlap audit after a verified concurrent retirement

- **ID**: ticket-622
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-02

## Cel i Zakres
Seeded read-only from Planfile ticket `PLF-44649` (https://github.com/wellmanifest/new-project/issues/905).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Reproduce the disappearance between registry discovery and inspection with isolated synthetic repositories. When independent terminal, release and fresh registry evidence proves a concurrent clean retirement for the same repository and exact path, allow at most one complete re-scan with fresh candidates, Git directories, identity and overlap checks. Record the reason concisely.
- [x] AC-02: Preserve failure on stale or dangling registrations, unknown or active leases, missing terminal proof, replaced or moved paths, inconsistent identity, unrelated Git errors and repeated change during the second scan. A new conflicting checkout visible on the fresh scan must still block the writer. Never skip unchecked candidates, change the registry or take over another lease.
- [x] AC-03: Exercise both discovery and inspection failure cases offline, including unchanged errors and a real overlap. Run the existing overlap suite and governance checks and request independent validation. No live cleanup, bypass, rollout or deployment.

## Ryzyka i Uwagi
- Recovery is confined to one fully repeated audit of the same primary after an independently verified, clean, merged release. Every missing or changed proof blocks inspection. No registry mutation or adoption rollout.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-622/`.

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
