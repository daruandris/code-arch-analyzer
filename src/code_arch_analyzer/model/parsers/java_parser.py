import tree_sitter_java as tsjava
from tree_sitter import Language, Parser, Query, QueryCursor, Node
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class JAVAParser(BaseParser):
    def __init__(self, file_system):
        super().__init__(file_system)
        self._language = Language(tsjava.language())
        self._parser = Parser(self._language)
        query_str = self._load_query("java.scm")
        if query_str:
            self._query = Query(self._language, query_str)

    def _process_nodes(self, tree):
        if not self._query:
            return

        pkg_node = next(
            (c for c in tree.root_node.children if c.type == "package_declaration"),
            None,
        )
        if pkg_node:
            pkg_text = (
                pkg_node.text.decode("utf8")
                .replace("package", "")
                .replace(";", "")
                .strip()
            )
            self._module_name = f"module_{pkg_text}"
        else:
            dir_name = self._file_system.dirname(self._module_name)
            if dir_name and dir_name != ".":
                self._module_name = f"module_{dir_name.replace('/', '.')}"
            else:
                self._module_name = "module_root"

        clean_mod_name = self._module_name.replace("module_", "")
        self._collected_nodes.append(
            {
                "id": self._module_name,
                "name": clean_mod_name,
                "label": clean_mod_name,
                "type": "module",
                "is_exported": True,
                "ts_node": tree.root_node,
            }
        )

        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)
        processed_ids = set()

        for pattern_index, match_dict in matches:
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
                    if details:
                        processed_ids.add(node.id)

                        parent_class_id = self._find_enclosing_class(node)
                        base_prefix = (
                            f"{parent_class_id}@"
                            if parent_class_id
                            else f"{self._module_name}@"
                        )

                        if details["type"] in ("class", "abstractclass", "interface"):
                            details["id"] = f"class_{details['name']}"
                            details["heritage"] = self._extract_heritage(node)
                        elif details["type"] == "import":
                            details["id"] = (
                                f"import_{details['import_source']}_{node.id}"
                            )
                            details["module_id"] = self._module_name
                        else:
                            p_count = (
                                f"_{details['param_count']}args"
                                if "param_count" in details
                                else ""
                            )
                            details["id"] = (
                                f"{base_prefix}{details['type']}_{details['name']}{p_count}"
                            )

                        details["ts_node"] = node
                        details.setdefault(
                            "is_exported", "public" in self._get_modifiers(node)
                        )
                        details.setdefault("imported_names", [])

                        self._collected_nodes.append(details)

    def _create_node_details(self, tag, node: Node):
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
            return {
                "name": base_name,
                "label": base_name,
                "type": "method",
                "param_count": param_count,
                "signature": sig,
            }

        elif tag == "decl.constructor":
            name_node = node.child_by_field_name("name")
            base_name = name_node.text.decode("utf8") if name_node else "<init>"
            sig = self._get_method_signature(node)
            param_count = len(sig.split(",")) if sig else 0
            return {
                "name": "<init>",
                "label": base_name,
                "type": "method",
                "param_count": param_count,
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

    def _get_modifiers(self, node: Node) -> list:
        mods = []
        for child in node.children:
            if child.type == "modifiers":
                for m in child.children:
                    mods.append(m.text.decode("utf8"))
        return mods

    def _get_method_signature(self, node: Node) -> str:
        params_node = node.child_by_field_name("parameters")
        if not params_node:
            return ""

        param_types = []
        for child in params_node.children:
            if child.type in ("formal_parameter", "receiver_parameter"):
                type_node = child.child_by_field_name("type")
                if type_node:
                    param_types.append(type_node.text.decode("utf8"))
        return ",".join(param_types)

    def _extract_heritage(self, node: Node) -> list:
        heritage = []
        superclass_node = node.child_by_field_name("superclass")
        if superclass_node:
            for child in superclass_node.children:
                if child.is_named:
                    text = child.text.decode("utf8").split("<")[0].strip()
                    heritage.append(("inherits", text))
                    break

        interfaces_node = node.child_by_field_name("interfaces")
        if interfaces_node:
            for child in interfaces_node.children:
                if child.type == "type_list":
                    for type_node in child.children:
                        if type_node.is_named:
                            text = type_node.text.decode("utf8").split("<")[0].strip()
                            heritage.append(("implements", text))
        return heritage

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
                    self._graph_edges.append((node["id"], target_id, rel_type))

            self._graph_edges.append((parent_id, node["id"], "contains"))
            self._graph_nodes.append(node)

        self._graph_nodes.extend(extra_nodes)

    def _process_calls(self, tree):
        if not self._query:
            return
        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for pattern_index, match_dict in matches:
            expr_nodes = match_dict.get("call.expr") or match_dict.get("call.new")
            target_nodes = match_dict.get("call.target")

            if not expr_nodes or not target_nodes:
                continue

            expr_node = expr_nodes[0]
            target_node = target_nodes[0]

            target_name = target_node.text.decode("utf8").split("<")[0]
            caller_id = self._find_enclosing_caller(expr_node)

            arg_count = 0
            args_node = expr_node.child_by_field_name("arguments")
            if args_node:
                arg_count = sum(1 for c in args_node.children if c.is_named)

            if expr_node.type == "object_creation_expression":
                target_id = f"UNRESOLVED_METHOD:<init>:{target_name}:{arg_count}"
                self._graph_edges.append((caller_id, target_id, "calls"))
                continue

            receiver_name = None
            if expr_node.type == "method_invocation":
                obj_node = expr_node.child_by_field_name("object")
                if obj_node:
                    receiver_name = obj_node.text.decode("utf8")

            if receiver_name == "super":
                target_id = f"UNRESOLVED_SUPER:{target_name}:{caller_id}:{arg_count}"
            elif receiver_name == "this":
                target_id = f"UNRESOLVED_THIS:{target_name}:{caller_id}:{arg_count}"
            elif receiver_name:
                target_id = (
                    f"UNRESOLVED_METHOD:{target_name}:{receiver_name}:{arg_count}"
                )
            else:
                target_id = f"UNRESOLVED_FUNC:{target_name}:UNKNOWN:{arg_count}"

            self._graph_edges.append((caller_id, target_id, "calls"))

    def _process_references(self, tree):
        if not self._query:
            return
        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for pattern_index, match_dict in matches:
            if "ref.expr" in match_dict:
                for node in match_dict["ref.expr"]:
                    target_name = node.child_by_field_name("field").text.decode("utf8")
                    obj_node = node.child_by_field_name("object")
                    receiver = obj_node.text.decode("utf8") if obj_node else None

                    caller_id = self._find_enclosing_caller(node)
                    class_id = self._find_enclosing_class(node)

                    is_local = class_id and self._is_known_attribute(
                        class_id, target_name
                    )

                    if receiver == "this":
                        if is_local:
                            target_id = f"{class_id}@attribute_{target_name}"
                        else:
                            target_id = f"UNRESOLVED_ATTR:{target_name}:{class_id}"
                    elif receiver:
                        target_id = f"UNRESOLVED_ATTR:{target_name}:{receiver}"
                    else:
                        target_id = f"UNRESOLVED_ATTR:{target_name}:UNKNOWN"

                    edge = (caller_id, target_id, "references")
                    if edge not in self._graph_edges:
                        self._graph_edges.append(edge)

            if "ref.bare" in match_dict:
                for node in match_dict["ref.bare"]:
                    if node.parent and node.parent.type == "field_access":
                        continue

                    target_name = node.text.decode("utf8")
                    class_id = self._find_enclosing_class(node)

                    if class_id and self._is_known_attribute(class_id, target_name):
                        caller_id = self._find_enclosing_caller(node)
                        target_id = f"{class_id}@attribute_{target_name}"

                        edge = (caller_id, target_id, "references")
                        if edge not in self._graph_edges:
                            self._graph_edges.append(edge)

    def _is_known_attribute(self, class_id, attr_name):
        expected_id = f"{class_id}@attribute_{attr_name}"
        for n in self._collected_nodes:
            if n.get("id") == expected_id:
                return True
        return False

    def _find_class_by_name(self, name: str):
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in (
                "class",
                "abstractclass",
                "interface",
            ):
                return node["id"]
        return None
