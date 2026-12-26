# Ticket 587: Vendor semver in its source layout

- **ID**: ticket-587
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-26

## Cel i zakres

Kopia `wellmanifest/semver` w `subprojects/semver` miała spłaszczone katalogi i nie miała
pięciu plików, które wskazuje jej `dsl-manifest.json`. Manifest i odnośniki w README
prowadziły więc do nieistniejących ścieżek. Kopia ma teraz układ źródła. Bajty plików i
przypięta rewizja `fcad2a9793` się nie zmieniają.

SESSION_EXECUTION_AUTHORIZATION: 2026-12-26 użytkownik zlecił dokończenie zadań
`manifest-migration-01` z pakietu Scope-Ecosystem r6.4.

## Kryteria odbioru

- [x] AC-01: `dsl_check.py validate --root subprojects/semver` nie zgłasza błędów (wcześniej 13).
- [x] AC-02: Testy pilnują układu źródła i tego, że manifest wskazuje tylko istniejące pliki o zgodnych sumach.
- [x] AC-03: Bramka governance przechodzi.

Manifest opisuje ścieżki względem swojego repozytorium, dlatego sprawdza się go z katalogu
`subprojects/semver`, a nie z katalogu głównego `new-project`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-587/`.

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
