import os
from analyzer.js_parser import JSParser

class CodeParser:
    def __init__(self, path):
        if not os.path.isdir(path):
            raise ValueError(f"A megadott útvonal nem létezik vagy nem mappa: {path}")
        self.path = os.path.abspath(path)
        self.javascriptParser = JSParser()

    def _resolve_import_path(self, current_file_dir, import_source):
        if not (import_source.startswith('./') or import_source.startswith('../')):
            return None
        full_path = os.path.normpath(os.path.join(current_file_dir, import_source))
        if not full_path.endswith('.js'):
            full_path += '.js'
        if full_path.startswith(self.path):
            rel_path = os.path.relpath(full_path, self.path).replace("\\", "/")
            return rel_path
            
        return None

    def analyze(self):
        global_nodes = []
        global_edges = []
        export_registry = {} 
        pending_imports = []

        for dir_path, _, file_names in os.walk(self.path):
            for filename in file_names:
                name, ext = os.path.splitext(filename)
                if ext == ".js":
                  full_path = os.path.join(dir_path, filename)
                  
                  rel_path = os.path.relpath(full_path, self.path).replace("\\", "/")
                  
                  result = self.javascriptParser.analyze_file(full_path, rel_path)
                  
                  if result:
                      global_nodes.extend(result["nodes"])
                      global_edges.extend(result["edges"])
                      
                      if rel_path not in export_registry:
                          export_registry[rel_path] = {}

                      for node in result["nodes"]:
                          if node.get("is_exported"):
                              export_registry[rel_path][node["name"]] = node["id"]
                          
                          if node["type"] == "import":
                              print("Pending import: ")
                              print(node)
                              pending_imports.append({
                                  "node_id": node["id"],
                                  "source_module_id": rel_path,
                                  "dir_path": dir_path,
                                  "source": node.get("import_source"),
                                  "names": node.get("imported_names", [])
                              })

        created_external_modules = {}
        created_external_items = {}
        new_nodes_buffer = []

        def get_or_create_ext_module(lib_name):
            if lib_name in created_external_modules:
                return created_external_modules[lib_name]
            
            mod_id = f"ext_mod_{lib_name}"
            mod_node = {
                "id": mod_id,
                "name": lib_name,
                "type": "module",
                "is_exported": False
            }
            created_external_modules[lib_name] = mod_id
            new_nodes_buffer.append(mod_node)
            return mod_id

        def get_or_create_ext_item(lib_name, item_name, parent_mod_id):
            key = (lib_name, item_name)
            if key in created_external_items:
                return created_external_items[key]
            
            item_id = f"ext_item_{lib_name}_{item_name}"
            item_node = {
                "id": item_id,
                "name": item_name,
                "type": "class",
                "is_exported": False
            }
            created_external_items[key] = item_id
            new_nodes_buffer.append(item_node)
            global_edges.append((parent_mod_id, item_id, "CONTAINS"))

            return item_id

        for imp in pending_imports:
            target_rel_path = self._resolve_import_path(imp["dir_path"], imp["source"])
            import_source_name = imp["source"]

            if target_rel_path and target_rel_path in export_registry:
                target_exports = export_registry[target_rel_path]
                
                found_all = True
                for imported_name in imp["names"]:
                    if imported_name in target_exports:
                        target_node_id = target_exports[imported_name]
                        global_edges.append((imp["source_module_id"], target_node_id, "IMPORT"))
                    else:
                        found_all = False
                
                if found_all and len(imp["names"]) > 0:
                    continue

            ext_mod_id = get_or_create_ext_module(import_source_name)

            if imp["names"]:
                for imported_name in imp["names"]:
                    item_id = get_or_create_ext_item(import_source_name, imported_name, ext_mod_id)
                    global_edges.append((imp["source_module_id"], item_id, "IMPORT"))

            else:
                edge_exists = False
                for edge in global_edges:
                    if edge[0] == imp["source_module_id"] and edge[1] == ext_mod_id and edge[2] == "IMPORT":
                        edge_exists = True
                        break
                
                if not edge_exists:
                    global_edges.append((imp["source_module_id"], ext_mod_id, "IMPORT"))
            
        global_nodes.extend(new_nodes_buffer)

        final_nodes = []
        import_node_ids = set()

        for node in global_nodes:
            if node["type"] == "import":
                import_node_ids.add(node["id"])
            else:
                final_nodes.append(node)

        final_edges = []
        for edge in global_edges:
            source, target, label = edge
            if target in import_node_ids:
                continue
            if source in import_node_ids:
                continue
            final_edges.append(edge)

        elements = []

        for node in final_nodes:
            elements.append({
                "data": {
                    "id": str(node["id"]),
                    "label": node.get("name", str(node["id"])),
                    "type": node.get("type", "")
                }
            })

        for i, edge in enumerate(final_edges):
            elements.append({
                "data": {
                    "id": f"e{i}",
                    "source": str(edge[0]),
                    "target": str(edge[1]),
                    "label": edge[2]
                }
            })

        return {"elements": elements}

if __name__ == "__main__":
    try:
        test_path = "C:\\Users\\darua\\Documents\\egyetem\\6.félév\\szakdolgozat\\test"
        if os.path.exists(test_path):
            parser = CodeParser(test_path)
            graph = parser.analyze()
            print(f"Elemzés kész. Elemek száma: {len(graph['elements'])}")
    except Exception as e:
        print(f"Hiba: {e}")