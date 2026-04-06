import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric
from code_arch_analyzer.model.evaluation.graph_utils import get_module_category
from code_arch_analyzer.model.evaluation.config import PARAMS

# ==========================================
# UTILITIES
# ==========================================


def _get_class_of_node(graph: ig.Graph, node_id: int) -> int | None:
    """Recursively traces up 'contains' edges to find the enclosing class of a node."""
    node = graph.vs[node_id]
    if node["type"] in ("class", "abstractclass", "interface"):
        return node_id

    for edge_id in graph.incident(node_id, mode="in"):
        e = graph.es[edge_id]
        if e["label"] == "contains":
            return _get_class_of_node(graph, e.source)

    return None


def _get_module_of_node(graph: ig.Graph, node_id: int) -> int | None:
    """Recursively traces up 'contains' edges to find the enclosing module of a node."""
    node = graph.vs[node_id]
    if node["type"] == "module":
        return node_id

    for edge_id in graph.incident(node_id, mode="in"):
        e = graph.es[edge_id]
        if e["label"] == "contains":
            return _get_module_of_node(graph, e.source)

    return None


# ==========================================
# BASE MODULE METRIC
# ==========================================


class ModuleMetricBase(NodeMetric):
    def _get_module_classes(self, module_id: int) -> set[int]:
        """Collects all class, abstract class, and interface vertices within a module."""
        classes = set()
        queue = [module_id]
        visited = {module_id}

        while queue:
            curr = queue.pop(0)
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains":
                    target = e.target
                    if target not in visited:
                        visited.add(target)
                        queue.append(target)
                        target_type = self.graph.vs[target]["type"]
                        if target_type in ("class", "abstractclass", "interface"):
                            classes.add(target)

        return classes

    def _get_module_nodes(self, module_id: int) -> set[int]:
        """Collects all nodes contained transitively within a module."""
        v_m = {module_id}
        queue = [module_id]
        while queue:
            curr = queue.pop(0)
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "contains" and e.target not in v_m:
                    v_m.add(e.target)
                    queue.append(e.target)
        return v_m


# ==========================================
# SIMPLE MODULE METRICS
# ==========================================


class CaMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return None

        v_m = self._get_module_nodes(vertex_id)
        external_dependents = set()

        for node_id in v_m:
            for edge_id in self.graph.incident(node_id, mode="in"):
                e = self.graph.es[edge_id]
                if e["label"] != "contains":
                    source_id = e.source

                    # If the source of the dependency is outside our module
                    if source_id not in v_m:
                        source_class_id = _get_class_of_node(self.graph, source_id)
                        if source_class_id is not None:
                            external_dependents.add(source_class_id)

        return float(len(external_dependents))


class CeMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return None

        v_m = self._get_module_nodes(vertex_id)
        external_dependencies = set()

        for node_id in v_m:
            for edge_id in self.graph.incident(node_id, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] != "contains":
                    target_id = e.target

                    # If the target of the dependency is outside our module
                    if target_id not in v_m:
                        target_class_id = _get_class_of_node(self.graph, target_id)
                        if target_class_id is not None:
                            external_dependencies.add(target_class_id)

        return float(len(external_dependencies))


class InstabilityMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return None

        ca = v.attributes().get("Ca", 0.0)
        ce = v.attributes().get("Ce", 0.0)

        total = ca + ce
        if total == 0:
            return None
        return float(ce / total)


class AbstractnessMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return None

        c_m = self._get_module_classes(vertex_id)
        total_classes = len(c_m)

        if total_classes == 0:
            return None

        abstract_count = sum(
            1
            for cid in c_m
            if self.graph.vs[cid]["type"] in ("abstractclass", "interface")
        )

        return float(abstract_count / total_classes)


class DistanceMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]
        if (
            v["type"] != "module"
            or get_module_category(self.graph, vertex_id) != "code_bearing"
        ):
            return None

        a = v.attributes().get("A")
        i = v.attributes().get("I")
        if a is None or i is None:
            return None

        return float(abs(a + i - 1.0))


# ==========================================
# GRAPH-BASED (CACHED) MODULE METRICS
# ==========================================


class ModuleBCMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._bc_cache = None

    def _build_cache(self):
        leaf_modules = [
            v.index
            for v in self.graph.vs
            if v["type"] == "module"
            and get_module_category(self.graph, v.index) == "code_bearing"
        ]

        if not leaf_modules:
            self._bc_cache = {}
            return

        g_mod_dep = ig.Graph(directed=True)
        g_mod_dep.add_vertices(len(leaf_modules))
        mod_to_idx = {m: i for i, m in enumerate(leaf_modules)}

        # Map nodes directly to their modules
        node_to_mod = {
            node: m for m in leaf_modules for node in self._get_module_nodes(m)
        }

        edge_weights = {}
        target_labels = {"calls", "references", "inherits", "implements"}

        # Search for dependencies between actual module contents
        for src_node, src_mod in node_to_mod.items():
            for edge_id in self.graph.incident(src_node, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] in target_labels:
                    tgt_node = e.target
                    if tgt_node in node_to_mod:
                        tgt_mod = node_to_mod[tgt_node]
                        if src_mod != tgt_mod:
                            pair = (mod_to_idx[src_mod], mod_to_idx[tgt_mod])
                            edge_weights[pair] = edge_weights.get(pair, 0.0) + 1.0

        edges = list(edge_weights.keys())
        # Inverse weighting (more connections = shorter distance)
        weights = [1.0 / w for w in edge_weights.values()]

        g_mod_dep.add_edges(edges)

        n = len(leaf_modules)
        norm_factor = max(1.0, float((n - 1) * (n - 2)))
        self._bc_cache = {}

        if edges:
            bc_values = g_mod_dep.betweenness(weights=weights, directed=True)
            for i, m in enumerate(leaf_modules):
                self._bc_cache[m] = float(bc_values[i]) / norm_factor
        else:
            for m in leaf_modules:
                self._bc_cache[m] = 0.0

    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]
        if v["type"] != "module":
            return None

        if self._bc_cache is None:
            self._build_cache()

        return self._bc_cache.get(vertex_id, 0.0)


class ModuleNRMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._nr_cache = None

    def _build_cache(self):
        # Only consider modules that bear code
        modules = [
            v.index
            for v in self.graph.vs
            if get_module_category(self.graph, v.index) == "code_bearing"
        ]

        if not modules:
            self._nr_cache = {}
            return

        g_imp = ig.Graph(directed=True)
        g_imp.add_vertices(len(modules))
        mod_to_idx = {m: i for i, m in enumerate(modules)}

        edges = []
        for e in self.graph.es.select(label="imports"):
            src_mod = _get_module_of_node(self.graph, e.source)
            tgt_mod = _get_module_of_node(self.graph, e.target)
            if src_mod in mod_to_idx and tgt_mod in mod_to_idx and src_mod != tgt_mod:
                edges.append((mod_to_idx[src_mod], mod_to_idx[tgt_mod]))

        g_imp.add_edges(edges)

        damping = PARAMS.get("node_rank_damping", 0.85)
        pr_values = g_imp.pagerank(damping=damping)

        self._nr_cache = {m: float(pr_values[i]) for i, m in enumerate(modules)}

    def calculate(self, vertex_id: int) -> float | None:
        if get_module_category(self.graph, vertex_id) != "code_bearing":
            return None

        if self._nr_cache is None:
            self._build_cache()

        return self._nr_cache.get(vertex_id, 0.0)


class CorenessMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._coreness_cache = None

    def _build_cache(self):
        modules = [
            v.index
            for v in self.graph.vs
            if get_module_category(self.graph, v.index) == "code_bearing"
        ]

        if not modules:
            self._coreness_cache = {}
            return

        g_undir = ig.Graph(directed=False)
        g_undir.add_vertices(len(modules))
        mod_to_idx = {m: i for i, m in enumerate(modules)}

        edges = set()
        # Roll up all meaningful relations (calls, references, inherits, implements)
        for e in self.graph.es:
            if e["label"] in ("calls", "references", "inherits", "implements"):
                src_mod = _get_module_of_node(self.graph, e.source)
                tgt_mod = _get_module_of_node(self.graph, e.target)

                if (
                    src_mod in mod_to_idx
                    and tgt_mod in mod_to_idx
                    and src_mod != tgt_mod
                ):
                    # Insert undirected edge (order doesn't matter for k-core)
                    u, w = (
                        min(mod_to_idx[src_mod], mod_to_idx[tgt_mod]),
                        max(mod_to_idx[src_mod], mod_to_idx[tgt_mod]),
                    )
                    edges.add((u, w))

        g_undir.add_edges(list(edges))

        # igraph's built in k-core algorithm
        coreness_values = g_undir.coreness()

        self._coreness_cache = {
            m: float(coreness_values[i]) for i, m in enumerate(modules)
        }

    def calculate(self, vertex_id: int) -> float | None:
        if get_module_category(self.graph, vertex_id) != "code_bearing":
            return None

        if self._coreness_cache is None:
            self._build_cache()

        return self._coreness_cache.get(vertex_id, 0.0)
