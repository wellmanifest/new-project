# Ticket 620: Verify admission of published upgrades with settled squash receipts

- **ID**: ticket-620
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-01

## Goal and scope

PLF-44711 · [wellmanifest/new-project#914](https://github.com/wellmanifest/new-project/issues/914).
SESSION_EXECUTION_AUTHORIZATION under the owner request to continue queued dependencies.
Use the published plan verifier, native allocator and their offline tests. Retain the
installed control and require the complete verified upgrade scope. Do not edit adopters,
retained checkouts, registry records, managed hashes, leases or the work-start checker.

## Acceptance criteria

- [x] AC-01: Reproduce the refusal for an older installed verifier, a new ownership seed and an independently settled squash on isolated repositories.
- [x] AC-02: Admit only an exact recomputed published plan after proving the discrepancy is limited to already settled work. Preserve every other refusal and the full work-start checks.
- [x] AC-03: Exercise modified plans, runtime drift, dirty or active writers, unverified history, unrelated allocation and the native test suites. Request independent review.

## Risks and controls

A stale observation or a marker file cannot confer authority. Use a fresh full-scope
comparison on the same state and require the native release proofs. No release or rollout.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-620/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 57 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
