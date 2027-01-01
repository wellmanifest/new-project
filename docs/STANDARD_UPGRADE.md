# Standard Upgrade — immutable adoption and protected publication

## Overview

### Preserving target concurrency and idle handoff policy

An immutable upgrade treats an already-installed target's
`coordination.maxActiveTicketsPerWorkstream` and `coordination.idleTakeover`
as target-owned controls. The adopter preserves their exact accepted-base
values, including an explicitly disabled or absent idle policy, while merging
the rest of the published standard. A fresh target receives the release's
defaults (currently WIP 8 and idle takeover 15/120 when enabled).

This compatibility rule does not grant ownership or takeover authority. Exact
writer/session/CAS, scope, lease and protected review checks remain required;
the upgrade itself never transfers ownership. Malformed policy or a target
that no longer extends its installed managed base is rejected by the existing
manifest and allocation gates.

### Terminal owner handoff after published checkout removal (0.20.135)

The local terminal-release controller accepts the explicit current owner's
handoff when the already-merged branch and canonical checkout have both been
removed. In a nonfrozen allocation, `headSha` records the accepted base rather
than the later publication head. The controller verifies that base against
the receipt's merged source using real Git ancestry without replacement refs,
and requires the checkout path, branch and worktree registration to be absent.

Owner/session, exact lease digest and fencing, verified terminal receipt,
atomic journal and filesystem checks remain required. A remaining checkout,
registration or ref, unrelated base, Git failure or reviewed-head mismatch
is refused. This releases only that owner's terminal reservation; it grants
no fresh writer, takeover, cleanup, restoration or merge approval. Preserve
the original lease and receipts until the published controller accepts the
exact request.

This patch also contains the previously approved baseline-equivalent history
repair. Adopt the immutable published release through Goal; an independently
merged but untagged source revision is not a production release.

### Named primary aliases

Native allocation and immutable adoption plans may preserve a named primary
branch other than the target when HEAD, the local target and the observed
`origin` target identify the same commit. An alias with missing or divergent
refs, or a detached primary, is refused. These are observed local refs, not a
claim of network freshness. The primary branch, index and unrelated dirty
files remain unchanged. Native allocation rechecks the exact branch and target
observations immediately before reserving an identity; adoption verification
recomputes the package and target plan. Work-start ownership, WIP, published
source, managed metadata, fencing and independent publication still apply.


### Binding required checks on first adoption (0.20.115)

The adopter binds `.governance/required-checks.json` to the target's real
`OWNER/NAME` in the same pass whenever an `origin` remote exists. To adopt
before `git remote add`, pass `--repository OWNER/NAME`; a value that disagrees
with an existing origin is refused. Without either, the template marker
`unresolved/adopter` is kept and the adopter prints `UNBOUND ...` instead of
inventing an identity. The required-checks gate (`GOV-SYNC-001`) then names the
detected origin, or its absence, and the deterministic remedy: rerun the
managed updater at the locked `sourceRevision` with `--upgrade`. The updater
remains the only writer; do not edit the placeholder by hand.

### Compare the published PR checks before opening the adoption PR

Record the job names and conclusions from a pull request that used the
same workflow revision. Check the event and the commit SHA. A job called
`test` can publish separate checks such as `test (3.10)` and `test (3.11)`.
Inspect the job condition before treating a skipped job as push-only.
Include the new governance jobs when comparing the target profile.

In the candidate checkout, use a read-only snapshot of the protected
Validator registry for the target repository. Set `REGISTRY_SNAPSHOT` to
the path of that snapshot and run

```sh
python3 .governance/check_required_checks.py --root . \
  --registry "$REGISTRY_SNAPSHOT" --format json
```

For `declaration->validator_registry` and `workflow->validator_registry`,
`missingInRight` lists names absent from the registry. `extraInRight`
lists names present only on the registry side of that comparison. If both
pairs disagree in the same way, check the published names again. The
declaration and workflow parser can agree on a single `test` while the
platform reports four distinct checks.

Stop the migration on a discrepancy. Route an incorrect projection to the
installer and an incorrect profile to its independent registry owner.
Preserve the individual tests while the mismatch is resolved. Repeat the
comparison after correction and verify the checks on the actual PR head.
The comparison grants no approval or publication authority.

### Fresh bootstrap with historical file tickets (0.20.89)

A repository without committed native governance can contain old file tickets.
The fresh bootstrap route accepts those carriers only when every directory
and regular file matches the exact committed tree at the receipt-bound original
HEAD. Historical status text stays unchanged; this observation grants no owner,
closure, retrospective compliance or review approval. Changed, missing,
untracked, symlinked or non-regular carriers require owner reconciliation.

Review and apply the same published immutable adopter with
`--bootstrap-native-adoption` only after preserving and reconciling any partial
installation. Reuse the existing trusted controller; do not fabricate a minimal
manifest to pass scaffold migration. Then confirm the actual primary dirty digest
through the first allocator's `--bootstrap-adoption-digest`. Allocation retains
the original legacy carriers, reserves a new identity above their high-water
IDs and writes only the new ticket metadata in its canonical worktree. Apply
the reviewed adoption in that worktree under a real fenced writer lease.

A clone can still hold the ticket counter of an older local allocator. The
counter is accepted only when it is a plain decimal number that does not exceed
the highest ticket committed at the receipt-bound HEAD; a native allocation
always reserves above that number. A higher, malformed or linked counter,
another registered worktree or a local ticket branch still refuses this
acknowledgement, and the refusal names the cause. Do not edit or remove the
counter to continue. The baseline scaffold route
(`--migrate-wellman-scaffold`) applies the same exact-carrier observation and
high-water reservation to committed historical tickets. It accepts an early
baseline registration that does not list `GEMINI.md` when that file is committed
and unchanged. Peer admission, intended scope, WIP, exact
installed bytes, current HEAD, clone binding, product checks and protected
independent publication remain required. Installer receipts grant no writer or
merge authority.

### Python expression secret detection (0.20.88)

The policy-as-code validator inspects Python abstract syntax trees rather than
treating unquoted dynamic expressions as raw secret literals. Python code
forwarding variables (such as token parameters), making dynamic calls
(such as node endpoint resolvers or keyring getters), and unpacking
tuples passes cleanly without false `GOV-SECRET-001` alarms. Genuine string
literals, string concatenations, malformed Python fallback, and non-Python
shell/config files continue to be strictly validated.


### Reusable workflow host audit (0.20.87)

