# Ticket 513: bootstrap: admit a committed legacy ticket carrier in scaffold migration

- **ID**: ticket-513
- **Owner**: agent:opencode
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-11
- **Consumer**: maskservice/c2004 PLF-27187 / #824, upstream #639

## Goal and scope

Allow `validate_wellman_scaffold` to accept a legacy checkout whose committed
`.governance/manifest.json` is exactly the minimal scaffold plus an unchanged
`ticket` carrier with the canonical key set and scalar/list types. Unknown
manifest extensions, invalid ticket contracts and uncommitted carriers must
remain fail-closed. The migration still replaces the carrier with the standard
projection, so no legacy policy survives adoption.

In scope:
- `scripts/create_adoption_lock.py` — predicate change.
- `tests/adoption_legacy_scaffold_test.py` — committed-carrier migration and
  uncommitted-carrier refusal regression tests.

Authorization: the repository owner asked the agent to continue and execute
the prepared upstream fix in this session.

## Acceptance criteria

- [ ] AC-01: committed carrier with canonical key set/types is accepted; ticket+extra keys, invalid ticket contract and uncommitted carrier are refused.
- [ ] AC-02: fixture migration with a committed carrier reports the reviewed 136 changes; `--upgrade` installs `project/new-ticket.sh` and replaces the carrier with the canonical projection.
- [ ] AC-03: `tests/adoption_legacy_scaffold_test.py` passes and `./project/governance-check.sh` is green.

## Risks

- The predicate admits one additional standard-owned carrier only; unknown keys stay refused and the migration replaces the carrier bytes. Verified on the real C2004 manifest and on a synthetic fixture.

## Tracking boundary

Source, tests and scripts stay in their normal directories; this ticket holds
the intent and acceptance evidence only.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 59 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
