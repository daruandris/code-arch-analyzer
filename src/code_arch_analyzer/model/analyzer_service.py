from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.model.graph_builder import GraphBuilder
from code_arch_analyzer.model.import_resolver import ImportResolver
from code_arch_analyzer.model.parser_factory import ParserFactory
from code_arch_analyzer.persistence.ai_client import GeminiClient
from code_arch_analyzer.model.ai_manager import AIManager

# from app.models.rules import RuleChecker


class AnalyzerService:
    def __init__(self):
        self._file_system = FileSystem()
        self._graph_builder = GraphBuilder()
        self._import_resolver = ImportResolver(self._file_system)
        # self._rule_checker = RuleChecker()
        self._parser_factory = ParserFactory(self._file_system)

        self._ai_client = None
        self._ai_manager = None

        self.export_registry = {}
        self.pending_imports = []

    def analyze_project(self, path: str, use_ai: bool = False) -> dict:
        print("[AnalyzerService] 1. Fázis: Statikus kódelemzés indítása (Parserek)...")
        self._scan_and_parse(path)

        self._import_resolver.resolve_directory_hierarchy(self._graph_builder)
        self._import_resolver.resolve_imports(
            self.pending_imports, self.export_registry, self._graph_builder, path
        )
        self._import_resolver.rewire_heritage_edges(self._graph_builder)
        self._import_resolver.resolve_global_calls(self._graph_builder)

        for parser in self._parser_factory.get_unique_parsers():
            parser.post_process(self._graph_builder)

        if use_ai:
            print("[AnalyzerService] 2. Fázis: AI szemantikai elemzés indítása...")
            self._ai_client = GeminiClient(self._file_system)
            self._ai_manager = AIManager(self._ai_client, self._file_system)
            self._ai_manager.enhance_graph_with_semantic_edges(
                self._graph_builder, path
            )
        else:
            print(
                "[AnalyzerService] AI elemzés kikapcsolva. Csak statikus gráf készül."
            )

        print("[AnalyzerService] 3. Fázis: Gráf JSON előállítása...")
        return self._graph_builder.build_graph()

    def _scan_and_parse(self, path: str):
        for full_path in self._file_system.scan_directory(path):
            ext = self._file_system.get_extension(full_path)

            parser = self._parser_factory.get_parser(ext)

            if parser:
                rel_path = self._file_system.relpath(full_path, path).replace("\\", "/")
                code = self._file_system.read_file(full_path)

                result = parser.analyze_file(rel_path, code)

                if not result:
                    continue

                for node in result.get("nodes", []):
                    self._graph_builder.add_node(node["id"], node["type"], **node)

                    if node.get("is_exported"):
                        if rel_path not in self.export_registry:
                            self.export_registry[rel_path] = {}
                        self.export_registry[rel_path][node["name"]] = node["id"]

                    if node["type"] == "import":
                        self.pending_imports.append(
                            {
                                "node_id": node["id"],
                                "source_module_id": node.get("module_id", rel_path),
                                "dir_path": self._file_system.dirname(full_path),
                                "source": node.get("import_source"),
                                "names": node.get("imported_names", []),
                            }
                        )

                for source, target, label in result.get("edges", []):
                    self._graph_builder.add_edge(source, target, label)
