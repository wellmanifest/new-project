# Required-checks drift across declaration, workflow, registry, and ruleset

Kody: `required-checks drift` (diagnostyka emitowana przez
`scripts/check_required_checks.py` i jego kopię `.governance/check_required_checks.py`).

## Situation

Rozbieżność (dryf) nazw wymaganych checków między dowolną parą z czterech źródeł:

| Źródło | Lokalizacja / system | Właściciel naprawy |
| --- | --- | --- |
| `declaration` | `governance/required-checks.json` (hub) lub `.governance/required-checks.json` (adopter) | `repository-governance` |
| `workflow` | `.github/workflows/*.yml` (wyświetlane nazwy jobów `name:` lub klucze jobów) | `repository-ci` |
| `validator_registry` | `config/direct-pr-registry.json` w `subactor/validator-agent` (`repositories.<repo>.required_checks`) | `subactor/validator-agent` |
| `github_ruleset` | GitHub ruleset `main-governance-protection` (`required_status_checks[].context`) | `github-repository-admin` |

Zewnętrzne konteksty zadeklarowane w `externalChecks` (np. `onedev/local-verify`)
nie są jobami GitHub Actions i nie są porównywane ze zbiorem `workflow`, ale
nadal muszą się dokładnie zgadzać między `declaration`, `validator_registry`
i `github_ruleset`.

## Meaning

Każdy konsument (GitHub ruleset, `ifuri-validator-agent`, bramka lokalna/CI)
egzekwuje własny widok nazw wymaganych checków. Gdy choć jedna para się różni,
PR zostaje zablokowany (np. na checku, który nigdy nie wystartuje albo nie jest
wymagany), zamiast zgłosić konkretną niezgodność właściciela.

## Safe resolution

Aktualizuj cztery źródła w bezpiecznej kolejności (nigdy nie usuwaj wymaganej
ochrony przed pojawieniem się nowego checku):

1. **Dodawanie nowego checku**:
   - Najpierw opublikuj job w workflow (`.github/workflows/*.yml`) i poczekaj na jego pierwsze zielone uruchomienie.
   - Następnie dopisz nazwę w `governance/required-checks.json` (lub `.governance/required-checks.json`).
   - Zaktualizuj `config/direct-pr-registry.json` w `subactor/validator-agent` przez niezależny PR.
   - Na końcu dodaj kontekst w rulesecie GitHub `main-governance-protection`.
2. **Usuwanie lub zmiana nazwy checku**:
   - Najpierw usuń starą nazwę z rulesetu `main-governance-protection`.
   - Następnie zaktualizuj `config/direct-pr-registry.json` w `subactor/validator-agent`.
   - Zmień `required-checks.json` i dopiero na końcu usuń job z workflow.
3. **Kierowanie naprawy**: użyj pól `repairOwners`, `leftSource` i `rightSource`
   z raportu `--format json` (`new-project.required-checks-drift-report/v1`), aby
   otworzyć zadanie u właściwego właściciela zamiast generycznego blokera review.

## Verification

Uruchom deterministyczne sprawdzenie (lokalnie bez sieci, z opcjonalnymi
migawkami rejestru i rulesetu):

```sh
python3 scripts/check_required_checks.py \
  --root . \
  --registry path/to/direct-pr-registry.json \
  --ruleset path/to/main-governance-protection.json \
  --format json
```

Oczekiwany wynik: kod wyjścia `0`, `"ok": true`, `"drifts": []`.

## Do not

- Nie wyłączaj rulesetu `main-governance-protection`, aby obejść dryf nazw.
- Nie edytuj ręcznie `.governance/manifest.lock.json` ani nie pomijaj niezależnego PR w `subactor/validator-agent`.
- Nie przenoś jobów hostowanych do `externalChecks`, aby ukryć brakujący check w workflow.

## Related rules

- `P-CORE-015`
- `GOV-REQUIRED-CHECKS`
- `C-PUBLISH-003`, `C-PUBLISH-009`
