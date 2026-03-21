import os
import tree_sitter_javascript as tsjavascript
from tree_sitter import Language, Parser, Node, QueryCursor
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class JSParser(BaseParser):
    def __init__(self):
        self._language = Language(tsjavascript.language())
        self._parser = Parser(self._language)
        self._module_name = ""
        self._collected_nodes = []
        self._graph_nodes = []
        self._graph_edges = []
        
        query_path = os.path.join(
            os.path.dirname(__file__), "..", "queries", "javascript.scm"
        )
        try:
            with open(query_path, "r", encoding="utf-8") as f:
                self._query = self._language.query(f.read())
        except Exception as e:
            print(f"Figyelem: Nem található a javascript.scm lekérdezés: {e}")
            self._query = None

    # --- Segédmetódusok ---

    def _get_node_name(self, node: Node):
        if node.type in ("variable_declarator", "expression_statement", "assignment_expression"):
            if node.type == "expression_statement":
                node = node.child(0)
            if node and node.type == "assignment_expression":
                name_node = node.child_by_field_name("left")
            else:
                name_node = node.child_by_field_name("name")
        else:
            name_node = node.child_by_field_name("name")
            
        return name_node.text.decode("utf8") if name_node else None

    def _is_exported(self, node: Node):
        return node.parent and (
            node.parent.type == "export_statement"
            or (node.parent.parent and node.parent.parent.type == "export_statement")
        )

    def _get_import_name(self, node: Node):
        if node.type == "identifier":
            return node.text.decode("utf8")
        if node.type == "import_specifier":
            name_node = node.child_by_field_name("name")
            return name_node.text.decode("utf8") if name_node else None

    def _find_graph_parent(self, node: dict):
        current = node["ts_node"].parent
        while current:
            for candidate in self._collected_nodes:
                if candidate["ts_node"].id == current.id:
                    return candidate
            current = current.parent
        return None

    def _find_class_by_name(self, name: str):
        for node in self._collected_nodes:
            # JAVÍTÁS: Keresés kiterjesztése az összes osztályszerű elemre
            if node.get("name") == name and node.get("type") in ("class", "abstract_class", "interface"):
                return node["id"]
        return None

    def _find_import_by_name(self, name: str):
        for node in self._collected_nodes:
            if node.get("type") == "import" and name in node.get("imported_names", []):
                return node["id"]
        return None

    def ensure_external_node(self, name: str, extra_nodes: list):
        ext_id = f"external_{name}"
        exists = any(n["id"] == ext_id for n in self._graph_nodes) or any(
            n["id"] == ext_id for n in extra_nodes
        )
        if not exists:
            extra_nodes.append(
                {
                    "id": ext_id,
                    "name": name,
                    "type": "external_class",
                    "is_exported": False,
                }
            )
        return ext_id

    def _find_target_by_name(self, name: str):
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in ("function", "method", "class"):
                return node["id"]
        return None

    def _find_enclosing_caller(self, ts_node: Node):
        current = ts_node.parent
        while current:
            for candidate in self._collected_nodes:
                if candidate["ts_node"].id == current.id and candidate.get("type") in ("function", "method"):
                    return candidate["id"]
            current = current.parent
        return self._module_name

    # --- Kinyerő metódusok ---

    def _extract_es6_import(self, node: Node):
        source_node = node.child_by_field_name("source")
        if not source_node:
            return None

        source_text = source_node.text.decode("utf8")[1:-1]
        imported = []

        for child in node.children:
            if child.type == "import_clause":
                for sub in child.children:
                    if sub.type == "named_imports":
                        for spec in sub.children:
                            name = self._get_import_name(spec)
                            if name:
                                imported.append(name)
                    elif sub.type == "identifier":
                        imported.append(sub.text.decode("utf8"))
                    elif sub.type == "namespace_import":
                        pass

        clause_text = ",".join(imported)
        name = f"{source_text}>{clause_text}" if clause_text else f"{source_text}>"

        return {
            "name": name,
            "type": "import",
            "import_source": source_text,
            "imported_names": imported,
        }

    def _extract_require(self, node: Node):
        value_node = None
        if node.type == "variable_declarator":
            value_node = node.child_by_field_name("value")
        elif node.type == "expression_statement":
            expr = node.child(0)
            if expr and expr.type == "assignment_expression":
                value_node = expr.child_by_field_name("right")

        if not value_node:
            return None

        source = None
        accessed_property = None
        current_node = value_node

        while current_node:
            if current_node.type == "call_expression":
                func_node = current_node.child_by_field_name("function")
                if func_node and func_node.text.decode("utf8") == "require":
                    args = current_node.child_by_field_name("arguments")
                    if args:
                        for child in args.children:
                            if child.type == "string":
                                source = child.text.decode("utf8")[1:-1]
                                break
                    break
                current_node = func_node
            elif current_node.type == "member_expression":
                if not accessed_property:
                    prop_node = current_node.child_by_field_name("property")
                    if prop_node:
                        accessed_property = prop_node.text.decode("utf8")
                current_node = current_node.child_by_field_name("object")
            else:
                break

        if not source:
            return None

        imported_names = []
        if accessed_property:
            imported_names.append(accessed_property)

        clause_text = ",".join(imported_names)
        name = f"{source}>{clause_text}" if clause_text else f"{source}>"

        return {
            "name": name,
            "type": "import",
            "import_source": source,
            "imported_names": imported_names,
        }

    # --- Fő feldolgozó logikák (SCM Alapján) ---

    def _process_nodes(self, tree):
        if not self._query:
            return

        query_cursor = QueryCursor(self._query)
        # Itt captures() helyett a nálad is jól működő matches()-t használjuk
        matches = query_cursor.matches(tree.root_node)

        processed_ids = set()

        # Fő fájl (modul) regisztrálása
        self._collected_nodes.append({
            "id": self._module_name,
            "name": self._module_name,
            "type": "module",
            "is_exported": False,
            "ts_node": tree.root_node
        })

        for pattern_index, match_dict in matches:
            for tag, nodes in match_dict.items():
                if tag.startswith("call."):
                    continue

                for node in nodes:
                    if node.id in processed_ids:
                        continue

                    details = None
                    name = self._get_node_name(node)

                    if tag in ("decl.class", "decl.var_class"):
                        details = {"name": name, "type": "class"}
                    elif tag == "decl.abstract_class":
                        details = {"name": name, "type": "abstract_class"}
                    elif tag == "decl.interface":
                        details = {"name": name, "type": "interface"}
                    elif tag == "decl.type_alias":
                        details = {"name": name, "type": "type_alias"}
                    elif tag == "decl.enum":
                        details = {"name": name, "type": "enum"}
                    elif tag in ("decl.function", "decl.var_func"):
                        details = {"name": name, "type": "function"}
                    elif tag == "decl.method":
                        details = {"name": name, "type": "method"}
                    elif tag == "import.stmt":
                        details = self._extract_es6_import(node)
                    elif tag.startswith("import.require"):
                        details = self._extract_require(node)

                    if details:
                        processed_ids.add(node.id)
                        details["id"] = f"{self._module_name}@{node.id}"
                        details["ts_node"] = node
                        details.setdefault("is_exported", self._is_exported(node))
                        details.setdefault("import_source", None)
                        details.setdefault("imported_names", [])

                        # JAVÍTÁS: Univerzális Extends és Implements kinyerés (JS és TS támogatás egyben)
                        if details["type"] in ("class", "abstract_class", "interface"):
                            details["extends"] = []
                            
                            def extract_types(n):
                                for item in n.children:
                                    # 1. Ha megtalálta a tényleges nevet (JS és TS is ide fut ki végül)
                                    if item.type in ("identifier", "type_identifier", "member_expression"):
                                        details["extends"].append(item.text.decode('utf8'))
                                    # 2. TS Generikusok (pl. Box<Dog> -> Box)
                                    elif item.type == "generic_type":
                                        base = item.child(0)
                                        if base:
                                            details["extends"].append(base.text.decode('utf8'))
                                    # 3. Kicsomagolja a TS/JS rétegeket (rekurzió)
                                    elif item.type in ("extends_clause", "implements_clause", "type_list"):
                                        extract_types(item)

                            # Ráküldjük a segédfüggvényt a megfelelő gyökér node-okra
                            for child in node.children:
                                if child.type in ("class_heritage", "extends_clause", "implements_clause"):
                                    extract_types(child)

                        self._collected_nodes.append(details)

    def _build_edges(self):
        extra_nodes = []
        for node in self._collected_nodes:
            if node["type"] == "module":
                self._graph_nodes.append(node)
                continue

            parent = self._find_graph_parent(node)
            parent_id = parent["id"] if parent else self._module_name

            # Öröklődési (IMPLEMENTS) él felépítése
            if node.get("type") in ("class", "abstract_class", "interface") and node.get("extends"):
                for heritage_name in node["extends"]:
                    target_id = self._find_class_by_name(heritage_name)
                    if not target_id:
                        target_id = self._find_import_by_name(heritage_name)
                    if not target_id:
                        target_id = self.ensure_external_node(heritage_name, extra_nodes)
                    self._graph_edges.append((target_id, node["id"], "IMPLEMENTS"))

            # Struktúra (CONTAINS) él
            self._graph_edges.append((parent_id, node["id"], "CONTAINS"))
            self._graph_nodes.append(node)

        self._graph_nodes.extend(extra_nodes)

    def _process_calls(self, tree):
        if not self._query:
            return

        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for pattern_index, match_dict in matches:
            expr_nodes = match_dict.get("call.expr")
            target_nodes = match_dict.get("call.target")
            receiver_nodes = match_dict.get("call.receiver")

            if not expr_nodes or not target_nodes:
                continue

            expr_node = expr_nodes[0]
            target_node = target_nodes[0]
            target_name = target_node.text.decode("utf8")
            receiver_name = (
                receiver_nodes[0].text.decode("utf8") if receiver_nodes else None
            )

            caller_id = self._find_enclosing_caller(expr_node)
            target_id = self._find_target_by_name(target_name)

            if not target_id:
                if receiver_name == "super":
                    target_id = f"UNRESOLVED_SUPER:{target_name}:{caller_id}"
                elif receiver_name == "this":
                    target_id = f"UNRESOLVED_THIS:{target_name}:{caller_id}"
                elif receiver_name:
                    target_id = f"UNRESOLVED_METHOD:{target_name}:{receiver_name}"
                else:
                    target_id = f"UNRESOLVED_FUNC:{target_name}"

            self._graph_edges.append((caller_id, target_id, "CALLS"))

    def analyze_file(self, path: str, code: str) -> dict:
        if not self._language or not code:
            return None
            
        self._graph_nodes = []
        self._graph_edges = []
        self._collected_nodes = []
        self._module_name = path.replace("\\", "/")

        try:
            source_bytes = code.encode("utf-8")
        except Exception as e:
            print(f"Hiba a kódolásakor ({path}): {e}")
            return None

        tree = self._parser.parse(source_bytes)

        # 1. Csomópontok lekérdezése SCM captures alapján
        self._process_nodes(tree)

        # 2. Hierarchia (CONTAINS) és Öröklődés (IMPLEMENTS) generálása
        self._build_edges()

        # 3. Hívások (CALLS) lekérdezése és bekötése
        self._process_calls(tree)

        # 4. ts_node objektumok eltakarítása a JSON kompatibilitásért
        final_nodes = []
        for n in self._graph_nodes:
            node_copy = n.copy()
            if "ts_node" in node_copy:
                del node_copy["ts_node"]
            final_nodes.append(node_copy)

        return {"nodes": final_nodes, "edges": self._graph_edges}