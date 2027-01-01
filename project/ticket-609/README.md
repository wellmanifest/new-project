# Ticket 609: Resolve static GitHub Actions matrix checks and push-only jobs during adoption (PLF-44555)

- **ID**: ticket-609
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-01

## Cel i zakres

Zweryfikować zgodność nazw każdej kontroli PR z profilem Validatora podczas pierwszej instalacji. To pierwsza z dwóch części PLF-44555.

Test wykorzystuje jawne nazwy opublikowanych kontroli jako punkt odniesienia. Obejmuje braki pojedynczych wersji, zbiorczą nazwę test i nadmiarowe zadanie build. Instrukcja opisuje odczyt raportu i bezpieczne przerwanie migracji w razie różnic.

## Kryteria odbioru

- [x] AC-01 — Potwierdzić zgodność czterech wersji i dwóch kontroli zarządzania oraz wykrycie utraty każdego kontekstu.
- [x] AC-02 — Sprawdzić przypadki zbiorczej nazwy i nadmiarowego zadania w obu dostarczanych weryfikatorach. Zachować źródła bez zmian.
- [x] AC-03 — Udokumentować odczyt raportu i zweryfikować zakres oraz zgodność kopii pakietu.

## Ryzyka i ograniczenia

Ten test sprawdza diagnostykę na jawnych nazwach. Obsługa składni macierzy w generatorze i skryptach pakietu wymaga drugiego przeglądu po scaleniu tej części.

## Upoważnienie

Zlecenie właściciela z 31 grudnia 2026 r. obejmuje PLF-44555. Publikacja wymaga niezależnej kontroli.

## Weryfikacja

Oba weryfikatory zaakceptowały poprawny profil. Wykryły brak każdej z sześciu nazw, zastąpienie czterech wersji wspólną nazwą i dodatkowy build. Przeszło 65 testów, w tym 180 podtestów. Kopie pakietu są zgodne. Osobna część PLF-44555 obejmuje generowanie nazw z macierzy.
