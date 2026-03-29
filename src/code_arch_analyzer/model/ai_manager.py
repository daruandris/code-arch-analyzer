import json
from typing import List, Dict, Any

from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.persistence.ai_client import BaseAIClient
from code_arch_analyzer.model.graph_builder import GraphBuilder


class AIManager:
    def __init__(self, ai_client: BaseAIClient, file_system: FileSystem):
        self._ai_client = ai_client
        self._file_system = file_system

    def enhance_graph_with_semantic_edges(
        self, graph_builder: GraphBuilder, project_path: str
    ) -> None:
        print("[AI MANAGER] Szemantikai kontextus építése az LLM számára...")

        # 1. Fájlstruktúra begyűjtése
        tree_structure = self._build_directory_tree_string(project_path)

        # 2. Releváns csomópontok begyűjtése (modulok és osztályok kellenek csak)
        nodes = graph_builder.get_nodes()
        relevant_nodes = [
            {"id": n["id"], "name": n["name"], "type": n["type"]}
            for n in nodes
            if n["type"] in ("module", "class", "abstractclass", "interface")
        ]

        # 3. Promptok összeállítása
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(tree_structure, relevant_nodes)

        print(
            "[AI MANAGER] Elemzés indítása (ez eltarthat egy ideig a tool hívások miatt)..."
        )

        # 4. LLM hívás a kliensen keresztül (itt történik a Tool Calling iteráció is)
        raw_json_response = self._ai_client.discover_edges(
            system_prompt, user_prompt, project_path
        )

        # 5. Eredmény feldolgozása és a gráf bővítése
        self._process_and_apply_ai_edges(raw_json_response, graph_builder)

    def _build_directory_tree_string(self, project_path: str) -> str:
        files = list(self._file_system.scan_directory(project_path))
        relative_files = [
            self._file_system.relpath(f, project_path).replace("\\", "/") for f in files
        ]
        return "\n".join(relative_files)

    def _build_system_prompt(self) -> str:
        return """You are a Polyglot Software Architecture Analyzer.
The static parsers have built isolated subgraphs for each programming language in this repository.
Your EXCLUSIVE task is to find cross-language or cross-component communication strictly WITHIN this project.
Ignore all external APIs, third-party libraries, and external databases.

Allowed edge types (representing internal boundaries):
- `internal_api_call`: e.g., an internal JS frontend calling an internal Python backend route.
- `interop_call`: Foreign Function Interfaces (e.g., C# calling internal C++ DLLs, or Java JNI).
- `process_spawn`: e.g., a Python script executing an internal Node.js or Bash script.
- `message_exchange`: Internal async communication between provided modules.

RULES:
1. BOTH `source_id` and `target_id` MUST explicitly exist in the provided "Identified Components" list. 
2. Do NOT invent target IDs for external services (like Google API, AWS, external DBs). If it's not in the list, ignore it.
3. Use the `read_file` tool to inspect files that act as bridges (e.g., frontend API clients, backend route controllers, FFI bindings).

Respond ONLY with a valid JSON:
{
  "edges": [
    {
      "source_id": "exact_id_from_list",
      "target_id": "exact_id_from_list",
      "type": "internal_api_call",
      "reason": "Explain how they connect internally based on the code."
    }
  ]
}"""

    def _build_user_prompt(
        self, tree_structure: str, nodes: List[Dict[str, Any]]
    ) -> str:
        nodes_str = json.dumps(nodes, indent=2)
        return f"""Project Directory Structure:
{tree_structure}

Identified Components (Valid Source and Target IDs):
{nodes_str}

Please analyze the architecture, use the `read_file` tool to inspect files where semantic boundaries cross, and return the discovered edges in the requested JSON format.
"""

    def _process_and_apply_ai_edges(
        self, raw_json: str, graph_builder: GraphBuilder
    ) -> None:
        try:
            data = json.loads(raw_json)
            edges = data.get("edges", [])

            if not edges:
                print("[AI MANAGER] Az LLM nem talált új architekturális élt.")
                return

            print(
                f"[AI MANAGER] Sikeresen detektálva {len(edges)} darab szemantikai él!"
            )

            for edge in edges:
                src = edge.get("source_id")
                trg = edge.get("target_id")
                edge_type = edge.get("type")
                reason = edge.get("reason", "No reason provided")

                if src and trg and edge_type:
                    graph_builder.add_edge(src, trg, edge_type, weight=1)
                    print(f"  + [{edge_type}] {src} -> {trg} (Indok: {reason})")

        except json.JSONDecodeError as e:
            print(f"[HIBA] Az AI válasza nem volt valid JSON. Részletek: {e}")
            print(f"Nyers válasz:\n{raw_json}")
