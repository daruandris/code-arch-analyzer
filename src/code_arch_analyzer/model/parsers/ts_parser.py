import os
from code_arch_analyzer.model.parsers.js_parser import JSParser
import tree_sitter_typescript as tstypescript
from tree_sitter import Language, Parser, Query


class TSParser(JSParser):
    def __init__(self, file_system):
        super().__init__(file_system)
        self._language = Language(tstypescript.language_typescript())
        self._parser = Parser(self._language)

        query_str = self._load_query("typescript.scm")
        if query_str:
            self._query = Query(self._language, query_str)