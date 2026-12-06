# Ticket 492: fix(governance): exempt env-derived uppercase constant references in GOV-SECRET-001

- **ID**: ticket-492
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-06

## Cel i Zakres
Rozwiązuje `wellmanifest/new-project#701`: `GOV-SECRET-001` zgłaszał fałszywe alarmy dla
niecudzysłowionych odwołań do stałych wyliczonych ze zmiennych środowiskowych (np.
`token: SERVICE_TOKEN`, `password: AUTH_PASSWORD`) oraz bezpośrednich wyrażeń odczytu środowiska
(`process.env.*`, `os.environ.*`).

Zmiany:
- [`scripts/governance_check.py`](../../scripts/governance_check.py) oraz zsynchronizowana kopia
  [`packages/wellman/src/wellman/_bundled/governance_check.py`](../../packages/wellman/src/wellman/_bundled/governance_check.py):
  - dodano `_is_env_derived_constant_reference()` oraz obsługę wyrażeń środowiskowych
    (`ENV_EXPRESSION_VALUE_RE`, `ENV_CONST_IDENTIFIER_RE`) w `probable_secret_fields()`;
  - zwolnienie obowiązuje wyłącznie dla niecudzysłowionych wartości wskazujących bezpośrednio na
    źródło środowiskowe lub stałą `ALL_CAPS` (>= 12 znaków) przypisaną w tym samym pliku z odczytu
    środowiska; wartości w cudzysłowach i niepowiązane identyfikatory są nadal odrzucane.
- [`tests/secret_detection_test.py`](../../tests/secret_detection_test.py): dodano testy
  dwukierunkowe (przepuszczanie stałych środowiskowych i odrzucanie literałów w cudzysłowach oraz
  niepodpartych identyfikatorów) dla obu kopii checkerów.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Stałe `ALL_CAPS` przypisane z odczytu środowiska (`envString`, `envOptional`, `process.env`) oraz wyrażenia `process.env.*` nie wywołują `GOV-SECRET-001`.
- [x] AC-02: Literały w cudzysłowach (w tym `"SERVICE_TOKEN"` i `"a1b2c3d4e5f6g7h8"`) oraz niepodparte identyfikatory pozostają odrzucane przez `GOV-SECRET-001`.
- [x] AC-03: `python3 tests/secret_detection_test.py`, `bash tests/governance-validator.test.sh`, parytet bajtowy obu kopii `governance_check.py`, `./project/governance-check.sh` (`GOV-PASS`) oraz `wellman check` przechodzą bez błędów.

## Ryzyka i Uwagi
- Risk 1: Rozbiegnięcie kopii `scripts/governance_check.py` i kopii wbudowanej `wellman`; mitygacja przez synchronizację i weryfikację `diff -q` oraz wspólne uruchomienie obu modułów w `tests/secret_detection_test.py`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-492/`.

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