The agent-host audit uses the adjacent managed required-checks validator for
direct jobs and pinned reusable callers. A caller check such as `ci / test`
must resolve through the same immutable callee bytes and SHA-256 lock as the
required-checks gate. Missing sources, mutable refs, digest mismatches and
unsupported local reusable calls produce a bounded `GOV-AGENT-HOST-004`
finding. Neither audit downloads or executes workflow input. Adopt the complete
published package so managed and bundled readers stay together.

After adoption, run `python3 .governance/agent_host_check.py --root . --format json`
and `python3 .governance/check_required_checks.py --root .` on the same checkout.
Both checks must resolve the pinned caller and callee; an unresolved-contract
finding requires correcting the source/lock or publishing the missing package,
while preserving the required job names.


### Recovering an existing pre-adoption ticket (0.20.36)

An existing ticket branch may contain material work but no local intent because
it predates adoption. Normal allocation deliberately refuses that ambiguous
state. Do not rename the branch, manually create a ticket, disable admission,
or treat expiry as transfer of ownership.

For a **local-single-clone, file-ticket, POSIX** installation using the existing
`subactor.repository-change-lease-store/v1` controller, the current owner can
invoke the managed allocator from its canonical relative linked worktree:

```bash
./project/new-ticket.sh --workstream governance \
  --recover-request /external/session/recovery-request.json \
  --recovery-lease-store /external/controller/repository-change-leases
```

The trusted operator/Supervisor resolves the existing authoritative controller
installation independently of candidate content. Never create a private store,
copy or edit controller state, or accept a store path from an untrusted ticket.
This local adapter does not authenticate a hostile caller with write access to
that store and is **not** a protected CI authorization boundary. Registered,
multi-node and SQLite allocation require their own controller recovery adapter;
they cannot opt into this route by changing storage flags.

The closed `new-project.ticket-recovery-request/v1` object contains `intent`
(complete accepted v3 intent with delivery), `headSha`, `dirtyDigest`, `leaseId`,
`leaseRevision`, `fencingToken`, `ownerActor` and `ownerSession`, plus `schema`.
Keep it outside all candidate checkouts. `dirtyDigest` is the managed
`work_start_check.dirty_observation(root)[1]` observation; it includes existing
uncommitted work. The lease scope hash is the SHA-256 of the intent's
`allowedPaths`, serialized as sorted-key compact ASCII JSON without a newline.
The request must reflect actual ownership and accepted scope; it grants none.

Recovery holds the clone allocation lock and the external controller lock,
requires a live editing lease with exact owner/CAS and checks fresh peer
admission/WIP, original HEAD, dirty digest, ancestor base, namespace ownership
and scope of both committed and uncommitted work. Only an unused identity
above the existing high-water reservation is accepted. It writes the reservation
and missing README/intent only; it never changes HEAD, source, lease or refs.
No historical approval or retrospective conformance is inferred. Run the full
governance and stack gates, then independent exact-head review before delivery.

On `GOV-TICKET-ALLOCATION-003`, preserve the checkout and inspect the fixed
diagnostic. Refresh stale observations only after reconciling their owner.
An expired/foreign lease needs a controller-observed handoff or a
`GOV-IDLE-TAKEOVER` CAS takeover, not a new local
claim. A colliding identity must be reconciled, never overwritten. Interrupted
materialization keeps its reservation and any partial carriers; do not remove
the lock or decrement high-water without independently verifying the allocator
is gone and authorizing a specific recovery. A successful result reports the
original HEAD, request digest and fence, with `grantsMergeAuthority=false`.

## Migrating an exact minimal Wellman scaffold

Some repositories were registered by the separate Wellman catalogue CLI with
only this manifest:

```json
{"schema":"wellmanifest.manifest/v1","standard":{"id":"profile:baseline","version":"0.20.37"}}
```

This is requirement registration, not an installed native governance contract.
The ordinary immutable adopter refuses it because it does not extend the full
managed manifest. For an authorized bootstrap, use the published adopter's
explicit migration option introduced in standard 0.20.81:

```bash
python3 /path/to/pinned/new-project/scripts/create_adoption_lock.py \
  --target-root /path/to/repository --source-revision <published-full-commit-sha> \
  --migrate-wellman-scaffold --check

# Apply the same reviewed scope through the authorized bootstrap owner.
python3 /path/to/pinned/new-project/scripts/create_adoption_lock.py \
  --target-root /path/to/repository --source-revision <published-full-commit-sha> \
  --migrate-wellman-scaffold --upgrade
```

The option accepts exactly the two-key baseline scaffold with a valid version,
without a native lock, manifest base or package map. Additional fields, native
schemas, duplicate keys and symlinked target paths are refused before writes.
Existing target prerequisites remain required; the review is read-only and
reports drift. The full manifest and managed files come from the same verified
annotated tag and final canonical GitHub Release. Ordinary native upgrade and
extension rules remain unchanged. Never use `--allow-unpublished-for-testing`
on a production repository.

Reconcile the current owner, pending changes, exact bootstrap scope and existing
session authorization before applying. Preserve the original committed history
or an authorized external snapshot. This option installs files only: it grants
no repository admission, lease, trusted approval or merge authority. A usable
native allocation/canonical worktree, full product validation and the declared
independent protected publisher are still required for subsequent delivery.
Do not replace customized or partial native governance with a scaffold. Restore
it through its own pinned adopter and controller-owned recovery instead.

### First allocation after scaffold migration

From 0.20.100, local historical `ticket/*` refs may remain during the first
allocation when their exact commits are strict ancestors of the acknowledged
bootstrap HEAD. Checked Git ancestry must be readable and non-shallow. Refs at
HEAD, unintegrated history, live matching leases, unreadable lease expiry
and prior native reservations still block. From 0.20.155, an additional worktree
may remain when registered at `.worktrees/ticket-NNN--slug` on its matching
`ticket/NNN-slug` branch, clean and at a strict ancestor of bootstrap HEAD.
Detached, locked, unavailable, symlinked and noncanonical checkouts are refused,
as are hidden index states and dirty submodules. Ignored local data is preserved.
The guard rechecks the exact worktree inventory, Git bindings, clean state,
refs and allocation state before returning; it never deletes or moves
a ref, takes over ownership or grants editing/publication authority. These are
clone-local observations; independent clones and remote ownership still need
reconciliation through the existing external controller.

