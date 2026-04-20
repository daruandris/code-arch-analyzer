import tree_sitter_java as tsjava
from tree_sitter import Language, Parser, Query, QueryCursor, Node
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class JAVAParser(BaseParser):
    # ==========================================
    # INIT
    # ==========================================
    def __init__(self, file_system):
        super().__init__(file_system)
        self._language = Language(tsjava.language())
        self._parser = Parser(self._language)

        query_str = self._load_query("java.scm")
        if query_str:
            self._query = Query(self._language, query_str)

    # ==========================================
    # NODE PROCESSING & HIERARCHY
    # ==========================================
    def _process_nodes(self, tree):
        if not self._query:
            return

        self._determine_java_module_hierarchy(tree)

        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        self._handle_matched_nodes(matches)

    def _determine_java_module_hierarchy(self, tree):
        """Calculates the module hierarchy based on Java package declarations and physical directory."""
        pkg_node = next(
            (c for c in tree.root_node.children if c.type == "package_declaration"),
            None,
        )

        dir_name = self._file_system.dirname(self._module_name)
        base_dir_parts = []

        # 1. Determine base directory (everything above the package path)
        if dir_name and dir_name != ".":
            if pkg_node:
                pkg_text = (
                    pkg_node.text.decode("utf8")
                    .replace("package", "")
                    .replace(";", "")
                    .strip()
                )
                pkg_path = pkg_text.replace(".", "/")

                # If physical path perfectly mirrors the package (e.g., src/com/cc -> com/cc)
                if dir_name.replace("\\", "/").endswith(pkg_path):
                    base_dir = dir_name[: -len(pkg_path)].rstrip("/")
                    if base_dir:
                        base_dir_parts = base_dir.split("/")
                else:
                    base_dir_parts = dir_name.split("/")
            else:
                base_dir_parts = dir_name.split("/")

        # 2. Build base directory modules
        parent_mod = (
            self._build_module_hierarchy(base_dir_parts, separator="/")
            if base_dir_parts
            else None
        )

        # 3. Build package modules (Appended below the base directory)
        if pkg_node:
            pkg_text = (
                pkg_node.text.decode("utf8")
                .replace("package", "")
                .replace(";", "")
                .strip()
            )
            parts = pkg_text.split(".")
            prefix = f"{parent_mod}/module_" if parent_mod else "module_"

            self._module_name = self._build_module_hierarchy(
                parts, separator=".", prefix=prefix, start_parent_id=parent_mod
            )
        elif not base_dir_parts:
            self._module_name = "module_root"
            self._build_module_hierarchy(["root"], separator="", prefix="module_")
        else:
            self._module_name = parent_mod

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
                    self._assign_java_node_id_and_heritage(details, node)

    def _assign_java_node_id_and_heritage(self, details: dict, node: Node):
        """Calculates FQN, ID, and extracts heritage based on the Java context."""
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
            name = node.child_by_field_name("name").text.decode("utf8")
            is_abstract = "abstract" in self._get_modifiers(node)
            return {
                "name": name,
                "label": name,
                "type": "abstractclass" if is_abstract else "class",
            }

        elif tag == "decl.interface":
            name = node.child_by_field_name("name").text.decode("utf8")
            return {"name": name, "label": name, "type": "interface"}

        elif tag == "decl.anon_class":
            return {
                "name": f"AnonClass${node.id}",
                "label": "AnonClass",
                "type": "class",
            }

        elif tag == "decl.method":
            name_node = node.child_by_field_name("name")
            base_name = (
                name_node.text.decode("utf8") if name_node else f"method${node.id}"
            )
            sig = self._get_method_signature(node)
            param_count = len(sig.split(",")) if sig else 0

            # --- ÚJ: CC és Láthatóság ---
            cc = self._calculate_cyclomatic_complexity(node)
            mods = self._get_modifiers(node)
            visibility = (
                "private"
                if "private" in mods
                else "protected"
                if "protected" in mods
                else "public"
            )

            return {
                "name": base_name,
                "label": base_name,
                "type": "method",
                "param_count": param_count,
                "signature": sig,
                "CC": cc,
                "visibility": visibility,
            }

        elif tag == "decl.constructor":
            name_node = node.child_by_field_name("name")
            base_name = name_node.text.decode("utf8") if name_node else "<init>"
            sig = self._get_method_signature(node)
            param_count = len(sig.split(",")) if sig else 0

            # --- ÚJ: CC és Láthatóság ---
            cc = self._calculate_cyclomatic_complexity(node)
            mods = self._get_modifiers(node)
            visibility = (
                "private"
                if "private" in mods
                else "protected"
                if "protected" in mods
                else "public"
            )

            return {
                "name": "<init>",
                "label": base_name,
                "type": "method",
                "param_count": param_count,
                "CC": cc,
                "visibility": visibility,
            }

        elif tag == "decl.lambda":
            return {"name": f"lambda${node.id}", "label": "lambda", "type": "method"}

        elif tag == "decl.clinit":
            return {"name": "<clinit>", "label": "<clinit>", "type": "method"}

        elif tag == "decl.attribute":
            name = node.text.decode("utf8")
            return {"name": name, "label": name, "type": "attribute"}

        elif tag == "import.stmt":
            source = (
                node.text.decode("utf8")
                .replace("import ", "")
                .replace("static ", "")
                .replace(";", "")
                .strip()
            )

            if source.endswith(".*"):
                mod_name = source[:-2]
                return {
                    "name": source,
                    "label": source,
                    "type": "import",
                    "import_source": mod_name,
                    "imported_names": [],
                }
            else:
                parts = source.split(".")
                class_name = parts[-1]
                mod_name = ".".join(parts[:-1]) if len(parts) > 1 else source
                return {
                    "name": source,
                    "label": source,
                    "type": "import",
                    "import_source": mod_name,
                    "imported_names": [class_name],
                }

        return None

    # ==========================================
    # UTILITIES
    # ==========================================
    def _get_modifiers(self, node: Node) -> list:
        return [
            m.text.decode("utf8")
            for child in node.children
            if child.type == "modifiers"
            for m in child.children
        ]

    def _get_method_signature(self, node: Node) -> str:
        params_node = node.child_by_field_name("parameters")
        if not params_node:
            return ""

        param_types = [
            child.child_by_field_name("type").text.decode("utf8")
            for child in params_node.children
            if child.type in ("formal_parameter", "receiver_parameter")
            and child.child_by_field_name("type")
        ]
        return ",".join(param_types)

    def _extract_heritage(self, node: Node) -> list:
        """Extract Java inheritance while preserving interface-extends-interface as `inherits`."""
        heritage = []

        if node.type == "object_creation_expression":
            type_node = node.child_by_field_name("type")
            if type_node:
                text = type_node.text.decode("utf8").split("<")[0].strip()
                heritage.append(("implements", text))
            return heritage

        superclass_node = node.child_by_field_name("superclass")
        if superclass_node:
            for child in superclass_node.children:
                if child.is_named:
                    text = child.text.decode("utf8").split("<")[0].strip()
                    heritage.append(("inherits", text))
                    break

        interfaces_node = node.child_by_field_name("interfaces")
        if not interfaces_node:
            interfaces_node = next(
                (
                    child
                    for child in node.children
                    if child.type
                    in (
                        "super_interfaces",
                        "extends_interfaces",
                        "implements_interfaces",
                    )
                ),
                None,
            )
        if interfaces_node:
            rel_type = (
                "inherits" if node.type == "interface_declaration" else "implements"
            )
            for child in interfaces_node.children:
                if child.type == "type_list":
                    for type_node in child.children:
                        if type_node.is_named:
                            text = type_node.text.decode("utf8").split("<")[0].strip()
                            heritage.append((rel_type, text))
                elif child.is_named:
                    text = child.text.decode("utf8").split("<")[0].strip()
                    if text and text not in ("extends", "implements"):
                        heritage.append((rel_type, text))

        return heritage

    def _find_class_by_name(self, name: str) -> str | None:
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in (
                "class",
                "abstractclass",
                "interface",
            ):
                return node["id"]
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

            parent = self._find_graph_parent(node)
            parent_id = parent["id"] if parent else self._module_name

            if node.get("type") in ("class", "abstractclass", "interface") and node.get(
                "heritage"
            ):
                for rel_type, heritage_name in node["heritage"]:
                    target_id = self._find_class_by_name(heritage_name)
                    if not target_id:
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

        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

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
        if args_node:
            arg_count = sum(1 for c in args_node.children if c.is_named)

        receiver_name = None
        if expr_node.type == "method_invocation":
            obj_node = expr_node.child_by_field_name("object")
            if obj_node:
                receiver_name = obj_node.text.decode("utf8")

        self._add_unresolved_call(
            caller_id, target_name, receiver_name, arg_count, is_new
        )

    def _process_references(self, tree):
        if not self._query:
            return

        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for _, match_dict in matches:
            if "ref.expr" in match_dict:
                self._handle_ref_expr_nodes(match_dict["ref.expr"])
            if "ref.bare" in match_dict:
                self._handle_ref_bare_nodes(match_dict["ref.bare"])

    def _handle_ref_expr_nodes(self, nodes):
        for node in nodes:
            target_name = node.child_by_field_name("field").text.decode("utf8")
            obj_node = node.child_by_field_name("object")
            receiver = obj_node.text.decode("utf8") if obj_node else None

            caller_id = self._find_enclosing_caller(node)
            class_id = self._find_enclosing_class(node)

            self._add_unresolved_reference(caller_id, class_id, target_name, receiver)

    def _handle_ref_bare_nodes(self, nodes):
        for node in nodes:
            if node.parent and node.parent.type == "field_access":
                continue

            target_name = node.text.decode("utf8")
            class_id = self._find_enclosing_class(node)

            if class_id and self._is_known_attribute(class_id, target_name):
                caller_id = self._find_enclosing_caller(node)
                self._add_unresolved_reference(
                    caller_id, class_id, target_name, receiver_name="this"
                )

    def _add_unresolved_call(
        self,
        caller_id: str,
        target_name: str,
        receiver_name: str,
        arg_count: int | None = None,
        is_new: bool = False,
    ):
        """Overrides BaseParser's behavior to handle Java's implicit 'this' and 'super' resolution."""
        self_keywords = ("this", "super")
        arg_str = str(arg_count) if arg_count is not None else "UNKNOWN"

        if is_new:
            target_id = f"UNRESOLVED_METHOD:<init>:{target_name}:{arg_str}"
        elif receiver_name in self_keywords:
            if receiver_name == "super":
                target_id = f"UNRESOLVED_SUPER:{target_name}:{caller_id}:{arg_str}"
            else:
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

    def post_process(self, graph_builder):
        """Normalize Java interface heritage after the global graph has been built.

        Raw parsing already marks interface `extends` as `inherits`, but later graph
        phases may still leave an `implements` edge between two interface nodes.
        This pass canonicalises the final graph so interface-to-interface relations
        always use `inherits`.
        """
        nodes = {n["id"]: n for n in graph_builder.get_nodes()}
        new_edges = []
        changed = False
        for src, trg, label, weight in graph_builder.get_edges():
            src_type = nodes.get(src, {}).get("type")
            trg_type = nodes.get(trg, {}).get("type")
            if (
                label == "implements"
                and src_type == "interface"
                and trg_type == "interface"
            ):
                label = "inherits"
                changed = True
            new_edges.append((src, trg, label, weight))
        if changed:
            graph_builder.set_edges(new_edges)
