# Ticket 501: Create the canonical vX.Y.Z GitHub Release for every standard tag

- **ID**: ticket-501
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-09

## Cel i Zakres
Wydania 0.20.169–0.20.171 nie mają GitHub Release na kanonicznym tagu `vX.Y.Z` (tagi wypchnięto ręcznie; `wellman-publish.yml` tworzy tylko release pakietu `wellmanifest-governance-v*`). `goal governance adopt` i `create_adoption_lock.py` odmawiają wtedy adopcji, więc najnowsza adoptowalna wersja to 0.20.168. Dodać workflow `standard-release.yml`, który dla każdego zweryfikowanego annotowanego taga `vX.Y.Z` zintegrowanego z `main` tworzy idempotentnie finalny Release (bez mutacji tagów) i pozwala uzupełnić brakujące wydania przez `workflow_dispatch`. Źródło: planfile `uripot-refactor-20261209:np-release-tag`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Push taga `vX.Y.Z` i `workflow_dispatch(tag)` publikują finalny Release na tym tagu z pełnym SHA w notes; istniejący finalny Release jest akceptowany bez zmian, draft/prerelease/obcy tag kończy job błędem.
- [x] AC-02: Krok weryfikacji (wykonywany w testach na prawdziwym repo Git) odmawia tagu lekkiego, niezgodnego `VERSION`, niekanonicznej nazwy i commita spoza `main`; workflow nie zawiera `git tag`/`git push`/`--force`.
- [x] AC-03: `docs/RELEASES.md` opisuje lukę, workflow i jedyną dozwoloną ścieżkę uzupełnienia; `./project/governance-check.sh` przechodzi.

## Ryzyka i Uwagi
- Wyścig z `goal -a direct-main`: goal przy istniejącym Release robi `gh release edit`, workflow akceptuje istniejący finalny Release — oba kończą się jednym Release.
- Błędne `latest`: obliczane tylko z finalnych Release `vX.Y.Z`; release pakietu pozostaje `make_latest: false`.
- Po merge uzupełnienie 0.20.170 i 0.20.171 przez `workflow_dispatch` (0.20.169 nie ma taga — poza zakresem).

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-501/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 66 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
