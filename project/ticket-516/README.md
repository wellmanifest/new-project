# Ticket 516: Release 0.20.175

- **ID**: ticket-516
- **Owner**: agent:opencode
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-11
- **Consumer**: maskservice/c2004 adoption / #824

## Goal and scope

Prepare the 0.20.175 patch release containing the post-0.20.174 changes:
the backward-compatible multi-caller bootstrap reusable plan (ticket-514) and
the verified fast-forwarded merge-commit ticket-branch acceptance (ticket-515).
Bump VERSION, both governance manifests and the wellman package version, and
record the entries in CHANGELOG. The annotated tag and GitHub Release remain a
protected owner/Validator publication step.

In scope:
- `VERSION`, `CHANGELOG.md`, `governance/manifest.default.json`,
  `governance/manifest.hub.json`, `packages/wellman/pyproject.toml`.

## Acceptance criteria

- [ ] AC-01: VERSION, both manifests and packages/wellman/pyproject.toml agree on 0.20.175 and CHANGELOG records the release.
- [ ] AC-02: `./project/governance-check.sh` passes; the published tag can be verified by standard-release.

## Tracking boundary

Release metadata only; no runtime or consumer effect in this ticket.
