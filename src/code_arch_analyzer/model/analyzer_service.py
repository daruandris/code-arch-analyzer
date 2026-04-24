from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.model.graph_builder import GraphBuilder
from code_arch_analyzer.model.resolvers.edge_resolver import EdgeResolver
from code_arch_analyzer.model.parser_factory import ParserFactory
from code_arch_analyzer.model.evaluation.evaluator import Evaluator
from code_arch_analyzer.model.evaluation.duplication_analyzer import DuplicationAnalyzer
from code_arch_analyzer.persistence.ai_client import GeminiClient
from code_arch_analyzer.model.ai_manager import AIManager
from code_arch_analyzer.model.constants import DEFAULT_EXCLUDES, SUPPORTED_EXTENSIONS
from code_arch_analyzer.persistence.github_downloader import GithubDownloader
from code_arch_analyzer.model.error import AnalysisError

# ==========================================
# WORKER METHODS
# ==========================================


def _parse_file_worker(full_path: str, base_path: str, ext: str) -> dict | None:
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


class AnalyzerService:
    # ==========================================
    # INIT & SETUP
    # ==========================================

    def __init__(self, max_workers: int | None = None):
        self.max_workers = max_workers
        self._file_system = FileSystem()
        self._graph_builder = GraphBuilder()
        self._edge_resolver = EdgeResolver(self._file_system)
        self._parser_factory = ParserFactory(self._file_system)
        self._duplication_analyzer = DuplicationAnalyzer(self._file_system)
        self._ai_client = None
        self._ai_manager = None

        self.export_registry = {}
        self.pending_imports = []

        self._event_callback = None

    @staticmethod
    def get_default_excludes() -> list:
        return DEFAULT_EXCLUDES

    def _report(self, pct: int, msg: str):
        if hasattr(self, "_event_callback") and self._event_callback:
            self._event_callback({"type": "progress", "progress": pct, "message": msg})

    # ==========================================
    # PUBLIC METHODS
    # ==========================================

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
            self._report(0, f"Downloading GitHub repo: {path}")
            downloader = GithubDownloader()
            try:
                with downloader.download_repo(path) as repo_path:
                    self._report(5, "GitHub repo downloaded. Preparing analysis...")
                    return self._run_analysis(
                        repo_path,
                        include,
                        exclude,
                        use_ai,
                        ai_provider,
                        ai_model,
                        ai_api_key,
                    )
            except AnalysisError:
                raise
            except Exception as e:
                raise AnalysisError(
                    "source",
                    "Cannot download or unzip github repository.",
                    stage="download",
                    details=str(e),
                ) from e
        else:
            if not self._file_system.is_dir(path):
                raise AnalysisError(
                    "source",
                    "Local path invalid or not accessable.",
                    stage="input_validation",
                    details=path,
                )

            self._report(5, "Scanning local files...")
            return self._run_analysis(
                path, include, exclude, use_ai, ai_provider, ai_model, ai_api_key
            )

    # ==========================================
    # CORE ANALYSIS PIPELINE
    # ==========================================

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

        self._report(5, "Scanning directory...")
        raw_files = list(self._file_system.scan_directory(path, include, exclude))
        files_to_scan = [
            f
            for f in raw_files
            if self._file_system.get_extension(f) in SUPPORTED_EXTENSIONS
        ]

        if not files_to_scan:
            return self._generate_graph_stream()

        # Duplikációs elemzés indítása a háttérben az új osztály segítségével
        with ThreadPoolExecutor(max_workers=1) as dup_executor:
            dup_future = dup_executor.submit(
                self._duplication_analyzer.analyze, files_to_scan
            )

            # Phase 1: Statikus elemzés (5-50%)
            self._report(5, "Starting static code analysis...")
            self._scan_and_parse(files_to_scan, path)

            # Phase 2: Élek feloldása (50-55%)
            self._resolve_edges(path)

            # Phase 3: AI elemzés (55-70%)
            self._run_ai_analysis(
                path, include, exclude, use_ai, ai_provider, ai_model, ai_api_key
            )

            # Duplikációs eredmények lekérése (max 60 mp várakozás)
            try:
                dup_result = dup_future.result(timeout=60)
            except Exception:
                dup_result = None

            # Phase 4: Architektúra kiértékelés (70-80%)
            # Itt adjuk át a duplikációs adatokat az evaluatornak vagy a riportnak
            self._evaluate_metrics(use_ai, dup_result)

            # Phase 5: JSON stream (85%)
            return self._generate_graph_stream()

    def _resolve_edges(self, path: str):
        self._report(50, "Resolving imports and references...")
        try:
            self._edge_resolver.resolve(
                self.pending_imports, self.export_registry, self._graph_builder, path
            )
            for parser in self._parser_factory.get_unique_parsers():
                parser.post_process(self._graph_builder)

            self._graph_builder.collapse_passthrough_modules()
            self._report(55, "Static graph edges successfully connected.")

        except Exception as e:
            raise AnalysisError(
                "edge_resolving",
                "Resolving imports/references was unsuccessfull.",
                stage="resolve_edges",
                details=str(e),
            ) from e

    def _run_ai_analysis(
        self,
        path: str,
        include: list,
        exclude: list,
        use_ai: bool,
        ai_provider: str,
        ai_model: str,
        ai_api_key: str,
    ):
        if not use_ai:
            self._report(70, "AI analysis disabled. Skipping step.")
            return

        self._report(55, "Starting AI semantic analysis...")
        try:
            if ai_provider == "gemini":
                self._ai_client = GeminiClient(
                    file_system=self._file_system,
                    model_name=ai_model,
                    api_key=ai_api_key,
                )
            else:
                raise ValueError(f"Unsupported AI provider: {ai_provider}")

            self._ai_manager = AIManager(self._ai_client, self._file_system)
            self._ai_manager.enhance_graph_with_semantic_edges(
                self._graph_builder, path, include, exclude
            )
            self._report(70, "AI analysis completed successfully.")

        except Exception as e:
            raise AnalysisError(
                "ai",
                "AI-based edge and entrypoints detection failed.",
                stage="ai_analysis",
                details=str(e),
            ) from e

    def _evaluate_metrics(self, use_ai : bool, duplication_data: dict | None = None):
        self._report(70, "Evaluating architectural metrics and rules...")
        try:
            evaluator = Evaluator(self._graph_builder.get_igraph())
            evaluator.evaluate(use_ai)
            metrics_payload = evaluator.get_frontend_metrics()
            if duplication_data:
                metrics_payload["code_duplication"] = duplication_data

            if hasattr(self, "_event_callback") and self._event_callback:
                self._event_callback({"type": "metrics", "data": metrics_payload})
        except Exception as e:
            raise AnalysisError(
                "evaluation",
                "Evaluating metrcis and rules was unsuccessfull.",
                stage="evaluation",
                details=str(e),
            ) from e

    def _generate_graph_stream(self) -> dict:
        self._report(85, "Generating Graph JSON for transfer...")
        try:
            return self._graph_builder.build_graph_stream(batch_size=2000)
        except Exception as e:
            raise AnalysisError(
                "graph_building",
                "Cannot transform graph into frontend format.",
                stage="graph_export",
                details=str(e),
            ) from e

    # ==========================================
    # GRAPH PROCESSING
    # ==========================================

    def _infer_source_module_id(self, node: dict, rel_path: str) -> str:
        """
        Resolve the real containing module ID for an import node.

        Why this exists:
        - several parsers do not always populate `module_id` on import nodes
        - using `rel_path` as fallback creates synthetic UNKNOWN vertices in GraphBuilder
        because `rel_path` is often not an actual graph node id
        - those UNKNOWN vertices then pollute subsystem detection and global antipatterns
        """
        explicit_module_id = node.get("module_id")
        if explicit_module_id and explicit_module_id in {
            n["id"] for n in self._graph_builder.get_nodes()
        }:
            return explicit_module_id

        node_id = node.get("id", "")
        if "@" in node_id:
            candidate = node_id.split("@", 1)[0]
            if candidate in {n["id"] for n in self._graph_builder.get_nodes()}:
                return candidate

        # Fallback 1: exact rel_path only if it really exists as a graph node
        existing_ids = {n["id"] for n in self._graph_builder.get_nodes()}
        if rel_path in existing_ids:
            return rel_path

        # Fallback 2: find the deepest module whose id is a prefix of the node id
        module_candidates = [
            n["id"]
            for n in self._graph_builder.get_nodes()
            if n.get("type") == "module" and node_id.startswith(f"{n['id']}@")
        ]
        if module_candidates:
            return max(module_candidates, key=len)

        # Final fallback: if nothing better exists, keep the explicit value if present,
        # otherwise rel_path. This should be rare after the prefixes above.
        return explicit_module_id or rel_path

    def _register_result(self, result: dict):
        rel_path = result["rel_path"]
        dir_path = result["dir_path"]

        for node in result.get("nodes", []):
            self._graph_builder.add_node(node["id"], node["type"], **node)

            if node.get("is_exported"):
                self.export_registry.setdefault(rel_path, {})[node["name"]] = node["id"]

            if node["type"] == "import":
                source_module_id = self._infer_source_module_id(node, rel_path)

                self.pending_imports.append(
                    {
                        "node_id": node["id"],
                        "source_module_id": source_module_id,
                        "dir_path": dir_path,
                        "source": node.get("import_source"),
                        "names": node.get("imported_names", []),
                        "name": node.get("name"),
                    }
                )

        for source, target, label in result.get("edges", []):
            self._graph_builder.add_edge(source, target, label)

    # ==========================================
    # PARSING & SCANNING
    # ==========================================

    def _scan_and_parse(self, files_to_scan: list, path: str):
        total_files = len(files_to_scan)
        if not total_files:
            return
        if self.max_workers == 1:
            self._parse_synchronously(files_to_scan, path, total_files)
        else:
            self._parse_asynchronously(files_to_scan, path, total_files)

    def _parse_synchronously(self, files_to_scan: list, path: str, total_files: int):
        for processed, full_path in enumerate(files_to_scan, start=1):
            ext = self._file_system.get_extension(full_path)
            result = _parse_file_worker(full_path, path, ext)
            self._process_parsed_result(result, processed, total_files)

    def _parse_asynchronously(self, files_to_scan: list, path: str, total_files: int):
        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_file = {}
            for full_path in files_to_scan:
                ext = self._file_system.get_extension(full_path)
                future = executor.submit(_parse_file_worker, full_path, path, ext)
                future_to_file[future] = full_path

            for processed, future in enumerate(as_completed(future_to_file), start=1):
                self._process_parsed_result(future.result(), processed, total_files)

    def _process_parsed_result(
        self, result: dict | None, processed: int, total_files: int
    ):
        """
        Handles progress reporting and registers the parsed data into the graph.
        Shared between synchronous and asynchronous parsing.
        """
        if processed % max(1, total_files // 20) == 0 or processed == total_files:
            current_pct = 5 + int((processed / total_files) * 45)
            self._report(current_pct, f"Parsing files ({processed}/{total_files})")

        if not result:
            return

        if "error" in result:
            raise AnalysisError(
                "parsing",
                f"Proble processing file: {result['rel_path']}",
                stage="parse_file",
                details=result["error"],
            )

        try:
            self._register_result(result)
        except Exception as e:
            raise AnalysisError(
                "graph_building",
                f"Cannot build the graph from the registered elements: {result['rel_path']}",
                stage="register_graph_elements",
                details=str(e),
            ) from e
