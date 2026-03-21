import os


class ImportResolver:
    def __init__(self, supported_extensions=None):
        # Ha nem adunk meg kiterjesztéseket, beállítunk egy alapértelmezett listát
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
        """Végigmegy a függőben lévő importokon, és feloldja őket (belső vagy külső hivatkozásként)."""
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
        """Kicseréli az import node-okra mutató öröklődési éleket a tényleges ősosztályokra."""
        import_node_ids = {
            node["id"]
            for node in graph_builder.get_nodes()
            if node.get("type") == "import"
        }
        rewired_edges = []
        node_lookup = {n["id"]: n for n in graph_builder.get_nodes()}

        for source, target, label in graph_builder.get_edges():
            if label == "IMPLEMENTS" and source in import_node_ids:
                # JAVÍTÁS: Listát kérünk vissza, hátha több őst is fel kell oldani ugyanabból az importból
                new_sources = self._find_real_heritage_sources(source, target, node_lookup)
                if new_sources:
                    for new_src in new_sources:
                        if (new_src, target, label) not in rewired_edges:
                            rewired_edges.append((new_src, target, label))
                    continue

            rewired_edges.append((source, target, label))

        graph_builder.set_edges(rewired_edges)

    # --- Privát segédmetódusok az Importokhoz ---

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
            # Ha nincs specifikus elem, magára a modulra/fájlra hivatkozunk
            graph_builder.add_edge(imp["source_module_id"], target_rel_path, "IMPORT")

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
            # Teljes könyvtár import
            graph_builder.add_edge(imp["source_module_id"], mod_id, "IMPORT")

    def _add_import_edge(self, imp, target_id, name, graph_builder):
        graph_builder.add_edge(imp["source_module_id"], target_id, "IMPORT")

        if imp["node_id"] not in self._resolution_map:
            self._resolution_map[imp["node_id"]] = {}
        self._resolution_map[imp["node_id"]][name] = target_id

    # --- Privát segédmetódusok a Külső elemekhez ---

    def _get_or_create_ext_module(self, lib_name, graph_builder):
        if lib_name in self._external_modules:
            return self._external_modules[lib_name]

        mod_id = f"ext_mod_{lib_name}"
        graph_builder.add_node(
            mod_id, "external_module", name=lib_name, is_exported=False
        )
        self._external_modules[lib_name] = mod_id
        return mod_id

    def _get_or_create_ext_item(
        self, lib_name, item_name, parent_mod_id, graph_builder
    ):
        key = (lib_name, item_name)
        if key in self._external_items:
            return self._external_items[key]

        item_id = f"ext_item_{lib_name}_{item_name}"
        graph_builder.add_node(
            item_id, "external_class", name=item_name, is_exported=False
        )
        graph_builder.add_edge(parent_mod_id, item_id, "CONTAINS")
        self._external_items[key] = item_id
        return item_id

    # --- Privát segédmetódusok az Útvonal és Öröklődés kereséshez ---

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

    def _find_real_heritage_sources(self, import_source_id, child_id, node_lookup):
        child_node = node_lookup.get(child_id)
        if not child_node or "extends" not in child_node:
            return []

        extends_data = child_node["extends"]
        extends_list = extends_data if isinstance(extends_data, list) else [extends_data]

        resolved = []
        if import_source_id in self._resolution_map:
            # Végigmegyünk az összes implementált/kiterjesztett osztályon
            for needed_name in extends_list:
                if needed_name in self._resolution_map[import_source_id]:
                    resolved.append(self._resolution_map[import_source_id][needed_name])
                    
        return resolved

    def resolve_global_calls(self, graph_builder):
        """Feloldja a hívásokat, objektum metódusokat, és eldobja a projektben nem létezőket."""
        nodes = graph_builder.get_nodes()
        edges = graph_builder.get_edges()

        contains_map = {}
        implements_map = {}
        node_lookup = {n["id"]: n for n in nodes}
        name_to_id = {}  # Osztályok és modulok nevei alapján kereséshez

        method_lookup = {}  # methodName -> id
        func_lookup = {}  # funcName -> id

        # 1. Térkép építése a gyors kereséshez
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

        # 2. Öröklődési és tartalmazási hierarchia felépítése
        for src, trg, label in edges:
            if label == "CONTAINS":
                if src not in contains_map:
                    contains_map[src] = []
                contains_map[src].append(trg)
            elif label == "IMPLEMENTS":
                implements_map[trg] = src  # Trg a gyerek, src a szülő

        def find_method_in_class(class_id, method_name):
            for child_id in contains_map.get(class_id, []):
                child_node = node_lookup.get(child_id)
                if (
                    child_node
                    and child_node.get("type") == "method"
                    and child_node.get("name") == method_name
                ):
                    return child_id
            return None

        def find_parent_class_of_caller(caller_id):
            for parent_id, children in contains_map.items():
                if caller_id in children:
                    return parent_id
            return None

        resolved_edges = []
        for src, trg, label in edges:
            if label == "CALLS" and trg.startswith("UNRESOLVED_"):
                parts = trg.split(":")
                call_type = parts[0]
                target_name = parts[1]
                resolved_target = None

                # A: SUPER és THIS hívások (Pontos feloldás a hierarchiában)
                if call_type in ("UNRESOLVED_SUPER", "UNRESOLVED_THIS"):
                    caller_id = parts[2]
                    class_id = find_parent_class_of_caller(caller_id)
                    if class_id:
                        if call_type == "UNRESOLVED_THIS":
                            resolved_target = find_method_in_class(
                                class_id, target_name
                            )
                        if not resolved_target and class_id in implements_map:
                            parent_class_id = implements_map[class_id]
                            resolved_target = find_method_in_class(
                                parent_class_id, target_name
                            )

                # B: OBJEKTUM vagy KÜLSŐ MODUL metódus hívások (pl. myGarage.open() vagy ExternalClass.setup())
                elif call_type == "UNRESOLVED_METHOD":
                    receiver_name = parts[2]
                    # Ha a pont előtti rész egy ismert osztály vagy külső modul neve
                    if receiver_name in name_to_id:
                        resolved_target = name_to_id[receiver_name]
                    # Ha nem tudjuk mi az az objektum, de a projektben létezik ilyen metódus (best-effort tipp)
                    elif target_name in method_lookup:
                        resolved_target = method_lookup[target_name][0]

                # C: GLOBÁLIS/LOKÁLIS függvények (pl. honk())
                elif call_type == "UNRESOLVED_FUNC":
                    if target_name in func_lookup:
                        resolved_target = func_lookup[target_name][0]
                    elif (
                        target_name in method_lookup
                    ):  # Fallback, hátha valahol mégis létezik
                        resolved_target = method_lookup[target_name][0]

                # Ha sikerült feloldani, bekötjük. Ha nem (pl. console.log), akkor csendben eldobjuk!
                if resolved_target:
                    new_edge = (src, resolved_target, "CALLS")
                    if new_edge not in resolved_edges:
                        resolved_edges.append(new_edge)
                continue
            else:
                if (src, trg, label) not in resolved_edges:
                    resolved_edges.append((src, trg, label))

        graph_builder.set_edges(resolved_edges)
