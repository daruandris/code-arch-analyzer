import os
import tree_sitter_cpp as tscpp
from tree_sitter import Language, Parser, Query, QueryCursor
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class CPPParser(BaseParser):
    # ==========================================
    # INIT
    # ==========================================
    def __init__(self, file_system):
        super().__init__(file_system)
        self._language = Language(tscpp.language())
        self._parser = Parser(self._language)

        query_str = self._load_query("cpp.scm")
        if query_str:
            self._query = Query(self._language, query_str)

    def _custom_pre_edges(self):
        """Normalize overload IDs before edge construction starts."""
        self._resolve_overloads()

    # ==========================================
    # SCOPE & NAME UTILITIES
    # ==========================================
    def _get_parent_scopes(self, ts_node):
        if ts_node is None:
            return []
        scopes = []
        if ts_node.type == "function_definition":
            decl = ts_node.child_by_field_name("declarator")
            if decl and decl.type == "function_declarator":
                inner_decl = decl.child_by_field_name("declarator")
                if inner_decl and inner_decl.type == "qualified_identifier":
                    scope_node = inner_decl.child_by_field_name("scope")
                    if scope_node:
                        scopes.append(
                            {"name": scope_node.text.decode("utf8"), "type": "class"}
                        )

        current = ts_node.parent
        while current:
            if current.type in ("class_specifier", "struct_specifier"):
                name_node = current.child_by_field_name("name")
                if name_node:
                    scopes.insert(
                        0, {"name": name_node.text.decode("utf8"), "type": "class"}
                    )
            elif current.type == "namespace_definition":
                name_node = current.child_by_field_name("name")
                if name_node:
                    scopes.insert(
                        0, {"name": name_node.text.decode("utf8"), "type": "namespace"}
                    )
            current = current.parent

        return scopes

    def _get_class_scope(self, ts_node):
        scopes = self._get_parent_scopes(ts_node)
        return "::".join(s["name"] for s in scopes) if scopes else None

    def _get_node_name(self, node):
        if not node:
            return "unknown"

        if node.type in ("class_specifier", "struct_specifier"):
            name_node = node.child_by_field_name("name")
            return name_node.text.decode("utf8") if name_node else "unknown"

        if node.type in ("function_definition", "field_declaration", "declaration"):
            decl = node.child_by_field_name("declarator")
            found_name = self._find_declarator_name(decl)
            if found_name:
                return found_name

        return node.text.decode("utf8")

    def _find_declarator_name(self, n):
        """Recursive helper extracted from _get_node_name to avoid nested functions."""
        if not n:
            return None

        if n.type in ("identifier", "field_identifier", "destructor_name"):
            return n.text.decode("utf8")

        if n.type == "qualified_identifier":
            name_node = n.child_by_field_name("name")
            return name_node.text.decode("utf8") if name_node else n.text.decode("utf8")

        inner = n.child_by_field_name("declarator")
        if inner:
            return self._find_declarator_name(inner)

        return None

    def _get_cpp_visibility(self, ts_node) -> str:
        """Kikeresi a C++ specifikus láthatósági blokkot (public:, private:, protected:)."""
        current = ts_node.prev_sibling
        while current:
            if current.type == "access_specifier":
                return current.text.decode("utf8").replace(":", "").strip()
            current = current.prev_sibling

        # Ha nem találtunk specifikátort, a szülő típusa dönt
        parent = ts_node.parent
        if parent and parent.type == "field_declaration_list":
            class_node = parent.parent
            if class_node and class_node.type == "struct_specifier":
                return "public"  # C++ struct alapból public
            return "private"  # C++ class alapból private

        return "public"  # Globális függvények

    # ==========================================
    # NODE PROCESSING
    # ==========================================
    def _process_nodes(self, tree):
        if not self._query:
            return

        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)
        processed_ids = set()

        parts = self._module_name.split("/")
        self._module_name = self._build_module_hierarchy(parts, separator="/")

        for _, match_dict in matches:
            for tag, nodes in match_dict.items():
                if tag.startswith("call.") or tag.startswith("ref."):
                    continue

                for node in nodes:
                    if node.id in processed_ids:
                        continue

                    self._handle_matched_node(tag, node, processed_ids)

    def _handle_matched_node(self, tag: str, node, processed_ids: set):
        """Processes a single matched TS node and extracts its details for the graph."""
        name = self._get_node_name(node)
        details = self._create_node_details(tag, node, name)

        if not details:
            return

        processed_ids.add(node.id)
        class_scope = self._get_class_scope(node)
        fqn = f"{class_scope}::{name}" if class_scope else name

        details["label"] = name
        if details["type"] in ("class", "function"):
            details["name"] = fqn

        if details["type"] == "class":
            details["type"] = self._determine_class_type(node)

        self._assign_node_id(details, node, fqn, class_scope, name)

        details["ts_node"] = node
        details.setdefault("is_exported", True)

        if details["type"] in ("class", "abstractclass", "interface"):
            details["heritage"] = self._extract_cpp_heritage(node)
        elif details["type"] == "import":
            details.setdefault("imported_names", [])

        self._register_node(details)

    def _assign_node_id(
        self, details: dict, node, fqn: str, class_scope: str | None, name: str
    ):
        """Calculates and assigns the correct ID format based on node type and scope."""
        if details["type"] in ("class", "abstractclass", "interface"):
            details["id"] = f"class_{fqn}"
        elif details["type"] == "import":
            details["id"] = f"import_{details['import_source']}_{node.id}"
        elif details["type"] in ("method", "attribute"):
            if class_scope:
                # Check if we are truly inside a class, or just inside a namespace
                scopes = self._get_parent_scopes(node)
                is_in_class = any(s["type"] == "class" for s in scopes)

                if is_in_class:
                    details["id"] = f"class_{class_scope}@{details['type']}_{name}"
                else:
                    # If it's only in a namespace, it belongs to the namespace module
                    ns_module_id = f"module_{class_scope}"
                    details["id"] = f"{ns_module_id}@{details['type']}_{name}"
            else:
                details["id"] = f"{self._module_name}@{details['type']}_{name}"
        else:
            details["id"] = f"{self._module_name}@{details['type']}_{fqn}"

    def _create_node_details(self, tag, node, name):
        mapping = {
            "decl.class": "class",
            "decl.function": "function",
            "decl.method": "method",
            "decl.attribute": "attribute",
            "decl.global_attr": "attribute",
        }

        if tag in mapping:
            if (
                tag == "decl.global_attr"
                and not self._is_global_or_namespace_declaration(node)
            ):
                return None
            details = {"name": name, "type": mapping[tag]}

            # --- ÚJ: CC és Láthatóság függvényekre/metódusokra ---
            if mapping[tag] in ("function", "method"):
                details["CC"] = self._calculate_cyclomatic_complexity(node)
                details["visibility"] = self._get_cpp_visibility(node)

            return details

        if tag == "import.stmt":
            path_node = node.child_by_field_name("path")
            if path_node:
                source = path_node.text.decode("utf8").strip('<>"')
                return {
                    "name": source,
                    "type": "import",
                    "import_source": source,
                    "imported_names": [],
                }
        return None

    def _is_global_or_namespace_declaration(self, ts_node) -> bool:
        """Return True only for declarations that belong to file or namespace scope.

        C and C++ surface many declarations through the same grammar nodes. This
        guard prevents local variables and class members from being emitted as
        module-level attributes when we capture generic declarations in queries.
        """
        current = ts_node.parent
        while current:
            if current.type in (
                "function_definition",
                "compound_statement",
                "parameter_list",
                "if_statement",
                "for_statement",
                "while_statement",
                "switch_statement",
            ):
                return False
            if current.type in ("class_specifier", "struct_specifier"):
                return False
            current = current.parent
        return True

    def _determine_class_type(self, ts_node) -> str:
        body = ts_node.child_by_field_name("body")
        if not body:
            return "class"

        has_pure_virtual, has_regular_method, has_attribute = False, False, False

        for child in body.children:
            if child.type == "field_declaration":
                decl = child.child_by_field_name("declarator")
                if decl and decl.type == "function_declarator":
                    text = child.text.decode("utf8").replace(" ", "")
                    if "=0;" in text:
                        has_pure_virtual = True
                    elif "~" not in text:
                        has_regular_method = True
                else:
                    has_attribute = True
            elif child.type == "function_definition":
                if "~" not in child.text.decode("utf8"):
                    has_regular_method = True
            elif child.type == "declaration":
                text = child.text.decode("utf8")
                if "using" not in text and "typedef" not in text:
                    has_attribute = True

        if has_pure_virtual:
            if not has_regular_method and not has_attribute:
                return "interface"
            return "abstractclass"

        return "class"

    def _extract_cpp_heritage(self, node) -> list:
        heritage = []
        for child in node.children:
            if child.type == "base_class_clause":
                for sub in child.children:
                    if "identifier" in sub.type or sub.type == "template_type":
                        text = sub.text.decode("utf8")
                        if "<" in text:
                            text = text[: text.find("<")]
                        heritage.append(("inherits", text.strip()))
        return heritage

    def _resolve_overloads(self):
        """Append parameter count to method/function IDs to disambiguate overloads.

        The parser initially creates IDs before it knows whether another function
        with the same base name exists in the same scope. Once all nodes were
        collected we rewrite only the conflicting IDs and then rebuild the base
        parser's lookup indexes so later parent/self resolution does not keep
        stale references.
        """
        id_map = {}
        changed_ids = False

        for node in self._collected_nodes:
            if node["type"] in ("method", "function"):
                id_map.setdefault(node["id"], []).append(node)

        for base_id, nodes in id_map.items():
            if len(nodes) <= 1:
                continue

            for i, node in enumerate(nodes):
                ts_node = node.get("ts_node")
                param_count = 0

                if ts_node:
                    param_list = None
                    decl = ts_node.child_by_field_name("declarator")
                    while decl and not param_list:
                        for child in decl.children:
                            if child.type == "parameter_list":
                                param_list = child
                                break
                        decl = decl.child_by_field_name("declarator") if decl else None

                    if param_list:
                        param_count = sum(
                            1
                            for c in param_list.children
                            if c.type
                            in (
                                "parameter_declaration",
                                "optional_parameter_declaration",
                            )
                        )

                node["param_count"] = param_count
                new_id = f"{base_id}_{param_count}args_{i}"
                if new_id != node["id"]:
                    node["id"] = new_id
                    changed_ids = True

        if changed_ids:
            self._rebuild_node_indexes()

    # ==========================================
    # EDGE BUILDING
    # ==========================================
    def _build_edges(self):
        extra_nodes = []
        namespaces_created = set()

        file_module_needed = self._check_if_file_module_needed()
        file_alias_id = self._determine_file_alias(file_module_needed)

        for node in self._collected_nodes:
            self._route_node_edges(
                node, file_module_needed, file_alias_id, namespaces_created, extra_nodes
            )

        self._graph_nodes.extend(extra_nodes)

    def _check_if_file_module_needed(self) -> bool:
        """Determines if a file-level module is needed (i.e. code exists outside namespaces)."""
        top_level_types = ("class", "abstractclass", "interface", "function")
        has_namespaces = False

        for node in self._collected_nodes:
            if node["type"] in top_level_types:
                scopes = self._get_parent_scopes(node.get("ts_node"))
                if any(s["type"] == "namespace" for s in scopes):
                    has_namespaces = True
                else:
                    # Found code outside of any namespace
                    return True

        # If there are no namespaces at all, file module is mandatory
        return not has_namespaces

    def _determine_file_alias(self, file_module_needed: bool) -> str:
        """If file module is skipped, assign imports to the first discovered namespace."""
        file_alias_id = self._module_name
        if not file_module_needed:
            top_level_types = ("class", "abstractclass", "interface", "function")
            for node in self._collected_nodes:
                if node["type"] in top_level_types:
                    for s in self._get_parent_scopes(node.get("ts_node")):
                        if s["type"] == "namespace":
                            return f"module_{s['name']}"
        return file_alias_id

    def _route_node_edges(
        self, node, file_module_needed, file_alias_id, namespaces_created, extra_nodes
    ):
        """Processes an individual node to build its parent-child containment and inheritance edges."""
        if node["type"] == "module":
            if node["id"] != self._module_name or file_module_needed:
                self._graph_nodes.append(node)
            return

        if node["type"] == "import":
            node.setdefault("imported_names", [])
            node["module_id"] = file_alias_id
            self._graph_nodes.append(node)
            return

        parent_id = None
        scopes = self._get_parent_scopes(node.get("ts_node"))
        current_path = []

        for scope in scopes:
            current_path.append(scope["name"])
            if scope["type"] == "namespace":
                ns_id = self._build_module_hierarchy(
                    current_path, separator="::", prefix="module_"
                )

                if ns_id not in namespaces_created:
                    namespaces_created.add(ns_id)
                    if len(current_path) == 1 and file_module_needed:
                        self._graph_edges.add((self._module_name, ns_id, "contains"))

                parent_id = ns_id

            elif scope["type"] == "class":
                class_fqn = "::".join(current_path)
                parent_id = f"class_{class_fqn}"

        if not parent_id:
            parent_id = self._module_name if file_module_needed else file_alias_id

        self._graph_edges.add((parent_id, node["id"], "contains"))
        self._graph_nodes.append(node)

        # Handle Inheritance Edges
        if node.get("type") in ("class", "abstractclass", "interface") and node.get(
            "heritage"
        ):
            for rel_type, heritage_name in node["heritage"]:
                target_id = self._find_class_by_name(heritage_name)

                if not target_id:
                    target_id = self._ensure_external_node(heritage_name, extra_nodes)
                else:
                    target_node = next(
                        (n for n in self._collected_nodes if n["id"] == target_id), None
                    )
                    if target_node and target_node["type"] == "interface":
                        rel_type = "implements"

                self._graph_edges.add((node["id"], target_id, rel_type))

    def _find_class_by_name(self, name: str):
        search_names = {name, self._get_short_name(name)}
        for node in self._collected_nodes:
            if node.get("type") not in ("class", "abstractclass", "interface"):
                continue
            node_name = node.get("name", "")
            if (
                node_name in search_names
                or self._get_short_name(node_name) in search_names
            ):
                return node["id"]
        return None

    # ==========================================
    # CALLS & REFERENCES
    # ==========================================
    def _process_calls(self, tree):
        if not self._query:
            return

        matches = QueryCursor(self._query).matches(tree.root_node)

        for _, match_dict in matches:
            expr_nodes = match_dict.get("call.expr")
            target_nodes = match_dict.get("call.target")

            if not expr_nodes or not target_nodes:
                continue

            self._handle_single_call(expr_nodes[0], target_nodes[0])

    def _handle_single_call(self, expr_node, target_node):
        target_name = target_node.text.decode("utf8")
        receiver_name = None

        if target_node.type == "qualified_identifier":
            name_n = target_node.child_by_field_name("name")
            scope_n = target_node.child_by_field_name("scope")
            if name_n:
                target_name = name_n.text.decode("utf8")
            if scope_n:
                receiver_name = scope_n.text.decode("utf8").replace(" ", "")

        caller_id = self._find_enclosing_caller(expr_node)

        func_node = expr_node.child_by_field_name("function")
        if func_node and func_node.type == "field_expression":
            arg_node = func_node.child_by_field_name("argument")
            if arg_node:
                receiver_name = arg_node.text.decode("utf8")

        arg_count = 0
        args_node = expr_node.child_by_field_name("arguments")
        if args_node:
            arg_count = sum(1 for c in args_node.children if c.is_named)

        self._add_unresolved_call(
            caller_id, target_name, receiver_name, arg_count, is_new=False
        )

    def _process_references(self, tree):
        if not self._query:
            return

        matches = QueryCursor(self._query).matches(tree.root_node)

        for _, match_dict in matches:
            if "ref.attribute" in match_dict:
                self._handle_ref_attributes(match_dict["ref.attribute"], match_dict)

            if "ref.identifier" in match_dict:
                self._handle_ref_identifiers(match_dict["ref.identifier"])

    def _handle_ref_attributes(self, attribute_nodes, match_dict):
        for node in attribute_nodes:
            if self._is_actually_call(node):
                continue

            target_name = node.text.decode("utf8")
            caller_id = self._find_enclosing_caller(node)
            class_id = self._find_enclosing_class(node)

            if not class_id and caller_id and "@" in caller_id:
                prefix = caller_id.split("@")[0]
                if prefix.startswith("class_"):
                    class_id = prefix

            receiver_name = None
            if node.parent and node.parent.type == "field_expression":
                arg_node = node.parent.child_by_field_name("argument")
                if arg_node:
                    receiver_name = arg_node.text.decode("utf8")
            elif node.parent and node.parent.type == "field_initializer":
                receiver_name = "this"

            if not receiver_name and "ref.receiver" in match_dict:
                receiver_name = match_dict["ref.receiver"][0].text.decode("utf8")

            self._add_unresolved_reference(
                caller_id, class_id, target_name, receiver_name
            )

    def _handle_ref_identifiers(self, identifier_nodes):
        for node in identifier_nodes:
            if self._is_actually_call(node):
                continue

            target_name = node.text.decode("utf8")
            caller_id = self._find_enclosing_caller(node)

            # Look for local global attribute
            local_attr_id = self._find_node_by_name_and_type(
                target_name, ("attribute",)
            )

            if local_attr_id:
                # Found locally, link immediately
                edge = (caller_id, local_attr_id, "references")
                self._graph_edges.add(edge)
            else:
                class_id = self._find_enclosing_class(node)
                if not class_id and caller_id and "@" in caller_id:
                    prefix = caller_id.split("@")[0]
                    if prefix.startswith("class_"):
                        class_id = prefix

                if class_id:
                    # Inside a class: might be inherited or implicit 'this'
                    self._add_unresolved_reference(
                        caller_id, class_id, target_name, receiver_name="this"
                    )
                else:
                    # Global variable reference, likely from another file
                    self._add_unresolved_reference(
                        caller_id, None, target_name, receiver_name=None
                    )

    def _is_actually_call(self, ts_node) -> bool:
        p = ts_node.parent
        if p and p.type == "call_expression":
            return p.child_by_field_name("function") == ts_node

        if (
            p
            and p.type == "field_expression"
            and p.child_by_field_name("field") == ts_node
        ):
            grandparent = p.parent
            if grandparent and grandparent.type == "call_expression":
                return grandparent.child_by_field_name("function") == p

        return False

    # ==========================================
    # POST PROCESSING
    # ==========================================
    def post_process(self, graph_builder):
        """Merges matching C/C++ header and source files into logical modules."""
        nodes = graph_builder.get_nodes()
        edges = graph_builder.get_edges()

        merge_map, modules_to_remove, new_modules = self._compute_cpp_merges(nodes)
        if not merge_map:
            return

        new_nodes = [n for n in nodes if n["id"] not in modules_to_remove]

        for base_name in set(new_modules):
            new_nodes.append(
                {
                    "id": base_name,
                    "name": base_name,
                    "type": "module",
                    "is_exported": False,
                }
            )

        graph_builder.set_nodes(new_nodes)

        new_edges = []
        for src, trg, label, weight in edges:
            new_src = merge_map.get(src, src)
            new_trg = merge_map.get(trg, trg)

            if new_src == new_trg and label == "imports":
                continue

            new_edges.append((new_src, new_trg, label, weight))

        graph_builder.set_edges(new_edges)

    def _compute_cpp_merges(self, nodes: list) -> tuple:
        """Compute safe post-processing merges for C/C++ graphs.

        Two independent merge families exist here:
        1. extclass -> real class/interface/abstractclass merges, which must stay
            language-local to avoid accidental cross-language binding by short name;
        2. physical file modules (.cpp/.hpp/.c/.h) -> logical base module merges.

        The second family remains path-based and language-agnostic inside the C/C++
        parser domain, while the first must enforce same-language matching.
        """
        class_nodes = {}

        for node in nodes:
            if node["type"] in ("class", "abstractclass", "interface"):
                key = (node.get("language"), node["name"])
                class_nodes.setdefault(key, []).append(node["id"])

        merge_map = {}
        modules_to_remove = set()
        module_groups = {}

        # Merge resolved external classes only within the same language.
        for node in nodes:
            if node["type"] != "extclass":
                continue

            key = (node.get("language"), node["name"])
            candidates = class_nodes.get(key, [])
            if len(candidates) == 1:
                merge_map[node["id"]] = candidates[0]
                modules_to_remove.add(node["id"])

        # Group .cpp/.hpp/.c/.h file-backed modules by logical base name.
        for node in nodes:
            if node["type"] not in ("module", "unknown"):
                continue

            mod_id = node["id"]
            base_name, ext = os.path.splitext(mod_id)

            if ext.lower() in (".cpp", ".hpp", ".c", ".h"):
                module_groups.setdefault(base_name, []).append(mod_id)

        new_modules = []
        for base_name, mods in module_groups.items():
            for mod in mods:
                merge_map[mod] = base_name
                modules_to_remove.add(mod)
            new_modules.append(base_name)

        return merge_map, modules_to_remove, new_modules
