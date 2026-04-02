import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.model.graph_builder import GraphBuilder
from code_arch_analyzer.model.resolvers.edge_resolver import EdgeResolver
from code_arch_analyzer.model.parser_factory import ParserFactory
from code_arch_analyzer.model.evaluation.evaluator import Evaluator
from code_arch_analyzer.persistence.ai_client import GeminiClient
from code_arch_analyzer.model.ai_manager import AIManager
from code_arch_analyzer.model.constants import DEFAULT_EXCLUDES
from code_arch_analyzer.persistence.github_downloader import GithubDownloader


class AnalyzerService:
    def __init__(self, max_workers: int | None = None):
        self.max_workers = max_workers
        self._file_system = FileSystem()
        self._graph_builder = GraphBuilder()
        self._edge_resolver = EdgeResolver(self._file_system)
        self._parser_factory = ParserFactory(self._file_system)

        self._ai_client = None
        self._ai_manager = None

        self.export_registry = {}
        self.pending_imports = []

        self._event_callback = None

    @staticmethod
    def get_default_excludes() -> list:
        return DEFAULT_EXCLUDES

    def _report(self, pct: int, msg: str):
        if hasattr(self, '_event_callback') and self._event_callback:
            self._event_callback({"type": "progress", "progress": pct, "message": msg})
        print(f"[Progress {pct}%] {msg}")

    def analyze_project(
        self,
        path: str,
        include: list | None = None,
        exclude: list | None = None,
        use_ai: bool = False,
        ai_provider: str = "gemini",
        ai_model: str = "gemini-2.5-flash",
        ai_api_key: str = "",
        source_type: str = "local",
        event_callback=None,
    ) -> dict:
        self._event_callback = event_callback

        if source_type == "github":
            self._report(0, f"GitHub repó letöltése: {path}")
            downloader = GithubDownloader()
            try:
                with downloader.download_repo(path) as repo_path:
                    self._report(5, "GitHub repó letöltve. Elemzés előkészítése...")
                    return self._run_analysis(
                        repo_path,
                        include,
                        exclude,
                        use_ai,
                        ai_provider,
                        ai_model,
                        ai_api_key,
                    )
            except Exception as e:
                raise RuntimeError(
                    f"GitHub repó letöltése vagy kicsomagolása nem sikerült: {e!s}"
                ) from e
        else:
            if not self._file_system.is_dir(path):
                raise ValueError(
                    f"A megadott helyi mappa nem létezik vagy nem elérhető: {path}"
                )
            self._report(5, "Helyi fájlok felmérése...")
            return self._run_analysis(
                path, include, exclude, use_ai, ai_provider, ai_model, ai_api_key
            )

    def _run_analysis(
        self,
        path: str,
        include: list,
        exclude: list,
        use_ai: bool,
        ai_provider: str,
        ai_model: str,
        ai_api_key: str,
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
            self._graph_builder.collapse_passthrough_modules()
            self._report(55, "Statikus gráf élei összekötve.")

        except Exception as e:
            raise RuntimeError(
                f"A referenciák vagy parserek utófeldolgozása nem sikerült: {e!s}"
            ) from e

        # 55-70%: AI elemzés
        if use_ai:
            self._report(55, "AI szemantikai elemzés indítása...")
            try:
                if ai_provider == "gemini":
                    self._ai_client = GeminiClient(
                        file_system=self._file_system,
                        model_name=ai_model,
                        api_key=ai_api_key,
                    )
                else:
                    raise ValueError(f"Nem támogatott AI szolgáltató: {ai_provider}")

                self._ai_manager = AIManager(self._ai_client, self._file_system)
                self._ai_manager.enhance_graph_with_semantic_edges(
                    self._graph_builder, path, include, exclude
                )
                self._report(70, "AI elemzés sikeresen befejeződött.")
            except Exception as e:
                raise RuntimeError(f"AI alapú élkeresés nem sikerült: {e!s}") from e
        else:
            self._report(70, "AI elemzés kikapcsolva. Lépés átugrása.")

        # 70-80%: Gráf elemzése (Helyőrző)
        self._report(70, "Architekturális metrikák és szabályok kiértékelése...")
        # Példányosítjuk és lefuttatjuk az Evaluatort
        evaluator = Evaluator(self._graph_builder.get_igraph())
        evaluator.evaluate()

        if hasattr(self, '_event_callback') and self._event_callback:
            self._event_callback({
                "type": "metrics", 
                "data": evaluator.get_frontend_metrics()
            })

        # 85%: JSON Gráf kigenerálása
        self._report(85, "Gráf JSON előállítása átadáshoz...")
        try:
            return self._graph_builder.build_graph_stream(batch_size=2000)
        except Exception as e:
            raise RuntimeError(
                f"Nem sikerült a gráf cytoscape formátumba való konvertálása : {e!s}"
            ) from e

    def _register_result(self, result: dict):
        rel_path = result["rel_path"]
        dir_path = result["dir_path"]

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
                        "dir_path": dir_path,
                        "source": node.get("import_source"),
                        "names": node.get("imported_names", []),
                        "name": node.get("name"),
                    }
                )

        for source, target, label in result.get("edges", []):
            self._graph_builder.add_edge(source, target, label)

    def _scan_and_parse(self, path: str, include: list, exclude: list):
        try:
            files_to_scan = list(
                self._file_system.scan_directory(path, include, exclude)
            )
        except Exception as e:
            raise RuntimeError(f"Nem sikerült beolvasni a könyvtárat: {e!s}") from e

        total_files = len(files_to_scan)
        if total_files == 0:
            return

        # teszt
        if self.max_workers == 1:
            processed = 0
            for full_path in files_to_scan:
                ext = self._file_system.get_extension(full_path)
                result = _parse_file_worker(full_path, path, ext)
                processed += 1

                if (
                    processed % max(1, total_files // 20) == 0
                    or processed == total_files
                ):
                    current_pct = 5 + int((processed / total_files) * 45)
                    self._report(
                        current_pct, f"Fájlok parse-olása ({processed}/{total_files})"
                    )

                if not result:
                    continue
                if "error" in result:
                    raise RuntimeError(
                        f"Nem sikerült a '{result['rel_path']}' beolvasása: {result['error']}"
                    )

                try:
                    self._register_result(result)
                except Exception as e:
                    raise RuntimeError(
                        f"Hiba a fájlok gráf elemeinek regisztrálásakor: {e!s}"
                    ) from e
            return

        # Éles mód: Többszálúsítás (ProcessPoolExecutor)
        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_file = {}
            for full_path in files_to_scan:
                ext = self._file_system.get_extension(full_path)
                future = executor.submit(_parse_file_worker, full_path, path, ext)
                future_to_file[future] = full_path

            processed = 0
            for future in as_completed(future_to_file):
                processed += 1
                if (
                    processed % max(1, total_files // 20) == 0
                    or processed == total_files
                ):
                    current_pct = 5 + int((processed / total_files) * 45)
                    self._report(
                        current_pct, f"Fájlok parse-olása ({processed}/{total_files})"
                    )

                try:
                    result = future.result()
                    if not result:
                        continue
                    if "error" in result:
                        raise RuntimeError(
                            f"Nem sikerült a '{result['rel_path']}' beolvasása: {result['error']}"
                        )
                    self._register_result(result)
                except Exception as e:
                    raise RuntimeError(
                        f"Hiba a fájlok gráf elemeinek regisztrálásakor: {e!s}"
                    ) from e

    def _analyze_graph_placeholder(self):
        self._report(70, "Gráf strukturális elemzése folyamatban (Helyőrző)...")
        time.sleep(0.5)  # TODO: Ezt majd kiveszed, ha meglesz a logika
        self._report(80, "Gráf elemzése befejeződött.")

    def _score_metrics_placeholder(self):
        self._report(80, "Metrikák és szabályok pontozása (Helyőrző)...")
        time.sleep(0.5)  # TODO: Ezt majd kiveszed, ha meglesz a logika
        self._report(85, "Pontozás és validálás kész.")


def _parse_file_worker(full_path: str, base_path: str, ext: str):
    fs = FileSystem()
    factory = ParserFactory(fs)
    parser = factory.get_parser(ext)

    if not parser:
        return None

    rel_path = fs.relpath(full_path, base_path).replace("\\", "/")
    dir_path = fs.dirname(full_path)

    try:
        code = fs.read_file(full_path)
        result = parser.analyze_file(rel_path, code)
        if result:
            result["rel_path"] = rel_path
            result["dir_path"] = dir_path
        return result
    except Exception as e:
        return {"error": str(e), "rel_path": rel_path}
