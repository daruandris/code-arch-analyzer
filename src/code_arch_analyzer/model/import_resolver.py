class PathResolver:
    def __init__(self, supported_extensions, file_system):
        self.supported_extensions = supported_extensions
        self._file_system = file_system

    def resolve(
        self, current_dir: str, import_source: str, project_root_path: str
    ) -> str:
        proj_root_norm = self._file_system.normpath(project_root_path)

        # 1. Alapvető útvonalak (Relatív importok, vagy pontos abszolút importok)
        base_paths_to_check = [
            # A) Relatív import a jelenlegi mappából (pl. JS/TS: './valami')
            self._file_system.normpath(
                self._file_system.join_path(current_dir, import_source)
            ),
            # B) Abszolút import a projekt gyökeréből (pl. 'src/model/...')
            self._file_system.normpath(
                self._file_system.join_path(proj_root_norm, import_source)
            ),
            # C) Bónusz: Abszolút import egy feltételezett "src" mappából
            self._file_system.normpath(
                self._file_system.join_path(proj_root_norm, "src", import_source)
            ),
        ]

        # 2. ÚJ LOGIKA (Suffix Matching): A gyökérfüggetlen feloldás
        # Felbontjuk az importot (pl. "a/b/c" -> ["a", "b", "c"])
        parts = import_source.replace("\\", "/").split("/")

        # Balról jobbra haladva vágjuk le a modul nevét, és nézzük meg,
        # hogy a maradék útvonal létezik-e a mi projektünkben.
        # Ez megoldja azt, amikor az import tartalmazza a főkönyvtár nevét is!
        for i in range(1, len(parts)):
            truncated_source = "/".join(parts[i:])
            base_paths_to_check.append(
                self._file_system.normpath(
                    self._file_system.join_path(proj_root_norm, truncated_source)
                )
            )
            base_paths_to_check.append(
                self._file_system.normpath(
                    self._file_system.join_path(proj_root_norm, "src", truncated_source)
                )
            )

        full_path = None

        # 3. Végigmegyünk az összes lehetséges útvonalon, amíg meg nem találjuk
        for base_path in base_paths_to_check:
            # Fájl ellenőrzés (ha már eleve benne van a kiterjesztés)
            if self._file_system.is_file(base_path):
                full_path = base_path
                break

            # Kiterjesztések hozzápróbálása (.py, .js, .ts stb.)
            for ext in self.supported_extensions:
                candidate = base_path + ext
                if self._file_system.is_file(candidate):
                    full_path = candidate
                    break

            if full_path:
                break

            # Könyvtár ellenőrzés (Package importok esetén)
            if self._file_system.is_dir(base_path):
                for ext in self.supported_extensions:
                    # Python csomagok (__init__.py)
                    candidate_init = self._file_system.join_path(
                        base_path, f"__init__{ext}"
                    )
                    if self._file_system.is_file(candidate_init):
                        full_path = candidate_init
                        break

                    # JS/TS csomagok (index.js)
                    candidate_index = self._file_system.join_path(
                        base_path, f"index{ext}"
                    )
                    if self._file_system.is_file(candidate_index):
                        full_path = candidate_index
                        break

            if full_path:
                break

        # 4. Ha megvan a fájl, garantáljuk, hogy relatív útvonalat adunk vissza
        if full_path:
            full_path_norm = self._file_system.normpath(full_path)
            if full_path_norm.startswith(proj_root_norm):
                rel_path = self._file_system.relpath(full_path_norm, proj_root_norm)
                return rel_path.replace("\\", "/")

        return None


class GraphLookupContext:
    def __init__(self, nodes, edges):
        self.node_lookup = {n["id"]: n for n in nodes}
        self.name_to_id = {}
        self.method_lookup = {}
        self.func_lookup = {}
        self.attr_lookup = {}
        self.contains_map = {}
        self.implements_map = {}
        self._build(nodes, edges)

    def _build(self, nodes, edges):
        for n in nodes:
            n_type, n_name, n_id = n.get("type"), n.get("name"), n["id"]
            if n_name:
                self.name_to_id[n_name] = n_id
                if n_type == "method":
                    self.method_lookup.setdefault(n_name, []).append(n_id)
                elif n_type == "function":
                    self.func_lookup.setdefault(n_name, []).append(n_id)
                elif n_type == "attribute":
                    self.attr_lookup.setdefault(n_name, []).append(n_id)

        for src, trg, label, weight in edges:
            if label == "contains":
                self.contains_map.setdefault(src, []).append(trg)
            elif label in ("implements", "inherits"):
                self.implements_map.setdefault(src, []).append(trg)


