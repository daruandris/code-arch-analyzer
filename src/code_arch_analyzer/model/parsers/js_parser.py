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

    def _get_node_name(self, node: Node):
        # 1. Ha a csomópont maga egy azonosító (SCM capture esetén ez jön az attribútumoknál)
        if node.type in ("identifier", "property_identifier", "type_identifier"):
            return node.text.decode("utf8")

        # 2. Ha ez egy property hivatkozás (pl. this.name)
        if node.type == "member_expression":
            prop = node.child_by_field_name("property")
            if prop:
                return prop.text.decode("utf8")
        
        # 3. Ha ez egy értékadás (this.name = "Foo")
        if node.type == "assignment_expression":
            left = node.child_by_field_name("left")
            if left:
                return self._get_node_name(left)

        # 4. Ha ez egy TS mező vagy JS field definition
        if node.type in ("public_field_definition", "field_definition"):
            name_node = node.child_by_field_name("name") or node.child_by_field_name("property")
            if name_node:
                return name_node.text.decode("utf8")

        # 5. Általános eset (Class, Function, Method név mezővel)
        name_node = node.child_by_field_name("name")
        if name_node:
            return name_node.text.decode("utf8")

        # 6. Fallback: Megkeressük az első azonosító jellegű gyereket
        for child in node.children:
            if child.type in ("identifier", "property_identifier", "type_identifier"):
                return child.text.decode("utf8")
        
        return node.text.decode("utf8") if node else None
    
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
            if node.get("name") == name and node.get("type") in ("class", "abstractclass", "interface"):
                return node["id"]
        return None

    def _find_import_by_name(self, name: str):
        for node in self._collected_nodes:
            if node.get("type") == "import" and name in node.get("imported_names", []):
                return node["id"]
        return None

    def ensure_external_node(self, name: str, extra_nodes: list):
        ext_id = f"ext_item_{name}"
        exists = any(n["id"] == ext_id for n in self._graph_nodes) or any(
            n["id"] == ext_id for n in extra_nodes
        )
        if not exists:
            extra_nodes.append(
                {
                    "id": ext_id,
                    "name": name,
                    "type": "extclass",  # Elmélet szerinti pontos típus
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
        
    def _find_enclosing_class(self, ts_node: Node):
        current = ts_node.parent
        while current:
            for candidate in self._collected_nodes:
                if candidate["ts_node"].id == current.id and candidate.get("type") in ("class", "abstractclass"):
                    return candidate["id"]
            current = current.parent
        return None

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

    def _process_nodes(self, tree):
        if not self._query:
            return

        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        processed_ids = set()

        self._collected_nodes.append({
            "id": self._module_name,
            "name": self._module_name,
            "type": "module",
            "is_exported": False,
            "ts_node": tree.root_node
        })

        for pattern_index, match_dict in matches:
            for tag, nodes in match_dict.items():
                if tag.startswith("call.") or tag.startswith("ref."):
                    continue

                for node in nodes:
                    if node.id in processed_ids:
                        continue

                    details = None
                    name = self._get_node_name(node)

                    # Típusok szigorú illesztése az elméleti halmazhoz
                    if tag in ("decl.class", "decl.var_class"):
                        details = {"name": name, "type": "class"}
                    elif tag == "decl.abstractclass":
                        details = {"name": name, "type": "abstractclass"}
                    elif tag == "decl.interface":
                        details = {"name": name, "type": "interface"}
                    elif tag in ("decl.function", "decl.var_func"):
                        details = {"name": name, "type": "function"}
                    elif tag == "decl.method":
                        details = {"name": name, "type": "method"}
                    elif tag == "decl.attribute":
                        details = {"name": name, "type": "attribute"}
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

                        # JAVÍTÁS: Kettébontva inherits és implements alapú élekre
                        if details["type"] in ("class", "abstractclass", "interface"):
                            details["heritage"] = []
                            
                            def extract_types(n, rel_type):
                                for item in n.children:
                                    if item.type in ("identifier", "type_identifier", "member_expression"):
                                        details["heritage"].append((rel_type, item.text.decode('utf8')))
                                    elif item.type == "generic_type":
                                        base = item.child(0)
                                        if base:
                                            details["heritage"].append((rel_type, base.text.decode('utf8')))
                                    elif item.type in ("extends_clause", "class_heritage"):
                                        extract_types(item, "inherits")
                                    elif item.type == "implements_clause":
                                        extract_types(item, "implements")
                                    elif item.type == "type_list":
                                        extract_types(item, rel_type)

                            for child in node.children:
                                if child.type in ("class_heritage", "extends_clause"):
                                    extract_types(child, "inherits")
                                elif child.type == "implements_clause":
                                    extract_types(child, "implements")

                        self._collected_nodes.append(details)

    def _build_edges(self):
        extra_nodes = []
        for node in self._collected_nodes:
            if node["type"] == "module":
                self._graph_nodes.append(node)
                continue

            # JAVÍTÁS: Ha attribútumról van szó, akkor ne a közvetlen szülőt (ami metódus is lehet)
            # hanem az őt tartalmazó osztályt keressük meg szülőnek!
            if node["type"] == "attribute":
                parent_id = self._find_enclosing_class(node["ts_node"])
                if not parent_id:
                    parent_id = self._module_name
            else:
                parent = self._find_graph_parent(node)
                parent_id = parent["id"] if parent else self._module_name

            # Dinamikus inherits vagy implements él felépítése
            if node.get("type") in ("class", "abstractclass", "interface") and node.get("heritage"):
                for rel_type, heritage_name in node["heritage"]:
                    target_id = self._find_class_by_name(heritage_name)
                    if not target_id:
                        target_id = self._find_import_by_name(heritage_name)
                    if not target_id:
                        target_id = self.ensure_external_node(heritage_name, extra_nodes)
                    self._graph_edges.append((target_id, node["id"], rel_type))

            # Tartalmazási él
            self._graph_edges.append((parent_id, node["id"], "contains"))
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

            self._graph_edges.append((caller_id, target_id, "calls"))

    def _process_references(self, tree):
        """Kikeresi a változó/attribútum hivatkozásokat (references), amire a kohéziós metrikáknál van szükség."""
        if not self._query:
            return

        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for pattern_index, match_dict in matches:
            ref_nodes = match_dict.get("ref.attribute")
            if not ref_nodes:
                continue
                
            for node in ref_nodes:
                target_name = node.text.decode("utf8")
                caller_id = self._find_enclosing_caller(node)
                class_id = self._find_enclosing_class(node)
                
                # Egyelőre UNRESOLVED_ATTR-ként kötjük be, az ImportResolver majd a helyére húzza,
                # vagy a GraphBuilderben marad, és a metrika tudja majd használni azonosító alapján!
                target_id = f"UNRESOLVED_ATTR:{target_name}:{class_id}"
                self._graph_edges.append((caller_id, target_id, "references"))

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

        self._process_nodes(tree)
        self._build_edges()
        self._process_calls(tree)
        self._process_references(tree)

        final_nodes = []
        for n in self._graph_nodes:
            node_copy = n.copy()
            if "ts_node" in node_copy:
                del node_copy["ts_node"]
            final_nodes.append(node_copy)

        return {"nodes": final_nodes, "edges": self._graph_edges}