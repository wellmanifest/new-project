# Ticket 495: fix governance: use canonical .governance/ticket-activity.override.json path in GOV-BASE-002 and GOV-MATERIAL-001 remediations

- **ID**: ticket-495
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-07

## Cel i Zakres
Fix a documentation/remediation filename typo introduced in PR #708 (`58513e9d`, Refs `#704`): `GOV-BASE-002` and `GOV-MATERIAL-001` remediation texts pointed operators at `.governance/ticket-activity-override.json` (hyphen), whereas `scripts/ticket_activity.py` (`override_path`) reads `.governance/ticket-activity.override.json` (dot). Align `scripts/governance_check.py`, `packages/wellman/src/wellman/_bundled/governance_check.py`, and `tests/delivery-post-merge-base.test.py` with the canonical dotted path.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `GOV-BASE-002` and `GOV-MATERIAL-001` remediation messages in `scripts/governance_check.py` and `packages/wellman/src/wellman/_bundled/governance_check.py` reference `.governance/ticket-activity.override.json`, and `tests/delivery-post-merge-base.test.py` passes (`39 tests`).
- [x] AC-02: `tests/wellman-package.test.sh`, `tests/governance-preflight-cache.test.py`, `./project/governance-check.sh`, CI hub `governance_check.py --actor ci`, and `wellman check` pass cleanly.

## Ryzyka i Uwagi
- Risk 1: Leaving the hyphenated filename in remediation hints causes adopters to create `.governance/ticket-activity-override.json` which is silently ignored by `ticket_activity.py`. Mitigated by updating both scripts and bundled wheel parity plus exact unit test assertions.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-495/`.
