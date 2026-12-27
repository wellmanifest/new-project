# Ticket 590: Do not report JavaScript names as secrets

- **ID**: ticket-590
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-27

## Cel i Zakres
GOV-SECRET-001 refused files because of names of variables and functions assigned to password fields, so subactor/connectors#57 could not pass (issue #856). In JavaScript and TypeScript an unquoted reference to a name declared in the same file is no longer reported. Other files are checked as before.

## Kryteria Odbioru (Acceptance Criteria)
- [ ] AC-01: References to declared names, properties and calls are accepted in both copies of the checker.
- [ ] AC-02: Quoted values, text in strings, templates and comments, undeclared names, and values in YAML, `.env` and shell files are still refused.

## Ryzyka i Uwagi
- A real value could be accepted only if it is unquoted code and equals a name declared in that file.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-590/`.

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
