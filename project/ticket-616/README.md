# Ticket 616: Read the takeover policy from the hub manifest

- **ID**: ticket-616
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2027-01-01

## Cel i zakres

Automatyczna naprawa PR #903 nie mogła przejąć bezczynnego ticketu, bo skrypt
zgłaszał `POLICY_DISABLED`. Ustawienie jest włączone w `governance/manifest.hub.json`,
ale od ticketu 517 wcześniej czytany jest `.governance/manifest.json`, który nie ma
sekcji `coordination`. Taki plik nie rozstrzyga już o zasadach przejęcia.

## Upoważnienie

SESSION_EXECUTION_AUTHORIZATION: 2027-01-01 właściciel zatwierdził tę poprawkę oraz
zmianę w subactor/coding-agent (PR 640).

## Kryteria odbioru

- [x] AC-01: Repozytorium standardu stosuje ustawienie ze swojego manifestu.
- [x] AC-02: Zadeklarowana sekcja `coordination`, także pusta lub wyłączona, nadal rozstrzyga.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-616/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
