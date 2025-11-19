import tree_sitter_javascript as tsjavascript
from tree_sitter import Language, Parser, Node
import os
import ntpath

class JavaScriptParser:
    def __init__(self):
        try:
            self.JS_LANGUAGE = Language(tsjavascript.language())
        except Exception as e:
            print(f"Hiba a JavaScript nyelvtan betöltésekor: {e}")
            self.JS_LANGUAGE = None
            
        self.parser = Parser(self.JS_LANGUAGE)
        self.nodes = []
        self.edges = []
        self.file_path = None
        self.module_name = ""

    def _get_node_details(self, node: Node):
        node_type = node.type
        name = "[Anonymous]"
        name_node = None
        unique_id = None
        graph_node_type = node_type 

        if node_type == 'program':
            unique_id = ntpath.basename(self.file_path)
            graph_node_type = "module"
            
        elif node_type in ('function_declaration', 'class_declaration', 'method_definition'):
            name_node = node.child_by_field_name('name')
            if name_node:
                name = name_node.text.decode("utf8")
            
        elif node_type == 'import_statement':            
            source_text = node.child_by_field_name('source').text.decode("utf8")[1:-1]
            clause_node = None
            clause_text = ""

            for child in node.children:
                if child.type == 'import_clause':
                    clause_node = child
                    if clause_node:
                        for subchild in clause_node.children:
                            if subchild.type == "named_imports":
                                named_imports_node = subchild
                                for specifier in named_imports_node.children:
                                    if specifier.type == 'import_specifier':
                                        clause_text += specifier.child_by_field_name('name').text.decode("utf8") + ","

            if clause_node:
                name  = f"{source_text}>{clause_text[:-1]}"
                unique_id  = f"{source_text}>{clause_text[:-1]}"
            else:
                name = f"{source_text}>"
                unique_id = f"{source_text}>"
        
            graph_node_type = "import"
                
        elif node_type == 'export_statement':
            declaration = node.child_by_field_name('declaration')
            if declaration.type == "class_declaration" or declaration.type == "function_declaration":
                name = declaration.child_by_field_name('name').text.decode("utf8")
                unique_id = f">{name}"
                graph_node_type = "export"
            
            else:
                return None

        elif node_type == 'variable_declarator':
            value_node = node.child_by_field_name('value')
            if value_node and value_node.type in ('arrow_function', 'function_expression', 'class'):
                name_node = node.child_by_field_name('name')
                if name_node:
                    name = name_node.text.decode("utf8")
                graph_node_type = value_node.type
            else:
                return None
        
        elif node_type == 'lexical_declaration' or node_type == 'variable_declaration':
             declarator = node.child(0)
             if declarator and declarator.type == 'variable_declarator':
                 value_node = declarator.child_by_field_name('value')
                 if value_node and value_node.type not in ('arrow_function', 'function_expression', 'class'):
                     name_node = declarator.child_by_field_name('name')
                     if name_node:
                         name = name_node.text.decode("utf8")
                         graph_node_type = "variable"
                     else:
                         return None
                 else:
                     return None
             else:
                return None
             
        elif node_type == 'class_heritage':
            name = f"{node.child(1).text.decode("utf8")}"
            unique_id = f"{node.parent.child_by_field_name('name').text.decode("utf8")}<{node.child(1).text.decode("utf8")}"
            graph_node_type = 'class_heritage'

        else:
            return None

        if not unique_id:
            pos_node = name_node if name_node else node
            unique_id = f"{name}@{pos_node.id}"

        return {"id": unique_id, "name": name, "type": graph_node_type}

    def _walk_recursive(self, cursor, parent_id=None):
        node = cursor.node
        details = self._get_node_details(node)
        
        current_node_id = parent_id

        if details:
            current_node_id = details['id']

            if not any(n['id'] == current_node_id for n in self.nodes):
                self.nodes.append(details)
            
            if parent_id:
                if parent_id != current_node_id:

                    if details['type'] == "import":
                        self.edges.append((parent_id, current_node_id, "IMPORT"))

                    elif details['type'] == "class_heritage":
                        parent_class_id = None
                        for existing_node in self.nodes:
                            if (
                                existing_node['name'] == details['name'] 
                                and (existing_node['type'] == "class_declaration" or existing_node['type'] == "class")
                            ):
                                parent_class_id = existing_node['id']
                        if parent_class_id:
                            self.edges.append((parent_class_id, parent_id, "HERITAGE"))
                            
                        else:
                            self.edges.append((details['name'], parent_id, "HERITAGE"))
                        self.nodes.remove(details)

                    elif (
                        details['type'] != "export"
                        and next((node['type'] for node in self.nodes if node['id'] == parent_id), None) != "export"
                        ):
                            self.edges.append((parent_id, current_node_id, "CONTAINS"))
        
        if node.type == 'import_statement':
            return

        if cursor.goto_first_child():
            while True:
                self._walk_recursive(cursor, current_node_id)                
                if not cursor.goto_next_sibling():
                    break
            cursor.goto_parent()

    def analyze_file(self, file_path: str):
        if not self.JS_LANGUAGE:
            print("Nyelvtan nincs betöltve.")
            return None
            
        self.nodes = []
        self.edges = []
        self.file_path = file_path

        source_bytes = None
        try:
            with open(file_path, 'rb') as f:
                source_bytes = f.read()
        except Exception as e:
            print(f"Hiba a fájl olvasásakor: {e}")
            return None
            
        tree = self.parser.parse(source_bytes)
        cursor = tree.walk()
        self._walk_recursive(cursor)

        for export_node in self.nodes:
            if export_node['type'] == 'export':
                for node in self.nodes:
                    if (
                        export_node['name'] == node['name']
                        and node['type'] in (
                            "class_declaration",
                            "class",
                            "function_declaration",
                        )
                    ):
                        self.edges.append(("semmi", node['id'], "IMPORT"))
                        break 
        
        for node_to_delete in self.nodes:
            if node_to_delete['type'] == "export":
                self.nodes.remove(node_to_delete)

        return {"nodes": self.nodes, "edges": self.edges}