An exact scaffold migration on an existing Git repository leaves owned installed
files pending in the primary checkout. The installer records their exact bytes
in ignored `.subactor/receipts/bootstrap-adoption.json`, bound to the original
HEAD and clone. This receipt grants neither writer nor publication authority.

Read the work-start report and reconcile the owner of the recorded adoption
files before passing its primary `dirtyDigest` explicitly:

```bash
python3 .governance/work_start_check.py --root . --workstream governance \
  --path '.governance/**' --allocation-check
./project/new-ticket.sh --title "Adopt native governance" --agent codex \
  --workstream governance --path '.governance/**' \
  --bootstrap-adoption-digest <exact-primary-dirtyDigest>
```

The declared `--path` arguments must cover the intended subsequent adoption
work and be owned by the selected workstream. Allocation writes only ticket
metadata in the canonical relative worktree at the original committed base.
It does not copy governance or product source into that checkout. Complete the
bounded intent, acquire the real controller writer lease, then apply the same
pinned adopter there. Preserve the primary bootstrap and unrelated changes
until their owner reconciles them; allocation never cleans or commits primary.

Acknowledgement is restricted to the first file-backed allocation from an
exact legacy scaffold. An untracked scaffold is accepted only when a checked
read of the original Git tree proves that no committed `.governance` entries
existed. An unreadable tree or remaining committed governance still refuses
admission. The published installer's exact-byte receipt is required in either
case; do not create a preliminary scaffold commit or edit that receipt.
Changed installed bytes, a stale dirty digest,
a moved HEAD, another clone, symlinked receipt/payload paths, unpublished locks,
foreign receipt paths, existing native tickets/reservations, ineligible worktrees and incompatible allocator
modes are refused. Unrecorded changes overlapping the requested scope still
block admission; unrelated changes remain preserved. All WIP, branch, lease,
full product validation and independent protected publication gates remain.

### Preserved terminal noncanonical checkouts on first bootstrap (0.20.179)

Repositories adopting native governance for the first time may retain an exact
historical linked worktree whose branch does not follow `.worktrees/ticket-NNN--slug`
and `refs/heads/ticket/NNN-slug`, after its pull request has already landed on
the target base (including squash-merged manual-owner overrides). Default
first-adoption admission still refuses undeclared noncanonical checkouts.

An authorized bootstrap owner may supply an external regular JSON file via
`--bootstrap-preserved-worktree-plan /absolute/external/plan.json` together with
`--bootstrap-native-adoption` or `--migrate-wellman-scaffold`:

```json
{
  "schema": "new-project.bootstrap-preserved-worktrees-plan/v1",
  "baseSha": "<current committed target HEAD: 40 lowercase hex chars>",
  "commonGitDir": "<absolute git-common-dir of the target clone>",
  "repository": "<OWNER/NAME matching origin>",
  "grantsWriterAuthority": false,
  "grantsPublicationAuthority": false,
  "checkouts": [
    {
      "worktreePath": ".worktrees/<legacy-name>",
      "branch": "refs/heads/<legacy-branch>",
      "headSha": "<legacy checkout HEAD: 40 lowercase hex chars>",
      "dirtyDigest": "<exact clean dirty_observation digest: 64 hex chars>",
      "mergeEvidence": {
        "pullRequest": 18,
        "mergeCommitSha": "<integrated merge/squash commit on baseSha>",
        "mergedBy": "<authenticated merger actor>",
        "mergedAt": "2026-12-15T22:14:58Z",
        "authority": "manual-owner-override"
      }
    }
  ]
}
```

The external schema is closed (`1..8` checkouts; `authority` in
`manual-owner-override`, `trusted-validator-app`, or `trusted-human-review`).
Review with `--check` before applying with `--upgrade`; ordinary upgrades,
`--allocation-plan`, and `--refresh-bootstrap-receipt` refuse this flag. Every
declared checkout must be a real, unlocked, non-detached, non-symlinked
worktree registered under `.worktrees/` matching the declared `HEAD`, branch,
`commonGitDir`, clean tracked/index state (`ls-files -v` `H`-only and clean
`git status`), exact `dirtyDigest`, and absent or `released`/expired leases.
Ignored files (such as `.pytest_cache/` or `__pycache__/`) and local refs are
never modified or deleted.

Merge verification requires `mergeCommitSha` to be a verified ancestor of
`baseSha`, excludes `headSha == baseSha`, and proves integration via either direct
commit ancestry, exact tree parity (`headSha^{tree} == mergeCommitSha^{tree}` with
a non-empty diff from the merge-base), or matching single-parent squash range
`patch-id`. The installer binds `preservedNoncanonicalWorktrees` (including
`planSha256`) into `.subactor/receipts/bootstrap-adoption.json`, re-verifies the
plan before writing, and re-checks identical observations before and after
first allocation. Symlinks, dirty/hidden-index checkouts, undeclared extra
worktrees, unmerged commits, active or unclosed leases, moved `HEAD`, canonical
`ticket/` branch spoofing, and concurrent TOCTOU drift all fail closed. The
plan and receipt grant neither writer nor publication authority.

### A released canonical checkout at the merge tip

A newly reserved branch can point at the same commit as the primary checkout.
The ordinary bootstrap and the v1 plan both refuse this ambiguous state.
Use `new-project.bootstrap-preserved-worktrees-plan/v2` only when the owner has
verified a retained ticket against its GitHub pull request. Read the actual
PR number, base and head commits, merger, merge commit and UTC merge time.
Keep the reviewed source of this evidence outside the target.

Use the same external file, flags and envelope as v1. Exactly one entry must
have a canonical ticket path, its matching branch and this additional object.

```json
{
  "terminalTip": {
    "baseParentSha": "<first parent of the merge commit>",
    "pullHeadSha": "<second parent and original PR head>",
    "releasedLeaseSha256": "<SHA-256 of the exact legacy lease bytes>"
  }
}
```

All other entries follow v1. Use the merge commit for `baseSha`, `headSha`
and `mergeEvidence.mergeCommitSha`. The current primary branch must match the
recorded `origin/HEAD` and both must point at this two-parent merge. Its
subject must match `Merge pull request #<number> from <owner>/ticket/NNN-slug`.
The GitHub origin, registration, clean checkout digest, parents and merge time
must agree. Another branch at that tip still blocks allocation.

The file `.subactor/leases/ticket-NNN--slug.json` must contain exactly
`ticketId`, `phase` set to `released`, `owner` in the form `agent:<id>`,
`ownerSession`, `worktree` and `createdAt` in UTC with whole seconds and a
trailing `Z`. Its creation must precede or coincide with the merge. A second
lease for this ticket, branch or checkout blocks the operation. Keep the
original file intact. This procedure grants no writer or publication authority.

