# Ticket 536: Restore hub work-start beside the baseline manifest

- **ID**: ticket-536
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-18

## Cel i Zakres
PR #773 dodał do huba `.governance/manifest.json` z rejestracją bazową
(`wellmanifest.manifest/v1`). Kontrola work-start i alokator wybierały ten plik
przed `governance/manifest.hub.json` i odrzucały każdą alokację komunikatem
`Unsupported governance manifest` (#777). Ticket przywraca wybór właściwego
rejestru huba. Nie zmienia żadnej reguły admisji.

Właściciel zgodził się 2026-12-18 na jednorazowe przydzielenie tego ticketu
alokatorem z tą poprawką, bo wersja z `main` nie mogła przydzielić żadnego.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Hub z niezmienionymi, zacommitowanymi plikami i kanonicznym
  `origin` wybiera `governance/manifest.hub.json`.
- [x] AC-02: Inny `origin`, zmieniona treść, dowiązanie, dodatkowy
  `manifest.base.json` i niedokładna rejestracja są nadal odrzucane.
- [x] AC-03: Alokator i work-start korzystają z jednego wyboru, a wybór
  manifestu nie tworzy ticketu.

## Ryzyka i Uwagi
- `scripts/idle_takeover.py` i `scripts/owner_handoff.py` czytają manifest
  własną listą ścieżek i nadal trafiają na rejestrację bazową. Ich zmiana
  wpływa na przejmowanie dzierżaw, więc pozostaje w #777 jako osobny krok.
- Ponowna kontrola zakresu po `--refresh-remote` należy do #778.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-536/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 54 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
