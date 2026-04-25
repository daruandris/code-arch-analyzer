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
    # CONTEXT & PROMPT PREPARATION
    # ==========================================
    def _load_prompt(self, filename: str) -> str:
        # A mappaszerkezetedtől függően frissítsd a path-t, ha szükséges!
        content = self._file_system.read_file(f"prompts/{filename}")
        if not content:
            # Ha esetleg máshol vannak a promptok:
            content = self._file_system.read_file(filename)
        return content

    def initialize_session(
        self, graph_builder: GraphBuilder, project_path: str, include=None, exclude=None
    ):
        """Első lépés: Betölti a kontextust egy stateful sessionbe."""
        print("[AI MANAGER] Inicializáljuk a hosszan tartó LLM Session-t...")
        system_prompt = self._load_prompt("edge_finding_system.txt")
        self._active_session = self._ai_client.start_chat_session(
            system_prompt, project_path
        )

        # Felépítjük a fát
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
        """Kikeresi a rejtett kapcsolatokat a betáplált kontextus alapján."""
        if not self._active_session:
            raise ValueError("Az AI session nincs inicializálva!")

        print("[AI MANAGER] Szemantikus élek és belépési pontok keresése...")
        response = self._ai_client.send_message(
            self._active_session, full_context_prompt
        )

        parsed = json.loads(response)
        self._apply_edges(parsed.get("edges", []), graph_builder)
        self._apply_entry_points(parsed.get("entry_points", []), graph_builder)

    def validate_functional_decompositions(self, suspects: list[dict]) -> set[str]:
        """A korábban megnyitott sessionben validáltatja a gyanús osztályokat."""
        if not suspects or not self._active_session:
            return set()

        print(
            f"[AI MANAGER] {len(suspects)} Functional Decomposition gyanúsított validálása az LLM-mel..."
        )

        prompt_template = self._load_prompt("fd_validation_user.txt")
        suspects_json = json.dumps(suspects, indent=2)
        user_prompt = prompt_template.replace("{suspects}", suspects_json)
        print(
            "[AI MANAGER] Várakozás az LLM válaszára (a kódolvasások miatt ez eltarthat egy ideig)..."
        )
        response = self._ai_client.send_message(self._active_session, user_prompt)

        clean_response = (
            response.strip("` \n").replace("```json\n", "").replace("```", "")
        )
        parsed = json.loads(clean_response)
        confirmed = set(parsed.get("confirmed_node_ids", []))

        print(
            f"[AI MANAGER] Sikeres validáció! Az LLM {len(confirmed)} igazi Functional Decomposition-t hagyott jóvá a {len(suspects)} gyanúsítottból."
        )
        return set(parsed.get("confirmed_node_ids", []))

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
