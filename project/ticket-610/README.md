# Ticket 610: Resolve static GitHub Actions matrix checks and push-only jobs during adoption (PLF-44555)

- **ID**: ticket-610
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-01

## Cel i zakres

Uzgodnić nazwy wymaganych kontroli PR z nazwami publikowanymi dla stałej macierzy zadań GitHub Actions. Zachować osobne kontrole poszczególnych wersji i pominąć zadanie ograniczone do zdarzenia push.

Generator i weryfikator korzystają ze wspólnej interpretacji bez wykonywania kodu workflow. Wspieramy jawne, ograniczone listy stałych wartości. W razie niejednoznaczności macierzy przerywamy zapis. Obie kopie w pakiecie oraz wersja standardu muszą być zgodne ze źródłem.

## Kryteria odbioru

- [x] AC-01 — Odtworzyć cztery nazwy testów i obie kontrole zarządzania. Wykluczyć wyłącznie dowiedziony przypadek ograniczenia do push.
- [x] AC-02 — Wykryć brak pojedynczego testu i zachować deklarację po odmowie. Zachować działanie zadań zwykłych i wielokrotnego użytku.
- [x] AC-03 — Zweryfikować spójność wersji, projekcji, plików instalatora i zakresu przed niezależnym przeglądem.

## Ryzyka i ograniczenia

Pominięcie kontroli PR mogłoby osłabić walidację. Testy obejmują warunki alternatywne, niejednoznaczne wartości i bezpieczną odmowę. Samo przygotowanie poprawki nie publikuje wydania.

## Upoważnienie

Zlecenie właściciela z 31 grudnia 2026 r. obejmuje realizację PLF-44555. Zakres zapisano w pliku intent.json. Publikacja wymaga niezależnej kontroli.

## Weryfikacja

Przeszły 72 testy i 214 podtestów. Dla niezmienionego workflow obie kopie weryfikatora potwierdziły wszystkie sześć nazw z aktywnego profilu, w tym cztery wersje języka. Odrzucone macierze nie zmieniają deklaracji. Testy obejmują warunki dopuszczające PR, zdarzenie push oraz spójność pakietu i wersji. Publiczny tag wymaga osobnej decyzji po przeglądzie i testach na scalonym commicie.
