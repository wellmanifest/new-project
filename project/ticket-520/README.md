# Ticket 520: Own the standard artifact paths in the default manifest and name the prune remediation

- **ID**: ticket-520
- **Owner**: unresolved:human
- **Status**: DONE
- **Workflow state**: DONE
- **Utworzono**: 2026-12-12

## Cel i Zakres

Dwa findingi governed wymagają plików w ścieżkach, których `governance/manifest.default.json`
nie przypisuje **nikomu**:

| Finding | Wymaga | Właściciel przed |
| --- | --- | --- |
| `GOV-LOGS-MISSING` | `errors/README.md` | brak |
| `GOV-PLANFILE-SYNC-002` | `integrations.github.sync.enqueue_on_done` w `.planfile/*.planfile.yaml` | brak |

Ticket, który próbuje naprawić którykolwiek z nich, pada najpierw na `GOV-WORKSTREAM-003`,
więc remediacja, którą czyta operator, jest niewykonalna. Default manifest utrwala też
niezadeklarowaną konwencję: ze 158 checkoutów z `coordination.workstreams` tylko 17 ma
`errors/**`, w **czterech różnych workstreamach** (9 governance, 6 integration,
1 application, 2 mieszane), a tylko jeden ma `.planfile/*.planfile.yaml` — dopisane
ręcznie dzisiaj w `semcod/planfile`.

## Zmiana

1. `governance/manifest.default.json` — `coordination.workstreams.governance.ownedPaths`
   dostaje `.planfile/*.planfile.yaml`, `.planfile/config.yaml` i `errors/**`.
   Pliki sprintów zostają tam, gdzie deklaruje je repozytorium; żadna ścieżka nie ma
   dwóch właścicieli.
2. `scripts/worktree_overlap_check.py` — fallback `GOV-WORKTREE-OVERLAP-003` nazywa
   teraz właściwą naprawę (`git worktree prune`) zamiast „repair repository metadata".
   `wellmanifest/worktrees` już dokumentuje tę komendę, więc komunikat wreszcie
   zgadza się ze standardem.
3. `tests/scope_ownership_message_test.py` — trzy testy w istniejącym, już wpiętym w CI pliku: każdy standardowy
   artefakt ma dokładnie jednego właściciela, jest nim `governance`, sprinty
   pozostają poza governance, a remediacja prune nazywa komendę.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Jeden ticket może zaalokować `--path 'errors/**'` albo `--path '.planfile/*.planfile.yaml'`.
- [x] AC-02: Żaden standardowy artefakt nie ma dwóch właścicieli.
- [x] AC-03: Remediacja overlap fallback nazywa `git worktree prune`.
- [x] AC-04: Nowe testy padają, jeśli którakolwiek deklaracja zniknie.

## Ryzyka i Uwagi
- Risk 1: rozszerzenie `ownedPaths` mogłoby kolidować z `error/**` (integration, inny
  katalog) — test `test_a_standard_artifact_is_never_claimed_twice` oraz walidacja
  manifestu to pokrywają.
- Risk 2: repozytoria, które już mają `errors/**` w innym workstreamie, zachowują swoje
  historyczne przypisanie; ten ticket nie przepisuje cudzych manifestów.

## Dowody

- Przed: `new-ticket.sh --path 'errors/**'` → `GOV-WORK-START-001: path(s) not owned by
  workstream 'governance': errors/** (owned by no workstream)`.
- Skan floty (158 checkoutów) w
  [#757](https://github.com/wellmanifest/new-project/issues/757).
- `tests/scope_ownership_message_test.py`: 11 passed (3 nowe); manifest nadal parsuje się i
  `errors/**` jest rozłączne z `error/**` (integration).

## Publikacja

- PR [#758](https://github.com/wellmanifest/new-project/pull/758) zmergowany
  niezależnie przez `ifuri-validator-agent[bot]` `2026-12-12T18:32:49Z`.
- Head `fb6f399628f617f62c787bb1cca528b7e0831210`; merge commit
  `d1e9129c1d27888d6c1feb917c0cdc34bb38405f`.
- Wymagane checki `onedev/local-verify`, `test` i `windows-governance` przeszły;
  terminal receipt
  `83fe548bd54d46ac0f83678ed6dc79e45af66c7e68239bf5e860645be92c8d2d`.


## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-520/`.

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
