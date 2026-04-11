class GraphLookupContext:
    """Precomputed lookup indexes used by the edge resolver.

    Resolution is performance sensitive, therefore the resolver builds a compact
    context once and then performs only O(1) or low-cardinality lookups while
    reconnecting unresolved calls, references, and heritage edges.
    """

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
        """Initialise the lookup context by processing all nodes and edges."""
        self._process_nodes(node_iterator)
        self._process_edges(edge_iterator)

    # ==========================================
    # PROCESSING METHODS
    # ==========================================
    def _process_nodes(self, node_iterator):
        """Cache nodes by type, full name, and short name.

        The short-name alias is especially important for languages that keep
        fully-qualified backend names (for example `demo::util`) while call sites
        often reference only the leaf name (`util`).
        """
        for n in node_iterator:
            n_type, n_name, n_id = n.get("type"), n.get("name"), n["id"]

            if n_type not in ("unknown", "import", "export"):
                self.node_lookup[n_id] = n

            if n_name:
                self._register_name_alias(n_name, n_id, n_type)
                short_name = self._get_short_name(n_name)
                if short_name != n_name:
                    self._register_name_alias(short_name, n_id, n_type)

    def _register_name_alias(self, name: str, node_id: str, node_type: str):
        self.name_to_id.setdefault(name, []).append(node_id)
        if node_type == "method":
            self.method_lookup.setdefault(name, []).append(node_id)
        elif node_type == "function":
            self.func_lookup.setdefault(name, []).append(node_id)
        elif node_type == "attribute":
            self.attr_lookup.setdefault(name, []).append(node_id)

    def _process_edges(self, edge_iterator):
        """Iterate edges to build structural maps used by the resolver."""
        for src, trg, label, _ in edge_iterator:
            if label == "contains":
                self.contains_map.setdefault(src, set()).add(trg)
                self.parent_map[trg] = src

                child_node = self.node_lookup.get(trg)
                if child_node:
                    c_type, c_name = child_node.get("type"), child_node.get("name")

                    if c_type == "method":
                        self.class_methods.setdefault(src, {}).setdefault(
                            c_name, []
                        ).append(child_node)
                        short_name = self._get_short_name(c_name)
                        if short_name != c_name:
                            self.class_methods.setdefault(src, {}).setdefault(
                                short_name, []
                            ).append(child_node)
                    elif c_type == "attribute":
                        self.class_attrs.setdefault(src, {})[c_name] = trg
                        short_name = self._get_short_name(c_name)
                        if short_name != c_name:
                            self.class_attrs.setdefault(src, {})[short_name] = trg

            elif label in ("implements", "inherits"):
                self.implements_map.setdefault(src, []).append(trg)

    def _get_short_name(self, name: str) -> str:
        for sep in ("::", "."):
            if sep in name:
                return name.rsplit(sep, maxsplit=1)[-1]
        return name
