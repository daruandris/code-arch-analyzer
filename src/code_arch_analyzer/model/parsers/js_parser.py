import tree_sitter_javascript as tsjavascript
from tree_sitter import Language, Parser, Node, QueryCursor, Query
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class JSParser(BaseParser):
    """Parser for JavaScript-like languages.

    TypeScript reuses most of this implementation and only overrides the few
    syntax and classification differences that matter for the graph model.
    """

    # ==========================================
    # INIT
    # ==========================================
    def __init__(self, file_system):
        super().__init__(file_system)
        self._language = Language(tsjavascript.language())
        self._parser = Parser(self._language)
        self._imported_names = set()

        query_str = self._load_query("javascript.scm")
        if query_str:
            self._query = Query(self._language, query_str)

    # ==========================================
    # NODE PROCESSING
    # ==========================================
    def _process_nodes(self, tree):
        if not self._query:
            return

        self._imported_names = set()

        parts = self._module_name.split("/")
        self._module_name = self._build_module_hierarchy(parts, separator="/")

        self._register_node(
            {
                "id": self._module_name,
                "name": self._module_name,
                "type": "module",
                "is_exported": False,
                "ts_node": tree.root_node,
            }
        )

        matches = QueryCursor(self._query).matches(tree.root_node)
        self._handle_matched_nodes(matches)

    def _handle_matched_nodes(self, matches):
        """Iterate through all query matches and register graph nodes."""
        processed_ids = set()

        for _, match_dict in matches:
            for tag, nodes in match_dict.items():
                if tag.startswith("call.") or tag.startswith("ref."):
                    continue

                for node in nodes:
                    if node.id in processed_ids:
                        continue

                    name = self._get_node_name(node)
                    details = self._create_node_details(tag, node, name)

                    if not details:
                        continue

                    processed_ids.add(node.id)
                    details["id"] = f"{self._module_name}@{node.id}"
                    details["ts_node"] = node
                    details.setdefault("is_exported", self._is_exported(node))
                    details.setdefault("import_source", None)
                    details.setdefault("imported_names", [])

                    self._process_class_heritage(node, details)
                    self._register_node(details)

    def _process_class_heritage(self, node: Node, details: dict):
        """Extract inheritance and implementation data for classes and interfaces."""
        if details["type"] not in ("class", "abstractclass", "interface"):
            return

        details["heritage"] = []
        for child in node.children:
            if child.type in ("class_heritage", "extends_clause"):
                self._extract_heritage_types(child, "inherits", details["heritage"])
            elif child.type == "implements_clause":
                self._extract_heritage_types(child, "implements", details["heritage"])

    def _create_node_details(self, tag: str, node: Node, name: str) -> dict | None:
        tag_mapping = {
            "decl.class": "class",
            "decl.var_class": "class",
            "decl.abstractclass": "abstractclass",
            "decl.interface": "interface",
            "decl.function": "function",
            "decl.var_func": "function",
            "decl.method": "method",
            "decl.attribute": "attribute",
        }

        if tag in tag_mapping:
            details = {"name": name, "type": tag_mapping[tag]}

            # --- ÚJ: CC és Láthatóság ---
            if tag_mapping[tag] in ("function", "method"):
                details["CC"] = self._calculate_cyclomatic_complexity(node)

                # JS/TS láthatóság vizsgálat
                if name.startswith("#"):
                    visibility = "private"
                else:
                    # Biztonsági ellenőrzés: ha a node None, nem keresünk módosítókat
                    mods = []
                    if node:
                        mods = [
                            c.text.decode("utf8")
                            for c in node.children
                            if c.type == "accessibility_modifier"
                        ]

                    if "private" in mods:
                        visibility = "private"
                    elif "protected" in mods:
                        visibility = "protected"
                    else:
                        visibility = "public"

                details["visibility"] = visibility

            return details

        if tag == "decl.global_attr":
            if self._is_function_like_assignment(node):
                return None
            return {"name": name, "type": "attribute"}

        if tag == "import.stmt":
            return self._extract_es6_import(node)

        if tag.startswith("import.require"):
            return self._extract_require(node)

        return None

    # ==========================================
    # EDGE BUILDING
    # ==========================================
    def _build_edges(self):
        extra_nodes = []
        for node in self._collected_nodes:
            if node["type"] == "module":
                self._graph_nodes.append(node)
                continue

            if node["type"] == "attribute":
                parent_id = self._find_enclosing_class(node["ts_node"])
                if not parent_id:
                    parent_id = self._module_name
            else:
                parent = self._find_graph_parent(node)
                parent_id = parent["id"] if parent else self._module_name

            self._resolve_heritage_edges(node, extra_nodes)

            self._graph_edges.add((parent_id, node["id"], "contains"))
            self._graph_nodes.append(node)

        self._graph_nodes.extend(extra_nodes)

    def _resolve_heritage_edges(self, node: dict, extra_nodes: list):
        if node.get("type") in ("class", "abstractclass", "interface") and node.get(
            "heritage"
        ):
            for rel_type, heritage_name in node["heritage"]:
                target_id = self._find_class_by_name(heritage_name)

                if not target_id:
                    target_id = self._find_import_by_name(heritage_name)
                if not target_id:
                    target_id = self._ensure_external_node(heritage_name, extra_nodes)

                self._graph_edges.add((node["id"], target_id, rel_type))

    # ==========================================
    # CALLS & REFERENCES
    # ==========================================
    def _process_calls(self, tree):
        if not self._query:
            return

        matches = QueryCursor(self._query).matches(tree.root_node)

        for _, match_dict in matches:
            self._handle_single_call(match_dict)

    def _handle_single_call(self, match_dict: dict):
        expr_nodes = match_dict.get("call.expr") or match_dict.get("call.new")
        target_nodes = match_dict.get("call.target")
        receiver_nodes = match_dict.get("call.receiver")

        if not expr_nodes or not target_nodes:
            return

        expr_node = expr_nodes[0]
        target_name = target_nodes[0].text.decode("utf8")
        receiver_name = (
            receiver_nodes[0].text.decode("utf8") if receiver_nodes else None
        )
        caller_id = self._find_enclosing_caller(expr_node)

        is_new = expr_node.type == "new_expression"

        if is_new:
            target_id = f"UNRESOLVED_METHOD:constructor:{target_name}:UNKNOWN"
            self._graph_edges.add((caller_id, target_id, "calls"))
        else:
            self._add_unresolved_call(
                caller_id, target_name, receiver_name, arg_count=None, is_new=False
            )

    def _process_references(self, tree):
        if not self._query:
            return

        matches = QueryCursor(self._query).matches(tree.root_node)

        for _, match_dict in matches:
            ref_attr_nodes = match_dict.get("ref.attribute") or []
            ref_ident_nodes = match_dict.get("ref.identifier") or []

            self._handle_ref_attributes(ref_attr_nodes)
            self._handle_ref_identifiers(ref_ident_nodes)

    def _handle_ref_attributes(self, nodes: list):
        for node in nodes:
            target_name = node.text.decode("utf8")
            caller_id = self._find_enclosing_caller(node)
            class_id = self._find_enclosing_class(node)

            self._add_unresolved_reference(
                caller_id, class_id, target_name, receiver_name="this"
            )

    def _handle_ref_identifiers(self, nodes: list):
        for node in nodes:
            target_name = node.text.decode("utf8")
            caller_id = self._find_enclosing_caller(node)

            local_attr_id = self._find_node_by_name_and_type(
                target_name, ("attribute",)
            )

            if local_attr_id:
                edge = (caller_id, local_attr_id, "references")
                self._graph_edges.add(edge)
            elif target_name in getattr(self, "_imported_names", set()):
                self._add_unresolved_reference(
                    caller_id, None, target_name, receiver_name=None
                )

    # ==========================================
    # EXTRACTION UTILITIES
    # ==========================================
    def _extract_heritage_types(self, node: Node, rel_type: str, heritage_list: list):
        for item in node.children:
            if item.type in ("identifier", "type_identifier", "member_expression"):
                heritage_list.append((rel_type, item.text.decode("utf8")))
            elif item.type == "generic_type":
                base = item.child(0)
                if base:
                    heritage_list.append((rel_type, base.text.decode("utf8")))
            elif item.type in ("extends_clause", "class_heritage"):
                self._extract_heritage_types(item, "inherits", heritage_list)
            elif item.type == "implements_clause":
                self._extract_heritage_types(item, "implements", heritage_list)
            elif item.type == "type_list":
                self._extract_heritage_types(item, rel_type, heritage_list)

    def _extract_es6_import(self, node: Node) -> dict | None:
        """Parse ES6 imports, including namespace imports like `* as fs`."""
        source_node = node.child_by_field_name("source")
        if not source_node:
            return None

        source_text = source_node.text.decode("utf8")[1:-1]
        imported = []
        module_alias = None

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
                        module_alias = self._get_namespace_import_alias(sub)

        self._imported_names.update(imported)
        clause_text = ",".join(imported)
        display_name = module_alias or (
            f"{source_text}>{clause_text}" if clause_text else f"{source_text}>"
        )

        return {
            "name": display_name,
            "type": "import",
            "import_source": source_text,
            "imported_names": imported,
        }

    def _extract_require(self, node: Node) -> dict | None:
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

        imported_names = [accessed_property] if accessed_property else []
        self._imported_names.update(imported_names)
        clause_text = ",".join(imported_names)
        name = f"{source}>{clause_text}" if clause_text else f"{source}>"

        return {
            "name": name,
            "type": "import",
            "import_source": source,
            "imported_names": imported_names,
        }

    def _get_node_name(self, node: Node) -> str | None:
        if not node:
            return None

        if node.type in (
            "identifier",
            "property_identifier",
            "type_identifier",
            "private_property_identifier",
        ):
            text = node.text.decode("utf8").strip()
            return text or None

        if node.type == "member_expression":
            prop = node.child_by_field_name("property")
            if prop:
                text = prop.text.decode("utf8").strip()
                return text or None

        if node.type == "assignment_expression":
            left = node.child_by_field_name("left")
            if left:
                return self._get_node_name(left)

        if node.type in ("public_field_definition", "field_definition"):
            name_node = node.child_by_field_name("name") or node.child_by_field_name(
                "property"
            )
            if name_node:
                text = name_node.text.decode("utf8").strip()
                return text or None

        name_node = node.child_by_field_name("name")
        if name_node:
            text = name_node.text.decode("utf8").strip()
            return text or None

        for child in node.children:
            if child.type in (
                "identifier",
                "property_identifier",
                "type_identifier",
                "private_property_identifier",
            ):
                text = child.text.decode("utf8").strip()
                if text:
                    return text

        # Ne engedjünk át több soros / teljes kifejezéses fallback neveket.
        raw_text = node.text.decode("utf8").strip()
        if not raw_text:
            return None

        if "\n" in raw_text or len(raw_text) > 120:
            return f"anon_{node.type}_{node.id}"

        return raw_text

    def _get_import_name(self, node: Node) -> str | None:
        if node.type == "identifier":
            return node.text.decode("utf8")
        if node.type == "import_specifier":
            name_node = node.child_by_field_name("name")
            return name_node.text.decode("utf8") if name_node else None
        return None

    def _get_namespace_import_alias(self, node: Node) -> str | None:
        for child in node.children:
            if child.type == "identifier":
                return child.text.decode("utf8")
        return None

    def _is_exported(self, node: Node) -> bool:
        """Walk ancestor chain because exports may wrap declarations multiple levels deep."""
        current = node.parent
        while current:
            if current.type == "export_statement":
                return True
            # Stop once we leave the declaration subtree.
            if current.type in ("program", "statement_block", "class_body"):
                return False
            current = current.parent
        return False

    def _find_class_by_name(self, name: str) -> str | None:
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in (
                "class",
                "abstractclass",
                "interface",
            ):
                return node["id"]
        return None

    def _find_import_by_name(self, name: str) -> str | None:
        for node in self._collected_nodes:
            if node.get("type") == "import" and name in node.get("imported_names", []):
                return node["id"]
        return None

    def _is_function_like_assignment(self, node: Node) -> bool:
        parent = node.parent if node else None
        if parent and parent.type == "variable_declarator":
            value_node = parent.child_by_field_name("value")
            return bool(
                value_node
                and value_node.type
                in ("arrow_function", "function_expression", "class")
            )
        return False
