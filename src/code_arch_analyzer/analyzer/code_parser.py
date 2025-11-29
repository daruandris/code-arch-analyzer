import os
from code_arch_analyzer.analyzer.js_parser import JSParser
from code_arch_analyzer.analyzer.ts_parser import TSParser
from code_arch_analyzer.analyzer.tsx_parser import TSXParser
from code_arch_analyzer.analyzer.cpp_parser import CPPParser
from code_arch_analyzer.analyzer.cs_parser import CSParser
from code_arch_analyzer.analyzer.java_parser import JAVAParser
from code_arch_analyzer.analyzer.py_parser import PYParser
from code_arch_analyzer.analyzer.php_parser import PHPParser

from code_arch_analyzer.analyzer.excluded_dirs import EXCLUDED_DIRECTORIES

class CodeParser:
    def __init__(self, path):
        if not os.path.isdir(path):
            raise ValueError(f"A megadott útvonal nem létezik vagy nem mappa: {path}")
        self.path = os.path.abspath(path)
        self.parsers = {
            '.js': JSParser(),
            '.jsx': JSParser(),
            '.ts': TSParser(),
            '.tsx': TSXParser(),
            '.cpp': CPPParser(),
            '.hpp': CPPParser(),
            '.c': CPPParser(),
            '.h': CPPParser(),
            '.cs': CSParser(),
            '.java': JAVAParser(),
            '.py': PYParser(),
            '.php': PHPParser()
        }
        self.supported_extensions = list(self.parsers.keys())
        self.nodes = []
        self.edges = []
        self.export_registry = {}
        self.pending_imports = []
        self.import_resolution_map = {}
        self._external_modules = {}
        self._external_items = {}

    def analyze(self):
        self._reset_state()
        self._scan_project()
        self._resolve_all_imports()
        self._rewire_heritage_edges()
        return self._format_output()

    def _reset_state(self):
        self.nodes = []
        self.edges = []
        self.export_registry = {}
        self.pending_imports = []
        self.import_resolution_map = {}
        self._external_modules = {}
        self._external_items = {}

    # --- 1. fázis: Szkennelés ---
    def _scan_project(self):
        for dir_path, dirs, file_names in os.walk(self.path):
            print(dir_path)
            dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRECTORIES]
            for filename in file_names:
                self._process_file(dir_path, filename)

    def _process_file(self, dir_path, filename):
        #print(f"Processing file: {filename}")
        _, ext = os.path.splitext(filename)
        parser = self.parsers.get(ext.lower())
        if not parser:
            return
        
        full_path = os.path.join(dir_path, filename)
        rel_path = os.path.relpath(full_path, self.path).replace("\\", "/")
        
        result = parser.analyze_file(full_path, rel_path)
        if not result:
            return

        self.nodes.extend(result["nodes"])
        self.edges.extend(result["edges"])
        
        # Exportok és Importok regisztrálása
        if rel_path not in self.export_registry:
            self.export_registry[rel_path] = {}

        for node in result["nodes"]:
            if node.get("is_exported"):
                self.export_registry[rel_path][node["name"]] = node["id"]
            
            if node["type"] == "import":
                self.pending_imports.append({
                    "node_id": node["id"],
                    "source_module_id": rel_path,
                    "dir_path": dir_path,
                    "source": node.get("import_source"),
                    "names": node.get("imported_names", [])
                })

    # --- 2. fázis: Import Feloldás ---
    def _resolve_all_imports(self):
        for imp in self.pending_imports:
            target_rel_path = self._resolve_file_path(imp["dir_path"], imp["source"])
            
            if target_rel_path and target_rel_path in self.export_registry:
                self._handle_internal_import(imp, target_rel_path)
            else:
                self._handle_external_import(imp)

    def _handle_internal_import(self, imp, target_rel_path):
        target_exports = self.export_registry[target_rel_path]
        linked_specific_item = False
        for name in imp["names"]:
            if name in target_exports:
                target_id = target_exports[name]
                self._add_import_edge(imp, target_id, name)
                linked_specific_item = True
        if not linked_specific_item:
            self._ensure_edge(imp["source_module_id"], target_rel_path, "IMPORT")

    def _handle_external_import(self, imp):
        lib_name = imp["source"]
        mod_id = self._get_or_create_ext_module(lib_name)
        
        if imp["names"]:
            for name in imp["names"]:
                item_id = self._get_or_create_ext_item(lib_name, name, mod_id)
                self._add_import_edge(imp, item_id, name)
        else:
            # Teljes könyvtár import
            self._ensure_edge(imp["source_module_id"], mod_id, "IMPORT")

    def _add_import_edge(self, imp, target_id, name):
        self.edges.append((imp["source_module_id"], target_id, "IMPORT"))
        
        if imp["node_id"] not in self.import_resolution_map:
            self.import_resolution_map[imp["node_id"]] = {}
        self.import_resolution_map[imp["node_id"]][name] = target_id

    # --- Segédfüggvények a külső elemekhez ---
    def _get_or_create_ext_module(self, lib_name):
        if lib_name in self._external_modules:
            return self._external_modules[lib_name]
        
        mod_id = f"ext_mod_{lib_name}"
        self.nodes.append({
            "id": mod_id, "name": lib_name, "type": "external_module", "is_exported": False
        })
        self._external_modules[lib_name] = mod_id
        return mod_id

    def _get_or_create_ext_item(self, lib_name, item_name, parent_mod_id):
        key = (lib_name, item_name)
        if key in self._external_items:
            return self._external_items[key]
        
        item_id = f"ext_item_{lib_name}_{item_name}"
        self.nodes.append({
            "id": item_id, "name": item_name, "type": "class", "is_exported": False
        })
        self.edges.append((parent_mod_id, item_id, "CONTAINS"))
        self._external_items[key] = item_id
        return item_id

    # --- 3. fázis: Heritage Javítás ---
    def _rewire_heritage_edges(self):
        import_node_ids = {node["id"] for node in self.nodes if node["type"] == "import"}
        rewired_edges = []
        node_lookup = {n["id"]: n for n in self.nodes}

        for source, target, label in self.edges:
            if label == "HERITAGE" and source in import_node_ids:
                # Megpróbáljuk javítani
                new_source = self._find_real_heritage_source(source, target, node_lookup)
                if new_source:
                    rewired_edges.append((new_source, target, label))
                    continue
            
            rewired_edges.append((source, target, label))
        
        self.edges = rewired_edges

    def _find_real_heritage_source(self, import_source_id, child_id, node_lookup):
        child_node = node_lookup.get(child_id)
        if not child_node or 'extends' not in child_node:
            return None
            
        needed_name = child_node['extends']
        
        if (import_source_id in self.import_resolution_map and 
            needed_name in self.import_resolution_map[import_source_id]):
            return self.import_resolution_map[import_source_id][needed_name]
            
        return None

    # --- 4. fázis: Formázás ---
    def _format_output(self):
        import_node_ids = {node["id"] for node in self.nodes if node["type"] == "import"}
        elements = []

        # Node-ok hozzáadása (Importok nélkül)
        for node in self.nodes:
            if node["type"] != "import":
                elements.append({
                    "data": {
                        "id": str(node["id"]),
                        "label": node.get("name", str(node["id"])),
                        "type": node.get("type", "")
                    }
                })

        # Élek hozzáadása (Import node-hoz kapcsolódók nélkül)
        for i, (source, target, label) in enumerate(self.edges):
            if source not in import_node_ids and target not in import_node_ids:
                elements.append({
                    "data": {
                        "id": f"e{i}",
                        "source": str(source),
                        "target": str(target),
                        "label": label
                    }
                })

        return {"elements": elements}

    # --- Egyéb Utility ---
    def _resolve_file_path(self, current_dir, import_source):
        base_path = os.path.normpath(os.path.join(current_dir, import_source))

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
            
            if not found:
                return None

        if full_path.startswith(self.path):
            return os.path.relpath(full_path, self.path).replace("\\", "/")
        return None

    def _ensure_edge(self, source, target, label):
        edge = (source, target, label)
        if edge not in self.edges:
            self.edges.append(edge)