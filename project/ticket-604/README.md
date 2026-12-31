# Ticket 604: Document docs/README.md scope reconciliation and missing amend-scope capability (PLF-44487)

- **ID**: ticket-604
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Utworzono**: 2026-12-31

## Cel i Zakres
Udokumentowanie procedury uzgodnienia wymaganego linku `docs/README.md` z istniejącym
zakresem (`allowedPaths` / `scopeHash`) i dzierżawą biletu `integration`, jawne wskazanie
braku operacji `amend-scope` oraz jej właścicieli (`wellmanifest/new-project` i kontroler
`subactor/validator-agent`), wraz z syntetycznymi testami w `tests/work_start_controller_test.py`
(`PLF-44487`). Brak zmian w żywych dzierżawach, politykach, repozytoriach docelowych ani uprawnieniach.

Authority: `SESSION_EXECUTION_AUTHORIZATION` (`PLF-44487`, `grantId: owner-chat-20261231-technical-continuation`).

## Kryteria Odbioru (Acceptance Criteria)
- [x] AC-01: W `docs/information/work-registration.md` (`version: 3`) i `docs/README.md` opisano zweryfikowany stan alokatora, `work_start_check.py`, `change_lease_check.py` oraz dokładną brakującą zdolność `amend-scope` i jej właścicieli.
- [x] AC-02: `tests/work_start_controller_test.py` potwierdza na danych syntetycznych brak `amend-scope`, read-only sprawdzanie kolizji `docs/README.md`, odrzucenie przeterminowanego CAS (`GOV-CHANGE-LEASE-002`) i brakującego/niezgodnego receiptu (`GOV-CHANGE-LEASE-004`) oraz akceptację `supersede` bez zmiany `scopeHash`.

## Ryzyka i Uwagi
- Risk 1: Brak bezpośredniego `amend-scope` wymaga `supersede` + nowej dzierżawy z przeliczonym `scopeHash`; ryzyko rozjazdu zredukowano przez jawne udokumentowanie sekwencji CAS i test syntetyczny.

## Granica katalogu

Ten katalog przechowuje minimalny kontrakt i opcjonalne decyzje. Surowe logi
pozostają poza śledzonym repozytorium; Git zapisuje tylko skrót wyniku i
referencję do receiptu. Kod wykonywalny, skrypty badawcze i testy należą do
zwykłych katalogów źródłowych, nie do `project/ticket-604/`.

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
