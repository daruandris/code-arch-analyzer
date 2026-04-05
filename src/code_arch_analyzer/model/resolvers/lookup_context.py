class GraphLookupContext:
    # ==========================================
    # INIT
    # ==========================================
    def __init__(self, node_iterator, edge_iterator):
        self.node_lookup = {}
        self.name_to_id = {}
        self.method_lookup = {}
        self.func_lookup = {}
        self.attr_lookup = {}
        self.contains_map = {}
        self.implements_map = {}
        self.parent_map = {}
        self.class_methods = {}
        self.class_attrs = {}

        self._build(node_iterator, edge_iterator)

    # ==========================================
    # BUILDER PIPELINE
    # ==========================================
    def _build(self, node_iterator, edge_iterator):
        """Initializes the lookup context by processing all nodes and edges."""
        self._process_nodes(node_iterator)
        self._process_edges(edge_iterator)

    # ==========================================
    # PROCESSING METHODS
    # ==========================================
    def _process_nodes(self, node_iterator):
        """Phase 1: Iterate and cache nodes by their type, name, and ID."""
        for n in node_iterator:
            n_type, n_name, n_id = n.get("type"), n.get("name"), n["id"]

            # Skip caching basic or unresolvable node types to save memory
            if n_type not in ("unknown", "import", "export"):
                self.node_lookup[n_id] = n

            if n_name:
                self.name_to_id.setdefault(n_name, []).append(n_id)
                
                if n_type == "method":
                    self.method_lookup.setdefault(n_name, []).append(n_id)
                elif n_type == "function":
                    self.func_lookup.setdefault(n_name, []).append(n_id)
                elif n_type == "attribute":
                    self.attr_lookup.setdefault(n_name, []).append(n_id)

    def _process_edges(self, edge_iterator):
        """Phase 2: Iterate edges to build structural maps (contains, implements)."""
        for src, trg, label, _ in edge_iterator:
            if label == "contains":
                self.contains_map.setdefault(src, []).append(trg)
                self.parent_map[trg] = src

                child_node = self.node_lookup.get(trg)
                if child_node:
                    c_type, c_name = child_node.get("type"), child_node.get("name")
                    
                    if c_type == "method":
                        self.class_methods.setdefault(src, {}).setdefault(c_name, []).append(child_node)
                    elif c_type == "attribute":
                        self.class_attrs.setdefault(src, {})[c_name] = trg
                        
            elif label in ("implements", "inherits"):
                self.implements_map.setdefault(src, []).append(trg)