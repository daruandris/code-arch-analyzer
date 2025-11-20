import tree_sitter_javascript as tsjavascript
from tree_sitter import Language, Parser, Node
import ntpath

class JSParser:
    def __init__(self):
        self.JS_LANGUAGE = Language(tsjavascript.language())
        self.parser = Parser(self.JS_LANGUAGE)
        self.module_name = ""
        self._collected_items = [] 
        self.nodes = []
        self.edges = []

    def _identify_node(self, node: Node):
        node_type = node.type
        name = "[Anonymous]"
        unique_id = f"{self.module_name}@{node.id}"
        graph_node_type = node_type
        is_exported = False
        import_source = None
        imported_names = []

        if node_type == "program":
            name = self.module_name
            unique_id = self.module_name
            graph_node_type = "module"
        
        elif node_type in ('function_declaration', 'class_declaration', 'method_definition'):
            name_node = node.child_by_field_name('name')
            if name_node:
                name = name_node.text.decode("utf8")
            
            if node.parent and node.parent.type == 'export_statement':
                is_exported = True

        elif node_type == 'import_statement':            
            source_node = node.child_by_field_name('source')
            if not source_node: return None
            
            source_text = source_node.text.decode("utf8")[1:-1]
            import_source = source_text
            
            clause_text = ""
            for child in node.children:
                if child.type == 'import_clause':
                    for subchild in child.children:
                        if subchild.type == "named_imports":
                            for specifier in subchild.children:
                                if specifier.type == 'import_specifier':
                                    imp_name_node = specifier.child_by_field_name('name')
                                    if imp_name_node:
                                        imp_name = imp_name_node.text.decode("utf8")
                                        imported_names.append(imp_name)
                                        clause_text += imp_name + ","
                        elif subchild.type == "identifier":
                            imp_name = subchild.text.decode("utf8")
                            imported_names.append(imp_name)
                            clause_text += imp_name + ","

            name = f"{source_text}>{clause_text[:-1]}" if clause_text else f"{source_text}>"
            graph_node_type = "import"
        
        elif node_type == 'variable_declarator':
            value_node = node.child_by_field_name('value')
            if value_node and value_node.type in ('arrow_function', 'function_expression', 'class'):
                name_node = node.child_by_field_name('name')
                if name_node:
                    name = name_node.text.decode("utf8")
                graph_node_type = value_node.type
                
                if (node.parent and node.parent.parent and 
                    node.parent.parent.type == 'export_statement'):
                    is_exported = True
            else:
                return None

        elif node_type in ('lexical_declaration', 'variable_declaration'):
             declarator = node.child(0)
             if declarator and declarator.type == 'variable_declarator':
                 value_node = declarator.child_by_field_name('value')
                 if value_node and value_node.type not in ('arrow_function', 'function_expression', 'class'):
                     name_node = declarator.child_by_field_name('name')
                     if name_node:
                         name = name_node.text.decode("utf8")
                         graph_node_type = "variable"
                         
                         if node.parent and node.parent.type == 'export_statement':
                            is_exported = True
                     else:
                         return None
                 else:
                     return None
             else:
                return None
             
        elif node_type == 'class_heritage':
            if node.child_count > 1:
                name = node.child(1).text.decode("utf8")
                graph_node_type = 'class_heritage'
            else:
                return None
        
        elif node_type == 'export_statement':
            return None

        else:
            return None

        return {
            "id": unique_id,
            "name": name,
            "type": graph_node_type,
            "ts_node": node,
            "is_exported": is_exported,
            "import_source": import_source,
            "imported_names": imported_names
        }

    def _collect_nodes(self, cursor):
        while True:
            node = cursor.node
            details = self._identify_node(node)
            
            if details:
                self._collected_items.append(details)

            if node.type != 'import_statement' and cursor.goto_first_child():
                continue
            if cursor.goto_next_sibling():
                continue
            while True:
                if not cursor.goto_parent():
                    return
                if cursor.goto_next_sibling():
                    break

    def _build_local_relationships(self):
        def find_graph_parent(item):
            current = item['ts_node'].parent
            while current:
                for candidate in self._collected_items:
                    if candidate['ts_node'].id == current.id:
                        return candidate
                current = current.parent
            return None

        extra_nodes = []

        for item in self._collected_items:
            parent_item = find_graph_parent(item)
            parent_id = parent_item['id'] if parent_item else None

            if parent_id:
                if item['type'] == "class_heritage":
                    heritage_name = item['name']
                    target_id = None
                    
                    for existing in self._collected_items:
                         if (existing['name'] == heritage_name and 
                            existing['type'] in ("class_declaration", "class")):
                             target_id = existing['id']
                             break
                    
                    if not target_id:
                        for existing in self._collected_items:
                            if existing['type'] == 'import':
                                if heritage_name in existing['imported_names']:
                                    target_id = existing['id']
                                    break
                    
                    if not target_id:
                        target_id = f"external_{heritage_name}"
                        
                        if not any(n['id'] == target_id for n in self.nodes) and \
                           not any(n['id'] == target_id for n in extra_nodes):
                            extra_nodes.append({
                                "id": target_id,
                                "name": heritage_name,
                                "type": "external_class",
                                "is_exported": False
                            })

                    self.edges.append((target_id, parent_id, "HERITAGE"))
                    continue 

                self.edges.append((parent_id, item['id'], "CONTAINS"))

            self.nodes.append(item)
        print("-------------------------------------------")
        print(extra_nodes)
        print("-------------------------------------------")

        self.nodes.extend(extra_nodes)

    def analyze_file(self, file_path: str, module_name: str):
        if not self.JS_LANGUAGE:
            return None
            
        self.nodes = []
        self.edges = []
        self._collected_items = []
        self.module_name = module_name
        self.file_path = file_path

        try:
            with open(file_path, 'rb') as f:
                source_bytes = f.read()
        except Exception as e:
            print(f"Hiba a fájl olvasásakor: {e}")
            return None
            
        tree = self.parser.parse(source_bytes)
        cursor = tree.walk()
        
        self._collect_nodes(cursor)
        self._build_local_relationships()

        final_nodes = []
        for n in self.nodes:
            node_copy = n.copy()
            if 'ts_node' in node_copy:
                del node_copy['ts_node']
            final_nodes.append(node_copy)

        return {"nodes": final_nodes, "edges": self.edges}