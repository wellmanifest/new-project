# Ticket 612: Preserve the terminal receipt number floor for direct allocation on legacy adopters (PLF-44563)

- **ID**: ticket-612
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-01

## Cel i zakres

Przydzielić wolny numer powyżej ostatniego potwierdzonego zadania, także gdy starszy projekt nie potrafi odczytać rejestru zakończonych prac.

Przy wywołaniu z pakietu użyć jego czytnika i sprawdzić rejestr oraz politykę projektu docelowego przed rezerwacją. Zachować blokadę, starsze numery, bieżące pliki i zasady odmowy dla niepoprawnych danych.

## Kryteria odbioru

- [x] AC-01 — Sprawdzić starszą i aktualną instalację, tryb bezpośredni i aktualizację, powtórzenie przydziału oraz brak kolizji z potwierdzonymi numerami.
- [x] AC-02 — Odrzucić obce i uszkodzone dowody oraz brak wymaganego czytnika przed rezerwacją. Zweryfikować pusty rejestr, brak rejestru oraz zachowanie wcześniejszych plików i gałęzi.
- [x] AC-03 — Potwierdzić zgodność materiału, wersji i przydzielonych ścieżek. Wymagać niezależnego przeglądu.

## Ryzyka i ograniczenia

Powtórne użycie numeru może przypisać nowe zadanie do zakończonej pracy. Próby wykorzystują wyłącznie izolowane repozytoria z kontrolowanym rejestrem.

## Upoważnienie

Zlecenie właściciela z 31 grudnia 2026 r. obejmuje realizację PLF-44563. Zakres zapisano w pliku intent.json. Publikacja wymaga niezależnej kontroli.

## Weryfikacja

Przeszło 10 testów numeracji, 51 testów przydzielania katalogów roboczych oraz 31 testów odczytu stanu z trzema podtestami. Próba w izolowanej kopii starszego projektu z 573 wpisami w rejestrze przydzieliła kolejno numery 716 i 717. Rejestr i lokalne zmiany pozostały bez zmian. Sprawdzono zgodność wersji i zakresu. Publikacja wydania pozostaje poza zakresem.
