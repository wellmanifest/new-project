# Ticket 605: Preserve a verified terminal checkout at the merged tip during first adoption (PLF-44521)

- **ID**: ticket-605
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2026-12-31

## Cel i zakres

Umożliwić pierwszą adopcję z zachowaniem zakończonego zadania, którego gałąź wskazuje commit scalenia na głównej gałęzi.

Wersja v2 zewnętrznego planu zachowania katalogów wiąże jedno takie zadanie z repozytorium, PR-em, oboma rodzicami scalenia, ścieżką, czystym stanem i skrótem zamkniętej dzierżawy. Sprawdzenia są ponawiane przy rezerwacji i odświeżaniu.

## Kryteria odbioru

- [x] AC-01 — Pierwsza rezerwacja przekracza numer historyczny i pozostawia dotychczasowe gałęzie, pliki oraz dzierżawy bez zmian.
- [x] AC-02 — Brak dowodu zamknięcia, sprzeczne dzierżawy, zmiana planu, niezgodne scalenie lub zmieniony katalog powodują odmowę.
- [x] AC-03 — Kontrole zachowują obsługę planu v1 i wymagania dotyczące niezależnego przeglądu.

## Ryzyka i ograniczenia

Równość identyfikatorów commitów może oznaczać nową rezerwację. Niejasne przypadki wymagają uzgodnienia z właścicielem.

## Upoważnienie

Zlecenie właściciela z 31 grudnia 2026 r. obejmuje realizację PLF-44521. Zakres zapisano w pliku intent.json. Publikacja wymaga niezależnej kontroli.

## Weryfikacja

18 testów zachowania katalogów i 127 testów dopuszczenia pracy zakończyło się pomyślnie. Kontrola zasad projektu przeszła bez błędów i ostrzeżeń.
