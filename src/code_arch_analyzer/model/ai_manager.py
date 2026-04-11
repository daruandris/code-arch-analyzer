import json

from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.persistence.ai_client import BaseAIClient
from code_arch_analyzer.model.graph_builder import GraphBuilder
from code_arch_analyzer.model.constants import STRUCTURAL_NODE_TYPES


class AIManager:
    # ==========================================
    # INIT
    # ==========================================
    def __init__(self, ai_client: BaseAIClient, file_system: FileSystem):
        self._ai_client = ai_client
        self._file_system = file_system

    # ==========================================
    # MAIN PIPELINE
    # ==========================================
    def enhance_graph_with_semantic_edges(
        self,
        graph_builder: GraphBuilder,
        project_path: str,
        include: list | None = None,
        exclude: list | None = None,
    ) -> None:
        """
        Orchestrates the AI-driven graph enhancement process.
        It gathers context, prompts the LLM via tool-calling, and applies the discovered insights.
        """
        print("[AI MANAGER] Building semantic context for the LLM...")

        system_prompt = self._load_prompt("edge_finding_system.txt")
        user_prompt = self._prepare_user_prompt(
            graph_builder, project_path, include, exclude
        )

        print(
            "[AI MANAGER] Starting analysis (this may take a while due to tool calls)..."
        )

        raw_json_response = self._ai_client.discover_edges(
            system_prompt, user_prompt, project_path
        )

        self._process_and_apply_ai_edges(raw_json_response, graph_builder)

    # ==========================================
    # CONTEXT & PROMPT PREPARATION
    # ==========================================
    def _prepare_user_prompt(
        self,
        graph_builder: GraphBuilder,
        project_path: str,
        include: list | None,
        exclude: list | None,
    ) -> str:
        """Generates the user prompt by injecting the directory tree and relevant nodes."""
        tree_structure = self._build_directory_tree_string(
            project_path, include, exclude
        )

        relevant_nodes = [
            {"id": n["id"], "name": n["name"], "type": n["type"]}
            for n in graph_builder.get_nodes()
            if n["type"] in STRUCTURAL_NODE_TYPES
        ]

        template = self._load_prompt("edge_finding_user.txt")
        return template.format(
            tree_structure=tree_structure,
            nodes_str=json.dumps(relevant_nodes, indent=2),
        )

    def _build_directory_tree_string(
        self,
        project_path: str,
        include: list | None = None,
        exclude: list | None = None,
    ) -> str:
        files = self._file_system.scan_directory(project_path, include, exclude)
        return "\n".join(
            self._file_system.relpath(f, project_path).replace("\\", "/") for f in files
        )

    def _load_prompt(self, filename: str) -> str:
        current_dir = self._file_system.dirname(__file__)
        prompt_path = self._file_system.join_path(
            current_dir, "..", "resources", "prompts", filename
        )

        content = self._file_system.read_file(prompt_path)
        if not content:
            print(f"[WARNING] Prompt file missing or empty: {filename}")
            raise ValueError(f"Prompt file missing or empty: {filename}")
        return content

    # ==========================================
    # RESULT PROCESSING
    # ==========================================
    def _process_and_apply_ai_edges(
        self, raw_json: str, graph_builder: GraphBuilder
    ) -> None:
        """Parses the LLM's JSON response and routes the data to specific appliers."""
        try:
            data = json.loads(raw_json)
            edges = data.get("edges", [])
            entry_points = data.get("entry_points", [])

            if not edges and not entry_points:
                print(
                    "[AI MANAGER] LLM found no new architectural edges or entry points."
                )
                return

            self._apply_edges(edges, graph_builder)
            self._apply_entry_points(entry_points, graph_builder)

        except json.JSONDecodeError as e:
            print(f"[ERROR] AI response was not valid JSON. Details: {e!s}")
            print(f"Raw response:\n{raw_json}")
            raise ValueError(f"AI response was not valid JSON. Details: {e!s}") from e

    def _apply_edges(self, edges: list, graph_builder: GraphBuilder) -> None:
        if not edges:
            return

        print(f"[AI MANAGER] Successfully detected {len(edges)} semantic edge(s)!")
        for edge in edges:
            src, trg, edge_type, reason = (
                edge.get("source_id"),
                edge.get("target_id"),
                edge.get("type"),
                edge.get("reason", "No reason provided"),
            )

            if src and trg and edge_type:
                graph_builder.add_edge(src, trg, edge_type, weight=1)
                print(f"  + [{edge_type}] {src} -> {trg} (Reason: {reason})")

    def _apply_entry_points(
        self, entry_points: list, graph_builder: GraphBuilder
    ) -> None:
        if not entry_points:
            return

        print(f"[AI MANAGER] Successfully detected {len(entry_points)} entry point(s)!")
        for ep in entry_points:
            node_id, reason = ep.get("node_id"), ep.get("reason", "No reason provided")

            if node_id:
                graph_builder.update_node(node_id, is_entry_point=True)
                print(f"  * [Entry Point] {node_id} (Reason: {reason})")