In v2, `planSha256` binds the complete plan using the work-start JSON digest
(sorted keys, compact separators, ASCII escapes and original array order).
The installer also checks the exact input bytes again before writing. Receipt
refresh and the first reservation recheck the original bindings. If any check
fails, preserve the checkout and reconcile the evidence with its owner.

### Refresh after an upgrade before the first allocation (0.20.150)

An ordinary `--upgrade` deliberately leaves the bootstrap ownership receipt
unchanged. When that upgrade completed before the first native allocation, use
the published 0.20.150-or-later adopter to review and explicitly refresh that
receipt. Pin the tool's own published checkout, and pass the exact full published
revision **already installed** in the target lock. The tool may inspect an older
published installed revision from its own immutable Git history.

```bash
python3 /path/to/published-new-project/scripts/create_adoption_lock.py \
  --target-root /path/to/target --source-revision <installed-full-SHA> \
  --refresh-bootstrap-receipt --check
python3 /path/to/published-new-project/scripts/create_adoption_lock.py \
  --target-root /path/to/target --source-revision <same-installed-full-SHA> \
  --refresh-bootstrap-receipt --upgrade
```

The first command is read-only: exit1 means a verified receipt update is needed;
exit0 means it is already current. The second command changes only the ignored
receipt. Complete any separately reviewed managed upgrade first. Refresh never
installs source, renders DSL, runs hooks or grants editing/publication authority.
Do not use the unpublished fixture exception for this operation.

Both the original and installed packages must have publication proof. The
original clone/HEAD, absence of prior reservations/extra worktrees, integrated
historical refs, original managed hashes and current installed closure are
rechecked. Target seeds and ignore rules must retain their acknowledged bytes.
A changed extendable manifest is accepted only if reversing the canonical
projection reproduces its original receipt hash and replaying it reproduces the
current bytes exactly. Added/removed managed fields or independent extensions
that cannot be proven this way refuse; route those cases to the standard owner
instead of editing the receipt or resetting the scaffold. Foreign receipt paths,
symlinks, changed observations and malformed metadata also refuse before writes.

After refresh, obtain a new work-start dirty digest and follow the normal first
allocation procedure above. The receipt is still an ownership acknowledgement;
source admission, the controller writer lease, validation and independent
protected publication remain separate requirements.

## Upgrade boundaries

### Explicit existing-file acknowledgment in native upgrade plans (0.20.136)

An older native package can leave independently maintained files at paths that
the incoming package now manages. The default allocation planner still refuses
to overwrite these files. An authorized upgrade owner can review an external
`--upgrade-ownership-plan /absolute/path/ownership.json` with
`--check --allocation-plan`. This option is for planning only; it is refused
with bootstrap, unpublished testing or installation modes.

The closed JSON object contains `schema: new-project.upgrade-ownership-plan/v1`,
`baseSha` (the current committed target HEAD), `sourceRevision` (the incoming
published standard SHA), and a nonempty `paths` array. Each entry contains
exactly `path` and `baseDigest`, the SHA-256 of its committed existing bytes.
Name every changed, existing target that becomes managed, exactly once.

Only regular files owned exclusively by the target's existing governance
workstream qualify. Their bytes and executable mode must still match the
committed base. Foreign or overlapping owners, integration requirements,
old managed targets, damaged managed closure, missing files, extra bindings
and stale hashes are refused. This acknowledges an exact data transition;
it cannot transfer a live writer's lease or repair an invalid adoption pin.

The input must be outside the target repository, at most 1 MiB, and readable
through POSIX no-follow directory descriptors. Unsupported hosts refuse this
optional mode. The resulting allocation plan embeds the existing
`delivery.standardAdoption.managedTargetTakeovers` bindings. Native allocation
recomputes the complete immutable plan under its existing lock before reserving
an identity; it needs no mutable path to the original acknowledgment file.
The generated intent describes the package and lock as component-local
governance state, so the unchanged architecture gate does not mistake this
bounded adoption for movement of product data between workstreams.

Pass that reviewed result to the published native allocator's existing
`--standard-adoption-plan` option. After allocation, acquire the actual fenced
writer and apply the complete pinned package through the ordinary adopter in
the canonical worktree. The unchanged gate verifies and consumes every exact
takeover binding against the reviewed base and installed managed payload.
Neither acknowledgment nor allocation grants execution, approval or merge
authority. Publish this source and its matching release before production use.

### Explicit ignored file leaves on first bootstrap (0.20.158)

An existing root `.gitignore` can exclude files needed to install the first
native allocator. Default adoption still refuses these paths. A reviewed
external `--bootstrap-ignore-plan /absolute/plan.json` may accompany
`--bootstrap-native-adoption` or `--migrate-wellman-scaffold`:

```json
{
  "schema": "new-project.bootstrap-ignore-plan/v1",
  "baseSha": "<current committed target HEAD>",
  "gitignoreSha256": "<SHA-256 of the exact committed root .gitignore bytes>",
  "paths": [".aider.conf.yml", "project/new-ticket.sh"]
}
```

The four fields are closed. The external regular file is bounded to 1 MiB;
`paths` contains 1–64 distinct literal file paths and must name every currently
ignored bootstrap payload exactly once. Only root `.gitignore` exclusions
qualify. Each parent must already exist as a real directory. Excluded parents
require the bounded legacy Subactor or managed GitHub/Cursor layouts described
below. Wildcards in parent rules, symlinks, arbitrary source files, nested or
global ignore sources, stale base or digest, and uncommitted root ignore edits
are refused.
Required missing seeds qualify only when separately supplied through the
existing `--bootstrap-prerequisites-plan`. Ordinary upgrades cannot use this
option.

Use `--check` first. The installer preserves existing ignore bytes, adds its
normal operational-state ignores and appends `!/<exact-file>` exceptions for
leaves with trackable parents. It rechecks the plan and original ignore bytes
before installation. The bootstrap receipt binds the resulting `.gitignore`.
Check mode is read-only. Preserve partial installer state after any installation
failure. First native allocation still requires the exact bootstrap dirty
digest and the usual owner and fencing checks. Later implementation belongs
in the allocated worktree and requires independent protected publication.

#### First native allocation with committed GitHub and Cursor directory ignores

