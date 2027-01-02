# Ticket 626: Diagnose a late detached pull request head after the exact squash (PLF-44745)

- **ID**: ticket-626
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-02

## Cel i zakres

[PLF-44745, zgłoszenie #921](https://github.com/wellmanifest/new-project/issues/921)
dotyczy kontroli CI uruchomionej dla dokładnej rewizji PR po scaleniu przez squash.
Przy jednoznacznych dowodach wyjaśnij, dlaczego bieżąca gałąź docelowa nie ma
już aktywnej rezerwacji. Zachowaj wszystkie decyzje bramki i ocenę historii.

## Kryteria odbioru

- [x] AC-01: Odtworzyć bezpośredni zakres PR, zmianę na niezależnej ścieżce i późne scalenie w rzeczywistym repozytorium testowym. Wykazać różnicę między takim odczytem a brakiem zadania. Zachować kod, poziom i wynik błędu oraz brak uprawnień. Zweryfikować kontrolne przypadki odmowy i zgodność obu kopii skryptu.

## Ryzyka i uwagi

Sprzeczne lub niepełne dowody pozostawiają dotychczasową diagnozę.
Recenzja dotyczy tylko rozpoznania przyczyny. Bez zmiany polityk, przejęcia
dzierżawy, publikowania wydania ani wdrażania w repozytoriach odbiorców.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-626/`.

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
