import json

from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.persistence.ai_client import BaseAIClient
from code_arch_analyzer.model.graph_builder import GraphBuilder
from code_arch_analyzer.model.constants import STRUCTURAL_NODE_TYPES


class AIManager:
    def __init__(self, ai_client: BaseAIClient, file_system: FileSystem):
        self._ai_client = ai_client
        self._file_system = file_system

    def _load_prompt(self, filename: str) -> str:
        content = self._file_system.read_file(f"prompts/{filename}")
        if not content:
            content = self._file_system.read_file(filename)
        return content

    def initialize_session(
        self, graph_builder: GraphBuilder, project_path: str, include=None, exclude=None
    ):
        print("[AI MANAGER] Initializing session...")
        system_prompt = self._load_prompt("edge_finding_system.txt")
        self._active_session = self._ai_client.start_chat_session(
            system_prompt, project_path
        )

        # building the tree
        tree_structure = self._build_directory_tree_string(
            project_path, include, exclude
        )
        relevant_nodes = [
            {"id": n["id"], "name": n["name"], "type": n["type"]}
            for n in graph_builder.get_nodes()
            if n["type"] in STRUCTURAL_NODE_TYPES
        ]
        nodes_str = json.dumps(relevant_nodes, indent=2)

        user_message_template = self._load_prompt("edge_finding_user.txt")
        full_context_prompt = user_message_template.replace(
            "{tree_structure}", tree_structure
        ).replace("{nodes_str}", nodes_str)

        return full_context_prompt

    def discover_edges(
        self, graph_builder: GraphBuilder, full_context_prompt: str
    ) -> None:
        if not self._active_session:
            raise ValueError("AI session isnt initialized!")

        response = self._ai_client.send_message(
            self._active_session, full_context_prompt
        )

        parsed = json.loads(response)
        self._apply_edges(parsed.get("edges", []), graph_builder)
        self._apply_entry_points(parsed.get("entry_points", []), graph_builder)

    def validate_functional_decompositions(self, suspects: list[dict]) -> set[str]:
        if not suspects or not self._active_session:
            return set()

        print(
            f"[AI MANAGER] {len(suspects)} Functional Decomposition suspect validating with LLM"
        )

        prompt_template = self._load_prompt("fd_validation_user.txt")
        suspects_json = json.dumps(suspects, indent=2)
        user_prompt = prompt_template.replace("{suspects}", suspects_json)

        response = self._ai_client.send_message(self._active_session, user_prompt)

        clean_response = (
            response.strip("` \n").replace("```json\n", "").replace("```", "")
        )
        parsed = json.loads(clean_response)
        confirmed = set(parsed.get("confirmed_node_ids", []))

        print(
            f"[AI MANAGER] Validation succed! LLM {len(confirmed)} Functional Decomposition accepted from {len(suspects)} suspect."
        )
        return set(parsed.get("confirmed_node_ids", []))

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

    def _apply_edges(self, edges: list, graph_builder: GraphBuilder) -> None:
        if not edges:
            return

        print(f"[AI MANAGER] Successfully detected {len(edges)} semantic edges")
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

        print(f"[AI MANAGER] Successfully detected {len(entry_points)} entry points")
        for ep in entry_points:
            node_id, reason = ep.get("node_id"), ep.get("reason", "No reason provided")

            if node_id:
                graph_builder.update_node(node_id, is_entry_point=True)
                print(f"  * [Entry Point] {node_id} (Reason: {reason})")
