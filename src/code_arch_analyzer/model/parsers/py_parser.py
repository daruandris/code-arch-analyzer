import tree_sitter_python as tspython
from tree_sitter import Language, Parser, Query, QueryCursor, Node
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class PYParser(BaseParser):
    """Python parser with lightweight semantic classification for classes and globals."""

    # ==========================================
    # INIT
    # ==========================================
    def __init__(self, file_system):
        super().__init__(file_system)
        self._language = Language(tspython.language())
        self._parser = Parser(self._language)

        query_str = self._load_query("python.scm")
        if query_str:
            self._query = Query(self._language, query_str)

        self._built_in_decorators = {
            "staticmethod",
            "classmethod",
            "property",
            "abstractmethod",
        }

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
                "is_exported": True,
                "ts_node": tree.root_node,
            }
        )

        matches = QueryCursor(self._query).matches(tree.root_node)
        self._handle_matched_nodes(matches)

    def _handle_matched_nodes(self, matches):
        processed_ids = set()

        for _, match_dict in matches:
            for tag, nodes in match_dict.items():
                if (
                    tag.startswith("call.")
                    or tag.startswith("ref.")
                    or tag.endswith(".name")
                ):
                    continue

                for node in nodes:
                    if node.id in processed_ids:
                        continue

                    details = self._create_node_details(tag, node, match_dict)
                    if not details:
                        continue

                    if details["type"] == "attribute":
                        class_id = self._find_enclosing_class(node)
                        node_id = (
                            f"{class_id}@attribute_{details['name']}"
                            if class_id
                            else f"{self._module_name}@attribute_{details['name']}"
                        )
                    else:
                        node_id = f"{self._module_name}@{node.id}"

                    if any(n["id"] == node_id for n in self._collected_nodes):
                        continue

                    processed_ids.add(node.id)
                    details["id"] = node_id
                    details["ts_node"] = node
                    details.setdefault("is_exported", True)

                    if details["type"] in ("class", "abstractclass", "interface"):
                        details["heritage"] = self._extract_heritage(node)
                        details["type"] = self._determine_class_type(
                            node, details["heritage"]
                        )

                    self._register_node(details)

    def _create_node_details(
        self, tag: str, node: Node, match_dict: dict
    ) -> dict | None:
        if tag == "decl.class":
            name_node = match_dict.get("decl.class.name", [None])[0]
            name = name_node.text.decode("utf8") if name_node else "UnknownClass"
            return {"name": name, "type": "class"}

        if tag == "decl.function":
            name_node = match_dict.get("decl.function.name", [None])[0]
            name = name_node.text.decode("utf8") if name_node else "UnknownFunction"
            node_type = "method" if self._is_method(node) else "function"

            # --- ÚJ: CC és Láthatóság ---
            cc = self._calculate_cyclomatic_complexity(node)

            # Pythonban a _ kezdetűek privátak, kivéve a varázsmetódusokat (pl. __init__)
            is_public = not name.startswith("_") or (
                name.startswith("__") and name.endswith("__")
            )
            visibility = "public" if is_public else "private"

            return {
                "name": name,
                "type": node_type,
                "CC": cc,  # Ciklomatikus Komplexitás
                "visibility": visibility,  # Láthatóság
            }

        if tag == "decl.attribute":
            name_node = match_dict.get("decl.attribute.name", [None])[0]
            name = name_node.text.decode("utf8") if name_node else "UnknownAttr"
            return {"name": name, "type": "attribute"}

        if tag == "decl.global_attr":
            if self._is_local_assignment(node):
                return None
            name_node = match_dict.get("decl.global_attr.name", [None])[0]
            name = name_node.text.decode("utf8") if name_node else "UnknownAttr"
            value_node = node.child_by_field_name("right") or node.child_by_field_name(
                "value"
            )
            if value_node and value_node.type == "lambda":
                return {"name": name, "type": "function"}
            return {"name": name, "type": "attribute"}

        if tag in ("import.stmt", "import.from_stmt"):
            return self._extract_import(node)

        return None

    # ==========================================
    # IMPORT EXTRACTION
    # ==========================================
    def _extract_import(self, node: Node) -> dict | None:
        if node.type == "import_statement":
            return self._extract_regular_import(node)
        if node.type == "import_from_statement":
            return self._extract_from_import(node)
        return None

    def _extract_regular_import(self, node: Node) -> dict | None:
        names = []
        for child in node.children:
            if child.type == "dotted_name":
                names.append(child.text.decode("utf8"))
            elif child.type == "aliased_import":
                orig = child.child_by_field_name("name")
                if orig:
                    names.append(orig.text.decode("utf8"))

        if not names:
            return None

        source_path = names[0].replace(".", "/")
        return {
            "name": names[0],
            "type": "import",
            "import_source": source_path,
            "imported_names": [],
        }

    def _extract_from_import(self, node: Node) -> dict:
        module_name_node = node.child_by_field_name("module_name")
        raw_source = module_name_node.text.decode("utf8") if module_name_node else ""

        leading_dots = len(raw_source) - len(raw_source.lstrip("."))
        rest_of_source = raw_source.lstrip(".")

        if leading_dots > 0:
            if leading_dots == 1:
                source_path = "./" + rest_of_source.replace(".", "/")
            else:
                source_path = "../" * (leading_dots - 1) + rest_of_source.replace(
                    ".", "/"
                )
        else:
            source_path = rest_of_source.replace(".", "/")

        if not source_path:
            source_path = "unknown"

        names = []
        for child in node.children:
            if child.type == "dotted_name" and child != module_name_node:
                names.append(child.text.decode("utf8"))
            elif child.type == "aliased_import":
                orig = child.child_by_field_name("name")
                if orig:
                    names.append(orig.text.decode("utf8"))

        self._imported_names.update(names)
        return {
            "name": f"{raw_source}>" + ",".join(names),
            "type": "import",
            "import_source": source_path,
            "imported_names": names,
        }

    # ==========================================
    # HERITAGE & CLASS TYPING
    # ==========================================
    def _extract_heritage(self, node: Node) -> list:
        heritage = []
        args_node = node.child_by_field_name("superclasses")
        if args_node:
            for child in args_node.children:
                if child.type in ("identifier", "attribute"):
                    base_name = child.text.decode("utf8")
                    rel_type = (
                        "implements"
                        if self._is_protocol_name(base_name)
                        else "inherits"
                    )
                    heritage.append((rel_type, base_name))
        return heritage

    def _determine_class_type(self, node: Node, heritage: list) -> str:
        """Classify a Python class as concrete, abstract, or interface-like.

        The tricky case is mixed inheritance. A class implementing a `Protocol`
        should not itself become an interface if it also extends a concrete or
        abstract base class and contains real behaviour. Therefore Protocol-based
        classification is only promoted to `interface` when the class looks like a
        contract definition rather than an implementation.
        """
        base_names = [h[1] for h in heritage]
        protocol_bases = [name for name in base_names if self._is_protocol_name(name)]
        concrete_bases = [name for name in base_names if name not in protocol_bases]

        is_abc = any(name in ("ABC", "abc.ABC") for name in concrete_bases)
        body = node.child_by_field_name("body")
        if not body:
            return "class"

        all_methods_empty = True
        has_methods = False
        has_abstract_decorator = False

        for child in body.children:
            func_node = None

            if child.type == "function_definition":
                func_node = child
            elif child.type == "decorated_definition":
                for dec_child in child.children:
                    if dec_child.type == "decorator":
                        dec_name = dec_child.text.decode("utf8")
                        if "abstractmethod" in dec_name:
                            has_abstract_decorator = True
                    elif dec_child.type == "function_definition":
                        func_node = dec_child

            if func_node:
                has_methods = True
                if not self._check_if_method_is_empty(func_node):
                    all_methods_empty = False

        if is_abc or has_abstract_decorator:
            return "abstractclass"

        if has_methods and all_methods_empty:
            return "interface"

        if protocol_bases and not concrete_bases and not has_abstract_decorator:
            return "interface"

        return "class"

    def _check_if_method_is_empty(self, func_node: Node) -> bool:
        """Return True for methods that only contain placeholder behaviour."""
        func_body = func_node.child_by_field_name("body")
        if not func_body:
            return False

        body_text = func_body.text.decode("utf8").strip()
        return body_text in ("pass", "...") or "raise NotImplementedError" in body_text

    def _is_protocol_name(self, name: str) -> bool:
        return name in ("Protocol", "typing.Protocol") or name.endswith(".Protocol")

    def _is_local_assignment(self, node: Node) -> bool:
        """Return True when an assignment is nested inside a function or lambda."""
        current = node.parent
        while current:
            if current.type in ("function_definition", "lambda"):
                return True
            if current.type == "module":
                return False
            current = current.parent
        return False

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

            if node.get("type") in ("class", "abstractclass", "interface") and node.get(
                "heritage"
            ):
                for rel_type, heritage_name in node["heritage"]:
                    target_id = self._find_class_by_name(heritage_name)

                    if not target_id:
                        target_id = self._find_import_by_name(heritage_name)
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

        matches = QueryCursor(self._query).matches(tree.root_node)

        for _, match_dict in matches:
            if "call.expr" in match_dict:
                for node in match_dict["call.expr"]:
                    self._handle_call(node)

            if "call.decorator" in match_dict:
                for node in match_dict["call.decorator"]:
                    self._handle_decorator(node)

    def _handle_call(self, node: Node):
        caller_id = self._find_enclosing_caller(node)
        func_node = node.child_by_field_name("function")
        if not func_node:
            return

        target_name = func_node.text.decode("utf8")
        receiver_name = None

        if func_node.type == "attribute":
            attr_node = func_node.child_by_field_name("attribute")
            if not attr_node:
                return
            target_name = attr_node.text.decode("utf8")
            obj_node = func_node.child_by_field_name("object")
            if obj_node:
                receiver_name = obj_node.text.decode("utf8")

        if receiver_name == "super()":
            receiver_name = "super"

        self._add_unresolved_call(
            caller_id, target_name, receiver_name, arg_count=None, is_new=False
        )

    def _handle_decorator(self, node: Node):
        caller_id = self._get_decorator_caller_id(node)

        if not caller_id:
            caller_id = self._find_enclosing_caller(node)

        dec_text = (
            node.text.decode("utf8")
            .replace("@", "")
            .split("(")[0]
            .split("#")[0]
            .strip()
        )

        if dec_text in self._built_in_decorators:
            return

        target_id = self._find_target_by_name(dec_text)
        if not target_id:
            target_id = f"UNRESOLVED_FUNC:{dec_text}:{caller_id}"

        self._graph_edges.add((caller_id, target_id, "calls"))

    def _get_decorator_caller_id(self, decorator_node: Node) -> str | None:
        parent = decorator_node.parent
        if parent and parent.type == "decorated_definition":
            for child in parent.children:
                if child.type in ("function_definition", "class_definition"):
                    for candidate in self._collected_nodes:
                        if (
                            candidate.get("ts_node")
                            and candidate["ts_node"].id == child.id
                        ):
                            return candidate["id"]
        return None

    def _process_references(self, tree):
        if not self._query:
            return

        matches = QueryCursor(self._query).matches(tree.root_node)

        for _, match_dict in matches:
            if "ref.expr" in match_dict:
                for node in match_dict["ref.expr"]:
                    attr_node = node.child_by_field_name("attribute")
                    if not attr_node:
                        continue
                    target_name = attr_node.text.decode("utf8")
                    obj_node = node.child_by_field_name("object")
                    receiver = obj_node.text.decode("utf8") if obj_node else None

                    caller_id = self._find_enclosing_caller(node)
                    class_id = self._find_enclosing_class(node)

                    self._add_unresolved_reference(
                        caller_id, class_id, target_name, receiver
                    )

            if "ref.identifier" in match_dict:
                for node in match_dict["ref.identifier"]:
                    if (
                        node.parent
                        and node.parent.type == "call"
                        and node.parent.child_by_field_name("function") == node
                    ):
                        continue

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
    # UTILITIES
    # ==========================================
    def _find_class_by_name(self, name: str) -> str | None:
        base_name = name.rsplit(".", maxsplit=1)[-1]
        for node in self._collected_nodes:
            if node.get("name") == base_name and node.get("type") in (
                "class",
                "abstractclass",
                "interface",
            ):
                return node["id"]
        return None

    def _find_import_by_name(self, name: str) -> str | None:
        for node in self._collected_nodes:
            if node.get("type") == "import":
                if name in node.get("imported_names", []):
                    return node["id"]
                if node.get("import_source") == name:
                    return node["id"]
        return None

    def _is_method(self, node: Node) -> bool:
        if not node:
            return False

        curr = node.parent
        while curr:
            if curr.type == "class_definition":
                return True
            if curr.type == "function_definition":
                return False
            curr = curr.parent

        return False
