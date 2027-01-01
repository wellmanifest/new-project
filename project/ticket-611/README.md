# Ticket 611 — Opóźniona kontrola PR po scaleniu

- **ID**: ticket-611
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-01

## Cel i zakres

Sprawdzić pierwotną bazę zdarzenia PR także po integracji. Wykluczyć własne zmiany z porównania tylko po rozpoznaniu dokładnego scalenia na gałęzi zdalnej. Zakres PLF-44562 obejmuje weryfikator, jego kopię w pakiecie, testy i deklaracje wersji.

## Kryteria odbioru

- [x] AC-01 — Odtworzyć opóźnioną kontrolę i przypadek wykonany przed scaleniem, używając rzeczywistej historii Git. Sprawdzić oba stany po scaleniu.
- [x] AC-02 — Odrzucić niepełne dowody i zachować wykrywanie rzeczywistego konfliktu oraz błędnej bazy.
- [x] AC-03 — Sprawdzić zgodność obu kopii weryfikatora, wersji i pakietu oraz uruchomić bramkę projektu.

## Ryzyko

Zbyt szeroki wyjątek mógłby ukryć obcą zmianę na gałęzi docelowej. Kontrola uwzględnia zmiany między zaakceptowaną bazą a bazą zdarzenia, nawet jeśli rozpoznała już scalenie.

## Upoważnienie

Właściciel zlecił usuwanie powtarzających się zatorów w dostarczaniu zmian. Zgłoszenie [PLF-44562](https://github.com/wellmanifest/new-project/issues/896) określa zakres zapisany w intent.json. Niezależny Validator rozstrzyga o scaleniu. Wdrożenie produkcyjne pozostaje w stanie HOLD.

## Weryfikacja

Dwa przypadki odtworzyły błąd przed poprawką. Po zmianie przeszło 46 testów z rzeczywistą historią Git, w tym ponowny odczyt gałęzi przesuniętej w trakcie kontroli. Testy obejmują też odmowę przy braku danych, zmianach lokalnych i niewłaściwej kolejności rodziców.

Sprawdzono zgodność obu kopii kodu, wersji i pakietu po instalacji z pliku wheel. Przeszły test cyklu dostarczania i kontrola projektu. Publikacja wydania i aktualizacje w innych repozytoriach pozostają poza zakresem.
