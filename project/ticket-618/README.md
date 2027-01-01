# Ticket 618: Preserve validated autonomous paths when allocating a ticket from Planfile

- **ID**: ticket-618
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-01

## Cel i Zakres
Seeded read-only from Planfile ticket `PLF-44631` (https://github.com/wellmanifest/new-project/issues/902).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Use offline fixtures to reproduce missing top-level files and an inconsistent joined string. For a valid autonomous ticket preserve the individual canonical nested paths and verify the target repository. Maintain supported legacy seeds, exact case and a genuine filename with a comma.
- [x] AC-02: Refuse malformed, unsafe or conflicting path sources, repository mismatch and unauthorized extra paths before reserving an ID, branch, worktree or lease. Never split a path by punctuation or silently broaden scope. Keep every existing admission and consent check.
- [ ] AC-03: Exercise the real allocator on isolated fixtures, including no-mutation refusals and a disjoint positive case. Keep the required version metadata consistent, run governance and request independent validation. No live adopter edits, release, approval or deployment.

## Ryzyka i Uwagi
Brak listy files usuwał zakres zgłoszenia autonomicznego. Dwie ścieżki
zlepione w jednym polu mogły trafić do pobierania lub przydziału. Alokator
porównuje zadeklarowane listy jako zbiory, a ścieżki zapisuje w kolejności
zgody. Przecinek w nazwie pliku pozostaje częścią nazwy. Przy aktywnej zgodzie
sprawdza też repozytorium i zadeklarowane powiązanie GitHub. Odmawia
rozszerzenia zakresu i nie tworzy uprawnień do pracy.

## Wyniki lokalne

Przeszło 58 testów alokatora, 5 testów klasyfikacji, 10 testów dolnej granicy
numeracji oraz 28 wybranych testów przyjęcia zadań. Próba na kopii 69 niezakończonych
rekordów zachowała 61 zakresów, w tym 25 przy braku files. Pięć sprzecznych
zakresów, dwie rozbieżności repozytorium i jeden brak zgody zatrzymały odczyt.
Próba nie zmieniła rekordów, zgód ani właścicieli. Zgodność wersji 0.20.197
sprawdzono lokalnie. Odbiór wymaga osobnego sprawdzenia zgłoszonej rewizji.
Wdrożenie i aktualizacje odbiorców pozostają poza zakresem.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-618/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 70 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
