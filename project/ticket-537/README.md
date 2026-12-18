# Ticket 537: Skip the pip cache in repositories without Python dependency files

- **ID**: ticket-537
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-18

## Cel i Zakres
Od ticketu 518 (#738) szablon workflow zawsze włącza pamięć podręczną pip.
Akcja `setup-python` kończy się wtedy błędem, gdy repozytorium nie ma
`requirements.txt` ani `pyproject.toml`, i bramka governance w ogóle nie
startuje (#775). Dotyczy to m.in. `anonflow-com/anonflow-handoff`,
`wellmanifest/urlni` i `wellmanifest/blog`.

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: Bez plików zależności pamięć podręczna jest wyłączona.
- [x] AC-02: Z `requirements.txt` lub `pyproject.toml` działa jak dotąd.
- [x] AC-03: Test pilnuje dokładnej postaci warunku w szablonie.

## Ryzyka i Uwagi
- Repozytoria dostaną poprawkę dopiero po przyjęciu nowej rewizji standardu.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-537/`.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 59 min |
| Planning budget | 10 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
