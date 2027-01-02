# Skąd pytest importuje pomocniczy moduł testów

Gdy test korzysta z funkcji w sąsiednim pliku, umieść oba pliki w pakiecie
o nazwie charakterystycznej dla projektu. Dodaj pusty `__init__.py`
i użyj importu względnego. Nazwa katalogu może być inna niż `tests`.
Wskaż ją w poleceniu albo w ustawieniu `testpaths` projektu.

## Minimalny przykład

Utwórz pusty plik `project_specific_checks/__init__.py`.
W `project_specific_checks/helper.py` zapisz

```python
origin = "local"
```

W `project_specific_checks/test_consumer.py` sprawdź pochodzenie pomocnika.

```python
from .helper import origin


def test_source():
    assert origin == "local"
```

Z katalogu nadrzędnego uruchom w osobnych procesach

```sh
python -m pytest -q --import-mode=prepend project_specific_checks
python -m pytest -q --import-mode=importlib project_specific_checks
```

Obie próby powinny zaliczyć jeden test. Przy sprawdzaniu własnego projektu
użyj jego środowiska testowego i zwykłych wtyczek. Jeśli projekt używa tylko
jednego trybu importu, drugi przebieg służy do diagnozy.

## Gdy projekt ma już katalog tests

- Jeśli testy importują się nawzajem, dodaj `tests/__init__.py` i zmień
  `from tests.helper import origin` na `from .helper import origin`.
  Sprawdź również sposób uruchamiania w CI. Import względny wymaga kontekstu
  pakietu, więc bezpośrednie uruchomienie pliku testu może przestać działać.
- Sprawdź ścieżkę załadowanego pomocnika przez `helper.__file__` w procesie
  testowym. Wtyczka lub wcześniejszy import mogły już zająć nazwę `tests`
  w `sys.modules`. Import względny korzysta z bieżącego pakietu.
  W takiej sytuacji nawet z `__init__.py` może wskazać obcy moduł.
  Powtórz próbę w czystym procesie i rozważ unikalną nazwę pakietu.
- Sprawdź, czy pakowanie dystrybucji nie dołącza prywatnego katalogu
  `tests` na najwyższym poziomie. Osobno sprawdź instalację edytowalną
  i wheel zainstalowany w czystym środowisku, uruchamiając konsumenta
  spoza katalogu źródeł. Zawartość wheela i ścieżki dodawane przez
  instalację edytowalną mogą się różnić.

To wskazówka dla autorów testów, które współdzielą pomocniki.
Samodzielny test bez takich importów nie wymaga zmiany układu katalogów.
