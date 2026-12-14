# Ticket 519: Set the default idle takeover threshold to 10 minutes

- **ID**: ticket-519
- **Owner**: agent:claude
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-12

## Cel i Zakres

The owner asked on 2026-12-12 to shorten the idle takeover threshold from 15 to
10 minutes, permanently. Change the default that new adoptions receive and the
hub's own policy. `leaseMinutes` (120), the schema bounds (5-240) and every
ownership, lease and review check stay as they are.

An upgrade preserves the value of an existing adopter, so repositories that
already carry 15 need their own ticket.

`docs/STANDARD_UPGRADE.md` still says "15/120": ticket-478 holds uncommitted
changes to that file, so the sentence is left for a follow-up.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: Both shipped manifests and a fresh adoption carry 10/120 and pass
  the policy validator (`tests/idle_takeover_test.py`,
  `tests/adoption_upgrade_harmonization_test.py`).

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-519/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 64 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