class HeritageResolver:
    def __init__(self, resolution_map):
        self._resolution_map = resolution_map

    def rewire(self, graph_builder):
        import_node_ids = {
            n["id"] for n in graph_builder.get_nodes() if n.get("type") == "import"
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
                        edge = (source, new_trg, label, weight)
                        if edge not in rewired_edges:
                            rewired_edges.append(edge)
                    continue
            rewired_edges.append((source, target, label, weight))
        graph_builder.set_edges(rewired_edges)

    def _find_real_heritage_sources(
        self, import_source_id, child_id, node_lookup, original_label
    ):
        child_node = node_lookup.get(child_id)
        if not child_node or "heritage" not in child_node:
            return []

        resolved = []
        if import_source_id in self._resolution_map:
            for rel_type, needed_name in child_node["heritage"]:
                if (
                    rel_type == original_label
                    and needed_name in self._resolution_map[import_source_id]
                ):
                    resolved.append(self._resolution_map[import_source_id][needed_name])
        return resolved


class CallResolver:
    def __init__(self, resolution_map):
        self._resolution_map = resolution_map

    def resolve(self, graph_builder):
        ctx = GraphLookupContext(graph_builder.get_nodes(), graph_builder.get_edges())
        resolved_edges = []

        for src, trg, label, weight in graph_builder.get_edges():
            if label == "calls" and trg.startswith("UNRESOLVED_"):
                resolved_target = self._resolve_call(trg, ctx)
                target = resolved_target if resolved_target else trg
                resolved_edges.append((src, target, "calls", weight))

            elif label == "references" and trg.startswith("UNRESOLVED_ATTR"):
                resolved_target = self._resolve_attr(trg, ctx)
                target = resolved_target if resolved_target else trg
                resolved_edges.append((src, target, "references", weight))

            else:
                resolved_edges.append((src, trg, label, weight))

        graph_builder.set_edges(resolved_edges)

    def _resolve_call(self, unresolved_target, ctx: GraphLookupContext):
        parts = unresolved_target.split(":")
        call_type, target_name = parts[0], parts[1]

        receiver_id = parts[2] if len(parts) > 2 else None
        arg_count = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else None

        if call_type in ("UNRESOLVED_SUPER", "UNRESOLVED_THIS"):
            return self._resolve_self_or_super(receiver_id, target_name, arg_count, ctx)

        elif call_type == "UNRESOLVED_METHOD":
            return self._resolve_method_call(receiver_id, target_name, arg_count, ctx)

        elif call_type == "UNRESOLVED_FUNC":
            return self._resolve_func_call(receiver_id, target_name, arg_count, ctx)

        return None

    def _resolve_self_or_super(self, caller_id, target_name, arg_count, ctx):
        class_id = self._find_parent_class_of_caller(caller_id, ctx.contains_map)
        if class_id:
            resolved = self._find_method_in_class(
                class_id, target_name, arg_count, ctx.contains_map, ctx.node_lookup
            )
            if resolved:
                return resolved

            for parent_class_id in ctx.implements_map.get(class_id, []):
                resolved = self._find_method_in_class(
                    parent_class_id,
                    target_name,
                    arg_count,
                    ctx.contains_map,
                    ctx.node_lookup,
                )
                if resolved:
                    return resolved
        return None

    def _resolve_method_call(self, receiver_name, target_name, arg_count, ctx):
        receiver_id = ctx.name_to_id.get(receiver_name)
        if receiver_id:
            receiver_node = ctx.node_lookup.get(receiver_id)
            if receiver_node:
                r_type = receiver_node.get("type")
                if r_type in ("class", "abstractclass", "interface", "extclass"):
                    resolved = self._find_method_in_class(
                        receiver_id,
                        target_name,
                        arg_count,
                        ctx.contains_map,
                        ctx.node_lookup,
                    )
                    if resolved:
                        return resolved
                    for parent_class_id in ctx.implements_map.get(receiver_id, []):
                        resolved = self._find_method_in_class(
                            parent_class_id,
                            target_name,
                            arg_count,
                            ctx.contains_map,
                            ctx.node_lookup,
                        )
                        if resolved:
                            return resolved
                elif r_type == "module":
                    for child_id in ctx.contains_map.get(receiver_id, []):
                        child = ctx.node_lookup.get(child_id)
                        if (
                            child
                            and child.get("name") == target_name
                            and child.get("type") in ("function", "method")
                        ):
                            return child_id

        candidates = ctx.method_lookup.get(target_name, [])
        if candidates:
            if arg_count is not None:
                for c_id in candidates:
                    if ctx.node_lookup.get(c_id, {}).get("param_count") == arg_count:
                        return c_id
            return candidates[0]
        return None

    def _resolve_func_call(self, caller_id, target_name, arg_count, ctx):
        if caller_id:
            module_id = caller_id.split("@")[0]
            for imp_node_id, resolved_names in self._resolution_map.items():
                if (
                    imp_node_id.startswith(module_id + "@")
                    and target_name in resolved_names
                ):
                    return resolved_names[target_name]

        for lookup in (ctx.func_lookup, ctx.method_lookup):
            candidates = lookup.get(target_name, [])
            if candidates:
                if arg_count is not None:
                    for c_id in candidates:
                        if (
                            ctx.node_lookup.get(c_id, {}).get("param_count")
                            == arg_count
                        ):
                            return c_id
                return candidates[0]
        return None

    def _resolve_attr(self, unresolved_target, ctx: GraphLookupContext):
        parts = unresolved_target.split(":")
        target_name = parts[1]
        class_id = parts[2] if len(parts) > 2 and parts[2] != "None" else None

        if class_id:
            resolved = self._find_attr_in_class(
                class_id, target_name, ctx.contains_map, ctx.node_lookup
            )
            if resolved:
                return resolved
            for parent_class_id in ctx.implements_map.get(class_id, []):
                resolved = self._find_attr_in_class(
                    parent_class_id, target_name, ctx.contains_map, ctx.node_lookup
                )
                if resolved:
                    return resolved

        if target_name in ctx.attr_lookup:
            return ctx.attr_lookup[target_name][0]
        return None

    def _find_method_in_class(
        self, class_id, method_name, arg_count, contains_map, node_lookup
    ):
        candidates = []
        for child_id in contains_map.get(class_id, []):
            child_node = node_lookup.get(child_id)
            if child_node and child_node.get("type") == "method":
                if (
                    child_node.get("name") == method_name
                    or child_node.get("label") == method_name
                ):
                    candidates.append(child_node)

        if not candidates:
            return None

        if arg_count is not None:
            for cand in candidates:
                if cand.get("param_count") == arg_count:
                    return cand["id"]

        return candidates[0]["id"]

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


class ImportResolver:
    def __init__(self, file_system, supported_extensions=None):
        self._file_system = file_system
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

        self._path_resolver = PathResolver(self.supported_extensions, self._file_system)
        self._heritage_resolver = HeritageResolver(self._resolution_map)
        self._call_resolver = CallResolver(self._resolution_map)

    def resolve_imports(
        self,
        pending_imports: list,
        export_registry: dict,
        graph_builder,
        project_root_path: str,
    ):
        for imp in pending_imports:
            target_rel_path = self._path_resolver.resolve(
                imp["dir_path"], imp["source"], project_root_path
            )

            if target_rel_path and target_rel_path in export_registry:
                self._handle_internal_import(
                    imp, target_rel_path, export_registry, graph_builder
                )
            else:
                self._handle_external_import(imp, graph_builder)

    def rewire_heritage_edges(self, graph_builder):
        self._heritage_resolver.rewire(graph_builder)

    def resolve_global_calls(self, graph_builder):
        self._call_resolver.resolve(graph_builder)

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
        self._resolution_map.setdefault(imp["node_id"], {})[name] = target_id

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

    def resolve_directory_hierarchy(self, graph_builder):
        existing_nodes = {n["id"] for n in graph_builder.get_nodes()}
        nodes_to_add = []
        edges_to_add = []

        for node in graph_builder.get_nodes():
            if node["type"] == "module":
                parts = str(node["id"]).split("/")

                if len(parts) > 1:
                    current_dir_id = ""
                    for i in range(len(parts) - 1):
                        folder_name = parts[i]
                        parent_dir_id = current_dir_id

                        current_dir_id = (
                            f"{current_dir_id}/{folder_name}"
                            if current_dir_id
                            else folder_name
                        )

                        if current_dir_id not in existing_nodes:
                            nodes_to_add.append(
                                {
                                    "id": current_dir_id,
                                    "type": "module",
                                    "name": folder_name,
                                    "is_exported": True,
                                }
                            )
                            existing_nodes.add(current_dir_id)

                        if parent_dir_id:
                            edges_to_add.append(
                                (parent_dir_id, current_dir_id, "contains")
                            )

                    edges_to_add.append((current_dir_id, node["id"], "contains"))

        for n in nodes_to_add:
            graph_builder.add_node(n["id"], n["type"], **n)

        for src, trg, label in edges_to_add:
            graph_builder.add_edge(src, trg, label)
