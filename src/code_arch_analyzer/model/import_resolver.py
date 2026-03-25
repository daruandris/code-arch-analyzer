import os


class ImportResolver:
    def __init__(self, supported_extensions=None):
        self.supported_extensions = supported_extensions or [
            ".js",
            ".jsx",
            ".ts",
            ".tsx",
            ".py",
            ".java",
            ".cs",
            ".php",
            ".cpp",
            ".hpp",
            ".c",
            ".h",
        ]
        self._resolution_map = {}
        self._external_modules = {}
        self._external_items = {}

    def resolve_imports(
        self,
        pending_imports: list,
        export_registry: dict,
        graph_builder,
        project_root_path: str,
    ):
        for imp in pending_imports:
            target_rel_path = self._resolve_path(
                imp["dir_path"], imp["source"], project_root_path
            )

            if target_rel_path and target_rel_path in export_registry:
                self._handle_internal_import(
                    imp, target_rel_path, export_registry, graph_builder
                )
            else:
                self._handle_external_import(imp, graph_builder)

    def rewire_heritage_edges(self, graph_builder):
        import_node_ids = {
            node["id"]
            for node in graph_builder.get_nodes()
            if node.get("type") == "import"
        }
        rewired_edges = []
        node_lookup = {n["id"]: n for n in graph_builder.get_nodes()}

        for source, target, label, weight in graph_builder.get_edges():
            if label in ("implements", "inherits") and target in import_node_ids:
                new_targets = self._find_real_heritage_sources(
                    target, source, node_lookup, label
                )
                if new_targets:
                    for new_trg in new_targets:
                        if (source, new_trg, label, weight) not in rewired_edges:
                            rewired_edges.append((source, new_trg, label, weight))
                    continue

            rewired_edges.append((source, target, label, weight))

        graph_builder.set_edges(rewired_edges)

    def resolve_global_calls(self, graph_builder):
        nodes = graph_builder.get_nodes()
        edges = graph_builder.get_edges()

        contains_map = {}
        implements_map = {}
        node_lookup = {n["id"]: n for n in nodes}
        name_to_id = {}
        method_lookup = {}
        func_lookup = {}
        attr_lookup = {}

        for n in nodes:
            n_type = n.get("type")
            n_name = n.get("name")
            n_id = n["id"]

            if n_name:
                name_to_id[n_name] = n_id
                if n_type == "method":
                    if n_name not in method_lookup:
                        method_lookup[n_name] = []
                    method_lookup[n_name].append(n_id)
                elif n_type == "function":
                    if n_name not in func_lookup:
                        func_lookup[n_name] = []
                    func_lookup[n_name].append(n_id)
                elif n_type == "attribute":
                    if n_name not in attr_lookup:
                        attr_lookup[n_name] = []
                    attr_lookup[n_name].append(n_id)

        for src, trg, label, weight in edges:
            if label == "contains":
                if src not in contains_map:
                    contains_map[src] = []
                contains_map[src].append(trg)
            elif label in ("implements", "inherits"):
                if src not in implements_map:
                    implements_map[src] = []
                implements_map[src].append(trg)

        resolved_edges = []
        for src, trg, label, weight in edges:
            if label == "calls" and trg.startswith("UNRESOLVED_"):
                parts = trg.split(":")
                call_type = parts[0]
                target_name = parts[1]
                resolved_target = None

                if call_type in ("UNRESOLVED_SUPER", "UNRESOLVED_THIS"):
                    caller_id = parts[2]
                    class_id = self._find_parent_class_of_caller(
                        caller_id, contains_map
                    )
                    if class_id:
                        if call_type == "UNRESOLVED_THIS":
                            resolved_target = self._find_method_in_class(
                                class_id, target_name, contains_map, node_lookup
                            )
                        if not resolved_target and class_id in implements_map:
                            for parent_class_id in implements_map[class_id]:
                                resolved_target = self._find_method_in_class(
                                    parent_class_id,
                                    target_name,
                                    contains_map,
                                    node_lookup,
                                )
                                if resolved_target:
                                    break

                elif call_type == "UNRESOLVED_METHOD":
                    receiver_name = parts[2]

                    if receiver_name in name_to_id:
                        receiver_id = name_to_id[receiver_name]
                        receiver_node = node_lookup.get(receiver_id)

                        if receiver_node:
                            r_type = receiver_node.get("type")

                            if r_type in (
                                "class",
                                "abstractclass",
                                "interface",
                                "extclass",
                            ):
                                resolved_target = self._find_method_in_class(
                                    receiver_id, target_name, contains_map, node_lookup
                                )
                                if (
                                    not resolved_target
                                    and receiver_id in implements_map
                                ):
                                    for parent_class_id in implements_map[receiver_id]:
                                        resolved_target = self._find_method_in_class(
                                            parent_class_id,
                                            target_name,
                                            contains_map,
                                            node_lookup,
                                        )
                                        if resolved_target:
                                            break

                            elif r_type == "extmodule":
                                lib_name = receiver_node.get("name")
                                resolved_target = self._get_or_create_ext_item(
                                    lib_name,
                                    target_name,
                                    receiver_id,
                                    graph_builder,
                                    node_type="function",
                                )

                            elif r_type == "module":
                                for child_id in contains_map.get(receiver_id, []):
                                    child_node = node_lookup.get(child_id)
                                    if (
                                        child_node
                                        and child_node.get("name") == target_name
                                        and child_node.get("type")
                                        in ("function", "method")
                                    ):
                                        resolved_target = child_id
                                        break

                    if not resolved_target and target_name in method_lookup:
                        resolved_target = method_lookup[target_name][0]

                elif call_type == "UNRESOLVED_FUNC":
                    caller_id = parts[2] if len(parts) > 2 else None

                    if caller_id:
                        module_id = caller_id.split("@")[0]
                        for imp_node_id, resolved_names in self._resolution_map.items():
                            if imp_node_id.startswith(module_id + "@"):
                                if target_name in resolved_names:
                                    resolved_target = resolved_names[target_name]
                                    break

                    if not resolved_target and target_name in func_lookup:
                        resolved_target = func_lookup[target_name][0]
                    elif not resolved_target and target_name in method_lookup:
                        resolved_target = method_lookup[target_name][0]

                if resolved_target:
                    resolved_edges.append((src, resolved_target, "calls", weight))
                else:
                    resolved_edges.append((src, trg, label, weight))
                continue

            elif label == "references" and trg.startswith("UNRESOLVED_ATTR"):
                parts = trg.split(":")
                target_name = parts[1]
                class_id = parts[2] if len(parts) > 2 and parts[2] != "None" else None
                resolved_target = None

                if class_id:
                    resolved_target = self._find_attr_in_class(
                        class_id, target_name, contains_map, node_lookup
                    )
                    if not resolved_target and class_id in implements_map:
                        for parent_class_id in implements_map[class_id]:
                            resolved_target = self._find_attr_in_class(
                                parent_class_id, target_name, contains_map, node_lookup
                            )
                            if resolved_target:
                                break

                if not resolved_target and target_name in attr_lookup:
                    resolved_target = attr_lookup[target_name][0]

                if resolved_target:
                    resolved_edges.append((src, resolved_target, "references", weight))
                continue

            else:
                resolved_edges.append((src, trg, label, weight))

        current_graph_edges = graph_builder.get_edges()
        for edge in current_graph_edges:
            if edge not in edges and edge not in resolved_edges:
                resolved_edges.append(edge)

        graph_builder.set_edges(resolved_edges)

    def _resolve_path(
        self, current_dir: str, import_source: str, project_root_path: str
    ) -> str:
        base_path = os.path.normpath(os.path.join(current_dir, import_source))
        full_path = None

        if os.path.isfile(base_path):
            full_path = base_path
        else:
            found = False
            for ext in self.supported_extensions:
                candidate = base_path + ext
                if os.path.isfile(candidate):
                    full_path = candidate
                    found = True
                    break

            if not found and os.path.isdir(base_path):
                for ext in self.supported_extensions:
                    candidate = os.path.join(base_path, f"index{ext}")
                    if os.path.isfile(candidate):
                        full_path = candidate
                        found = True
                        break

        if full_path and full_path.startswith(project_root_path):
            return os.path.relpath(full_path, project_root_path).replace("\\", "/")
        return None

    def _handle_internal_import(
        self, imp, target_rel_path, export_registry, graph_builder
    ):
        target_exports = export_registry[target_rel_path]
        linked_specific_item = False

        for name in imp.get("names", []):
            if name in target_exports:
                target_id = target_exports[name]
                self._add_import_edge(imp, target_id, name, graph_builder)
                linked_specific_item = True

        if not linked_specific_item:
            graph_builder.add_edge(imp["source_module_id"], target_rel_path, "imports")

    def _handle_external_import(self, imp, graph_builder):
        lib_name = imp["source"]
        mod_id = self._get_or_create_ext_module(lib_name, graph_builder)

        if imp.get("names"):
            for name in imp["names"]:
                item_id = self._get_or_create_ext_item(
                    lib_name, name, mod_id, graph_builder
                )
                self._add_import_edge(imp, item_id, name, graph_builder)
        else:
            graph_builder.add_edge(imp["source_module_id"], mod_id, "imports")

    def _add_import_edge(self, imp, target_id, name, graph_builder):
        graph_builder.add_edge(imp["source_module_id"], target_id, "imports")

        if imp["node_id"] not in self._resolution_map:
            self._resolution_map[imp["node_id"]] = {}
        self._resolution_map[imp["node_id"]][name] = target_id

    def _get_or_create_ext_module(self, lib_name, graph_builder):
        if lib_name in self._external_modules:
            return self._external_modules[lib_name]

        mod_id = f"ext_mod_{lib_name}"
        graph_builder.add_node(mod_id, "extmodule", name=lib_name, is_exported=False)
        self._external_modules[lib_name] = mod_id
        return mod_id

    def _get_or_create_ext_item(
        self, lib_name, item_name, parent_mod_id, graph_builder, node_type="extclass"
    ):
        key = (lib_name, item_name)
        if key in self._external_items:
            return self._external_items[key]

        item_id = f"ext_item_{lib_name}_{item_name}"
        graph_builder.add_node(item_id, node_type, name=item_name, is_exported=False)
        graph_builder.add_edge(parent_mod_id, item_id, "contains")
        self._external_items[key] = item_id
        return item_id

    def _find_real_heritage_sources(
        self, import_source_id, child_id, node_lookup, original_label
    ):
        child_node = node_lookup.get(child_id)
        if not child_node or "heritage" not in child_node:
            return []

        heritage_list = child_node["heritage"]

        resolved = []
        if import_source_id in self._resolution_map:
            for rel_type, needed_name in heritage_list:
                if (
                    rel_type == original_label
                    and needed_name in self._resolution_map[import_source_id]
                ):
                    resolved.append(self._resolution_map[import_source_id][needed_name])

        return resolved

    def _find_method_in_class(self, class_id, method_name, contains_map, node_lookup):
        for child_id in contains_map.get(class_id, []):
            child_node = node_lookup.get(child_id)
            if (
                child_node
                and child_node.get("type") == "method"
                and child_node.get("name") == method_name
            ):
                return child_id
        return None

    def _find_attr_in_class(self, class_id, attr_name, contains_map, node_lookup):
        for child_id in contains_map.get(class_id, []):
            child_node = node_lookup.get(child_id)
            if (
                child_node
                and child_node.get("type") == "attribute"
                and child_node.get("name") == attr_name
            ):
                return child_id
        return None

    def _find_parent_class_of_caller(self, caller_id, contains_map):
        for parent_id, children in contains_map.items():
            if caller_id in children:
                return parent_id
        return None
