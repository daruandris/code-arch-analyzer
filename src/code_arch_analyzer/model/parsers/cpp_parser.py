import os
import tree_sitter_cpp as tscpp
from tree_sitter import Language, Parser, Query, QueryCursor
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class CPPParser(BaseParser):
    def __init__(self):
        super().__init__()
        self._language = Language(tscpp.language())
        self._parser = Parser(self._language)

        query_path = os.path.join(os.path.dirname(__file__), "..", "queries", "cpp.scm")
        try:
            with open(query_path, "r", encoding="utf-8") as f:
                self._query = Query(self._language, f.read())
        except Exception as e:
            print(f"Hiba a cpp.scm betöltésekor: {e}")
            self._query = None

    def analyze_file(self, path: str, code: str) -> dict:
        if not self._language or not self._parser or not code:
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
        self._extract_data(tree)

        final_nodes = []
        for n in self._graph_nodes:
            node_copy = n.copy()
            if "ts_node" in node_copy:
                del node_copy["ts_node"]
            final_nodes.append(node_copy)

        return {"nodes": final_nodes, "edges": self._graph_edges}

    def _extract_data(self, tree):
        self._process_nodes(tree)
        self._resolve_overloads()
        self._build_edges()
        self._build_namespace_and_file_modules()
        self._process_calls(tree)
        self._process_references(tree)

    def _get_class_scope(self, ts_node):
        scopes = []

        if ts_node.type == "function_definition":
            decl = ts_node.child_by_field_name("declarator")
            if decl and decl.type == "function_declarator":
                inner_decl = decl.child_by_field_name("declarator")
                if inner_decl and inner_decl.type == "qualified_identifier":
                    scope_node = inner_decl.child_by_field_name("scope")
                    if scope_node:
                        scopes.append(scope_node.text.decode("utf8"))

        current = ts_node.parent
        while current:
            if current.type in (
                "class_specifier",
                "struct_specifier",
                "namespace_definition",
            ):
                name_node = current.child_by_field_name("name")
                if name_node:
                    scopes.insert(0, name_node.text.decode("utf8"))
            current = current.parent

        return "::".join(scopes) if scopes else None

    def _process_nodes(self, tree):
        if not self._query:
            return
        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)
        processed_ids = set()

        self._collected_nodes.append(
            {
                "id": self._module_name,
                "name": self._module_name,
                "type": "module",
                "is_exported": False,
                "ts_node": tree.root_node,
            }
        )

        for pattern_index, match_dict in matches:
            for tag, nodes in match_dict.items():
                if tag.startswith("call.") or tag.startswith("ref."):
                    continue

                for node in nodes:
                    if node.id in processed_ids:
                        continue

                    name = self._get_node_name(node)
                    details = self._create_node_details(tag, node, name)

                    if details:
                        processed_ids.add(node.id)
                        class_scope = self._get_class_scope(node)
                        fqn = f"{class_scope}::{name}" if class_scope else name
                        details["label"] = name
                        if details["type"] in ("class", "function"):
                            details["name"] = fqn
                        if details["type"] == "class":
                            details["type"] = self._determine_class_type(node)
                        if details["type"] in ("class", "abstractclass", "interface"):
                            details["id"] = f"class_{fqn}"
                            details["heritage"] = self._extract_cpp_heritage(node)
                        elif details["type"] == "import":
                            details["id"] = (
                                f"import_{details['import_source']}_{node.id}"
                            )
                        elif details["type"] in ("method", "attribute"):
                            if class_scope:
                                details["id"] = (
                                    f"class_{class_scope}@{details['type']}_{name}"
                                )
                            else:
                                details["id"] = (
                                    f"{self._module_name}@{details['type']}_{name}"
                                )
                        else:
                            details["id"] = (
                                f"{self._module_name}@{details['type']}_{fqn}"
                            )

                        details["ts_node"] = node
                        details.setdefault("is_exported", True)

                        if details["type"] == "class":
                            details["heritage"] = self._extract_cpp_heritage(node)
                        elif details["type"] == "import":
                            details.setdefault("imported_names", [])

                        self._collected_nodes.append(details)

    def _create_node_details(self, tag, node, name):
        if tag == "decl.class":
            return {"name": name, "type": "class"}
        elif tag == "decl.function":
            return {"name": name, "type": "function"}
        elif tag == "decl.method":
            return {"name": name, "type": "method"}
        elif tag == "decl.attribute":
            return {"name": name, "type": "attribute"}
        elif tag == "import.stmt":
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

    def _get_node_name(self, node):
        if not node:
            return "unknown"

        if node.type in ("class_specifier", "struct_specifier"):
            name_node = node.child_by_field_name("name")
            return name_node.text.decode("utf8") if name_node else "unknown"

        if node.type in ("function_definition", "field_declaration"):
            decl = node.child_by_field_name("declarator")

            def find_name(n):
                if not n:
                    return None
                if n.type in ("identifier", "field_identifier"):
                    return n.text.decode("utf8")
                if n.type == "qualified_identifier":
                    name_node = n.child_by_field_name("name")
                    return (
                        name_node.text.decode("utf8")
                        if name_node
                        else n.text.decode("utf8")
                    )

                inner = n.child_by_field_name("declarator")
                if inner:
                    return find_name(inner)
                return None

            found_name = find_name(decl)
            if found_name:
                return found_name

        return node.text.decode("utf8")

    def _extract_cpp_heritage(self, node):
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

    def _build_edges(self):
        extra_nodes = []
        for node in self._collected_nodes:
            if node["type"] == "module":
                self._graph_nodes.append(node)
                continue

            parent = self._find_graph_parent(node)
            parent_id = parent["id"] if parent else self._module_name

            self._graph_edges.append((parent_id, node["id"], "contains"))
            self._graph_nodes.append(node)

            if node.get("type") in ("class", "abstractclass", "interface") and node.get(
                "heritage"
            ):
                for rel_type, heritage_name in node["heritage"]:
                    target_id = self._find_class_by_name(heritage_name)

                    if not target_id:
                        target_id = self._ensure_external_node(
                            heritage_name, extra_nodes
                        )
                    else:
                        target_node = next(
                            (n for n in self._collected_nodes if n["id"] == target_id),
                            None,
                        )
                        if target_node and target_node["type"] == "interface":
                            rel_type = "implements"

                    self._graph_edges.append((node["id"], target_id, rel_type))

        self._graph_nodes.extend(extra_nodes)

    def _find_graph_parent(self, node: dict):
        class_scope = self._get_class_scope(node["ts_node"])
        if class_scope:
            return {"id": f"class_{class_scope}"}
        return {"id": self._module_name}

    def _find_class_by_name(self, name: str):
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in (
                "class",
                "abstractclass",
                "interface",
            ):
                return node["id"]
        for node in self._collected_nodes:
            if node.get("name", "").endswith("::" + name) and node.get("type") in (
                "class",
                "abstractclass",
                "interface",
            ):
                return node["id"]
        return None

    def _ensure_external_node(self, name: str, extra_nodes: list):
        ext_id = f"ext_item_{name}"
        exists = any(n["id"] == ext_id for n in self._graph_nodes) or any(
            n["id"] == ext_id for n in extra_nodes
        )

        if not exists:
            extra_nodes.append(
                {
                    "id": ext_id,
                    "name": name,
                    "type": "extclass",
                    "is_exported": False,
                }
            )
        return ext_id

    def _process_calls(self, tree):
        if not self._query:
            return
        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for pattern_index, match_dict in matches:
            expr_nodes = match_dict.get("call.expr")
            target_nodes = match_dict.get("call.target")
            if not expr_nodes or not target_nodes:
                continue

            expr_node = expr_nodes[0]
            target_node = target_nodes[0]
            target_name = target_node.text.decode("utf8")
            caller_id = self._find_enclosing_caller(expr_node)

            func_node = expr_node.child_by_field_name("function")
            is_this_call = False
            receiver_name = None

            if func_node and func_node.type == "field_expression":
                arg_node = func_node.child_by_field_name("argument")
                if arg_node:
                    receiver_name = arg_node.text.decode("utf8")
                    if receiver_name == "this":
                        is_this_call = True

            if is_this_call:
                if caller_id.startswith("class_"):
                    class_name = caller_id.split("@")[0].replace("class_", "")
                    target_id = f"class_{class_name}@method_{target_name}"
                else:
                    target_id = f"{self._module_name}@method_{target_name}"
            else:
                target_id = self._find_target_by_name(target_name)
                if not target_id:
                    if receiver_name:
                        target_id = f"UNRESOLVED_METHOD:{target_name}:{receiver_name}"
                    else:
                        target_id = f"UNRESOLVED_FUNC:{target_name}"

            self._graph_edges.append((caller_id, target_id, "calls"))

    def _find_enclosing_caller(self, ts_node):
        current = ts_node.parent
        while current:
            for candidate in self._collected_nodes:
                ts_node_candidate = candidate.get("ts_node")
                if (
                    ts_node_candidate
                    and ts_node_candidate.id == current.id
                    and candidate.get("type") in ("function", "method")
                ):
                    return candidate["id"]
            current = current.parent
        return self._module_name  # Fallback a fájl modulra

    def _find_target_by_name(self, name: str):
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in (
                "function",
                "method",
                "class",
                "attribute",
            ):
                return node["id"]
        return None

    def _process_references(self, tree):
        if not self._query:
            return
        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for pattern_index, match_dict in matches:
            if "ref.attribute" in match_dict:
                for node in match_dict["ref.attribute"]:
                    if self._is_actually_call(node):
                        continue

                    target_name = node.text.decode("utf8")
                    caller_id = self._find_enclosing_caller(node)

                    receiver_name = None

                    if node.parent and node.parent.type == "field_expression":
                        arg_node = node.parent.child_by_field_name("argument")
                        if arg_node and arg_node.text.decode("utf8") == "this":
                            receiver_name = "this"

                    if not receiver_name and "ref.receiver" in match_dict:
                        if match_dict["ref.receiver"][0].text.decode("utf8") == "this":
                            receiver_name = "this"
                        else:
                            receiver_name = match_dict["ref.receiver"][0].text.decode(
                                "utf8"
                            )

                    if receiver_name == "this":
                        class_scope = None
                        if "@" in caller_id:
                            prefix = caller_id.split("@")[0]
                            if prefix.startswith("class_"):
                                class_scope = prefix[6:]

                        target_id = (
                            f"class_{class_scope}@attribute_{target_name}"
                            if class_scope
                            else f"{self._module_name}@attribute_{target_name}"
                        )
                    else:
                        target_id = f"UNRESOLVED_ATTR:{target_name}:{receiver_name}"

                    if (caller_id, target_id, "references") not in self._graph_edges:
                        self._graph_edges.append((caller_id, target_id, "references"))

            if "ref.potential" in match_dict:
                for node in match_dict["ref.potential"]:
                    if node.parent and node.parent.type in (
                        "field_expression",
                        "call_expression",
                    ):
                        continue

                    if self._is_declaration_identifier(node) or self._is_actually_call(
                        node
                    ):
                        continue

                    name = node.text.decode("utf8")
                    caller_id = self._find_enclosing_caller(node)

                    found_id = None
                    for candidate in self._collected_nodes:
                        if (
                            candidate.get("name") == name
                            and candidate.get("type") == "attribute"
                        ):
                            found_id = candidate["id"]
                            break

                    target_id = found_id if found_id else f"UNRESOLVED_ATTR:{name}:None"

                    if (caller_id, target_id, "references") not in self._graph_edges:
                        self._graph_edges.append((caller_id, target_id, "references"))

    def _is_actually_call(self, ts_node):
        p = ts_node.parent
        if p and p.type == "call_expression":
            return p.child_by_field_name("function") == ts_node

        if p and p.type == "field_expression":
            if p.child_by_field_name("field") == ts_node:
                grandparent = p.parent
                if grandparent and grandparent.type == "call_expression":
                    return grandparent.child_by_field_name("function") == p
        return False

    def _is_declaration_identifier(self, ts_node):
        p = ts_node.parent
        while p:
            if p.type in (
                "function_declarator",
                "class_specifier",
                "struct_specifier",
                "namespace_definition",
                "field_declaration",
            ):
                return True
            if p.type in (
                "compound_statement",
                "expression_statement",
                "return_statement",
            ):
                return False
            p = p.parent
        return False

    def post_process(self, graph_builder):
        import os

        nodes = graph_builder.get_nodes()
        edges = graph_builder.get_edges()

        class_nodes = {
            n["name"]: n["id"]
            for n in nodes
            if n["type"] in ("class", "abstractclass", "interface")
        }
        merge_map = {}
        modules_to_remove = set()

        for node in nodes:
            if node["type"] == "extclass":
                real_name = node["name"]
                if real_name in class_nodes:
                    merge_map[node["id"]] = class_nodes[real_name]
                    modules_to_remove.add(node["id"])

        module_groups = {}
        for node in nodes:
            if node["type"] == "module":
                mod_id = node["id"]
                base_name, ext = os.path.splitext(mod_id)

                if ext.lower() in (".cpp", ".hpp", ".c", ".h"):
                    if base_name not in module_groups:
                        module_groups[base_name] = []
                    module_groups[base_name].append(mod_id)

        new_modules = []
        for base_name, mods in module_groups.items():
            for mod in mods:
                merge_map[mod] = base_name
                modules_to_remove.add(mod)
            new_modules.append(base_name)

        if not merge_map:
            return

        new_nodes = [node for node in nodes if node["id"] not in modules_to_remove]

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

    def _determine_class_type(self, ts_node):
        body = ts_node.child_by_field_name("body")
        if not body:
            return "class"

        has_pure_virtual = False
        has_regular_method = False
        has_attribute = False

        for child in body.children:
            if child.type == "field_declaration":
                decl = child.child_by_field_name("declarator")
                if decl and decl.type == "function_declarator":
                    text = child.text.decode("utf8").replace(" ", "")
                    if "=0;" in text:
                        has_pure_virtual = True
                    else:
                        if "~" not in text:
                            has_regular_method = True
                else:
                    has_attribute = True
            elif child.type == "function_definition":
                text = child.text.decode("utf8")
                if "~" not in text:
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

    def _resolve_overloads(self):
        id_map = {}
        for node in self._collected_nodes:
            if node["type"] in ("method", "function"):
                id_map.setdefault(node["id"], []).append(node)

        for base_id, nodes in id_map.items():
            if len(nodes) > 1:
                for i, node in enumerate(nodes):
                    ts_node = node.get("ts_node")
                    param_count = 0

                    if ts_node:
                        param_list = None
                        decl = ts_node.child_by_field_name("declarator")
                        if decl:
                            for child in decl.children:
                                if child.type == "parameter_list":
                                    param_list = child
                                    break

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

                    new_id = f"{base_id}_{param_count}args_{i}"
                    node["id"] = new_id

    def _build_namespace_and_file_modules(self):
        top_level_types = ("class", "abstractclass", "interface", "function")
        target_ids_to_reparent = {
            n["id"] for n in self._collected_nodes if n.get("type") in top_level_types
        }

        self._graph_edges = [
            e
            for e in self._graph_edges
            if not (e[2] == "contains" and e[1] in target_ids_to_reparent)
        ]

        file_module_id = self._module_name
        namespaces_created = {}

        if not any(n["id"] == file_module_id for n in self._collected_nodes):
            f_node = {
                "id": file_module_id,
                "name": self._module_name,
                "label": self._module_name,
                "type": "module",
                "is_exported": True,
            }
            self._collected_nodes.append(f_node)
            self._graph_nodes.append(f_node)  # <-- EZ HIÁNYZOTT!

        new_edges = []
        for node in self._collected_nodes:
            if node.get("type") not in top_level_types:
                continue

            fqn = node.get("name", "")
            if "::" in fqn:
                parts = fqn.split("::")
                ns_parts = parts[:-1]
                current_parent_id = None

                for i in range(len(ns_parts)):
                    ns_name = "::".join(ns_parts[: i + 1])
                    short_name = ns_parts[i]
                    ns_id = f"module_{ns_name}"

                    if ns_id not in namespaces_created:
                        ns_node = {
                            "id": ns_id,
                            "name": ns_name,
                            "label": short_name,
                            "type": "module",
                            "is_exported": True,
                        }
                        self._collected_nodes.append(ns_node)
                        self._graph_nodes.append(ns_node)  # <-- EZ HIÁNYZOTT!
                        namespaces_created[ns_id] = ns_node

                        if current_parent_id:
                            new_edges.append((current_parent_id, ns_id, "contains"))

                    current_parent_id = ns_id

                new_edges.append((current_parent_id, node["id"], "contains"))
            else:
                new_edges.append((file_module_id, node["id"], "contains"))

        for edge in new_edges:
            if edge not in self._graph_edges:
                self._graph_edges.append(edge)
