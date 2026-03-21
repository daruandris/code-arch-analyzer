[![CI/CD pipeline](https://github.com/daruandris/code-arch-analyzer/actions/workflows/main.yml/badge.svg)](https://github.com/daruandris/code-arch-analyzer/actions/workflows/main.yml)
![Coverage](https://raw.githubusercontent.com/daruandris/code-arch-analyzer/badges/coverage.svg)

# Code Architecture Analyzer

Ez a projekt a Bsc szakdolgozatom keretében készült. Az alkalmazás célja szoftverprojektek forráskódjának statikus elemzése, komponens-gráfok generálása és architekturális metrikák vizualizációja.

## Telepítés és Beállítás

A projekt futtatásához Python 3.10 vagy újabb verzió szükséges.

1. Töltsd le a legfrissebb telepítőfájlt (.whl) a Releases menüpontból.

2. Nyisd meg a parancssort a letöltés helyén.

3. Telepítsd a csomagot:

```bash
# Cseréld ki a fájl nevét az aktuális verzióra!
pip install szakdoga_analyzer-1.0.0-py3-none-any.whl
```
4. Indítsd el az alkalmazást
```bash
analyzer-start
```
A parancs kiadása után a böngésző automatikusan megnyílik a http://127.0.0.1:5000 címen.
