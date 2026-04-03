import os
import tree_sitter_cpp as tscpp
from tree_sitter import Language, Parser, Query, QueryCursor
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class CPPParser(BaseParser):
    def __init__(self, file_system):
        super().__init__(file_system)
        self._language = Language(tscpp.language())
        self._parser = Parser(self._language)

        query_str = self._load_query("cpp.scm")
        if query_str:
            self._query = Query(self._language, query_str)

    def _custom_pre_edges(self):
        self._resolve_overloads()

    def _get_parent_scopes(self, ts_node):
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
                                # Ellenőrizzük, hogy valóban osztályban vagyunk-e, vagy csak egy névtérben
                                scopes = self._get_parent_scopes(node)
                                is_in_class = any(s["type"] == "class" for s in scopes)

                                if is_in_class:
                                    details["id"] = (
                                        f"class_{class_scope}@{details['type']}_{name}"
                                    )
                                else:
                                    # Ha csak namespace-ben van, akkor a namespace modulhoz tartozik
                                    ns_module_id = f"module_{class_scope}"
                                    details["id"] = (
                                        f"{ns_module_id}@{details['type']}_{name}"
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
        elif tag == "decl.global_attr":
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

            # Ne elgyen majd függvényen belüli függvény!
            def find_name(n):
                if not n:
                    return None
                if n.type in ("identifier", "field_identifier", "destructor_name"):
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
        file_module_needed = False
        top_level_types = ("class", "abstractclass", "interface", "function")
        namespaces_created = {}

        # 1. Eldöntjük, kell-e a fájl modul (Van-e névtéren kívüli kód?)
        for node in self._collected_nodes:
            if node["type"] in top_level_types:
                scopes = self._get_parent_scopes(node.get("ts_node"))
                if not any(s["type"] == "namespace" for s in scopes):
                    file_module_needed = True
                    break

        # Van egyáltalán névtér a fájlban? Ha nincs, a fájl modul kötelező.
        has_namespaces = False
        for node in self._collected_nodes:
            if node["type"] in top_level_types:
                scopes = self._get_parent_scopes(node.get("ts_node"))
                if any(s["type"] == "namespace" for s in scopes):
                    has_namespaces = True
                    break

        if not has_namespaces:
            file_module_needed = True

        # Ha a fájl modul nem jön létre, az importokat az első névtérhez rendeljük
        file_alias_id = self._module_name
        if not file_module_needed:
            for node in self._collected_nodes:
                if node["type"] in top_level_types:
                    for s in self._get_parent_scopes(node.get("ts_node")):
                        if s["type"] == "namespace":
                            file_alias_id = f"module_{s['name']}"
                            break
                    if file_alias_id != self._module_name:
                        break

        for node in self._collected_nodes:
            if node["type"] == "module":
                if node["id"] == self._module_name and not file_module_needed:
                    continue
                self._graph_nodes.append(node)
                continue

            if node["type"] == "import":
                node.setdefault("imported_names", [])
                node["module_id"] = file_alias_id
                self._graph_nodes.append(node)
                continue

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
                        namespaces_created[ns_id] = True

                        if len(current_path) == 1 and file_module_needed:
                            self._graph_edges.append(
                                (self._module_name, ns_id, "contains")
                            )

                    parent_id = ns_id

                elif scope["type"] == "class":
                    class_fqn = "::".join(current_path)
                    class_id = f"class_{class_fqn}"
                    parent_id = class_id

            if parent_id is None:
                parent_id = self._module_name if file_module_needed else file_alias_id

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

    def _process_calls(self, tree):
        if not self._query:
            return
        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for _, match_dict in matches:
            expr_nodes = match_dict.get("call.expr")
            target_nodes = match_dict.get("call.target")
            if not expr_nodes or not target_nodes:
                continue

            expr_node = expr_nodes[0]
            target_node = target_nodes[0]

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
        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for _, match_dict in matches:
            if "ref.attribute" in match_dict:
                for node in match_dict["ref.attribute"]:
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
                        receiver_name = match_dict["ref.receiver"][0].text.decode(
                            "utf8"
                        )

                    self._add_unresolved_reference(
                        caller_id, class_id, target_name, receiver_name
                    )

            if "ref.identifier" in match_dict:
                for node in match_dict["ref.identifier"]:
                    if self._is_actually_call(node):
                        continue

                    target_name = node.text.decode("utf8")
                    caller_id = self._find_enclosing_caller(node)

                    # A: Megkeressük lokálisan, hogy van-e ilyen nevű globális attribútum
                    local_attr_id = self._find_node_by_name_and_type(
                        target_name, ("attribute",)
                    )

                    if local_attr_id:
                        # Megvan lokálisan, azonnal behúzzuk
                        edge = (caller_id, local_attr_id, "references")
                        if edge not in self._graph_edges:
                            self._graph_edges.append(edge)
                    else:
                        class_id = self._find_enclosing_class(node)
                        if not class_id and caller_id and "@" in caller_id:
                            prefix = caller_id.split("@")[0]
                            if prefix.startswith("class_"):
                                class_id = prefix

                        if class_id:
                            # Osztályon belül vagyunk: lehet, hogy a szülőtől örökölte, vagy implicit 'this'
                            self._add_unresolved_reference(
                                caller_id, class_id, target_name, receiver_name="this"
                            )
                        else:
                            # Globális (fájl vagy névtér) változó hivatkozás, ami vélhetően egy másik fájlból jön
                            self._add_unresolved_reference(
                                caller_id, None, target_name, receiver_name=None
                            )

    def _is_actually_call(self, ts_node):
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

    def post_process(self, graph_builder):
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
            if node["type"] in ("module", "unknown"):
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
                    elif "~" not in text:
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
                        node["param_count"] = param_count

                    new_id = f"{base_id}_{param_count}args_{i}"
                    node["id"] = new_id
