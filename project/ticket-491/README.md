# Ticket 491: fix(allocator): bound derived worktree slug and validate lease schema before writing

- **ID**: ticket-491
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-06

## Cel i Zakres
Rozwiązuje `wellmanifest/new-project#699`: przy długim `--title` `./project/new-ticket.sh`
tworzył domyślny slug bez ograniczenia długości, co skutkowało `leaseId` przekraczającym
`maxLength: 160` w `change-lease.schema.json` i późniejszą blokadą pierwszego commita przez
`GOV-CHANGE-LEASE-001`.

Zmiany:
- [`project/new-ticket.sh`](../../project/new-ticket.sh):
  - dodano `resolve_worktree_slug()` (wywoływane zarówno w ścieżce zwykłej, jak i `SEED_MODE`), które
    dla automatycznie wyliczonego sluga z `--title` deterministycznie skraca go z 8-znakowym
    sufiksem SHA-256 tak, aby `allocation-${ticket_id}-${WORKTREE_SLUG}` mieściło się w 160
    znakach przy zachowaniu unikalności dla wspólnych prefiksów;
  - jawnie przekazany zbyt długi `--worktree-slug` jest odrzucany z komunikatem
    `GOV-TICKET-ALLOCATION-003` jeszcze przed rezerwacją numeru ticketu i utworzeniem worktree;
  - przed zapisem pliku lease w `.subactor/leases/` sprawdzane są limity długości pól oraz pełna
    walidacja `change_lease_check.validate_lease(lease)` (gdy lokalny checker jest zainstalowany).
- [`tests/ticket-allocation-worktree.test.py`](../../tests/ticket-allocation-worktree.test.py):
  dodano testy regresyjne dla długiego `--title` (+ przejście `change_lease_check.py writer-check`),
  rozróżniania dwóch długich tytułów o wspólnym prefiksie oraz odmowy dla jawnego zbyt długiego
  `--worktree-slug` bez skutków ubocznych.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Długie `--title` automatycznie generują deterministyczne slugi mieszczące `leaseId` w `<= 160` znakach i przechodzą `change_lease_check.py validate` oraz `writer-check --operation commit`.
- [x] AC-02: Zbyt długi jawny `--worktree-slug` oraz niezgodny ze schematem lease są odrzucane przed rezerwacją numeru ticketu / zapisem pliku lease.
- [x] AC-03: `bash tests/ticket-allocation-worktree.test.sh` (`39` testów), `python3 tests/change_lease_safety_test.py` (`22` testy), `bash tests/fresh-ticket-delivery-contract.test.sh` (`4` testy), `./project/governance-check.sh` (`GOV-PASS`) oraz `wellman check` przechodzą bez błędów.

## Ryzyka i Uwagi
- Risk 1: Obcięcie sluga mogłoby kolidować przy podobnych długich tytułach; mitygacja przez deterministyczny sufiks SHA-256 wyliczony z pełnego znormalizowanego sluga.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-491/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 55 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
