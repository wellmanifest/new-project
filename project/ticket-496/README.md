# Ticket 496: release new-project 0.20.171 with autonomy governance and packaging fixes

- **ID**: ticket-496
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-07

## Cel i Zakres
Prepare release `0.20.171` by bumping `VERSION`, `packages/wellman/pyproject.toml`, `governance/manifest.hub.json`, and `governance/manifest.default.json` from `0.20.170` to `0.20.171`, and documenting the six merged autonomy/governance fixes (`ticket-490` through `ticket-495`) in `CHANGELOG.md`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: All four version declarations agree on `0.20.171`, `CHANGELOG.md` documents `ticket-490` through `ticket-495`, and `tests/version-parity.test.sh` + `tests/wellman-package.test.sh` pass.
- [x] AC-02: `tests/adoption_release_auth_test.py`, `./project/governance-check.sh`, CI hub `governance_check.py --actor ci`, and `wellman check` pass cleanly.

## Ryzyka i Uwagi
- Risk 1: Version skew across the four declarations or workflow/wheel mismatch. Mitigated by running `tests/version-parity.test.sh`, `tests/wellman-package.test.sh`, and `tests/adoption_release_auth_test.py`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-496/`.
