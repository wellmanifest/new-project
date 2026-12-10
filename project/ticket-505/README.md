# Ticket 505: Standard Release workflow refetches the annotated tag on tag-push events

- **ID**: ticket-505
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-10

## Cel i Zakres
Przebieg `standard-release.yml` dla taga `v0.20.172` (zdarzenie push taga) odrzucił poprawny tag adnotowany: `actions/checkout` zapisuje tag z wypchnięcia jako referencję lekką (actions/checkout#290), więc `git cat-file -t` zwracał `commit`. Ręczne backfille przeszły, bo tam tag pobierał sam skrypt. Zakres: krok weryfikacji pobiera `refs/tags/$TAG` z `origin` przed sprawdzeniem. Release v0.20.172 utworzył `goal`, więc niczego nie trzeba ponawiać.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Tag adnotowany na `origin`, spłaszczony lokalnie do lekkiego, przechodzi weryfikację.
- [x] AC-02: Tag lekki na `origin` nadal jest odrzucany; workflow dalej nie tworzy, nie przesuwa ani nie wypycha tagów.
- [x] AC-03: `./project/governance-check.sh` przechodzi.

## Ryzyka i Uwagi
- Pobranie dotyczy tylko lokalnej referencji w runnerze; źródłem prawdy pozostaje `origin`.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-505/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | M |
| Estimated effort | 59 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
