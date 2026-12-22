# Ticket 572: Wire merge readiness check tests into CI (NP-064)

- **ID**: ticket-572
- **Planfile**: NP-064 (follow-up to `ticket-571` / PR `#830`)
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-22

## Goal and scope

Rename `tests/test_merge_readiness_check.py` to `tests/merge_readiness_check_test.py` (matching repository `*_test.py` convention) and wire it into `.github/workflows/ci.yml` so CI executes the suite and the workflow coverage assertion covers it.

## Acceptance criteria

- [x] AC-01: `tests/test_merge_readiness_check.py` is renamed to `tests/merge_readiness_check_test.py` and passes (`8/8 OK`).
- [x] AC-02: `.github/workflows/ci.yml` invokes `python3 tests/merge_readiness_check_test.py`, passing the CI suite-wiring check and `governance-check.sh`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-572/`.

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
