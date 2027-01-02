# Ticket 623: Restore the pinned Registry SQLite allocation tests with real hub identity and writer fencing

- **ID**: ticket-623
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-02

## Cel i Zakres
Seeded read-only from Planfile ticket `PLF-44724` (https://github.com/wellmanifest/new-project/issues/916).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Reproduce the four failures against the pinned modules explicitly supplied in a private local fixture. Use a valid canonical hub identity for that synthetic fixture only. Retain the missing-origin and foreign-origin rejection behavior. No network or unauthorised registry acquisition.
- [x] AC-02: Use the current allocator contract, test-owned issued leases and current fencing for successful hooks. Verify the actual checkout and reserved IDs across SQLite and file storage. Confirm stale or missing leases, inactive tickets, missing inputs, invalid scope and a changed module are refused by the intended checks. No disabling or bypassing hooks, fabricated approvals, fixture-specific code in production, relaxing assertions or extra skips.
- [x] AC-03: Run the SQLite suite with the independently pinned Registry modules and no skips. Also run the ordinary no-private-input suite, the ticket input and governance checks. Document exact versions, outcomes and any separate technical blocker. Publish only test code through independent validation.

## Ryzyka i Uwagi
- Synthetic hub only. Registry modules remain private and optional. Hooks use test-owned writer proofs. No external actions, authority change or deployment.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-623/`.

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
