from code_arch_analyzer.model.parsers.js_parser import JSParser
import tree_sitter_typescript as tstypescript
from tree_sitter import Language, Parser, Node


class TSParser(JSParser):
    def __init__(self):
        super().__init__()
        self._language = Language(tstypescript.language_typescript())
        self._parser = Parser(self._language)
        self._handlers.update(
            {
                "interface_declaration": self._declaration_details,
                "type_alias_declaration": self._declaration_details,
                "enum_declaration": self._declaration_details,
                "abstract_class_declaration": self._declaration_details,
                "implements_clause": self._heritage_details,
                "extends_clause": self._heritage_details,
            }
        )
