import os

class ImportResolver:
    def __init__(self, supported_extensions=None):
        # Ha nem adunk meg kiterjesztéseket, beállítunk egy alapértelmezett listát
        self.supported_extensions = supported_extensions or [
            '.js', '.jsx', '.ts', '.tsx', '.py', '.java', '.cs', '.php', '.cpp', '.hpp', '.c', '.h'
        ]
        
        self._resolution_map = {}
        self._external_modules = {}
        self._external_items = {}

    def resolve_imports(self, pending_imports: list, export_registry: dict, graph_builder, project_root_path: str):
        """Végigmegy a függőben lévő importokon, és feloldja őket (belső vagy külső hivatkozásként)."""
        for imp in pending_imports:
            target_rel_path = self._resolve_path(imp["dir_path"], imp["source"], project_root_path)
            
            if target_rel_path and target_rel_path in export_registry:
                self._handle_internal_import(imp, target_rel_path, export_registry, graph_builder)
            else:
                self._handle_external_import(imp, graph_builder)

    def rewire_heritage_edges(self, graph_builder):
        """A korábbi 'Heritage Javítás' fázis: kicseréli az import node-okra mutató öröklődési éleket a tényleges ősosztályokra."""
        import_node_ids = {node["id"] for node in graph_builder.get_nodes() if node.get("type") == "import"}
        rewired_edges = []
        node_lookup = {n["id"]: n for n in graph_builder.get_nodes()}

        for source, target, label in graph_builder.get_edges():
            if label == "HERITAGE" and source in import_node_ids:
                new_source = self._find_real_heritage_source(source, target, node_lookup)
                if new_source:
                    rewired_edges.append((new_source, target, label))
                    continue
            
            rewired_edges.append((source, target, label))
        
        # Frissítjük a gráf éleit a javított listával
        graph_builder.set_edges(rewired_edges)

    # --- Privát segédmetódusok az Importokhoz ---

    def _handle_internal_import(self, imp, target_rel_path, export_registry, graph_builder):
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
                item_id = self._get_or_create_ext_item(lib_name, name, mod_id, graph_builder)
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
        graph_builder.add_node(mod_id, "external_module", name=lib_name, is_exported=False)
        self._external_modules[lib_name] = mod_id
        return mod_id

    def _get_or_create_ext_item(self, lib_name, item_name, parent_mod_id, graph_builder):
        key = (lib_name, item_name)
        if key in self._external_items:
            return self._external_items[key]
        
        item_id = f"ext_item_{lib_name}_{item_name}"
        graph_builder.add_node(item_id, "external_class", name=item_name, is_exported=False)
        graph_builder.add_edge(parent_mod_id, item_id, "CONTAINS")
        self._external_items[key] = item_id
        return item_id

    # --- Privát segédmetódusok az Útvonal és Öröklődés kereséshez ---

    def _resolve_path(self, current_dir: str, import_source: str, project_root_path: str) -> str:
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

    def _find_real_heritage_source(self, import_source_id, child_id, node_lookup):
        child_node = node_lookup.get(child_id)
        if not child_node or 'extends' not in child_node:
            return None
            
        needed_name = child_node['extends']
        
        if (import_source_id in self._resolution_map and 
            needed_name in self._resolution_map[import_source_id]):
            return self._resolution_map[import_source_id][needed_name]
            
        return None