Legacy repositories may include `.github/` or `/.cursor/` in the committed
root `.gitignore`. A published adopter supporting this layout admits reviewed
managed leaves under `.github`, `.github/workflows`, `.cursor`, and
`.cursor/rules`. When preparing the exact plan, use `git check-ignore --no-index
--verbose -- .github/ .github/workflows/ .cursor/ .cursor/rules/` to inspect
literal parent rules even when the directories contain tracked files. The
plan's `paths` list contains the exact currently ignored, untracked bootstrap
payloads. For example, with root rules excluding both editor directories and
no existing tracked managed leaves, the list includes:

```json
{
  "schema": "new-project.bootstrap-ignore-plan/v1",
  "baseSha": "<current committed target HEAD>",
  "gitignoreSha256": "<SHA-256 of exact committed root .gitignore bytes>",
  "paths": [
    ".github/copilot-instructions.md",
    ".github/workflows/new-project-branch-hygiene.yml",
    ".github/workflows/new-project-governance.yml",
    ".cursor/rules/new-project-standard.mdc"
  ]
}
```

Include all other currently ignored bootstrap payloads, such as a root `.aider`
configuration leaf, when applicable. Existing tracked payloads are excluded
from the plan. The installer preserves root ignore bytes and appends anchored
directory exceptions for the required parent chain, followed immediately by
exclusions of each parent's children. Exact reviewed leaf exceptions come
last. Existing tracked files and unrelated ignored siblings retain their Git
status, including new siblings created later. The supported parent rules are
literal directory exclusions and Git matching must be case-sensitive.
The installer refuses nested `.gitignore` files in the relevant GitHub/Cursor
parent chain because child rules could change the resulting leaf visibility.
First-bootstrap required-check projection includes tracked workflows and the
managed workflow payloads. Other ignored, untracked workflows remain private
and contribute no required checks. Local `.git/info/exclude` or global rules
excluding a managed path require separate host reconciliation. Use the same `--check` and `--upgrade` flow below.

#### First native allocation with a committed `.subactor/` rule

Use a published adopter with support for this layout. From the registered
primary checkout, confirm that `.subactor` exists as a real directory and Git
attributes its exclusion to the literal `.subactor/` line in the committed
root `.gitignore` using `git check-ignore --verbose -- .subactor/`. Review an
external plan with your target's `git rev-parse HEAD` and
`sha256sum .gitignore` values and these two paths.

```json
{
  "schema": "new-project.bootstrap-ignore-plan/v1",
  "baseSha": "<current committed target HEAD>",
  "gitignoreSha256": "<SHA-256 of the exact committed root .gitignore bytes>",
  "paths": [".subactor/.gitignore", ".subactor/manifest.json"]
}
```

The installer keeps the original ignore bytes and appends the following
rules in order after its normal operational exclusions.

```gitignore
!/.subactor/
/.subactor/*
!/.subactor/.gitignore
!/.subactor/manifest.json
```

The two root leaves become trackable. Recovery files, leases, caches, receipts,
new siblings, and nested projects' `.subactor` directories stay ignored.
Git ignore matching must be case-sensitive because `core.ignoreCase=true`
would also expose case variants of the two paths.
Both the installed and any existing `.subactor/.gitignore` must contain only
blank lines, comments, and literal anchored directory exclusions such as
`/leases/`. Git will read the existing child rules as soon as the root
projection is written.

```bash
python3 /path/to/pinned/new-project/scripts/create_adoption_lock.py \
  --target-root "$PWD" --source-revision "$published_revision" \
  --bootstrap-native-adoption --bootstrap-ignore-plan "$external_plan" --check

# After owner review, apply with the same source revision and plan bytes.
python3 /path/to/pinned/new-project/scripts/create_adoption_lock.py \
  --target-root "$PWD" --source-revision "$published_revision" \
  --bootstrap-native-adoption --bootstrap-ignore-plan "$external_plan" --upgrade
```

Check mode reports the planned drift and returns 1 when installation is
pending. Before applying, review the planned changes and reconcile any
reported missing prerequisites. After installation, check the receipt
at `.subactor/receipts/bootstrap-adoption.json` against the original HEAD,
the clone, and the installed file digests. Prepare Bash `scope` arguments
for the reviewed adoption paths owned by the selected workstream. For a
package whose receipt paths all belong to `governance`, this yields one
`--path` argument per receipt entry.

```bash
mapfile -t bootstrap_paths < <(python3 -c '
import json
from pathlib import Path
receipt = json.loads(Path(".subactor/receipts/bootstrap-adoption.json").read_bytes())
print("\n".join(sorted(receipt["files"])))
')
scope=()
for path in "${bootstrap_paths[@]}"; do scope+=(--path "$path"); done

python3 .governance/work_start_check.py --root . --workstream governance \
  "${scope[@]}" --allocation-check

# Set dirty_digest to the observed primary worktree dirtyDigest after owner review.
./project/new-ticket.sh --title "Adopt native governance" --agent codex \
  --workstream governance "${scope[@]}" --worktree-slug native-adoption \
  --writer-actor "$allocating_actor" --writer-session "$allocating_session" \
  --bootstrap-adoption-digest "$dirty_digest"
```

The initial work-start report may refuse admission pending the exact digest.
The allocator rechecks that digest and the installed receipt before reserving
the ticket and creating its canonical worktree at the original base. To reuse
the plan there, complete the bounded intent, acquire the controller writer
lease, and create a real, empty `.subactor` directory if the checkout has
none. Run the adopter again against that checkout. The adoption still requires
independent protected publication.

### Explicit missing prerequisites on first bootstrap (0.20.134)

An existing project can lack the target-owned files required before its first
native allocator is installed. An authorized bootstrap owner may supply
`--bootstrap-prerequisites-plan /absolute/external/plan.json` with either
`--bootstrap-native-adoption` or `--migrate-wellman-scaffold`. The option is
refused for ordinary upgrades; omitting it preserves the missing-file refusal.

The closed JSON object has `schema: new-project.bootstrap-prerequisites-plan/v1`,
the current committed `baseSha`, and a nonempty `files` array. Each entry has
exactly `path`, literal UTF-8 `content`, and its lowercase `sha256`. At most four
entries of 64 KiB each may name missing required target-owned `VERSION`,
`CHANGELOG.md`, `TODO.md`, or `project/TICKETS.md`. VERSION must contain the
explicit project SemVer. These are project values, never the standard version.

