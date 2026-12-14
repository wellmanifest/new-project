# Ticket 521: Let the commit-msg hook recognise a merge commit so a merge needs no invented ticket

- **ID**: ticket-521
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-12

## Cel i Zakres

`git merge origin/main` w worktree ticketu kończył się odmową hooka:

```
GOV-AGENT-HOST-001: commit subject must include the branch ticket 'ticket-365'.
Not committing merge; use 'git commit' to complete the merge.
```

Hook `commit-msg` wymagał identyfikatora ticketu w **subject**, także wtedy gdy Git
sam komponuje `Merge branch ...`. Efekt: każde odświeżenie bazy wymagało ręcznego
wymyślania subjectu, a komunikat sugerował błąd autora, nie ograniczenie hooka.
Trafiło mnie to dwa razy dzisiaj (planfile ticket-365, hub ticket-369), za każdym
razem opóźniając merge o jedną iterację.

## Zmiana

1. `template/files/commit-msg.template.sh` — gdy w repozytorium trwa merge
   (`MERGE_HEAD` istnieje), hook przepuszcza wygenerowany subject. Wykrywanie po
   stanie repozytorium, nie po argumencie `$2`, bo starsze wersje Gita go nie
   przekazują.
2. `tests/commit_message_hook_test.py` — dwa testy: prawdziwy `git merge --no-ff`
   z wygenerowanym `Merge ...` przechodzi (i faktycznie tworzy commit z dwoma
   rodzicami), a zwykły commit bez ticketu nadal jest odrzucany.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: `git merge` z domyślnym subjectem tworzy commit na branchu ticketowym.
- [x] AC-02: Zwykły commit bez identyfikatora ticketu nadal kończy się `GOV-AGENT-HOST-001`.
- [x] AC-03: Wyjątek opiera się na stanie repozytorium, nie na argumencie wersji Gita.
- [x] AC-04: `tests/commit_message_hook_test.py` — 9 testów, wszystkie zielone.

## Ryzyka i Uwagi
- Risk 1: wyjątek mógłby osłabić wymóg ticketu. Mitygacja: dotyczy wyłącznie
  aktywnego merge (`MERGE_HEAD`), a zakres zmian i tak sprawdza gate CI
  (`GOV-SCOPE-001`, `GOV-MATERIAL-001`).
- Risk 2: hook działający na starym Gicie. Mitygacja: brak zależności od `$2`.

## Dowody

- Reprodukcja: `git merge origin/main -m "Merge main into ..."` → `GOV-AGENT-HOST-001`
  (planfile ticket-365), ręczna poprawka subjectu → sukces.
- `python tests/commit_message_hook_test.py` → `Ran 9 tests ... OK`.


## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-521/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 54 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
