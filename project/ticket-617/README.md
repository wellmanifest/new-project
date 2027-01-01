# Ticket 617: Avoid claiming Python packaging ignore rules for Node-only package directories during adoption

- **ID**: ticket-617
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Utworzono**: 2027-01-01

## Cel i Zakres
Seeded read-only from Planfile ticket `PLF-44564` (https://github.com/wellmanifest/new-project/issues/898).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Demonstrate the blocked plan on a Node workspace with preexisting operational and Node ignore rules. After the change its target-owned ignore file must remain byte-identical when no relevant rule is missing.
- [x] AC-02: Preserve required ignores for root Python, nested Python package metadata, mixed Node and Python, and incomplete operational ignores. Exercise empty, metadata-free and symlink cases without following foreign package trees or replacing existing content.
- [ ] AC-03: Verify adoption planning and the installed projections on isolated fixtures. Preserve target ownership and symlink guards, obtain independent review and keep release projections consistent. No adoption, tag or fleet change.

## Ryzyka i Uwagi
Projekt z czterema pakietami Node i kompletnymi regułami zgłaszał
UPDATE .gitignore. Reprodukcja wykazała też błędną klasyfikację katalogu bez
metadanych i dowiązania do obcego projektu. Generator rozpoznaje zwykłe pliki
pyproject.toml, setup.cfg lub setup.py w katalogu głównym albo bezpośrednio
w jednym z pakietów. Zachowuje wpisy właściciela, także po usunięciu metadanych.
Na systemach obsługujących deskryptory katalogów kontroluje również zamianę
katalogu na dowiązanie w trakcie odczytu.

## Wyniki lokalne

Przeszło 19 testów worktrees-adoption, 29 testów bootstrap_ignore_plan,
10 testów adoption_packaging_plan i 47 testów adoption_legacy_scaffold.
Próbna instalacja i ponowna kontrola zachowały bajty .gitignore i package.json.
Testy zgodności wersji przeszły w odizolowanym katalogu tymczasowym.
Projekcje wersji 0.20.196 stanowią część kandydata. Publikacja wymaga
niezależnej walidacji. Zakres nie obejmuje tagu ani aktualizacji odbiorców.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-617/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 72/100 |
| Complexity | L |
| Estimated effort | 82 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
