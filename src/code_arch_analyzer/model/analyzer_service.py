from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
import json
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

        # Duplikációs elemzés indítása a háttérben
        with ThreadPoolExecutor(max_workers=1) as dup_executor:
            dup_future = dup_executor.submit(
                self._duplication_analyzer.analyze, files_to_scan
            )

            # Phase 1: Statikus elemzés (5-50%)
            self._report(5, "Starting static code analysis...")
            self._scan_and_parse(files_to_scan, path)

            # Phase 2: Élek feloldása (50-55%)
            self._resolve_edges(path)

            # Phase 3: AI elemzés (Edges) (55-70%)
            self._run_ai_analysis(
                path, include, exclude, use_ai, ai_provider, ai_model, ai_api_key
            )

            # Duplikációs eredmények lekérése (max 60 mp várakozás)
            try:
                dup_result = dup_future.result(timeout=60)
            except Exception:
                dup_result = None

            # Phase 4: Architektúra kiértékelés és AI Validáció (70-80%)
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

            self._report(60, "Initializing AI session and context...")
            full_context_prompt = self._ai_manager.initialize_session(
                self._graph_builder, path, include=include, exclude=exclude
            )

            self._report(65, "Discovering semantic edges and entry points...")
            self._ai_manager.discover_edges(self._graph_builder, full_context_prompt)

            self._report(70, "AI Phase 1 (Edges) completed successfully.")

        except Exception as e:
            raise AnalysisError(
                "ai",
                "AI-based edge and entrypoints detection failed.",
                stage="ai_analysis",
                details=str(e),
            ) from e

    def _evaluate_metrics(self, use_ai: bool, duplication_data: dict | None = None):
        self._report(70, "Architectural metrics and rules...")
        try:
            evaluator = Evaluator(self._graph_builder.get_igraph())
            evaluator.evaluate(use_ai)

            # AI FD Validáció, ha engedélyezve van
            if use_ai and self._ai_manager:
                self._report(75, "AI-szintű Functional Decomposition validáció...")
                try:
                    self._validate_fd_with_ai(evaluator)
                except Exception as e:
                    print(
                        f"[WARNING] AI FD Validation failed, falling back to static results: {e}"
                    )

            self._report(80, "Generating final metrics payload...")
            metrics_payload = evaluator.get_frontend_metrics()

            file_name = "debug_metrics.json"
            debug_metrics = evaluator.get_debug_metrics()
            with open(file_name, "w", encoding="utf-8") as f:
                json.dump(debug_metrics, f, indent=4, ensure_ascii=False)

            print(f"A metrikák sikeresen elmentve a '{file_name}' fájlba.")

            if duplication_data:
                metrics_payload["code_duplication"] = duplication_data

            if hasattr(self, "_event_callback") and self._event_callback:
                self._event_callback({"type": "metrics", "data": metrics_payload})
        except Exception as e:
            raise AnalysisError(
                "evaluation",
                "Evaluating metrics and rules was unsuccessful.",
                stage="evaluation",
                details=str(e),
            ) from e

    def _validate_fd_with_ai(self, evaluator: Evaluator):
        """Kinyeri a gyanúsítottakat az Evaluator-ból, validáltatja, majd visszaszűri az eredményeket."""
        fd_details = evaluator._node_antipattern_details.get(
            "AntiPattern_FunctionalDecomp", []
        )
        if not fd_details:
            return

        # 1. Payload összeállítása az AI Manager számára
        suspects_for_ai = []
        for detail in fd_details:
            if not detail.get("node_ids"):
                continue

            node_idx = detail["node_ids"][0]
            frontend_id = evaluator._get_frontend_node_id(node_idx)

            suspects_for_ai.append(
                {
                    "node_id": frontend_id,
                    "reasons": detail.get("suspect_reasons", []),
                    "nom": detail.get("nom", 0),
                    "noa": detail.get("noa", 0),
                }
            )

        # 2. LLM hívás a már aktív sessionön keresztül
        if suspects_for_ai:
            confirmed_frontend_ids = (
                self._ai_manager.validate_functional_decompositions(suspects_for_ai)
            )

            # 3. Szűrés: Csak azokat tartjuk meg, amiket az AI megerősített
            confirmed_node_indices = []
            filtered_details = []

            for detail in fd_details:
                node_idx = detail["node_ids"][0]
                frontend_id = evaluator._get_frontend_node_id(node_idx)

                if frontend_id in confirmed_frontend_ids:
                    confirmed_node_indices.append(node_idx)
                    filtered_details.append(detail)

            # Felülírjuk az Evaluator listáit a tisztított adatokkal
            evaluator._node_antipattern_occurrences["AntiPattern_FunctionalDecomp"] = (
                confirmed_node_indices
            )
            evaluator._node_antipattern_details["AntiPattern_FunctionalDecomp"] = (
                filtered_details
            )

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

        existing_ids = {n["id"] for n in self._graph_builder.get_nodes()}
        if rel_path in existing_ids:
            return rel_path

        module_candidates = [
            n["id"]
            for n in self._graph_builder.get_nodes()
            if n.get("type") == "module" and node_id.startswith(f"{n['id']}@")
        ]
        if module_candidates:
            return max(module_candidates, key=len)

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
        if processed % max(1, total_files // 20) == 0 or processed == total_files:
            current_pct = 5 + int((processed / total_files) * 45)
            self._report(current_pct, f"Parsing files ({processed}/{total_files})")

        if not result:
            return

        if "error" in result:
            raise AnalysisError(
                "parsing",
                f"Problem processing file: {result['rel_path']}",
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
