class GraphLookupContext:
    def __init__(self, nodes, edges):
        self.node_lookup = {n["id"]: n for n in nodes}
        self.name_to_id = {}
        self.method_lookup = {}
        self.func_lookup = {}
        self.attr_lookup = {}
        self.contains_map = {}
        self.implements_map = {}
        self.parent_map = {}
        self.class_methods = {}
        self.class_attrs = {}

        self._build(nodes, edges)

    def _build(self, nodes, edges):
        for n in nodes:
            n_type, n_name, n_id = n.get("type"), n.get("name"), n["id"]
            if n_name:
                self.name_to_id[n_name] = n_id
                if n_type == "method":
                    self.method_lookup.setdefault(n_name, []).append(n_id)
                elif n_type == "function":
                    self.func_lookup.setdefault(n_name, []).append(n_id)
                elif n_type == "attribute":
                    self.attr_lookup.setdefault(n_name, []).append(n_id)

        for src, trg, label, weight in edges:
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
