# Ticket 547: Adopt safe empty cache seed in new projects

- **ID**: ticket-547
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-20

## Goal and scope

Complete the operator-transferred 0.20.178 cache declaration draft under
NP-090 / PLF-38141 / issue #798. Preserve the existing nine-file change,
including the root `.cache` and package seed, but give generic
projects an empty `entries` list. A seed cannot determine whether an
arbitrary `work/*` directory contains disposable data.

The Fixmem dry-run fixture showed that a successful `result.json` can
make the original broad seed select synthetic unique data. An empty seed
selects nothing and a project-specific declaration selects only its
specified job. All fixture bytes were preserved. The source handoff was
explicitly authorized by the operator after checking controller claims,
leases and running processes. The exact original files remain recoverable
from the owner recovery archive and verified Git stash.

## Acceptance criteria

- [x] AC-01: Complete the preserved cache declaration adoption draft with
  an empty generic seed and a package regression test.
- [x] AC-02: Validate the seed against the cache schema and reference
  validator; verify existing project declarations remain project-owned.
- [ ] AC-03: Run targeted regressions and the repository governance gate.
  Record independently reviewed publication evidence separately.

Local verification: two focused template/ownership tests passed, both
cache documents validated against the draft schema and reference checker,
and the governance gate reported zero findings. Publication of the cache
standard and independent review are pending.

## Scope and evidence

The accepted base and allowed paths are recorded in intent.json. No
existing project cleanup or unrelated standard changes are in scope.
Owner recovery receipt: `.subactor/recovery/fixmem-np090-owner-handoff-20261220.json`.
Raw fixture reports remain in ignored recovery storage.

## CI follow-up

Hosted CI exposed release-version drift, the new test class missing from the
explicit suite, and the compatibility impact of making `.cache` mandatory.
The bootstrap still seeds an empty declaration and preserves existing files
and directories. Older repositories and governance fixtures may omit it.
The separate release ticket will synchronize all version fields.
