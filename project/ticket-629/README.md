# Ticket 629: Revalidate an active first adoption after main advances (PLF-44841)

- **ID**: ticket-629
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-02

## Cel i zakres

SESSION_EXECUTION_AUTHORIZATION under the 2027-01-02 owner request. PLF-44841
covers a first native adoption where an upstream merge changes a component
during the original allocation. Revalidate only after both checkouts reach
the exact upstream commit and the owner accepts the new component snapshot.
Keep the existing overlap policy, original receipt, lease and ticket scope.

## Kryteria odbioru

- [x] AC-01: Reject stale owners, changed seeds, divergent history, hidden
  changes and mismatched observations. Verify a real Git fast-forward.
- [x] AC-02: Keep planning read-only and preserve the original allocation
  evidence across retry and subsequent packaging operations.

## Ryzyka i uwagi

No Git ref updates, lease extension, deployment or publication authority.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-629/`.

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
