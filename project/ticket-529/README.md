# Ticket 529: Make idle-takeover request placement actionable (GITHUB-660)

- **ID**: ticket-529
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-13

## Cel i Zakres
Usunąć trap `GOV-IDLE-TAKEOVER-001`: gdy plik żądania continuacji leży wewnątrz
repozytorium, komunikat ma wskazać dokładną bezpieczną lokalizację poza primary
i gotowy argument `--request`, zamiast samego „Request must be outside the
repository”.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Odrzucenie żądania wewnątrz repo zawiera proponowaną ścieżkę
  `../idle-takeover-requests/<nazwa>` poza primary oraz gotowe `--request <path>`.
- [x] AC-02: Regresja w `LocalContinuationTest` wymusza ten komunikat na realnym
  żądaniu renewal i zachowuje fail-closed bez efektów lease.

## Ryzyka i Uwagi
- Risk 1: Hint jest tylko komunikatem; walidacja położenia pozostaje bez zmian
  i nadal odrzuca plik przed jakimkolwiek CAS/lease effect.
- Risk 2: Proponowany katalog nie jest automatycznie tworzony; operator lub
  agent wybiera go świadomie poza checkoutem.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-529/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
