# Ticket 570: Derive decision-record and fleet-conformance required-check fixtures from SSOT

- **ID**: ticket-570
- **Origin**: Planfile `NP-084` (https://github.com/wellmanifest/new-project/issues/794)
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Usunięcie zahardkodowanych list checków (`["test", "windows-governance"]`) z `tests/decision-record.test.sh` oraz `tests/fleet-conformance.test.sh` i zastąpienie ich derywacją z kanonicznego `governance/required-checks.json` poprzez `tests/required_check_fixture.py` (bez naruszania zakresu obcego worktree `ticket-546`, który posiada `tests/required_check_fixture_guard_test.py`).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `tests/decision-record.test.sh` buduje `required_checks`, `observed_checks` i cel negatywnej mutacji dynamicznie z `required_check_fixture.hosted_check_names`.
- [x] AC-02: `tests/fleet-conformance.test.sh` buduje `d["requiredCheckNames"]` dynamicznie z `required_check_fixture.hosted_check_names`.
- [x] AC-03: Oba testy oraz `./project/governance-check.sh` przechodzą bez błędów.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu.
