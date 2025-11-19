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
                              pending_imports.append({
                                  "node_id": node["id"],
                                  "dir_path": dir_path,
                                  "source": node.get("import_source"),
                                  "names": node.get("imported_names", [])
                              })

        for imp in pending_imports:
            target_rel_path = self._resolve_import_path(imp["dir_path"], imp["source"])
            
            if target_rel_path and target_rel_path in export_registry:
                target_exports = export_registry[target_rel_path]
                
                for imported_name in imp["names"]:
                    if imported_name in target_exports:
                        target_node_id = target_exports[imported_name]
                        
                        global_edges.append((imp["node_id"], target_node_id, "RESOLVED_IMPORT"))
                    else:
                        pass
            else:
                pass

        elements = []

        for node in global_nodes:
            elements.append({
                "data": {
                    "id": str(node["id"]),
                    "label": node.get("name", str(node["id"])),
                    "type": node.get("type", "")
                }
            })

        for i, edge in enumerate(global_edges):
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