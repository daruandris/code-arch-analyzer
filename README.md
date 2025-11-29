# Forráskód Architekturális Elemző (Code Architecture Analyzer)

![CI Status](https://img.shields.io/github/actions/workflow/status/FELHASZNALONEV/REPONEV/main.yml?label=tests)
![Coverage](https://img.shields.io/badge/coverage-auto-green)
![Python Version](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

Ez a projekt a Bsc szakdolgozatom keretében készült. Az alkalmazás célja szoftverprojektek forráskódjának statikus elemzése, komponens-gráfok generálása és architekturális metrikák vizualizációja.

A rendszer képes feltérképezni a függvények, osztályok és modulok közötti függőségeket, segítve ezzel a kódminőség javítását és a refaktorálási pontok azonosítását.

## Telepítés és Beállítás

A projekt futtatásához Python 3.10 vagy újabb verzió szükséges.

### 1. A repository klónozása

```bash
# Cseréld ki a fájl nevét az aktuális verzióra!
pip install szakdoga_analyzer-1.0.0-py3-none-any.whl

analyzer-start
```