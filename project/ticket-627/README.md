# Ticket 627 · Importy modułów pomocniczych w testach Pythona

- **ID**: ticket-627
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-02

## Cel i zakres

PLF-26076, wellmanifest/new-project#869. SESSION_EXECUTION_AUTHORIZATION
wynika z polecenia wykonania zaległych zadań Planfile.
Dodać wskazówkę i przykład diagnostyczny dla autorów testów.
Zachować dotychczasowe zasady CI, szablony i zależności.

## Kryteria odbioru

- [x] AC-01: Z instrukcji walidacji można przejść do przykładu z importem
  względnym, sprawdzić jego wynik w obu trybach pytest i rozpoznać
  przypadek, w którym proces załadował obcy pakiet tests.

## Weryfikacja

W dwóch seriach po 24 przypadki porównano nazwę tests i nazwę
project_specific_checks. Z pustym __init__.py i importem względnym
druga nazwa dała sześć poprawnych odczytów w sześciu próbach.
Dla nazwy tests po wcześniejszym załadowaniu obcego pakietu oba
tryby zawiodły. Nie zmieniano żadnej zależności zewnętrznej.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-627/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 47 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
