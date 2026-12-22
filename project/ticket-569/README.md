# Ticket 569: Add the missing WellManifest error catalog entrypoint

- **ID**: ticket-569
- **Origin**: Planfile `NP-082` (https://github.com/wellmanifest/new-project/issues/781)
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-22

## Cel i Zakres
Dodanie brakującego punktu wejścia katalogu błędów `errors/README.md` wymaganego przez `wellmanifest/logs` (`GOV-LOGS-MISSING`), indeksującego rejestr `governance/diagnostics.json` (110 kodów `GOV-*`) oraz 22 istniejące runbooki w `error/` (w tym `GOV-REQUIRED-CHECKS.md` z PR `#827`), bez duplikowania plików i bez naruszania zakresu `#532`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `errors/README.md` istnieje i linkuje względnie do `governance/diagnostics.json`, `error/README.md` oraz wszystkich 22 runbooków `error/GOV-*.md`.
- [x] AC-02: Wszystkie względne linki w `errors/README.md` wskazują istniejące pliki.
- [x] AC-03: `wellman check` w tym worktree nie zgłasza już `GOV-LOGS-MISSING`, a `./project/governance-check.sh` zwraca `GOV-PASS`.
- [x] AC-04: Nie zmieniono żadnych plików poza `errors/README.md` i `project/ticket-569/` (zakres `#532` pozostaje nienaruszony).

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu.

## Weryfikacja

- 26/26 względnych linków w `errors/README.md` wskazuje istniejące pliki.
- `wellman check` nie zgłasza już `GOV-LOGS-MISSING`.
- Pierwszy bieg CI (`17336863`) zakończył `test` i `windows-governance` jako `SUCCESS`; `onedev/local-verify` trafił na wyścig `couldn't find remote ref refs/pull/828/head` 12 s po utworzeniu PR (ref istnieje już na `origin`).

