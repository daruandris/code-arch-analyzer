import tree_sitter_c_sharp as tscs
from tree_sitter import Language, Parser, Query, QueryCursor, Node
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class CSParser(BaseParser):
    """C# parser with namespace-aware IDs and overload-capable method names."""

    # ==========================================
    # INIT
    # ==========================================
    def __init__(self, file_system):
        super().__init__(file_system)
        self._language = Language(tscs.language())
        self._parser = Parser(self._language)

        query_str = self._load_query("cs.scm")
        if query_str:
            self._query = Query(self._language, query_str)

    # ==========================================
    # NODE PROCESSING
    # ==========================================
    def _process_nodes(self, tree):
        if not self._query:
            return

        self._module_name = self._determine_module_namespace(tree)

        matches = QueryCursor(self._query).matches(tree.root_node)
        self._handle_matched_nodes(matches)

        has_real_content = any(
            n.get("type") not in ("module", "import") for n in self._collected_nodes
        )
        if not has_real_content:
            self._collected_nodes.clear()

    def _determine_module_namespace(self, tree) -> str:
        """Determine the traditional or file-scoped namespace for the file."""
        ns_node = next(
            (
                c
                for c in tree.root_node.children
                if c.type
                in ("namespace_declaration", "file_scoped_namespace_declaration")
            ),
            None,
        )

        if ns_node:
            name_node = ns_node.child_by_field_name("name")
            ns_text = name_node.text.decode("utf8") if name_node else "unknown"
            parts = ns_text.split(".")
            return self._build_module_hierarchy(parts, separator=".", prefix="module_")

        dir_name = self._file_system.dirname(self._module_name)
        if dir_name and dir_name != ".":
            base_dir_parts = dir_name.replace("\\", "/").split("/")
            return self._build_module_hierarchy(base_dir_parts, separator="/")

        self._build_module_hierarchy(["root"], separator="", prefix="module_")
        return "module_root"

    def _handle_matched_nodes(self, matches):
        processed_ids = set()

        for _, match_dict in matches:
            for tag, nodes in match_dict.items():
                if (
                    tag.startswith("call.")
                    or tag.startswith("ref.")
                    or tag == "decl.package"
                ):
                    continue

                for node in nodes:
                    if node.id in processed_ids:
                        continue

                    details = self._create_node_details(tag, node)
                    if not details:
                        continue

                    processed_ids.add(node.id)
                    self._assign_cs_node_id_and_hierarchy(details, node)

    def _assign_cs_node_id_and_hierarchy(self, details: dict, node: Node):
        """Assign stable IDs while preserving local-function containment semantics."""
        parent_class_id = self._find_enclosing_class(node)
        base_prefix = (
            f"{parent_class_id}@" if parent_class_id else f"{self._module_name}@"
        )

        if details["type"] in ("class", "abstractclass", "interface"):
            if parent_class_id:
                fqn = f"{parent_class_id}.{details['name']}"
            else:
                mod_prefix = self._module_name.replace("module_", "")
                fqn = (
                    f"{mod_prefix}.{details['name']}"
                    if mod_prefix != "root"
                    else details["name"]
                )

            details["id"] = f"class_{fqn}"
            details["heritage"] = self._extract_heritage(node)

        elif details["type"] == "import":
            details["id"] = f"import_{details['import_source']}_{node.id}"
            details["module_id"] = self._module_name

        else:
            p_count = (
                f"_{details['param_count']}args" if "param_count" in details else ""
            )
            details["id"] = f"{base_prefix}{details['type']}_{details['name']}{p_count}"

        details["ts_node"] = node
        details.setdefault("is_exported", "public" in self._get_modifiers(node))
        details.setdefault("imported_names", [])

        self._register_node(details)

    def _create_node_details(self, tag: str, node: Node) -> dict | None:
        if tag == "decl.class":
            name_node = node.child_by_field_name("name")
            name = (
                name_node.text.decode("utf8") if name_node else f"AnonClass${node.id}"
            )
            is_abstract = "abstract" in self._get_modifiers(node)
            return {
                "name": name,
                "label": name,
                "type": "abstractclass" if is_abstract else "class",
            }

        if tag == "decl.interface":
            name_node = node.child_by_field_name("name")
            name = (
                name_node.text.decode("utf8") if name_node else f"Interface${node.id}"
            )
            return {"name": name, "label": name, "type": "interface"}

        if tag == "decl.method":
            name_node = node.child_by_field_name("name")
            base_name = (
                name_node.text.decode("utf8") if name_node else f"method${node.id}"
            )
            sig = self._get_method_signature(node)
            param_count = len(sig.split(",")) if sig else 0
            node_type = (
                "function" if node.type == "local_function_statement" else "method"
            )

            # --- ÚJ: CC és Láthatóság ---
            cc = self._calculate_cyclomatic_complexity(node)
            mods = self._get_modifiers(node)

            visibility = "private"  # Alapértelmezett osztálytagon belül
            if "public" in mods:
                visibility = "public"
            elif "protected" in mods:
                visibility = "protected"
            elif "internal" in mods:
                visibility = "internal"
            elif "private" in mods:
                visibility = "private"

            return {
                "name": base_name,
                "label": base_name,
                "type": node_type,
                "param_count": param_count,
                "CC": cc,
                "visibility": visibility,
            }

        if tag == "decl.constructor":
            name_node = node.child_by_field_name("name")
            base_name = name_node.text.decode("utf8") if name_node else "<init>"
            sig = self._get_method_signature(node)
            param_count = len(sig.split(",")) if sig else 0

            # --- ÚJ: CC és Láthatóság ---
            cc = self._calculate_cyclomatic_complexity(node)
            mods = self._get_modifiers(node)

            visibility = "private"
            if "public" in mods:
                visibility = "public"
            elif "protected" in mods:
                visibility = "protected"
            elif "internal" in mods:
                visibility = "internal"

            return {
                "name": "<init>",
                "label": base_name,
                "type": "method",
                "param_count": param_count,
                "CC": cc,
                "visibility": visibility,
            }

        if tag == "decl.attribute":
            # Events are treated as attribute-like architectural members for now.
            if node.type in ("field_declaration", "event_field_declaration"):
                name = self._extract_variable_name_from_declaration(node)
                if name:
                    return {"name": name, "label": name, "type": "attribute"}
            if node.type == "event_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = name_node.text.decode("utf8")
                    return {"name": name, "label": name, "type": "attribute"}
            if node.type == "property_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = name_node.text.decode("utf8")
                    return {"name": name, "label": name, "type": "attribute"}
            if node.type == "enum_member_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = name_node.text.decode("utf8")
                    return {"name": name, "label": name, "type": "attribute"}
            name = (
                self._extract_variable_name_from_declaration(node) or f"attr${node.id}"
            )
            return {"name": name, "label": name, "type": "attribute"}

        if tag == "import.stmt":
            name_node = node.child_by_field_name("name")
            if not name_node:
                candidates = [
                    c
                    for c in node.children
                    if c.type in ("identifier", "qualified_name")
                ]
                if candidates:
                    name_node = candidates[-1]

            if name_node:
                source = name_node.text.decode("utf8").strip()
                return {
                    "name": source,
                    "label": source,
                    "type": "import",
                    "import_source": source,
                    "imported_names": [],
                }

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

            if node["type"] == "function":
                parent = self._find_graph_parent(node)
                parent_id = parent["id"] if parent else self._module_name
            else:
                parent = self._find_graph_parent(node)
                parent_id = parent["id"] if parent else self._module_name

            if node.get("type") in ("class", "abstractclass", "interface") and node.get(
                "heritage"
            ):
                for rel_type, heritage_name in node["heritage"]:
                    target_id = self._find_class_by_name(heritage_name)

                    if target_id:
                        target_node = next(
                            (n for n in self._collected_nodes if n["id"] == target_id),
                            None,
                        )
                        if (
                            target_node
                            and target_node["type"] == "interface"
                            and node.get("type") != "interface"
                        ):
                            rel_type = "implements"
                    else:
                        target_id = self._ensure_external_node(
                            heritage_name, extra_nodes
                        )

                    self._graph_edges.add((node["id"], target_id, rel_type))

            self._graph_edges.add((parent_id, node["id"], "contains"))
            self._graph_nodes.append(node)

        self._graph_nodes.extend(extra_nodes)

    # ==========================================
    # CALLS & REFERENCES
    # ==========================================
    def _process_calls(self, tree):
        if not self._query:
            return

        matches = QueryCursor(self._query).matches(tree.root_node)

        for _, match_dict in matches:
            expr_nodes = match_dict.get("call.expr") or match_dict.get("call.new")
            target_nodes = match_dict.get("call.target")

            if not expr_nodes or not target_nodes:
                continue

            self._handle_single_call(expr_nodes[0], target_nodes[0])

    def _handle_single_call(self, expr_node: Node, target_node: Node):
        target_name = target_node.text.decode("utf8").split("<")[0]
        caller_id = self._find_enclosing_caller(expr_node)
        is_new = expr_node.type == "object_creation_expression"

        arg_count = 0
        args_node = expr_node.child_by_field_name("arguments")
        if not args_node:
            args_node = next(
                (c for c in expr_node.children if c.type == "argument_list"), None
            )

        if args_node:
            arg_count = sum(
                1 for c in args_node.children if c.is_named or c.type == "argument"
            )

        receiver_name = None
        if expr_node.type == "invocation_expression":
            func_node = expr_node.child_by_field_name("function")
            if not func_node and len(expr_node.children) > 0:
                func_node = expr_node.children[0]

            if func_node and func_node.type == "member_access_expression":
                obj_node = func_node.child_by_field_name("expression")
                if not obj_node and len(func_node.children) > 0:
                    obj_node = func_node.children[0]
                if obj_node:
                    receiver_name = obj_node.text.decode("utf8")

        self._add_unresolved_call(
            caller_id, target_name, receiver_name, arg_count, is_new
        )

    def _process_references(self, tree):
        if not self._query:
            return

        matches = QueryCursor(self._query).matches(tree.root_node)

        for _, match_dict in matches:
            if "ref.expr" in match_dict:
                self._handle_ref_expr_nodes(match_dict["ref.expr"])
            if "ref.bare" in match_dict:
                self._handle_ref_bare_nodes(match_dict["ref.bare"])

    def _handle_ref_expr_nodes(self, nodes):
        for node in nodes:
            if self._is_actually_call(node):
                continue

            name_node = node.child_by_field_name("name")
            if not name_node:
                continue

            target_name = name_node.text.decode("utf8")
            obj_node = node.child_by_field_name("expression")
            receiver = obj_node.text.decode("utf8") if obj_node else None

            caller_id = self._find_enclosing_caller(node)
            class_id = self._find_enclosing_class(node)

            # Some C# member access nodes inside properties/local functions are not
            # direct descendants of the class declaration in the temporary TS-node
            # mapping. In that case we recover the class from the caller ID so that
            # `this.Id` still resolves to the concrete class property instead of
            # falling back to a global/interface-level attribute lookup.
            if not class_id and caller_id and "@" in caller_id:
                candidate_class = caller_id.split("@", maxsplit=1)[0]
                if candidate_class.startswith("class_"):
                    class_id = candidate_class

            self._add_unresolved_reference(caller_id, class_id, target_name, receiver)

    def _handle_ref_bare_nodes(self, nodes):
        ignore_parents = (
            "property_declaration",
            "method_declaration",
            "class_declaration",
            "struct_declaration",
            "record_declaration",
            "interface_declaration",
            "namespace_declaration",
            "parameter",
        )

        for node in nodes:
            if node.parent and node.parent.type == "member_access_expression":
                continue
            if node.parent and node.parent.type in ignore_parents:
                continue
            if node.parent and node.parent.type == "variable_declarator":
                name_node = node.parent.child_by_field_name("name")
                if name_node is node:
                    continue

            target_name = node.text.decode("utf8")
            class_id = self._find_enclosing_class(node)

            if class_id and self._is_known_attribute(class_id, target_name):
                caller_id = self._find_enclosing_caller(node)
                self._add_unresolved_reference(
                    caller_id, class_id, target_name, receiver_name="this"
                )

    # ==========================================
    # POST PROCESSING
    # ==========================================
    def post_process(self, graph_builder):
        nodes = graph_builder.get_nodes()
        edges = graph_builder.get_edges()

        merge_map, nodes_to_remove = self._compute_merge_map(nodes)

        if nodes_to_remove:
            new_nodes = [n for n in nodes if n["id"] not in nodes_to_remove]
            graph_builder.set_nodes(new_nodes)

        interface_ids = {n["id"] for n in nodes if n.get("type") == "interface"}
        new_edges = []

        for src, trg, label, weight in edges:
            new_src = merge_map.get(src, src)
            new_trg = merge_map.get(trg, trg)

            # Kikeressük a forrás node-ot, hogy lássuk a típusát
            src_node = next((n for n in nodes if n["id"] == new_src), {})

            # Csak akkor lesz implements, ha a forrás NEM interface
            if (
                label == "inherits"
                and new_trg in interface_ids
                and src_node.get("type") != "interface"
            ):
                label = "implements"

            if new_src == new_trg and label == "imports":
                continue

            new_edges.append((new_src, new_trg, label, weight))

        unique_edges = list(dict.fromkeys(new_edges))
        graph_builder.set_edges(unique_edges)

    def _compute_merge_map(self, nodes: list) -> tuple:
        real_class_nodes = {
            n["name"]: n["id"]
            for n in nodes
            if n.get("type") in ("class", "abstractclass", "interface")
        }
        real_modules = {n["name"]: n["id"] for n in nodes if n.get("type") == "module"}

        merge_map = {}
        nodes_to_remove = set()

        for node in nodes:
            node_type = node.get("type")
            if node_type == "extclass":
                real_name = node.get("name")
                if real_name in real_class_nodes:
                    merge_map[node["id"]] = real_class_nodes[real_name]
                    nodes_to_remove.add(node["id"])
            elif node_type == "extmodule":
                real_name = node.get("name")
                if real_name in real_modules:
                    merge_map[node["id"]] = real_modules[real_name]
                    nodes_to_remove.add(node["id"])

        return merge_map, nodes_to_remove

    # ==========================================
    # UTILITIES
    # ==========================================
    def _find_class_by_name(self, name: str) -> str | None:
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in (
                "class",
                "abstractclass",
                "interface",
            ):
                return node["id"]
        return None

    def _get_modifiers(self, node: Node) -> list:
        return [
            child.text.decode("utf8")
            for child in node.children
            if child.type == "modifier"
        ]

    def _get_method_signature(self, node: Node) -> str:
        params_node = node.child_by_field_name("parameters")
        if not params_node:
            return ""

        param_types = []
        for child in params_node.children:
            if child.type == "parameter":
                type_node = child.child_by_field_name("type")
                if type_node:
                    param_types.append(type_node.text.decode("utf8"))

        return ",".join(param_types)

    def _extract_heritage(self, node: Node) -> list:
        heritage = []
        base_list_node = next((c for c in node.children if c.type == "base_list"), None)

        if base_list_node:
            for child in base_list_node.children:
                if child.is_named:
                    text = child.text.decode("utf8").split("<")[0].strip()
                    heritage.append(("inherits", text))

        return heritage

    def _is_actually_call(self, ts_node: Node) -> bool:
        p = ts_node.parent
        if p and p.type == "invocation_expression":
            return p.child_by_field_name("function") == ts_node
        return False

    def _add_unresolved_call(
        self,
        caller_id: str,
        target_name: str,
        receiver_name: str,
        arg_count: int | None = None,
        is_new: bool = False,
    ):
        """Handle C# implicit `this` calls and overload-aware unresolved IDs."""
        self_keywords = ("this", "self")
        super_keywords = ("super", "base")
        arg_str = str(arg_count) if arg_count is not None else "UNKNOWN"

        if is_new:
            target_id = f"UNRESOLVED_METHOD:<init>:{target_name}:{arg_str}"
        elif receiver_name in super_keywords:
            target_id = f"UNRESOLVED_SUPER:{target_name}:{caller_id}:{arg_str}"
        elif receiver_name in self_keywords:
            target_id = f"UNRESOLVED_THIS:{target_name}:{caller_id}:{arg_str}"
        elif receiver_name:
            target_id = f"UNRESOLVED_METHOD:{target_name}:{receiver_name}:{arg_str}"
        else:
            class_id = (
                caller_id.split("@", maxsplit=1)[0]
                if caller_id and "@" in caller_id
                else None
            )

            if class_id and class_id.startswith("class_"):
                target_id = f"UNRESOLVED_THIS:{target_name}:{caller_id}:{arg_str}"
            else:
                target_id = f"UNRESOLVED_FUNC:{target_name}:UNKNOWN:{arg_str}"

        self._graph_edges.add((caller_id, target_id, "calls"))

    def _extract_variable_name_from_declaration(self, node: Node) -> str | None:
        """Extract the first declared variable/event name from a declaration node."""
        if not node:
            return None

        if node.type == "event_declaration":
            name_node = node.child_by_field_name("name")
            return name_node.text.decode("utf8") if name_node else None

        for child in node.children:
            if child.type == "variable_declaration":
                for decl_child in child.children:
                    if decl_child.type == "variable_declarator":
                        name_node = decl_child.child_by_field_name("name")
                        if name_node:
                            return name_node.text.decode("utf8")
            if child.type == "variable_declarator":
                name_node = child.child_by_field_name("name")
                if name_node:
                    return name_node.text.decode("utf8")

        return None
