# Ticket 534: Release 0.20.176

- **ID**: ticket-534
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-14

## Cel i Zakres

Przygotowanie wydania patchowego `0.20.176` standardu `wellmanifest/new-project`, obejmującego m.in. poprawkę pustego pusha bazowego (`ticket-533`), aktualizację `VERSION`, `CHANGELOG.md`, `governance/manifest.default.json`, `governance/manifest.hub.json` oraz `packages/wellman/pyproject.toml`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `VERSION`, oba manifesty (`default` i `hub`) oraz `packages/wellman/pyproject.toml` wskazują `0.20.176`, a `CHANGELOG.md` zawiera wpis `## [0.20.176] - 2026-12-14`.
- [x] AC-02: `tests/pre_push_hook_test.py` oraz `./project/governance-check.sh --actor agent --base origin/main --head HEAD` przechodzą czysto (`GOV-PASS`).

## Ryzyka i Uwagi
- Wydanie taga `v0.20.176` i GitHub Release następuje dopiero z czystego merge commitu na `origin/main` po przejściu CI i akceptacji Validatora (`ifuri-validator-agent[bot]`).
