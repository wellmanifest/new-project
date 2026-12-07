# Ticket 494: test(packaging): assert governance workflow commands exist in installed packages/wellman wheel

- **ID**: ticket-494
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-07

## Cel i Zakres
Adresuje drugi punkt z `wellmanifest/new-project#698`: dodaje test regresyjny pakowania w
[`tests/wellman-package.test.sh`](../../tests/wellman-package.test.sh), który weryfikuje, że
wszystkie polecenia rozruchowe wywoływane przez szablony workflow governance
([`template/files/new-project-governance.workflow.yml`](../../template/files/new-project-governance.workflow.yml)
i [`.github/workflows/governance-gate-reusable.yml`](../../.github/workflows/governance-gate-reusable.yml))
istnieją jako `console_scripts` w zbudowanym i zainstalowanym kole `packages/wellman`
oraz zgadzają się z deklaracją w [`packages/wellman/pyproject.toml`](../../packages/wellman/pyproject.toml).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `tests/wellman-package.test.sh` buduje wheel `packages/wellman`, instaluje go w izolowanym venv i odrzuca każde bezpośrednie odwołanie `$runtime_venv/bin/<cmd>` nieobecne w `console_scripts`.
- [x] AC-02: Wszystkie deskryptory uruchomieniowe `("wellmanifest-governance", "<cmd>", "<module>")` w obu plikach workflow zgadzają się z `console_scripts` i posiadają wykonywalny launcher w środowisku docelowym.
- [x] AC-03: `bash tests/wellman-package.test.sh`, `python3 -B tests/governance-preflight-cache.test.py`, `./project/governance-check.sh` i `wellman check` przechodzą bez błędów.

## Ryzyka i Uwagi
- Risk 1: Różnice ścieżek uruchomieniowych na systemie Windows (`.exe` w `Scripts/`); mitygacja przez akceptację obu kandydatów (`<cmd>` oraz `<cmd>.exe`) bez twardo zakodowanego `bin/`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-494/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
