import igraph as ig

from code_arch_analyzer.model.evaluation.config import PARAMS
from code_arch_analyzer.model.evaluation.graph_utils import (
    get_module_category,
    is_data_class,
)
from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric


# ==========================================
# UTILITIES
# ==========================================


def _get_class_of_node(metric: NodeMetric, node_id: int) -> int | None:
    current = node_id
    while current is not None:
        current_type = metric.graph_index.vertex_types[current]
        if current_type in ("class", "abstractclass", "interface"):
            return current
        current = metric.graph_index.contains_parent[current]
    return None


def _get_module_of_node(metric: NodeMetric, node_id: int) -> int | None:
    return metric.graph_index.get_enclosing_module(node_id)


# ==========================================
# BASE MODULE METRIC
# ==========================================


class ModuleMetricBase(NodeMetric):
    def _get_module_classes(self, module_id: int) -> set[int]:
        return set(self.graph_index.get_module_classes(module_id))

    def _get_module_nodes(self, module_id: int) -> set[int]:
        return set(self.graph_index.get_module_nodes(module_id))


# ==========================================
# SIMPLE MODULE METRICS
# ==========================================


class CaMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] != "module":
            return None

        v_m = self._get_module_nodes(vertex_id)
        external_dependents: set[int] = set()
        for node_id in v_m:
            for edge_id in self.graph_index.in_edge_ids[node_id]:
                edge = self.graph.es[edge_id]
                if edge.attributes().get("label") == "contains":
                    continue
                source_id = edge.source
                if source_id not in v_m:
                    source_class_id = _get_class_of_node(self, source_id)
                    if source_class_id is not None:
                        external_dependents.add(source_class_id)

        return float(len(external_dependents))


class CeMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] != "module":
            return None

        v_m = self._get_module_nodes(vertex_id)
        external_dependencies: set[int] = set()
        for node_id in v_m:
            for edge_id in self.graph_index.out_edge_ids[node_id]:
                edge = self.graph.es[edge_id]
                if edge.attributes().get("label") == "contains":
                    continue
                target_id = edge.target
                if target_id not in v_m:
                    target_class_id = _get_class_of_node(self, target_id)
                    if target_class_id is not None:
                        external_dependencies.add(target_class_id)

        return float(len(external_dependencies))


class InstabilityMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] != "module":
            return None

        vertex = self.graph.vs[vertex_id]
        ca = vertex.attributes().get("Ca", 0.0)
        ce = vertex.attributes().get("Ce", 0.0)
        total = ca + ce
        if total == 0:
            return None
        return float(ce / total)


class AbstractnessMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] != "module":
            return None

        c_m = self._get_module_classes(vertex_id)
        valid_classes = [
            class_id for class_id in c_m if not is_data_class(self.graph, class_id)
        ]
        total_classes = len(valid_classes)
        if total_classes == 0:
            return None

        abstract_count = sum(
            1
            for class_id in c_m
            if self.graph_index.vertex_types[class_id] in ("abstractclass", "interface")
        )
        return float(abstract_count / total_classes)


class DistanceMetric(ModuleMetricBase):
    def calculate(self, vertex_id: int) -> float | None:
        if (
            self.graph_index.vertex_types[vertex_id] != "module"
            or get_module_category(self.graph, vertex_id) != "code_bearing"
        ):
            return None

        vertex = self.graph.vs[vertex_id]
        a = vertex.attributes().get("A")
        i = vertex.attributes().get("I")
        if a is None or i is None:
            return None

        return float(abs(a + i - 1.0))


# ==========================================
# GRAPH-BASED (CACHED) MODULE METRICS
# ==========================================


class ModuleBCMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._bc_cache: dict[int, float] | None = None

    def _build_cache(self) -> None:
        leaf_modules = [
            module_id
            for module_id in self.graph_index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, module_id) == "code_bearing"
        ]
        if not leaf_modules:
            self._bc_cache = {}
            return

        g_mod_dep = ig.Graph(directed=True)
        g_mod_dep.add_vertices(len(leaf_modules))
        mod_to_idx = {module_id: i for i, module_id in enumerate(leaf_modules)}

        node_to_mod = {
            node_id: module_id
            for module_id in leaf_modules
            for node_id in self._get_module_nodes(module_id)
        }

        edge_weights: dict[tuple[int, int], float] = {}
        target_labels = {"calls", "references", "inherits", "implements"}
        for src_node, src_mod in node_to_mod.items():
            for edge_id in self.graph_index.out_edge_ids[src_node]:
                edge = self.graph.es[edge_id]
                if edge.attributes().get("label") not in target_labels:
                    continue
                tgt_node = edge.target
                if tgt_node in node_to_mod:
                    tgt_mod = node_to_mod[tgt_node]
                    if src_mod != tgt_mod:
                        pair = (mod_to_idx[src_mod], mod_to_idx[tgt_mod])
                        edge_weights[pair] = edge_weights.get(pair, 0.0) + 1.0

        edges = list(edge_weights.keys())
        weights = [1.0 / weight for weight in edge_weights.values()]
        if edges:
            g_mod_dep.add_edges(edges)

        n = len(leaf_modules)
        norm_factor = max(1.0, float((n - 1) * (n - 2)))
        self._bc_cache = {}
        if edges:
            bc_values = g_mod_dep.betweenness(weights=weights, directed=True)
            for i, module_id in enumerate(leaf_modules):
                self._bc_cache[module_id] = float(bc_values[i]) / norm_factor
        else:
            for module_id in leaf_modules:
                self._bc_cache[module_id] = 0.0

    def calculate(self, vertex_id: int) -> float | None:
        if self.graph_index.vertex_types[vertex_id] != "module":
            return None

        if self._bc_cache is None:
            self._build_cache()

        return self._bc_cache.get(vertex_id, 0.0)


class ModuleNRMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._nr_cache: dict[int, float] | None = None

    def _build_cache(self) -> None:
        modules = [
            module_id
            for module_id in self.graph_index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, module_id) == "code_bearing"
        ]
        if not modules:
            self._nr_cache = {}
            return

        g_imp = ig.Graph(directed=True)
        g_imp.add_vertices(len(modules))
        mod_to_idx = {module_id: i for i, module_id in enumerate(modules)}

        edges: list[tuple[int, int]] = []
        for edge in self.graph.es:
            if edge.attributes().get("label") != "imports":
                continue
            src_mod = _get_module_of_node(self, edge.source)
            tgt_mod = _get_module_of_node(self, edge.target)
            if src_mod in mod_to_idx and tgt_mod in mod_to_idx and src_mod != tgt_mod:
                edges.append((mod_to_idx[src_mod], mod_to_idx[tgt_mod]))

        if edges:
            g_imp.add_edges(edges)

        damping = PARAMS.get("node_rank_damping", 0.85)
        pr_values = g_imp.pagerank(damping=damping)
        self._nr_cache = {
            module_id: float(pr_values[i]) for i, module_id in enumerate(modules)
        }

    def calculate(self, vertex_id: int) -> float | None:
        if get_module_category(self.graph, vertex_id) != "code_bearing":
            return None

        if self._nr_cache is None:
            self._build_cache()

        return self._nr_cache.get(vertex_id, 0.0)


class CorenessMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._coreness_cache: dict[int, float] | None = None

    def _build_cache(self) -> None:
        modules = [
            module_id
            for module_id in self.graph_index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, module_id) == "code_bearing"
        ]
        if not modules:
            self._coreness_cache = {}
            return

        g_undir = ig.Graph(directed=False)
        g_undir.add_vertices(len(modules))
        mod_to_idx = {module_id: i for i, module_id in enumerate(modules)}

        edges: set[tuple[int, int]] = set()
        for edge in self.graph.es:
            if edge.attributes().get("label") not in (
                "calls",
                "references",
                "inherits",
                "implements",
            ):
                continue
            src_mod = _get_module_of_node(self, edge.source)
            tgt_mod = _get_module_of_node(self, edge.target)
            if src_mod in mod_to_idx and tgt_mod in mod_to_idx and src_mod != tgt_mod:
                u, w = sorted((mod_to_idx[src_mod], mod_to_idx[tgt_mod]))
                edges.add((u, w))

        if edges:
            g_undir.add_edges(list(edges))

        coreness_values = g_undir.coreness()
        self._coreness_cache = {
            module_id: float(coreness_values[i]) for i, module_id in enumerate(modules)
        }

    def calculate(self, vertex_id: int) -> float | None:
        if get_module_category(self.graph, vertex_id) != "code_bearing":
            return None

        if self._coreness_cache is None:
            self._build_cache()

        return self._coreness_cache.get(vertex_id, 0.0)