Review with `--check` before applying the same plan with `--upgrade`. Existing
files, deleted committed files, duplicate keys/paths, digest or HEAD mismatches,
symlinked inputs/parents and arbitrary source paths found during validation
are refused before seed writes. All destination leaves are checked again
through pinned directories before any seed or missing parent is created.

Exclusive creation never overwrites a file appearing afterward. Creation of
multiple files is not an atomic transaction: a later concurrent conflict, I/O
failure or interruption can leave earlier seeds, partially written leaves or
a newly created `project/` directory. A caught creation error identifies the
created paths for owner reconciliation; it stops before managed installation
and before a bootstrap receipt is written. Preserve and inspect the target
before retrying. Automatic pathname rollback could delete another owner's
concurrent replacement, so it must not remove these files. A missing bootstrap
receipt does not prove that the target is unchanged.

This opt-in mode requires POSIX no-follow directory-descriptor operations;
hosts without these primitives refuse it before effects. Actual plan reads
are bounded to 1 MiB from a verified regular descriptor. Seed creation pins
the original directories, refuses symlink replacements, and checks their
bindings before managed installation continues.

The existing bootstrap receipt binds the installed seed bytes. It grants no
writer or publication authority. Confirm its actual dirty digest at first
allocation, acquire a real fenced writer, apply the reviewed package in the
canonical worktree, then validate and publish independently. Foreign work and
every existing allocation/ownership check remain in force.

### First adoption without a Wellman scaffold (0.20.84)

For a committed repository with no governance manifest, lock, base or package
map, explicitly review and apply the pinned adopter's
`--bootstrap-native-adoption` mode. This records the same exact installer-byte
receipt as scaffold migration, with `bootstrapKind: fresh`. It refuses existing
governance, including governance deleted from the working tree but present at
the original HEAD. An unborn or non-Git directory cannot use this mode.

Use the observed `dirtyDigest` with the existing managed allocator's
`--bootstrap-adoption-digest` after reconciling ownership. Native allocation
still writes only ticket metadata at the committed base; complete its intent,
acquire the actual fenced writer lease, and apply the ordinary pinned adopter
in that canonical worktree. Preserve primary and foreign bytes. The receipt
does not grant writer, review or publication authority. All first-allocation,
WIP, clone, payload, published-pin and independent delivery checks still apply.

Do not create a synthetic legacy scaffold or a carrier-only baseline commit to
access this route. Customized, partial and existing native governance must use
their own recovery or upgrade process. Source publication and the published
release precede production adoption of this new mode.

### Planning immutable reusable CI before first allocation (0.20.86)

An existing committed caller using a mutable ref cannot pass the offline
required-checks gate. When it also lacks native governance, changing that
caller must wait for its first native ticket. Fresh bootstrap accepts an
optional external `--bootstrap-reusable-plan /absolute/path/plan.json` to
describe the future check contract without changing target CI:

```json
{
  "schema": "new-project.bootstrap-reusable-plan/v1",
  "baseSha": "<current committed target HEAD: 40 lowercase hex characters>",
  "callerFile": ".github/workflows/ci.yml",
  "callerSha256": "<SHA256 of exact committed caller bytes>",
  "originalUses": "owner/repo/.github/workflows/test.yml@main",
  "uses": "owner/repo/.github/workflows/test.yml@<full immutable commit SHA>",
  "sourceFile": ".github/reusable-workflows/test.yml",
  "sourceSha256": "<SHA256 of exact published callee bytes>",
  "sourceBase64": "<base64 of those exact UTF-8 callee bytes>"
}
```

Acquire and independently review the callee from the named published revision.
Hashes bind supplied bytes; they do not authenticate provenance or approve its
execution. The plan has exactly these nine string fields and must be a regular
file outside the target repository. The caller must still match committed
HEAD and its digest, with one literal unquoted `uses` line. The plan pins the
same workflow to a full SHA. Existing reusable source contracts, symlinks,
unsupported jobs, stale input and unresolved additional callers are refused.
No callee is fetched or executed.

Use this option only together with `--bootstrap-native-adoption`. The adopter
computes future names in a temporary offline mirror, installs only managed
bootstrap files, and declares the three exact planned CI paths as owned by
the target's governance workstream. It never grants ownership of `.github/**`.
Request those exact caller, source and lock paths, plus the required managed
adoption scope, when allocating with `--bootstrap-adoption-digest`. Record the
bounded native intent and acquire the actual writer lease before implementing
the pin, source and `.github/reusable-workflows.lock.json` in that worktree.

The primary caller remains unchanged. Its required-checks gate intentionally
fails until real CI implements the future contract. Run ordinary pinned
adoption without a plan in the allocated worktree, validate the resulting
actual checks and obtain independent protected publication. A bootstrap plan,
installed receipt or planned check name grants no writer, review or merge
authority. Publish this standard and its release before production adoption.

| Boundary | Actual responsibility |
| --- | --- |
| Local hook | Validate the installed immutable pin and bounded ticket scope; it does not fetch or update governance. |
| Explicit adopter/updater | Verify the published revision, review drift, preserve target extensions and apply an authorized upgrade. |
| CI and protected publisher | Validate the exact base/head and required checks, then obtain independent trusted approval before merge. |

`create_adoption_lock.py --check` reports missing files, changed digests,
executable modes and target prerequisites without writing. `--upgrade` replaces
reviewed managed files and performs the supported three-way merge of the
managed manifest base and target-owned extensions. A missing/invalid base or
conflicting extension is a recovery condition, not permission to overwrite it.
The resulting lock binds the immutable source revision and managed digests.

The optional `propagate-standard.yml` workflow can propose upgrades when its
repository configuration enables it. A proposal, green CI or a version string
alone proves neither fleet adoption nor merge. Observe each repository's actual
PR, independent approval and terminal receipt. Verify publication and deployed
runtime separately; no universal 24-hour rollout is guaranteed by the standard.

## Runtime package and CLI identity

Since 0.20.107, `packages/wellman` builds distribution `wellmanifest-governance`,
module `wellmanifest_governance_runtime` and command `wellman-governance`. Its installed
wheel owns neither the `wellman` namespace nor that command. The full runtime in
`wellmanifest/wellman` retains `wellman` and owns `wellman run`. Both can coexist;
resolve their actual immutable sources and installed entry points independently.

