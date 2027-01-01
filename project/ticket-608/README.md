# Ticket 608: Keep the standard publication guide and regression checks consistent with the material delivery policy (PLF-44536)

- **ID**: ticket-608
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-01

## Cel i zakres

Ujednolicić instrukcję wydawania standardu z wymaganiami dotyczącymi wspólnego przeglądu zmiany i numeru wersji. Przygotować poprawkę 0.20.191 zawierającą sprawdzony mechanizm zachowania historycznych gałęzi.

Test zasad porówna instrukcję z obowiązkiem wspólnego zadania, commitu i PR. Publikacja nastąpi po niezależnej akceptacji i ponownym teście scalonej wersji.

## Kryteria odbioru

- [x] AC-01 — Instrukcja wymaga wspólnego zadania, commitu i przeglądu zmiany wraz z wersją. Test wykrywa dawną instrukcję osobnego zadania.
- [x] AC-02 — Wersja, oba manifesty, pakiet oraz historia zmian są zgodne.
- [x] AC-03 — Kontrola wydania i weryfikacja źródła wymagają właściwego taga i opublikowanego wydania.

## Ryzyka i ograniczenia

Wydanie może wskazać inny kod niż sprawdzony PR. Przed utworzeniem taga należy potwierdzić dokładny commit po scaleniu i ponowić testy. Istniejący tag pozostaje nienaruszony.

## Upoważnienie

Zlecenie właściciela z 31 grudnia 2026 r. obejmuje realizację PLF-44536. Zakres zapisano w pliku intent.json. Publikacja wymaga niezależnej kontroli.

## Weryfikacja

Test wykrył błędną instrukcję przed zmianą. Po poprawce przeszły kontrole zasad i wersji oraz 11 testów procesu wydania i weryfikacji źródła. Publikacja wymaga jeszcze niezależnej akceptacji PR i testów po scaleniu.
