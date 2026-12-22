# Ticket 565: Add --from-planfile ticket seeding to new-ticket.sh

- **ID**: ticket-565
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Utworzono**: 2026-12-22

## Cel i Zakres

Issue: `wellmanifest/new-project#809` / Planfile `NP-094` (`SESSION_EXECUTION_AUTHORIZATION`
z autonomicznej kontynuacji użytkownika).

Dodać do `project/new-ticket.sh` obsługę opcji `--from-planfile <TICKET_ID_OR_FILE>`,
która w trybie wyłącznie do odczytu wczytuje rekord `planfile.ticket/v1` (z lokalnego
`.planfile/` albo jawnego pliku JSON/YAML), automatycznie włącza `--refresh-remote`,
uzupełnia domyślne wartości tytułu, klasyfikacji (`kind`/`priority`/`origin`),
zakresu `--path`, kryteriów akceptacji w `README.md` oraz `delivery.validation` w
`intent.json` (z zachowaniem nadpisania przez jawne flagi CLI), i weryfikuje przed
rezerwacją przynależność ścieżek do wybranego workstreamu (`GOV-TICKET-ALLOCATION-003`).

Zakres:
- `project/new-ticket.sh`
- `tests/ticket-allocation-worktree.test.py`

## Kryteria Odbioru (Acceptance Criteria)

- [x] AC-01: `--from-planfile <ID|FILE>` wczytuje ticket `planfile.ticket/v1` read-only
  z `.planfile/` lub jawnego pliku i automatycznie włącza `--refresh-remote`.
- [x] AC-02: Zasianie tytułu, klasyfikacji, `allowedPaths` oraz kryteriów akceptacji
  w `README.md` i `delivery.validation` respektuje jawne flagi CLI (`--title`, `-k`,
  `-p`, `-o`, `--path`).
- [x] AC-03: Błędny/brakujący/zakończony rekord, niebezpieczna ścieżka lub ścieżka
  spoza workstreamu kończy się fail-closed (`GOV-TICKET-ALLOCATION-003`, exit 5) przed
  rezerwacją numeru ticketu, gałęzi, worktree i dzierżawy.
- [x] AC-04: Testy real-Git i brama `./project/governance-check.sh` przechodzą.

## Ryzyka i Uwagi

- Risk 1: Utrzymać dokładną kompatybilność z istniejącym komunikatem `refreshed target` w
  sprawdzeniu zakresu po `--refresh-remote`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-565/`.
