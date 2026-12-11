---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "pr-autonomy-delivery-gaps",
  "kind": "analysis",
  "version": 1,
  "title": "Why ecosystem pull requests stall in autonomous delivery",
  "status": "proposed",
  "owner": "wellmanifest/new-project",
  "created": "2026-12-11",
  "updated": "2026-12-11",
  "review_after": "2027-01-11",
  "source_revision": "f3cae9a4d342a60393618bab043ee8921a37f2de",
  "affected_repositories": [
    "wellmanifest/new-project"
  ],
  "evidence": [
    "https://github.com/wellmanifest/new-project/pull/720",
    "https://github.com/wellmanifest/new-project/pull/726",
    "https://github.com/wellmanifest/new-project/pull/728",
    "https://github.com/wellmanifest/new-project/pull/730",
    "https://github.com/wellmanifest/wellm/pull/10"
  ]
}
---

# Analysis: why ecosystem pull requests stall in autonomous delivery

<!-- docs:section question -->
## Question

Why did small, correct pull requests (for example new-project #720) take hours
to reach `main`? Which defects in the generator, the gate, CI and the merge
controller (Validator) stop autonomous agents from delivering them unattended?

<!-- docs:section scope -->
## Scope

The scope is the new-project delivery path (ticket allocation, local gate, CI,
Validator merge, release) and the first native adoption of 0.20.173 in
wellmanifest/wellm (#10). Koru and Heyasa appear only as candidate actors; their
code was not changed.

<!-- docs:section method -->
## Method

The method was to replay the timelines of #720, #726, #727, #728 and wellm #10.
For each one:

- read the CI job logs and the Validator journal (`validator-local-reconcile-*`);
- check the `main` protection settings;
- reproduce each failure locally in a ticket worktree before fixing it.

<!-- docs:section evidence -->
## Evidence

- **#720.** An intent edit (XS, `estimatedMinutes` 15) failed GOV-DELIVERY-001
  in CI but passed the local gate. The red check went unnoticed for about 3h45m.
- **#720 behind main.** `main` has `strict: true`. The Validator verified the
  behind PR in full and then received HTTP 405 "required status checks are
  expected". It classified this as `MergeOutcomeUnknown` and went into
  `retry_cooldown`. `local_reconcile.py` never passes `--update-branch`.
- **#728.** Once the PR was current and green, OneDev verified it and the
  Validator merged it about 25 minutes after the last push.
- **wellm #10.** Five independent CI failures followed the adoption:
  - the trust pin `NEW_PROJECT_RUNTIME_SHA` was unset;
  - push runs had no merge base;
  - Windows CRLF checkouts broke managed digests;
  - `sh -n` was run on bash scripts;
  - the pytest plugin was missing inside an e2e image.

  In addition, 184 tracked files had no owning workstream.

<!-- docs:section facts -->
## Facts

1. The local gate compared only committed ranges and missed uncommitted intent
   edits that CI rejected. Fixed in #726, which also made CI run once per PR
   commit.
2. Managed digests hashed raw worktree bytes, so every Windows adopter with
   `* text=auto` failed GOV-SYNC-001. Fixed in #728: the digest covers the
   committed bytes when Git reports its own LF→CRLF checkout conversion.
3. The pytest plugin could not resolve a base on push-triggered runs. Fixed in
   #728: in CI only, it fetches the target branch from origin.
4. Default workstream maps leave adopter-specific trees unowned. After adoption,
   GOV-WORKSTREAM-003 blocks every ticket on those paths. #730 adds warning
   GOV-WORKSTREAM-005. wellm #10 maps its layout explicitly.
5. The ticket generator is correct: the scaffold produces XS with 10 minutes.
   Over-budget estimates come from later hand edits.
6. validator-agent `main` CI has been red since 2026-12-10T18:25 (a subprocess
   timeout in an approval-epoch test). This lowers trust in its own releases.
7. The PyPI upload of a release fails with `invalid-publisher`: no trusted
   publisher is configured.

<!-- docs:section hypotheses -->
## Hypotheses

- An actor using the owner's token ran "Update branch" on #720 twice (Koru
  `publication.update_branch` is the likely source). This raced with the
  Validator and reset its checks. Not confirmed: the pull-request controller
  recorded 0 mutations.
- Most of the hours lost come from the `strict` × Validator interaction, not
  from CI duration. Every merge on `main` makes every other open PR behind.

<!-- docs:section limitations -->
## Limitations

Koru and Heyasa logs were not audited end to end. Hosted-runner queue time was
not measured separately from job time. The wellm findings come from one
adopter; other adopters may show further layout-specific gaps.

<!-- docs:section recommendations -->
## Recommendations

1. **Validator (subactor/validator-agent):**
   - check `behind` before running OneDev or LLM verification;
   - update only the next PR in line;
   - classify 405 "required status checks are expected" as behind, not as an
     unknown merge outcome;
   - pass `--update-branch` from `local_reconcile.py`.
2. **Either-or:** replace `strict: true` with a merge queue, or keep `strict`
   and let only the Validator update branches. Disable other update actors
   (Koru).
3. **Alerting:** report a red required check on an open agent PR within one
   reconcile cycle instead of leaving it to retry.
4. **Adopters:** after upgrading to 0.20.174, treat GOV-WORKSTREAM-005 as an
   adoption task and map every tracked path before the first delivery ticket.
5. **Owner-only steps:** setting the protected `NEW_PROJECT_RUNTIME_SHA`
   variable and the PyPI trusted publisher stay with the owner. They are trust
   roots and must not be set by the PR they protect.
