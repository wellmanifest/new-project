# Ticket 506: Initial adoption binds pre-existing manifest-declared container files to the governance ticket

- **ID**: ticket-506
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-10

## Cel i Zakres
Issue #715 (uzupełnienie pkt 2). Ticket-503 pozwolił pierwszej adopcji dodać pliki Dockerfile/Compose do zakresu, ale bramka nadal zgłaszała `GOV-WORKSTREAM-003`: pliki należą do workstreamu `infrastructure`, a wyjątek adopcji (`add_adoption_docker_bindings`) działa tylko przy `docker.required: true`. `GOV-DOCKER-002` sprawdza te pliki niezależnie od `required`, więc repozytorium z `required: false` (wellmanifest/wellm#10) nie mogło ich przypiąć. Zakres: `atomic_adoption_binding_paths` dla pierwszej (fromRevision null) adopcji w workstreamie governance wiąże pliki kontenerowe zadeklarowane w manifeście, o zamkniętym kształcie nazwy i zatwierdzone już w bazie bez natywnego governance; kopia w pakiecie wellman zsynchronizowana.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Zatwierdzone, zadeklarowane Dockerfile/Compose są wiązane bez `docker.required`.
- [x] AC-02: Pliki produktu, niezatwierdzone, z niebezpieczną ścieżką, baza z natywnym governance, nieznana baza, inny workstream lub upgrade nie otrzymują powiązania.
- [x] AC-03: `governance-validator.test.sh`, testy seedów i `./project/governance-check.sh` przechodzą; kopia w pakiecie jest identyczna.

## Ryzyka i Uwagi
- Wyjątek dotyczy tylko pierwszej adopcji i plików już istniejących w bazie; nie daje praw zapisu ani merge'a, a `GOV-DOCKER-002` nadal wymaga przypięcia digestów.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-506/`.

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
