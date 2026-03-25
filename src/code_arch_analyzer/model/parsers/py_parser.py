import os
import tree_sitter_python as tspython
from tree_sitter import Language, Parser, Query, QueryCursor, Node
from code_arch_analyzer.model.parsers.base_parser import BaseParser


class PYParser(BaseParser):
    def __init__(self):
        super().__init__()
        self._language = Language(tspython.language())
        self._parser = Parser(self._language)

        query_path = os.path.join(
            os.path.dirname(__file__), "..", "queries", "python.scm"
        )
        try:
            with open(query_path, "r", encoding="utf-8") as f:
                self._query = Query(self._language, f.read())
        except Exception as e:
            print(f"Figyelem: Nem található a python.scm lekérdezés: {e}")
            self._query = None

        self._built_in_decorators = {
            "staticmethod",
            "classmethod",
            "property",
            "abstractmethod",
        }

    def _extract_data(self, tree):
        self._process_nodes(tree)
        self._build_edges()
        self._process_calls(tree)
        self._process_references(tree)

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
                "is_exported": True,
                "ts_node": tree.root_node,
            }
        )

        for pattern_index, match_dict in matches:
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
                    if details:
                        
                        if details["type"] == "attribute":
                            class_id = self._find_enclosing_class(node)
                            node_id = f"{class_id}@attribute_{details['name']}" if class_id else f"{self._module_name}@attribute_{details['name']}"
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

                        self._collected_nodes.append(details)

    def _create_node_details(self, tag, node: Node, match_dict: dict):
        if tag == "decl.class":
            name_node = match_dict.get("decl.class.name", [None])[0]
            name = name_node.text.decode("utf8") if name_node else "UnknownClass"
            return {"name": name, "type": "class"}
            
        elif tag == "decl.function":
            name_node = match_dict.get("decl.function.name", [None])[0]
            name = name_node.text.decode("utf8") if name_node else "UnknownFunction"
            node_type = "method" if self._is_method(node) else "function"
            return {"name": name, "type": node_type}
            
        elif tag == "decl.attribute":
            name_node = match_dict.get("decl.attribute.name", [None])[0]
            name = name_node.text.decode("utf8") if name_node else "UnknownAttr"
            return {"name": name, "type": "attribute"}
            
        elif tag in ("import.stmt", "import.from_stmt"):
            return self._extract_import(node)
            
        return None

    def _extract_import(self, node: Node):
        if node.type == "import_statement":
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
                
            source_path = names[0].replace('.', '/')
            
            return {
                "name": names[0],
                "type": "import",
                "import_source": source_path,
                "imported_names": [],
            }
            
        elif node.type == "import_from_statement":
            module_name_node = node.child_by_field_name("module_name")
            raw_source = module_name_node.text.decode("utf8") if module_name_node else ""
            
            leading_dots = len(raw_source) - len(raw_source.lstrip('.'))
            rest_of_source = raw_source.lstrip('.')
            
            if leading_dots > 0:
                if leading_dots == 1:
                    source_path = "./" + rest_of_source.replace('.', '/')
                else:
                    source_path = "../" * (leading_dots - 1) + rest_of_source.replace('.', '/')
            else:
                source_path = rest_of_source.replace('.', '/')
                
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

            return {
                "name": f"{raw_source}>" + ",".join(names),
                "type": "import",
                "import_source": source_path,
                "imported_names": names,
            }
        return None
    
    def _find_import_by_name(self, name: str):
        for node in self._collected_nodes:
            if node.get("type") == "import":
                if name in node.get("imported_names", []):
                    return node["id"]
                if node.get("import_source") == name:
                    return node["id"]
        return None

    def _extract_heritage(self, node: Node):
        heritage = []
        args_node = node.child_by_field_name("superclasses")
        if args_node:
            for child in args_node.children:
                if child.type in ("identifier", "attribute"):
                    heritage.append(("inherits", child.text.decode("utf8")))
        return heritage

    def _determine_class_type(self, node: Node, heritage: list):
        base_names = [h[1] for h in heritage]
        
        if "Protocol" in base_names or "typing.Protocol" in base_names:
            return "interface"
            
        is_abc = "ABC" in base_names or "abc.ABC" in base_names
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
                func_body = func_node.child_by_field_name("body")
                
                is_empty = False
                if func_body:
                    body_text = func_body.text.decode("utf8").strip()
                    if body_text in ("pass", "...") or "raise NotImplementedError" in body_text:
                        is_empty = True
                
                if not is_empty:
                    all_methods_empty = False

        if has_methods and all_methods_empty:
            return "interface"
            
        if is_abc or has_abstract_decorator:
            return "abstractclass"
            
        return "class"
    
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
                        target_id = self._find_import_by_name(heritage_name)
                        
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
            if "call.expr" in match_dict:
                for node in match_dict["call.expr"]:
                    self._handle_call(node, match_dict)

            if "call.decorator" in match_dict:
                for node in match_dict["call.decorator"]:
                    self._handle_decorator(node)

    def _handle_call(self, node: Node, match_dict: dict):
        caller_id = self._find_enclosing_caller(node)
        func_node = node.child_by_field_name("function")
        if not func_node:
            return

        target_name = func_node.text.decode("utf8")
        receiver_name = None

        if func_node.type == "attribute":
            target_name = func_node.child_by_field_name("attribute").text.decode("utf8")
            obj_node = func_node.child_by_field_name("object")
            if obj_node:
                receiver_name = obj_node.text.decode("utf8")

        target_id = self._find_target_by_name(target_name)

        if not target_id:
            if receiver_name == "super()":
                target_id = f"UNRESOLVED_SUPER:{target_name}:{caller_id}"
            elif receiver_name == "self":
                target_id = f"UNRESOLVED_THIS:{target_name}:{caller_id}"
            elif receiver_name:
                target_id = f"UNRESOLVED_METHOD:{target_name}:{receiver_name}"
            else:
                target_id = f"UNRESOLVED_FUNC:{target_name}:{caller_id}"
            
        self._graph_edges.append((caller_id, target_id, "calls"))

    def _handle_decorator(self, node: Node):
        caller_id = self._get_decorator_caller_id(node)
        
        if not caller_id:
            caller_id = self._find_enclosing_caller(node)
            
        dec_text = node.text.decode("utf8").replace("@", "").split("(")[0].split("#")[0].strip()
        
        if dec_text in self._built_in_decorators:
            return
            
        target_id = self._find_target_by_name(dec_text)
        if not target_id:
            target_id = f"UNRESOLVED_FUNC:{dec_text}:{caller_id}"
            
        self._graph_edges.append((caller_id, target_id, "calls"))

    def _get_decorator_caller_id(self, decorator_node: Node):
        parent = decorator_node.parent
        if parent and parent.type == "decorated_definition":
            for child in parent.children:
                if child.type in ("function_definition", "class_definition"):
                    for candidate in self._collected_nodes:
                        if candidate["ts_node"].id == child.id:
                            return candidate["id"]
        return None

    def _process_references(self, tree):
        if not self._query:
            return
        query_cursor = QueryCursor(self._query)
        matches = query_cursor.matches(tree.root_node)

        for pattern_index, match_dict in matches:
            if "ref.expr" in match_dict:
                for node in match_dict["ref.expr"]:
                    target_name = node.child_by_field_name("attribute").text.decode(
                        "utf8"
                    )
                    obj_node = node.child_by_field_name("object")
                    receiver = obj_node.text.decode("utf8") if obj_node else None

                    if receiver == "self":
                        caller_id = self._find_enclosing_caller(node)
                        class_id = self._find_enclosing_class(node)
                        target_id = f"UNRESOLVED_ATTR:{target_name}:{class_id}"
                        self._graph_edges.append((caller_id, target_id, "references"))

    def _find_graph_parent(self, node: dict):
        current = node["ts_node"].parent
        while current:
            for candidate in self._collected_nodes:
                if candidate["ts_node"].id == current.id:
                    return candidate
            current = current.parent
        return None

    def _find_enclosing_caller(self, ts_node: Node):
        current = ts_node.parent
        while current:
            for candidate in self._collected_nodes:
                if candidate["ts_node"].id == current.id and candidate.get("type") in (
                    "function",
                    "method",
                    "class",
                ):
                    return candidate["id"]
            current = current.parent
        return self._module_name

    def _find_enclosing_class(self, ts_node: Node):
        current = ts_node.parent
        while current:
            for candidate in self._collected_nodes:
                if candidate["ts_node"].id == current.id and candidate.get("type") in (
                    "class",
                    "abstractclass",
                    "interface",
                ):
                    return candidate["id"]
            current = current.parent
        return None

    def _find_target_by_name(self, name: str):
        for node in self._collected_nodes:
            if node.get("name") == name and node.get("type") in (
                "function",
                "method",
                "class",
            ):
                return node["id"]
        return None

    def _find_class_by_name(self, name: str):
        base_name = name.split(".")[-1]
        for node in self._collected_nodes:
            if node.get("name") == base_name and node.get("type") in (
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


    def _is_method(self, node: Node):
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