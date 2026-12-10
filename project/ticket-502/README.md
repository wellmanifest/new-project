# Ticket 502: Fresh bootstrap scope controllers accept bases that track only non-native .governance artifacts

- **ID**: ticket-502
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-10

## Cel i Zakres
Issue #715 (pkt 1). `create_adoption_lock.py --bootstrap-native-adoption` uznaje bazę za świeżą, gdy nie ma w niej czterech natywnych nośników `.governance/{manifest.json,manifest.lock.json,manifest.base.json,package-manifest.json}`. Kontrolery `bootstrap_packaging_scope.py` (tryb fresh) i `bootstrap_adoption_split.py` odrzucały natomiast każdą bazę ze śledzonym plikiem pod `.governance/`, w tym `delivery-events.jsonl` zapisywany przez goal. Repozytoria publikowane przez goal (np. wellmanifest/wellm#10) nie mogły więc dodać `pyproject.toml` do zakresu pierwszej adopcji. Zakres: jeden wspólny predykat `native_governance_at` używany przez oba kontrolery, zgodny z adopterem. Bez zmian w adopterze i alokatorze (ticket-478), bez obsługi plików Docker (#715 pkt 2).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Baza śledząca tylko `.governance/delivery-events.jsonl` nie jest traktowana jako istniejące governance; każdy z czterech natywnych nośników nadal jest.
- [x] AC-02: Lista nośników jest przypięta testem do warunku adoptera, a kontroler split używa tego samego predykatu.
- [x] AC-03: Istniejące testy kontrolerów przechodzą i `./project/governance-check.sh` przechodzi.

## Ryzyka i Uwagi
- Poluzowanie predykatu dotyczy tylko plików, których adopter i tak nie uznaje za governance; walidacja receiptu, bajtów instalatora, leasu i fencingu pozostaje bez zmian.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-502/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 60 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
