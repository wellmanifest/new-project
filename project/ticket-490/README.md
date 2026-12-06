# Ticket 490: Seed delivery contract scaffold when required by manifest

- **ID**: ticket-490
- **Owner**: agent:gemini
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Utworzono**: 2026-12-06

## Cel i Zakres

Rozwiązanie regresji `wellmanifest/new-project#696`: gdy `manifest.delivery.requiredForImplementation` ma wartość `true`, nowo alokowany ticket z `project/new-ticket.sh` otrzymuje automatycznie schema-valid sekcję `delivery` (wyliczoną z `base_sha`, `TARGET_BRANCH`, `TITLE` oraz zadeklarowanych `--path`) jeszcze przed obliczeniem `planHash` w lease, a nowy test `tests/fresh-ticket-delivery-contract.test.sh` jest podpięty w `.github/workflows/ci.yml`.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: `bash tests/fresh-ticket-delivery-contract.test.sh` oraz powiązane istniejące testy (`governance-scripts.test.sh`, `ticket-allocation-worktree.test.sh`, `ticket-classification-allocation.test.sh`, `ticket-radar-allocation.test.sh`, `wellman-package.test.sh`, `version-parity.test.sh`) przechodzą z kodem `0`.
- [x] AC-02: Bramki `scripts/governance_check.py` (z `--manifest governance/manifest.hub.json`), `./project/governance-check.sh` i `wellman check` przechodzą bez błędów.

## Ryzyka i Uwagi

- Gdy `requiredForImplementation` jest `false`, `delivery` nie jest dodawane (pełna kompatybilność wsteczna).
- Gdy `--path` nie zostało podane, komponent otrzymuje ścieżkę placeholder `project/<ticket>/unscoped-pending-plan/**`, więc nieautoryzowane zmiany nadal są odrzucane przez `GOV-ARCHITECTURE-001`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-490/`.
