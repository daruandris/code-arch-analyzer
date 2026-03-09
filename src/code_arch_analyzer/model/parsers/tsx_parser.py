from code_arch_analyzer.model.parsers.ts_parser import TSParser
import tree_sitter_typescript as tstypescript
from tree_sitter import Language, Parser, Node


class TSXParser(TSParser):
    def __init__(self):
        super().__init__()
        self._language = Language(tstypescript.language_tsx())
        self._parser = Parser(self._language)
