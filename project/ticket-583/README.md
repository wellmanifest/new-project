# Ticket 583: Migrate dsl-manifest to DSL c9b44856 and wellmanifest.com schema ref

- **ID**: ticket-583
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-25

## Cel i Zakres
Scope task `wellmanifest/new-project/manifest-migration-01` (root `dsl-manifest.json`):
atomically bump the pinned `wellmanifest/dsl` schema reference from `b7d0595c95e5abbb48ebfdbdae0bc6d43c6f82f4`
(which rejects `llm.decisionProtocol="none"` as `additionalProperties`) to
`c9b44856168e80a0738342d0551c0f2ff64012c2`, migrate `standardsLock` contract `ref` from
`https://wellmanifest.dev/schemas/dsl-manifest/v1` to `https://wellmanifest.com/schemas/dsl-manifest/v1`,
and update the contract digest to `sha256:e64b59c27c6ae20b7a889b03a33eddaab80c29d93492ac838bd6e06e6a74cf15`.
Out of scope: vendored `subprojects/semver/dsl-manifest.json` (21 upstream shape errors owned by `wellmanifest/semver`)
and other `standardsLock` entries (`wellmanifest.policy`, `wellmanifest.poa`).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `$schema`, `standardsLock.entries[wellmanifest.dsl].revision`, `contracts[0].ref`, and `contracts[0].digest` updated atomically to `c9b44856168e80a0738342d0551c0f2ff64012c2` / `https://wellmanifest.com/schemas/dsl-manifest/v1` / `sha256:e64b59c27c6ae20b7a889b03a33eddaab80c29d93492ac838bd6e06e6a74cf15`.
- [x] AC-02: Zero `wellmanifest.dev` references remain in `dsl-manifest.json`; `jsonschema` Draft 2020-12 passes against `c9b44856` and `dsl_check.py validate dsl-manifest.json` passes.
- [x] AC-03: `./project/governance-check.sh --actor agent` passes.

## Ryzyka i Uwagi
- Risk 1: Consumers pinning `b7d0595c` still reject `llm.decisionProtocol="none"`. Mitigation: this PR aligns the root manifest with `c9b44856` and live `wellmanifest.com`; rollback is reverting the merge commit.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-583/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 48 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