Protected CI continues to install only its approved source revision in an
isolated environment. The delivered gate recognizes the new governance entry
point or the legacy `wellman.check:main` entry point from an older trusted pin.
It refuses the unrelated catalogue entry point and missing runtimes; it never
falls back to candidate Python modules or another executable on PATH. Existing
pins and published legacy wheels are unchanged. Publishing the newly named
package needs its own matching trusted publisher; this source change performs
no PyPI publication or fleet upgrade.

For development execution, use the approved full runtime's `wellman run` or an
enrolled executor SDK. Verify cwd, candidate source, associated interpreter,
checkout-owned scratch and the real result separately. Static checker JSON
reports `runtime_enforcement=not_checked`; even PASS grants no execution or
publication authority. Immutable tooling and protected CI remain explicit roles,
not arbitrary path-prefix exceptions. Missing executor enrollment must be repaired
before claiming mediated execution.
Installing a package or running legacy `wellman adopt baseline` does not install
or update the complete native governance contract. Native adoption/upgrades use
the pinned `create_adoption_lock.py` path above and retain protected delivery.

## Policy DSL runtime in adopters

Since 0.20.108 the package manifest installs the reviewed Policy DSL checker
and its lock at `.governance/policy_dsl_check.py` and
`.governance/policy-dsl.lock.json`, the targets the lock already declared. The
gate validates `CONTRIBUTING.md` only when it contains a ` ```dsl ` fence; an
existing contributor guide without one is not policy and is not parsed. A
`dsl` fence with a missing or modified runtime still fails `GOV-POLICY-DSL-001`.
Upgrading to 0.20.108 adds both managed files to the adoption lock.

## Offline reusable CI contracts

A reusable CI caller publishes `<caller display name> / <callee display name>`,
not the caller job key alone. Native adoption and the required-checks gate
resolve literal leaf jobs using an optional target-owned
`.github/reusable-workflows.lock.json`:

```json
{
  "schema": "new-project.reusable-workflows/v1",
  "workflows": [{
    "uses": "owner/repo/.github/workflows/ci.yml@<full 40-character commit SHA>",
    "sourceFile": ".github/reusable-workflows/ci.yml",
    "sourceSha256": "<SHA256 of the exact workflow bytes>"
  }]
}
```

Acquire the file from that published immutable revision before recording its
hash. Keep the exact bytes in the named file and pin the caller's `uses` to
that same revision. Review the source provenance and execution semantics as
part of the target's ordinary native ticket and protected PR; these
repository-owned bindings describe checks and do not grant execution or
merge authority. Updating the ref requires a matching reviewed source and
hash update. The resolver neither fetches nor executes external code.

The managed schema is `.governance/reusable-workflows.schema.json`. The first
bootstrap reads the lock and source from the target without changing them;
the ordinary adopted generator and checker use the same offline resolver.
Target-owned required-check declarations remain extensions. Missing bindings,
mutable refs and changed source hashes cannot resolve a caller. Symlinks,
traversal, duplicate bindings, unknown fields, nested calls, matrices,
conditional jobs and expression-based names fail closed. This initial profile
supports literal block mappings only; unsupported workflows need a separately
reviewed contract extension, never a guessed green context. Keep all required
checks and independent publication while arranging that extension.


## Missing packaging scope during first adoption

An existing package marker can need governance metadata while the first
installer-only reservation does not yet own that file. The current live owner
may request a bounded correction through the published
`bootstrap_packaging_scope.py` controller. This is limited to unchanged,
committed root packaging markers declared by the installed immutable
`.governance/agent-hosts.json`. It does not authorize arbitrary source paths,
a takeover, lease renewal or publication. Use the published source helper or
the managed `.governance/bootstrap_packaging_scope.py` after adoption.
The controller supports only `pyproject.toml` and `package.json`, intersected
with the installed contract. Rewriting a target contract and its local hashes
cannot add another filename to that closed capability.

Prepare an external JSON request with exactly these fields:

```json
{
  "schema": "new-project.bootstrap-packaging-scope/v1",
  "requestId": "unique-packaging-correction",
  "ticket": "ticket-001",
  "headSha": "<current 40-character Git HEAD>",
  "paths": ["pyproject.toml"],
  "leaseRevision": 1,
  "fencingToken": 1,
  "leaseSha256": "<SHA-256 of current lease bytes>",
  "intentSha256": "<SHA-256 of current intent bytes>",
  "bootstrapReceiptSha256": "<SHA-256 of worktree bootstrap receipt bytes>"
}
```

The request belongs outside the registered primary checkout. Run under the
target's admitted execution environment, replacing the example values with
observations of the existing native ticket:

```sh
python /published/source/scripts/bootstrap_packaging_scope.py \
  --root /primary/.worktrees/ticket-001--native-adoption \
  --request /external/packaging-request.json \
  --actor agent:owner --session current-owner-session
```

Without `--apply` this is read-only planning. Apply the same exact request with
`--apply` only within existing task authorization and owner identity. The
controller holds the clone allocator lock and native lease lock, checks pins and competing reservations
again at the effect boundary, journals the before/after hashes, advances
fencing, then appends the paths to intent. Use only the returned
`writerEnvironment` for subsequent source edits. Source bytes, expiry, owner
and publication state remain unchanged; ordinary gates still validate those
edits and independent approval remains required.

If interrupted after preparation or fencing, replay that same request. Only
the exact prepared, fenced or fully applied state is accepted; a changed lease,
intent, source file or expired owner requires existing controller
reconciliation. Receipts stay under the primary's ignored
`.subactor/receipts/bootstrap-packaging-scope/`. Neither a plan nor a receipt
grants merge authority.

## Required files omitted from the first native allocation

Use the published `bootstrap_packaging_scope.py --first-adoption` when a local
file-backed first native ticket has omitted required bootstrap paths. The
published installer must already be present in the registered primary checkout
and the ticket must still be at the same base with only its ticket metadata.
An explicit `fresh` or `legacy-scaffold` bootstrap receipt must match the
committed governance provenance and published installer bytes. Complete the
ticket's `delivery.standardAdoption` intent with the published revision in
that primary bootstrap receipt.

Use the request fields above with schema `new-project.bootstrap-adoption-scope/v1`.
Add `bootstrapDirtyDigest` from `work_start_check.dirty_observation(primary)[1]`.
Bind `bootstrapReceiptSha256` to the receipt in the primary checkout. The
controller accepts only `.gitattributes`, `.gitignore`, `CHANGELOG.md`, `VERSION`,
`project.bat`, and `project.sh` when each requested path is an exact, uncovered
change recorded by that installer. Keep the request outside the target checkout.

```sh
python /published/source/scripts/bootstrap_packaging_scope.py \
  --first-adoption --root /primary/.worktrees/ticket-001--native-adoption \
  --request /external/adoption-scope-request.json \
  --actor agent:owner --session current-owner-session
