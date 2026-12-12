# Ticket 522: Close ticket-520 and use a governed temp root for seed baseline tests

- **ID**: ticket-522
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-12

## Cel i Zakres

PR #754 ujawnił, że `tests/seed_baseline_test.py` tworzy fixture w domyślnym
`/tmp`; `worktree_path_check.py` odrzuca taką ścieżkę, więc test kończy się
`3 failures/1 error`, mimo że sam kod ticketu jest poprawny. Ten sam błąd
dotyka każdy PR, który uruchamia bazowy suite.

Jednocześnie ticket-520 został niezależnie zmergowany (PR #758), ale jego
status pozostał `IN_PROGRESS`. Zamknięcie odzwierciedla rzeczywisty stan
dostawy i usuwa fałszywy aktywny rekord z projekcji.

## Zmiana

1. `tests/seed_baseline_test.py` — fixture używa `TEMP_ROOT` w ignorowanym
   `.subactor/recovery/seed-baseline-tests`, nie domyślnego `/tmp`. To nie
   zmienia zachowania produktu ani polityki worktree; test przestaje tworzyć
   projektowy worktree poza dozwolonym obszarem.
2. `project/ticket-520/README.md` — status `DONE` i workflow `DONE`, z
   dowodem merge commita PR #758 i receiptem Validatora.

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: `python3 -B tests/seed_baseline_test.py` przechodzi bez ustawiania
  `TMPDIR`, a fixture nie powstaje w `/tmp`.
- [x] AC-02: `bash tests/agent-hosts.test.sh` nadal przechodzi i wywołuje seed
  suite z bezpiecznym rootem.
- [x] AC-03: `project/ticket-520/README.md` ma status `DONE` i wiąże merge
  commit `d1e9129c1d27888d6c1feb917c0cdc34bb38405f` z receiptem
  `83fe548bd54d46ac0f83678ed6dc79e45af66c7e68239bf5e860645be92c8d2d`.
- [x] AC-04: Governance/CI gate przechodzi dla zmienionych ścieżek.

## Dowody

- Przed: OneDev PR #754, `seed_baseline_test.py` → `FAILED (failures=3,
  errors=1)`; `TemporaryDirectory()` używał `/tmp`, który odrzuca
  `worktree_path_check.py`.
- Po: lokalny bieg `python3 -B tests/seed_baseline_test.py` → `Ran 17 tests
  ... OK` z `TEMP_ROOT` w repo.
- `bash tests/agent-hosts.test.sh` → `agent-hosts.test.sh OK` (seed suite
  wewnątrz harnessu: 17/17).
- `./project/governance-check.sh` → `GOV-PASS: passed (0 errors, 0 warnings)`.
- Ticket-520: PR #758 zmergowany przez `ifuri-validator-agent[bot]`
  `2026-12-12T18:32:49Z`; merge commit
  `d1e9129c1d27888d6c1feb917c0cdc34bb38405f`; terminal receipt
  `83fe548bd54d46ac0f83678ed6dc79e45af66c7e68239bf5e860645be92c8d2d`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-522/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 47 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
