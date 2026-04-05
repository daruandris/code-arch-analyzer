import json

from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.persistence.ai_client import BaseAIClient
from code_arch_analyzer.model.graph_builder import GraphBuilder
from code_arch_analyzer.model.constants import STRUCTURAL_NODE_TYPES


class AIManager:
    def __init__(self, ai_client: BaseAIClient, file_system: FileSystem):
        self._ai_client = ai_client
        self._file_system = file_system

    def enhance_graph_with_semantic_edges(
        self,
        graph_builder: GraphBuilder,
        project_path: str,
        include: list | None = None,
        exclude: list | None = None,
    ) -> None:
        print("[AI MANAGER] Szemantikai kontextus építése az LLM számára...")

        # 1. Fájlstruktúra begyűjtése
        tree_structure = self._build_directory_tree_string(
            project_path, include, exclude
        )

        # 2. Releváns csomópontok begyűjtése (modulok és osztályok kellenek csak)
        nodes = graph_builder.get_nodes()
        relevant_nodes = [
            {"id": n["id"], "name": n["name"], "type": n["type"]}
            for n in nodes
            if n["type"] in STRUCTURAL_NODE_TYPES
        ]

        # 3. Promptok összeállítása
        system_prompt = self._load_prompt("edge_finding_system.txt")
        user_prompt_template = self._load_prompt("edge_finding_user.txt")
        user_prompt = user_prompt_template.format(
            tree_structure=tree_structure,
            nodes_str=json.dumps(relevant_nodes, indent=2),
        )

        print(
            "[AI MANAGER] Elemzés indítása (ez eltarthat egy ideig a tool hívások miatt)..."
        )

        # 4. LLM hívás a kliensen keresztül (itt történik a Tool Calling iteráció is)
        raw_json_response = self._ai_client.discover_edges(
            system_prompt, user_prompt, project_path
        )

        # 5. Eredmény feldolgozása és a gráf bővítése
        self._process_and_apply_ai_edges(raw_json_response, graph_builder)

    def _build_directory_tree_string(
        self,
        project_path: str,
        include: list | None = None,
        exclude: list | None = None,
    ) -> str:
        files = list(self._file_system.scan_directory(project_path, include, exclude))
        relative_files = [
            self._file_system.relpath(f, project_path).replace("\\", "/") for f in files
        ]
        return "\n".join(relative_files)

    def _load_prompt(self, filename: str) -> str:
        current_dir = self._file_system.dirname(__file__)
        prompt_path = self._file_system.join_path(
            current_dir, "..", "resources", "prompts", filename
        )

        content = self._file_system.read_file(prompt_path)
        if not content:
            print(f"[FIGYELMEZTETÉS] Nem található vagy üres a prompt fájl: {filename}")
            raise ValueError(f"Nem található vagy üres a prompt fájl: {filename}")
        return content

    def _process_and_apply_ai_edges(
        self, raw_json: str, graph_builder: GraphBuilder
    ) -> None:
        try:
            data = json.loads(raw_json)
            edges = data.get("edges", [])
            entry_points = data.get("entry_points", [])

            if not edges and not entry_points:
                print("[AI MANAGER] Az LLM nem talált új architekturális élt vagy belépési pontot.")
                return

            if edges:
                print(f"[AI MANAGER] Sikeresen detektálva {len(edges)} darab szemantikai él!")
                for edge in edges:
                    src = edge.get("source_id")
                    trg = edge.get("target_id")
                    edge_type = edge.get("type")
                    reason = edge.get("reason", "No reason provided")

                    if src and trg and edge_type:
                        graph_builder.add_edge(src, trg, edge_type, weight=1)
                        print(f"  + [{edge_type}] {src} -> {trg} (Indok: {reason})")

            if entry_points:
                print(f"[AI MANAGER] Sikeresen detektálva {len(entry_points)} darab belépési pont!")
                for ep in entry_points:
                    node_id = ep.get("node_id")
                    reason = ep.get("reason", "No reason provided")
                    
                    if node_id:
                        # Frissítjük a csomópontot a gráfban
                        graph_builder.update_node(node_id, is_entry_point=True)
                        print(f"  * [Belépési pont] {node_id} (Indok: {reason})")

        except json.JSONDecodeError as e:
            print(f"[HIBA] Az AI válasza nem volt valid JSON. Részletek: {e!s}")
            print(f"Nyers válasz:\n{raw_json}")
            raise ValueError(
                f"Az AI válasza nem volt valid JSON. Részletek: {e!s}"
            ) from e