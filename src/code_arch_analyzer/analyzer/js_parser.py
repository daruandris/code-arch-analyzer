import tree_sitter_javascript as tsjavascript
from code_arch_analyzer.analyzer.abstract_parser import AbstractParser
from tree_sitter import Language, Parser, Node
import ntpath

class JSParser(AbstractParser):
    def __init__(self):
        self._language = Language(tsjavascript.language())
        self._parser = Parser(self._language)
        self._module_name = ""
        self._collected_nodes = [] 
        self._graph_nodes = []
        self._graph_edges = []
        self._handlers = {
            'program' : self._module_details,
            'function_declaration' : self._declaration_details,
            'class_declaration' : self._declaration_details,
            'method_definition' : self._declaration_details,
            'import_statement': self._import_details,
            'variable_declarator': self._variable_declarator_details,
            'lexical_declaration': self._lexical_declaration_details,
            'variable_declaration': self._lexical_declaration_details,
            'class_heritage': self._heritage_details,
            'expression_statement': self._expression_details
        }

    #helper methods
    def _get_node_name(self, node):
        name_node = node.child_by_field_name('name')
        return name_node.text.decode("utf8") if name_node else None
    
    def _is_exported(self, node):
        return (node.parent and 
        (node.parent.type == 'export_statement' or 
        (node.parent.parent and node.parent.parent.type == 'export_statement')))
    
    def _get_import_name(self, node):
        if node.type == "identifier":
            return node.text.decode("utf8")
        if node.type == "import_specifier":
            return self._get_node_name(node)
        
    def _find_graph_parent(self, node):
        current = node['ts_node'].parent
        while current:
            for candidate in self._collected_nodes:
                if candidate['ts_node'].id == current.id:
                    return candidate
            current = current.parent
        return None
    
    def _find_class_by_name(self, name):
        for node in self._collected_nodes:
            if node['name'] == name and node['type'] in ("class_declaration", "class"):
                return node['id']
        return None
    
    def _find_import_by_name(self, name):
        for node in self._collected_nodes:
            if node['type'] == 'import' and name in node['imported_names']:
                return node['id']
        return None
    
    def ensure_external_node(self, name, extra_nodes):
            ext_id = f"external_{name}"
            exists = any(n['id'] == ext_id for n in self._graph_nodes) or \
                    any(n['id'] == ext_id for n in extra_nodes)
            if not exists:
                extra_nodes.append({
                    "id": ext_id,
                    "name": name,
                    "type": "external_class",
                    "is_exported": False
                })
            return ext_id

    #node details methods
    def _module_details(self, node):
        id = self._module_name
        return {"name" : id,
                "type" : "module"}
    
    def _declaration_details(self, node):
        return {"name": self._get_node_name(node), 
               "type" : node.type, 
               "is_exported" : self._is_exported(node)}
    
    def _import_details(self, node):
        source_node = node.child_by_field_name('source')
        if not source_node: return None
        
        source_text = source_node.text.decode("utf8")[1:-1]
        imported = []

        for child in node.children:
            if child.type == "import_clause":
                for sub in child.children:
                    if sub.type == "named_imports":
                        for spec in sub.children:
                            name = self._get_import_name(spec)
                            if name: imported.append(name)
                    elif sub.type == "identifier":
                        imported.append(sub.text.decode("utf8"))
        
        clause_text = ",".join(imported)
        name = f"{source_text}>{clause_text}" if clause_text else f"{source_text}>"
        
        return {
            "name" : name,
            "type" : "import",
            "import_source" : source_text,
            "imported_names" : imported
        }
    

    def _variable_declarator_details(self, node):
        value_node = node.child_by_field_name('value')
        if not value_node: return None

        #require
        source, accessed_property = self._find_require_info(value_node)
        if source:
            return self._create_require_node(node, source, accessed_property)
        
        if not value_node.type in ('arrow_function', 'function_expression', 'class'):
            return None
        return {"name" : self._get_node_name(node), 
                "type" : value_node.type, 
                "is_exported" : self._is_exported(node)}
    
    def _find_require_info(self, value_node):
        current_node = value_node
        accessed_property = None
        
        while current_node:
            if current_node.type == 'call_expression':
                func_node = current_node.child_by_field_name('function')
                if func_node and func_node.text.decode("utf8") == 'require':
                    args = current_node.child_by_field_name('arguments')
                    if args:
                        for child in args.children:
                            if child.type == 'string':
                                return child.text.decode("utf8")[1:-1], accessed_property
                    return None, None
                current_node = func_node
            
            elif current_node.type == 'member_expression':
                if not accessed_property:
                    prop_node = current_node.child_by_field_name('property')
                    if prop_node:
                        accessed_property = prop_node.text.decode("utf8")
                current_node = current_node.child_by_field_name('object')
            
            else:
                break
        
        return None, None
    
    def _create_require_node(self, node, source_text, accessed_property):
        name_node = node.child_by_field_name('name')
        imported_names = []

        clause_text = ",".join(imported_names)
        name = f"{source_text}>{clause_text}" if clause_text else f"{source_text}>"

        return {
            "name": name,
            "type": "import",
            "import_source": source_text,
            "imported_names": imported_names
        }
    
    def _lexical_declaration_details(self, node):
        declarator = node.child(0)
        if not (declarator and declarator.type == 'variable_declarator'): return None

        value_node = declarator.child_by_field_name('value')
        if not value_node: return None

        source, _ = self._find_require_info(value_node)
        if source: return None

        if value_node.type not in ('arrow_function', 'function_expression', 'class'):
            name = self._get_node_name(declarator)
            if not name: return None
            return {"name" : name,
                    "type" : "variable",
                    "is_exported" : self._is_exported(node)}
        
        return None
    
    def _heritage_details(self, node):
        if node.child_count <= 1:
            return None
        return {"name" : node.child(1).text.decode("utf8"),
                "type" :  "class_heritage"}
    
    def _expression_details(self, node):
        if node.child_count == 0: return None
        expression = node.child(0)

        if expression.type == 'assignment_expression':
            right_node = expression.child_by_field_name('right')
            source, accessed_property = self._find_require_info(right_node)
            
            if source:
                imported_names = []
                if accessed_property:
                    imported_names.append(accessed_property)
                
                clause_text = ",".join(imported_names)
                name = f"{source}>{clause_text}" if clause_text else f"{source}>"

                return {
                    "name": name,
                    "type": "import",
                    "import_source": source,
                    "imported_names": imported_names
                }
        
        return None

    #main methods
    def _identify_node(self, node: Node):
        handler = self._handlers.get(node.type)
        if not handler:
            return None
        result = handler(node)
        if result:
            result["id"] = f"{self._module_name}@{node.id}" if result["type"] != "module" else self._module_name
            result["ts_node"] = node
            result.setdefault("is_exported", False)
            result.setdefault("import_source", None)
            result.setdefault("imported_names", [])
        return result

    def _collect_nodes(self, cursor):
        node = cursor.node
        details = self._identify_node(node)
        if details:
            self._collected_nodes.append(details)
        if node.type == 'import_statement':
            return
        if cursor.goto_first_child():
            self._collect_nodes(cursor)
            while cursor.goto_next_sibling():
                self._collect_nodes(cursor)
            cursor.goto_parent()

    def _collect_edges(self):
        extra_nodes = []
        for node in self._collected_nodes:
            parent = self._find_graph_parent(node)
            parent_id = parent['id'] if parent else None
            #Ha nincs szülő
            if not parent_id:
                self._graph_nodes.append(node)
                continue
            #öröklődés kezekése
            if node['type'] == "class_heritage":
                heritage_name = node['name']
                parent['extends'] = heritage_name
                target_id = self._find_class_by_name(heritage_name)
                # Ha nincs nézzük az importokat
                if not target_id:
                    target_id = self._find_import_by_name(heritage_name)
                # Ha még mindig nincs új external node
                if not target_id:
                    target_id = self.ensure_external_node(heritage_name, extra_nodes)
                self._graph_edges.append((target_id, parent_id, "HERITAGE"))
                continue
            self._graph_edges.append((parent_id, node['id'], "CONTAINS"))
            self._graph_nodes.append(node)
        self._graph_nodes.extend(extra_nodes)

    def analyze_file(self, file_path: str, module_name: str):
        if not self._language:
            return None     
        self._graph_nodes = []
        self._graph_edges = []
        self._collected_nodes = []
        self._module_name = module_name
        try:
            with open(file_path, 'rb') as f:
                source_bytes = f.read()
        except Exception as e:
            print(f"Hiba a fájl olvasásakor: {e}")
            return None
        tree = self._parser.parse(source_bytes)
        cursor = tree.walk()
        self._collect_nodes(cursor)
        self._collect_edges()
        final_nodes = []
        for n in self._graph_nodes:
            node_copy = n.copy()
            if 'ts_node' in node_copy:
                del node_copy['ts_node']
            final_nodes.append(node_copy)

        return {"nodes": final_nodes, "edges": self._graph_edges}