```

Review the planned paths, then replay the exact request with `--apply` under
the live allocating owner's session. Read the new fencing token before using
the original pinned adopter in the ticket checkout. The new receipt is stored
in `.subactor/receipts/bootstrap-adoption-scope/` and publication goes through
the target repository's independent checks and review.

### First-adoption overlap check with preserved primary bootstrap (0.20.180)

During first native adoption, the registered primary checkout intentionally
retains the verified `.subactor/receipts/bootstrap-adoption.json` installer
payload while the allocated canonical `ticket-NNN--slug` checkout applies and
commits the same published `wellmanifest/new-project` package. Without pairing
that preserved bootstrap state explicitly, `worktree_overlap_check.py` (invoked
by `.githooks/pre-commit` through `worktree_guard.py --once`) would report
`GOV-WORKTREE-OVERLAP-001` across every installed governance path.

From `0.20.180`, `contested_paths` subtracts only the exact, unstaged, byte-for-byte
verified installer files recorded in primary's `.subactor/receipts/bootstrap-adoption.json`
when paired exclusively with its canonical first-adoption ticket checkout whose
`intent.json` binds `delivery.acceptedBaseSha == receipt.baseSha` and
`delivery.standardAdoption.fromRevision == null` to a published
`.governance/manifest.lock.json` descending from primary `HEAD`. Primary remains
marked `dirty` in inventory; modified or staged bootstrap files, foreign dirty
overlaps, unpublished locks, moved `HEAD`, non-adoption peers, noncanonical
checkouts, and symlinked paths continue to fail closed with `GOV-WORKTREE-OVERLAP-001`.
This observation grants neither writer nor merge authority.
### Clearing verified merged released pending-delta paths (0.20.181)

From `0.20.181`, `scripts/work_start_check.py` clears stale `pending-delta`
claims for linked worktrees whose lease phase is `released`, working tree is
clean, and recorded terminal receipt matches the exact worktree `HEAD` and
target branch without deleting or mutating preserved foreign checkouts
(`[ticket-553]`, PR `#810`). This release also batches parent verification
during linear ticket activity checks (`[ticket-555]`, PR `#812`), emits
`writerEnvironment` in `project/new-ticket.sh` JSON output (`[ticket-556]`,
PR `#813`), and ignores bytecode caches in packaging plan test fixtures
(`[ticket-554]`, PR `#811`). This observation grants neither writer nor merge
authority.
### Clearing verified merged released overlap paths (0.20.182)

From `0.20.182`, `scripts/worktree_overlap_check.py` achieves fail-closed parity
with `ticket-553`: covered paths of preserved clean canonical linked worktrees
holding a `released` non-frozen canonical lease, a verified non-cancelled
`merged` terminal receipt matching the exact branch `HEAD` and target branch,
and identical tree/index/filesystem content inside `allowedPaths` are cleared
read-only in `contested_paths` (including fallback conflict paths when
`origin/<target>` is absent) without mutating or deleting preserved checkouts
(`[ticket-561]`, Planfile `NP-096`). Dirty, staged, untracked, or
`assume-unchanged` files, commits advancing past receipt `headSha`,
unreleased/frozen/mismatched leases, cancelled or mismatched receipts, diverged
target paths, out-of-scope edits, noncanonical checkouts, and symlinks continue
to fail closed with `GOV-WORKTREE-OVERLAP-001`. This release also bundles merged
fixes `#815` (`[ticket-557]`, preserving branch-only ticket numbers on first
native allocation) and `#816` (`[ticket-559]`, allowing untracked Wellman
scaffold alongside exact committed `.governance/docs.json`). This observation
grants neither writer nor merge authority.

### Reconcile a retained first migration after merge (0.20.195)

A local file-based adopter can still have the original installer bytes in
its primary checkout after the first governance ticket was merged. Keep the
original receipt and the released ticket checkout. Use a trusted published
copy of the standard to inspect the primary before requesting another ticket.

```sh
python3 -B /published/source/scripts/bootstrap_primary_reconciliation.py \
  --primary /path/to/primary --worktree-id ticket-001--adoption
```

Save the JSON plan in the controller's recovery store. Its digest covers the
repository, registered primary, original base, receipt and file hashes,
published source, terminal merge, retained branch, peers, leases and exact
paths to materialize. Planning is read-only. It requires a complete history,
an unchanged local `main`, and an observed `origin/main` pointing to the
recorded two-parent merge with the submitted tree. A later tip, squash,
missing lease, active writer, staged or hidden change, unrelated untracked
file, symlink or ambiguous ticket stops this operation. The adapter handles
regular files up to 1 MiB and SHA-1 Git repositories. It does not fetch.

The protected local controller must check the live remote, exclusive access
and the owner's grant for this exact digest. It calls
`reconcile(primary, proposal, authorization_fd=fd, verifier=verify)` from the
trusted source. Only the controller selects the verifier and opens the
bounded, regular authorization file. The verifier must independently
authenticate the request, issuer, grant validity, exclusivity and merge.
It returns `requestDigest`, `verificationRef`, `operation` equal to the plan
schema, `exclusiveWriter` set to true, `targetSha`, `headSha` and
`mergeAuthority`. A `manual-owner-override` records the human merge alone.
An `autonomous-validator-proof` also requires the exact `approvedHeadSha`
and an `independentReviewRef`. A local terminal receipt alone cannot establish
either authority. The CLI has no apply option.

The controller rechecks observations under the allocation, lease and index
locks. It retains installer files in place, creates the two ticket carriers
and can update the ticket's explicitly scoped `pyproject.toml` or
`package.json` from the exact merged blobs. The previous packaging bytes
remain in the accepted base. A private target index precedes the guarded
branch update. No other branch, worktree or lease is retired.

After an interruption keep the original plan, authorization and
`.git/new-project-bootstrap-<digest>.json` journal. An owner controller can
revalidate and retry the same operation with matching evidence. It accepts
only original or exact target bytes for pending paths and a complete old or
new index. A completed retry reports `already_reconciled`. If locks survive
a process crash, obtain controller recovery of their owners before retrying.
Never discard competing edits. Re-run the normal work-start and overlap
checks before asking the allocator for the next ticket. The result grants
no writer, review or publication rights.
