class GraphLookupContext:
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

    def _build(self, node_iterator, edge_iterator):
        # 1. Csúcsok iterálása
        for n in node_iterator:
            n_type, n_name, n_id = n.get("type"), n.get("name"), n["id"]

            # Felesleges pl. az "unknown", vagy a nagyon alap node-okat cache-elni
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

        # 2. Élek iterálása
        for src, trg, label, weight in edge_iterator:
            if label == "contains":
                self.contains_map.setdefault(src, []).append(trg)
                self.parent_map[trg] = src

                child_node = self.node_lookup.get(trg)
                if child_node:
                    c_type, c_name = child_node.get("type"), child_node.get("name")
                    if c_type == "method":
                        self.class_methods.setdefault(src, {}).setdefault(
                            c_name, []
                        ).append(child_node)
                    elif c_type == "attribute":
                        self.class_attrs.setdefault(src, {})[c_name] = trg
            elif label in ("implements", "inherits"):
                self.implements_map.setdefault(src, []).append(trg)
