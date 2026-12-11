# Ticket 514: bootstrap: support a complete multi-caller reusable plan

- **ID**: ticket-514
- **Owner**: agent:opencode
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-11
- **Consumer**: maskservice/c2004 PLF-27187 / #824, upstream #639

## Goal and scope

Add a backward-compatible `new-project.bootstrap-reusable-plan/v2` shape that
lists **every** reusable caller, each bound to the committed HEAD, pinned to an
exact callee SHA and paired with its reviewed source bytes. The existing v1
single-caller plan keeps working, and a plan that leaves any target caller
uncovered must still fail closed.

In scope:
- `scripts/create_adoption_lock.py` — normalize v1/v2 plans and project all
  callers in one mirror/lock.
- `tests/bootstrap_reusable_plan_test.py` — complete v2 plan projects both
  checks; an incomplete v2 plan refuses.

Authorization: the repository owner instructed the agent to continue and
execute the prepared fix in this session. The branch was refreshed onto main
89569daf (ticket-513 landed there); intent acceptedBaseSha was updated
accordingly.

## Acceptance criteria

- [ ] AC-01: v1 single-caller behavior and its multiple-caller refusal are unchanged.
- [ ] AC-02: v2 complete plan resolves all callers, writes all source/lock entries in the mirror and projects every required check.
- [ ] AC-03: v2 plan missing a caller refuses; tests and governance-check pass.

## Tracking boundary

Source and tests stay in their normal directories; this ticket holds intent and
acceptance evidence only.
