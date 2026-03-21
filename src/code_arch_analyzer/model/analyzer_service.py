import os
from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.model.graph_builder import GraphBuilder
from code_arch_analyzer.model.import_resolver import ImportResolver

# from app.models.rules import RuleChecker
from code_arch_analyzer.model.parsers.js_parser import JSParser
from code_arch_analyzer.model.parsers.ts_parser import TSParser

# Importáld a többi parsert is...


class AnalyzerService:
    def __init__(self):
        self._file_system = FileSystem()
        self._graph_builder = GraphBuilder()
        self._import_resolver = ImportResolver()
        # self._rule_checker = RuleChecker()

        # Parserek regisztrálása
        self._parsers = {
            ".js": JSParser(),
            ".ts": TSParser(),
            # '.py': PYParser(),
            # ...
        }

        self.export_registry = {}
        self.pending_imports = []

    def analyze_project(self, path: str) -> dict:
        self._scan_and_parse(path)

        self._import_resolver.resolve_imports(
            self.pending_imports, self.export_registry, self._graph_builder, path
        )
        self._import_resolver.rewire_heritage_edges(self._graph_builder)
        self._import_resolver.resolve_global_calls(self._graph_builder)

        # Szabályellenőrzés
        # if self._rule_checker:
        #    self._rule_checker.check_rules(self._graph_builder)

        return self._graph_builder.build_graph()

    def _scan_and_parse(self, path: str):
        for full_path in self._file_system.scan_directory(path):
            ext = os.path.splitext(full_path)[1].lower()
            parser = self._parsers.get(ext)

            if parser:
                rel_path = os.path.relpath(full_path, path).replace("\\", "/")
                code = self._file_system.read_file(full_path)

                # A parser most már megkapja a kódot stringként az UML alapján
                result = parser.analyze_file(rel_path, code)

                if not result:
                    continue

                # Eredmények áttöltése a GraphBuilder-be
                for node in result.get("nodes", []):
                    self._graph_builder.add_node(node["id"], node["type"], **node)

                    # Exportok regisztrálása (később az ImportResolver használja)
                    if node.get("is_exported"):
                        if rel_path not in self.export_registry:
                            self.export_registry[rel_path] = {}
                        self.export_registry[rel_path][node["name"]] = node["id"]

                    if node["type"] == "import":
                        self.pending_imports.append(
                            {
                                "node_id": node["id"],
                                "source_module_id": rel_path,
                                "dir_path": os.path.dirname(full_path),
                                "source": node.get("import_source"),
                                "names": node.get("imported_names", []),
                            }
                        )

                for source, target, label in result.get("edges", []):
                    self._graph_builder.add_edge(source, target, label)
