# Ticket 503: First adoption can add manifest-declared container files to its scope

- **ID**: ticket-503
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-10

## Cel i Zakres
Issue #715 (pkt 2). `GOV-DOCKER-002` sprawdza całe repozytorium według `docker.dockerfiles`/`docker.composeFiles` zainstalowanego manifestu. Repozytorium z niezapiętymi obrazami nie może ich poprawić przed adopcją (nie ma ticketu) ani w pierwszym tickecie (kontrolery zakresu przyjmowały tylko markery pakowania i pliki kontrolne adopcji). Przykład: wellmanifest/wellm#10. Zakres: `bootstrap_packaging_scope.py` w trybie packaging przyjmuje też pliki kontenerowe zadeklarowane w `.governance/manifest.json`, którego bajty zgadzają się z receiptem instalatora; nazwa musi mieć zamknięty kształt pliku kontenerowego w katalogu głównym, a plik musi być zatwierdzony i niezmieniony. Kontroler nadal zmienia tylko intencję i lease.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Zatwierdzony, niezmieniony `Dockerfile` zadeklarowany w manifeście dołącza do zakresu razem z `pyproject.toml`; bajty pliku pozostają bez zmian.
- [x] AC-02: Odmowa dla pliku niezadeklarowanego, nieobecnego w bazie, zmienionego, oraz gdy manifest różni się od receiptu instalatora (`container_contract_unbound`); kształt nazw jest zamknięty.
- [x] AC-03: Istniejące testy kontrolera przechodzą, dokumentacja opisuje ścieżkę, `./project/governance-check.sh` przechodzi.

## Ryzyka i Uwagi
- Poszerzenie zdolności kontrolera: ograniczone do nazw z manifestu powiązanego z receiptem i do zamkniętego wzorca nazw w katalogu głównym; przepisanie manifestu w celu dodania nazwy jest odrzucane. Kontroler nie daje praw do edycji ani merge'a.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-503/`.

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
