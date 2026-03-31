import time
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

        self._progress_callback = None

    @staticmethod
    def get_default_excludes() -> list:
        return DEFAULT_EXCLUDES

    def _report(self, pct: int, msg: str):
        if self._progress_callback:
            self._progress_callback(pct, msg)
        print(f"[Progress {pct}%] {msg}")

    def analyze_project(
        self,
        path: str,
        include: list = None,
        exclude: list = None,
        use_ai: bool = False,
        source_type: str = "local",
        progress_callback=None,
    ) -> dict:
        self._progress_callback = progress_callback

        if source_type == "github":
            self._report(0, f"GitHub repó letöltése: {path}")
            downloader = GithubDownloader()
            try:
                with downloader.download_repo(path) as repo_path:
                    self._report(5, "GitHub repó letöltve. Elemzés előkészítése...")
                    return self._run_analysis(repo_path, include, exclude, use_ai)
            except Exception as e:
                raise RuntimeError(
                    f"GitHub repó letöltése vagy kicsomagolása nem sikerült: {str(e)}"
                )
        else:
            if not self._file_system.is_dir(path):
                raise ValueError(
                    f"A megadott helyi mappa nem létezik vagy nem elérhető: {path}"
                )
            self._report(5, "Helyi fájlok felmérése...")
            return self._run_analysis(path, include, exclude, use_ai)

    def _run_analysis(
        self, path: str, include: list, exclude: list, use_ai: bool
    ) -> dict:
        # 5-50%: Fájlok beolvasása
        self._report(5, "Statikus kódelemzés indítása...")
        self._scan_and_parse(path, include, exclude)

        # 50-55%: Élek és referenciák feloldása (Gráf felépítése)
        self._report(50, "Importok,hívások feloldása feloldása...")
        try:
            self._edge_resolver.resolve(
                self.pending_imports, self.export_registry, self._graph_builder, path
            )
            for parser in self._parser_factory.get_unique_parsers():
                parser.post_process(self._graph_builder)
            self._report(55, "Statikus gráf élei összekötve.")
        except Exception as e:
            raise RuntimeError(
                f"A referenciák vagy parserek utófeldolgozása nem sikerült: {str(e)}"
            )

        # 55-70%: AI elemzés
        if use_ai:
            self._report(55, "AI szemantikai elemzés indítása...")
            try:
                self._ai_client = GeminiClient(self._file_system)
                self._ai_manager = AIManager(self._ai_client, self._file_system)
                self._ai_manager.enhance_graph_with_semantic_edges(
                    self._graph_builder, path, include, exclude
                )
                self._report(70, "AI elemzés sikeresen befejeződött.")
            except Exception as e:
                raise RuntimeError(f"AI alapú élkeresés nem sikerült: {str(e)}")
        else:
            self._report(70, "AI elemzés kikapcsolva. Lépés átugrása.")

        # 70-80%: Gráf elemzése (Helyőrző)
        self._analyze_graph_placeholder()

        # 80-85%: Metrikák és szabályok (Helyőrző)
        self._score_metrics_placeholder()

        # 85%: JSON Gráf kigenerálása
        self._report(85, "Gráf JSON előállítása átadáshoz...")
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

        total_files = len(files_to_scan)
        if total_files == 0:
            return

        for i, full_path in enumerate(files_to_scan):
            # Csak X fájlonként küldünk update-et, hogy ne terheljük túl a streamet, de azért folyamatos maradjon
            if i % max(1, total_files // 20) == 0 or i == total_files - 1:
                # Arányosítás 5% és 50% közé
                current_pct = 5 + int((i / total_files) * 45)
                self._report(
                    current_pct,
                    f"Fájl parse-olása ({i+1}/{total_files}): {self._file_system.basename(full_path)}",
                )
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

    def _analyze_graph_placeholder(self):
        self._report(70, "Gráf strukturális elemzése folyamatban (Helyőrző)...")
        time.sleep(0.5)  # TODO: Ezt majd kiveszed, ha meglesz a logika
        self._report(80, "Gráf elemzése befejeződött.")

    def _score_metrics_placeholder(self):
        self._report(80, "Metrikák és szabályok pontozása (Helyőrző)...")
        time.sleep(0.5)  # TODO: Ezt majd kiveszed, ha meglesz a logika
        self._report(85, "Pontozás és validálás kész.")
