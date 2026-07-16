[![CI/CD pipeline](https://github.com/daruandris/code-arch-analyzer/actions/workflows/main.yml/badge.svg)](https://github.com/daruandris/code-arch-analyzer/actions/workflows/main.yml)

# Code Architecture Analyzer

Ez a projekt a Bsc szakdolgozatom keretében készült. Az alkalmazás célja szoftverprojektek forráskódjának leképezése gráffá, ennek a gráfnak az elemzése, architekturális metrikák számítása, és antipattern-ek detektálása. A program képes elemezni C, C++, C#, Java, Javascript, Python, Typescript nyelveket.

## Telepítés

A projekt futtatásához Python 3.10 vagy újabb verzió szükséges.

1. Töltsd le a legfrissebb .whl telepítőfájlt a Releases menüpontból.

2. Nyisd meg a parancssort a letöltés helyén.

3. Telepitsd a csomagot:

```bash
# Cseréld ki a fájl nevét az aktuális verzióra!
pip install current_version.whl
```
4. Indítsd el az alkalmazást
```bash
analyzer-start
```
A parancs kiadása után a felhasználói felület automatikusan megnyílik.
