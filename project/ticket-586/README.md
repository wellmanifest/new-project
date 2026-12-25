# Ticket 586: Vendor updated wellmanifest/semver dsl-manifest.json from fcad2a9793

- **ID**: ticket-586
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION

## Goal and scope

Close the remaining `r6.2` vendored SemVer manifest gap (`wellmanifest/new-project/subprojects/semver/dsl-manifest.json`, previously 21 upstream shape errors) by vendoring the merged `wellmanifest/semver@fcad2a97932d9503b7260ef1723ed66947068035` (`#3`) `dsl-manifest.json` and updating `governance/semver.lock.json`.

`SESSION_EXECUTION_AUTHORIZATION`: Authorized continuation (`"kontynuuuj"`) executing unblocked `Scope-Ecosystem-Atlas-r6.2` work while `digitaltwin-run/twin` awaits owner promotion of `subactor/validator-agent@46150d2f`. Protected publication only.

## Acceptance criteria

- [x] AC-01: `subprojects/semver/dsl-manifest.json` matches upstream `wellmanifest/semver@fcad2a97932d9503b7260ef1723ed66947068035` byte-for-byte (`sha256:d67dbbdac6d9fc511559581be65c21858d7431da42ed1ff9c155c0da41007f56`) with `0` DSL schema errors against `wellmanifest/dsl@c9b44856`.
- [x] AC-02: `governance/semver.lock.json` pins `sourceRevision` to `fcad2a97932d9503b7260ef1723ed66947068035` and updates `dsl-manifest.json` `sourceSha256`.
- [x] AC-03: `tests/semver-adoption.test.py`, `tests/canonical-schema-hosts.test.py`, and `./project/governance-check.sh --no-cache` pass.

## Evidence

- Base SHA: `797481a7ad28d90678e7b951560b301151c5508a`.
- Upstream source: `wellmanifest/semver#3` merged at `fcad2a97932d9503b7260ef1723ed66947068035` (`DSL-PASS`, `13/13 OK`).
