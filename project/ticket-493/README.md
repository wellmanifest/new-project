# Ticket 493: fix(governance): skip GOV-BASE-002 for landed deliveries on clean scheduled target runs and document activity override

- **ID**: ticket-493
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-07

## Cel i Zakres
Rozwiązuje `wellmanifest/new-project#704`: gdy adopcja używa domyślnej polityki `status-projection`
bez lokalnego rejestru receiptów w CI, scalone tickety nadal oznaczane jako `IN_PROGRESS` wywoływały
fałszywy błąd `GOV-BASE-002` podczas cyklicznych uruchomień (`base is None`), a próba naprawy statusu
była odrzucana przez `GOV-MATERIAL-001` bez wskazówki o dostępnym obejściu.

Zmiany:
- [`scripts/governance_check.py`](../../scripts/governance_check.py) oraz zsynchronizowana kopia
  [`packages/wellman/src/wellman/_bundled/governance_check.py`](../../packages/wellman/src/wellman/_bundled/governance_check.py):
  - `check_delivery_base()` przekazuje `allow_landed_skip=(base is None)` do `check_observed_delivery_bases()`;
  - na czystym `HEAD` równym referencji docelowej (`_is_clean_target_head`) sprawdza `delivery_landed()`
    i pomija `GOV-BASE-002` dla ticketów, których dostawa jest już na gałęzi docelowej bez otwartych gałęzi;
  - jawne wywołania z `--base`, brudne drzewa robocze oraz tickety z niescaloną gałęzią nadal przechodzą
    pełne sprawdzenie `GOV-BASE-002`;
  - komunikaty naprawcze `GOV-BASE-002` i `GOV-MATERIAL-001` wskazują `.governance/ticket-activity-override.json`
    z `missingPolicy` ustawionym na `git-ancestry`.
- [`tests/delivery-post-merge-base.test.py`](../../tests/delivery-post-merge-base.test.py): dodano 5 testów
  weryfikujących pomijanie na czystym cyklicznym sprawdzeniu, zachowanie błędu przy brudnym drzewie / jawnym
  `--base` / otwartej gałęzi ticketu oraz treść komunikatów naprawczych.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Cykliczne sprawdzenie bez `--base` na czystym `HEAD` docelowym pomija `GOV-BASE-002` dla scalonej dostawy (`delivery_landed == True`).
- [x] AC-02: Jawny `--base`, brudny checkout lub niescalona gałąź ticketu nadal raportują `GOV-BASE-002`, a komunikaty `GOV-BASE-002` i `GOV-MATERIAL-001` dokumentują `.governance/ticket-activity-override.json` (`git-ancestry`).
- [x] AC-03: Testy `tests/delivery-post-merge-base.test.py`, `tests/governance-preflight-cache.test.py`, `tests/governance-validator.test.sh`, `./project/governance-check.sh` i `wellman check` przechodzą bez błędów przy pełnym parytecie obu kopii `governance_check.py`.

## Ryzyka i Uwagi
- Risk 1: Rozbiegnięcie kopii `scripts/governance_check.py` i kopii wbudowanej w `packages/wellman`; mitygacja przez synchronizację i weryfikację `diff -q` oraz wspólne testy.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-493/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 58 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
