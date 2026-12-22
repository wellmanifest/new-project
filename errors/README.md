# Error Catalog — `wellmanifest/new-project`

Entrypoint for the `wellmanifest/logs` error-catalog requirement (`GOV-LOGS-MISSING`).

This repository defines **110** stable `GOV-*` diagnostic codes in the
machine-readable registry [`../governance/diagnostics.json`](../governance/diagnostics.json)
and maintains its multi-step operator runbooks in [`../error/README.md`](../error/README.md)
(preserving existing managed paths and links without duplicating files across
`error/` and `errors/`).

## Authority order

When resolving a diagnostic finding, apply sources in strict order:

1. [`../POLICY.md`](../POLICY.md)
2. [`../CONTRIBUTING.md`](../CONTRIBUTING.md)
3. The exact finding emitted by the current check run
4. The linked runbook in `../error/`

Every linked runbook in `../error/` contains the six canonical sections:
`Situation`, `Meaning`, `Safe resolution`, `Verification`, `Do not`, and
`Related rules`.

## Runbook index (`../error/`)

| Runbook | Title |
| --- | --- |
| [`GOV-AGENT-HOST.md`](../error/GOV-AGENT-HOST.md) | `GOV-AGENT-HOST`: host-agnostic agent contract is not active |
| [`GOV-APPROVAL.md`](../error/GOV-APPROVAL.md) | `GOV-APPROVAL` — restore progress through the protected publisher |
| [`GOV-ARCHITECTURE-001.md`](../error/GOV-ARCHITECTURE-001.md) | `GOV-ARCHITECTURE-001`: reconcile architecture ownership |
| [`GOV-CHANGE-LEASE.md`](../error/GOV-CHANGE-LEASE.md) | `GOV-CHANGE-LEASE` |
| [`GOV-HOST-MERGE.md`](../error/GOV-HOST-MERGE.md) | `GOV-HOST-MERGE`: stale autonomous-merge block in host instructions |
| [`GOV-IDLE-TAKEOVER.md`](../error/GOV-IDLE-TAKEOVER.md) | `GOV-IDLE-TAKEOVER` |
| [`GOV-INTENT.md`](../error/GOV-INTENT.md) | `GOV-INTENT` |
| [`GOV-PACKAGING.md`](../error/GOV-PACKAGING.md) | `GOV-PACKAGING`: package metadata does not enforce the standard |
| [`GOV-PHYS.md`](../error/GOV-PHYS.md) | `GOV-PHYS` |
| [`GOV-PUSH.md`](../error/GOV-PUSH.md) | `GOV-PUSH`: direct push to target branch |
| [`GOV-REMEDIATION-INTENT.md`](../error/GOV-REMEDIATION-INTENT.md) | `GOV-REMEDIATION-001/002/003/004` — invalid or inconsistent remediation intent |
| [`GOV-REQUIRED-CHECKS.md`](../error/GOV-REQUIRED-CHECKS.md) | Required-checks drift across declaration, workflow, registry, and ruleset |
| [`GOV-SNAPSHOT-MIGRATION.md`](../error/GOV-SNAPSHOT-MIGRATION.md) | `GOV-SNAPSHOT-MIGRATION`: bounded import proof rejected |
| [`GOV-STANDARD-UPDATE.md`](../error/GOV-STANDARD-UPDATE.md) | `GOV-STANDARD-UPDATE-001`: explicit standard update could not complete |
| [`GOV-TICKET-001.md`](../error/GOV-TICKET-001.md) | `GOV-TICKET-001`: missing active implementation owner |
| [`GOV-TICKET-ACTIVITY.md`](../error/GOV-TICKET-ACTIVITY.md) | `GOV-TICKET-ACTIVITY` |
| [`GOV-TICKET-ALLOCATION.md`](../error/GOV-TICKET-ALLOCATION.md) | `GOV-TICKET-ALLOCATION` and `GOV-TICKET-LOCK` |
| [`GOV-VERSION.md`](../error/GOV-VERSION.md) | `GOV-VERSION`: version drift between `VERSION` and package declarations |
| [`GOV-WORK-CONTINUITY.md`](../error/GOV-WORK-CONTINUITY.md) | `GOV-WORK-CONTINUITY` |
| [`GOV-WORK-START.md`](../error/GOV-WORK-START.md) | `GOV-WORK-START-001` — work admission before allocation |
| [`GOV-WORKSPACE-LIFECYCLE.md`](../error/GOV-WORKSPACE-LIFECYCLE.md) | `GOV-WORKSPACE-LIFECYCLE` |
| [`GOV-WORKTREE-OVERLAP.md`](../error/GOV-WORKTREE-OVERLAP.md) | `GOV-WORKTREE-OVERLAP` |

## Verification

- `wellman check` — confirms `GOV-LOGS-MISSING` is cleared.
- `bash ./project/governance-check.sh` — validates the governance contract and
  diagnostic references.
- Structured `wellmanifest.logs/error/v1` JSON catalog adoption (when added) is
  validated with `wellmanifest/logs` `standard/logs_check.py error-adoption --catalog <path>`.
