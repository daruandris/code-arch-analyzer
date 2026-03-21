import os
from code_arch_analyzer.model.parsers.js_parser import JSParser
import tree_sitter_typescript as tstypescript
from tree_sitter import Language, Parser


class TSParser(JSParser):
    def __init__(self):
        super().__init__()
        self._language = Language(tstypescript.language_typescript())
        self._parser = Parser(self._language)
        
        # Betöltjük a TS specifikus lekérdezést
        query_path = os.path.join(
            os.path.dirname(__file__), "..", "queries", "typescript.scm"
        )
        try:
            with open(query_path, "r", encoding="utf-8") as f:
                self._query = self._language.query(f.read())
        except Exception as e:
            print(f"Figyelem: Nem található a typescript.scm lekérdezés: {e}")
            self._query = None