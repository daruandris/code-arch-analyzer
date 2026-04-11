from code_arch_analyzer.model.parsers.js_parser import JSParser
import tree_sitter_typescript as tstypescript
from tree_sitter import Language, Parser, Query, Node


class TSParser(JSParser):
    """TypeScript parser built on top of the JavaScript implementation."""

    def __init__(self, file_system):
        super().__init__(file_system)
        self._language = Language(tstypescript.language_typescript())
        self._parser = Parser(self._language)

        query_str = self._load_query("typescript.scm")
        if query_str:
            self._query = Query(self._language, query_str)

    def _create_node_details(self, tag: str, node: Node, name: str) -> dict | None:
        """Extend JS classification with TypeScript-specific declarations.

        The important nuance is that variable declarators split into two families:
        function-like assignments become `function` nodes, while ordinary module
        constants must remain `attribute` nodes because they participate in the
        import/export graph as attribute bindings.
        """
        if tag == "decl.global_attr":
            if self._is_function_like_assignment(node):
                return {"name": name, "type": "function"}
            return {"name": name, "type": "attribute"}
        return super()._create_node_details(tag, node, name)
