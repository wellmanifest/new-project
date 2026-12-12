# Ticket 523: Repair PR 754 deletion-material hook test against the current base

- **ID**: ticket-523
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-12

## Cel i Zakres

Przejęcie zewnętrznego PR #754 (fix/753-deletion-is-material) i doprowadzenie
go do zielonego CI. PR #754 sam w sobie przechodzi nowy test hooka, ale jego
non-carrier diff uruchamia w bazowym `tests/governance-preflight-cache.test.py`
aktywne rekordy 370 historycznych ticketów i 28 tys. findingów
`GOV-WORKSTREAM-004`. Test cache powinien być hermetyczny, a nie zależeć od
stanu floty ticketów.

## Zmiana

1. `tests/governance-preflight-cache.test.py` — po sklonowaniu fixture'u
   zatrzymuje wyłącznie ticket wprowadzony przez bieżący diff (`project/ticket-*`
   z `base..HEAD`), a usuwa historyczne aktywne rekordy z klonu. Dzięki temu test
   nadal sprawdza cache i cache invalidation, ale nie dziedziczy 28 tys.
   niepowiązanych overlapów.
2. Zachowanie PR #754 pozostaje: `.githooks/pre-commit` i template uznają
   staged deletion (`--diff-filter=AMRD`) za material delivery; test w
   `tests/agent-hosts.test.sh` pozostaje w diffie.
3. Weryfikacja przez `uritask harness`/`metrics` była użyta jako warstwa
   baseline/candidate; nie wpływa na decyzję Validatora.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: `python3 -B tests/governance-preflight-cache.test.py` → 13 tests OK
  na branchu PR #754.
- [x] AC-02: `bash tests/agent-hosts.test.sh` → PASS, w tym nowy przypadek
  deletion-only.
- [x] AC-03: `bash tests/governance-validator.test.sh` → PASS.
- [ ] AC-04: PR #754 ma zielony `onedev/local-verify` na nowym headzie i nie
  zmienia niepowiązanych plików poza ticket-523. (weryfikacja po pushu do fork)

## Dowody

- Baseline PR #754 + `origin/main 2ab8`: `governance-preflight-cache.test.py`
  → `Ran 13 tests ... FAILED (failures=3, errors=1)`; 28 tys. findingów
  `GOV-WORKSTREAM-004` z historycznych ticketów. Czas ~227 s.
- `uritask harness` (baseline `tests/agent-hosts.test.sh`):
  `exit_code=0`, `duration_ms≈62745`, `llm_calls=0`.
- Po naprawie: `governance-preflight-cache.test.py` → 13 tests OK (~11 s).
- `uritask harness` (candidate `tests/governance-validator.test.sh`):
  `exit_code=0`, `duration_ms≈147324`, `llm_calls=0`.
- Pełny `tests/governance-validator.test.sh` → PASS; `tests/agent-hosts.test.sh`
  → PASS. UriTask dostarczył baseline/candidate event logs i metryki; nie
  wskazał root-cause automatycznie — to wymagało inspekcji testu i governance.

## Ryzyka i Uwagi
- Risk 1: Usunięcie historycznych ticketów z fixture'u zmienia skład testu
  cache; test nadal ćwiczy governance check, cache hit/invalidation i
  unknown-storage rejection na ticketcie bieżącej dostawy.
- Risk 2: PR #754 jest cross-repository; push do brancha fork wymaga
  `maintainerCanModify=true` i jest wykonywany wyłącznie jako maintainer edit.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-523/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 61 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
