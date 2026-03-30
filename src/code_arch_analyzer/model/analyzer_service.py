from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.model.graph_builder import GraphBuilder
from code_arch_analyzer.model.resolvers.edge_resolver import EdgeResolver
from code_arch_analyzer.model.parser_factory import ParserFactory
from code_arch_analyzer.persistence.ai_client import GeminiClient
from code_arch_analyzer.model.ai_manager import AIManager
from code_arch_analyzer.model.constants import DEFAULT_EXCLUDES
from code_arch_analyzer.persistence.github_downloader import GithubDownloader


class AnalyzerService:
    def __init__(self):
        self._file_system = FileSystem()
        self._graph_builder = GraphBuilder()
        self._edge_resolver = EdgeResolver(self._file_system)
        self._parser_factory = ParserFactory(self._file_system)

        self._ai_client = None
        self._ai_manager = None

        self.export_registry = {}
        self.pending_imports = []

    @staticmethod
    def get_default_excludes() -> list:
        return DEFAULT_EXCLUDES

    def analyze_project(
        self,
        path: str,
        include: list = None,
        exclude: list = None,
        use_ai: bool = False,
        source_type: str = "local",
    ) -> dict:
        if source_type == "github":
            print(f"[AnalyzerService] GitHub repó letöltése: {path}")
            downloader = GithubDownloader()
            try:
                with downloader.download_repo(path) as repo_path:
                    return self._run_analysis(repo_path, include, exclude, use_ai)
            except (RuntimeError, ValueError):
                raise
            except Exception as e:
                raise RuntimeError(
                    f"GitHub repó letöltése vagy kicsomagolása nem sikerült: {str(e)}"
                )
        else:
            if not self._file_system.is_dir(path):
                raise ValueError(
                    f"A megadott helyi mappa nem létezik vagy nem elérhető: {path}"
                )
            return self._run_analysis(path, include, exclude, use_ai)

    def _run_analysis(
        self, path: str, include: list, exclude: list, use_ai: bool
    ) -> dict:
        print("[AnalyzerService] 1. Fázis: Statikus kódelemzés indítása (Parserek)...")
        self._scan_and_parse(path, include, exclude)

        print("[AnalyzerService] Referenciák (importok/hívások) feloldása...")
        try:
            self._edge_resolver.resolve(
                self.pending_imports, self.export_registry, self._graph_builder, path
            )
        except Exception as e:
            raise RuntimeError(f"Az élek feldolása nem sikerült: {str(e)}")

        print("[AnalyzerService] Utófeldolgozás futtatása...")
        try:
            for parser in self._parser_factory.get_unique_parsers():
                parser.post_process(self._graph_builder)
        except Exception as e:
            raise RuntimeError(f"A parserek útofeldolgozása nem sikerült: {str(e)}")

        if use_ai:
            print("[AnalyzerService] 2. Fázis: AI szemantikai elemzés indítása...")
            try:
                self._ai_client = GeminiClient(self._file_system)
                self._ai_manager = AIManager(self._ai_client, self._file_system)
                self._ai_manager.enhance_graph_with_semantic_edges(
                    self._graph_builder, path, include, exclude
                )
            except Exception as e:
                raise RuntimeError(f"AI alapú élkeresés nem sikerült: {str(e)}")
        else:
            print(
                "[AnalyzerService] AI elemzés kikapcsolva. Csak statikus gráf készül."
            )

        print("[AnalyzerService] 3. Fázis: Gráf JSON előállítása...")
        try:
            return self._graph_builder.build_graph()
        except Exception as e:
            raise RuntimeError(
                f"Nem sikerült a gráf cytoscape formátumba való konvertálása : {str(e)}"
            )

    def _scan_and_parse(self, path: str, include: list, exclude: list):
        try:
            files_to_scan = list(
                self._file_system.scan_directory(path, include, exclude)
            )
        except Exception as e:
            raise RuntimeError(f"Nem sikerült beolvasni a könyvtárat: {str(e)}")

        for full_path in files_to_scan:
            ext = self._file_system.get_extension(full_path)
            parser = self._parser_factory.get_parser(ext)

            if parser:
                rel_path = self._file_system.relpath(full_path, path).replace("\\", "/")
                try:
                    code = self._file_system.read_file(full_path)
                    result = parser.analyze_file(rel_path, code)
                except Exception as e:
                    raise RuntimeError(
                        f"Nem sikerült a '{rel_path}' fájl beolvasása vagy elemzése: {str(e)}"
                    )

                if not result:
                    continue

                try:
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

                except Exception as e:
                    raise RuntimeError(
                        f"Nem sikerült a '{rel_path}' fájl gráf elemeinek regisztrálása: {str(e)}"
                    )
