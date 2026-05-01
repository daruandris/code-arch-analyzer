import igraph as ig
from code_arch_analyzer.model.evaluation.config import CONFIG
from code_arch_analyzer.model.evaluation.graph_utils import (
    get_module_category,
    is_data_class,
)
from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric


def _get_class_of_node(metric: NodeMetric, node: int) -> int | None:
    current = node
    while current is not None:
        current_type = metric.graph_index.vertex_types[current]
        if current_type in ("class", "abstractclass", "interface"):
            return current
        current = metric.graph_index.contains_parent[current]
    return None


class ModuleMetricBase(NodeMetric):
    def _get_module_nodes(self, module_id: int) -> set[int]:
        return set(self.graph_index.get_module_nodes(module_id))


class CaMetric(ModuleMetricBase):
    # calculate incoming depedencies
    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] != "module":
            return None

        v_m = self._get_module_nodes(id)
        externals: set[int] = set()
        for n in v_m:
            for e in self.graph_index.in_edge_ids[n]:
                edge = self.graph.es[e]
                if edge.attributes().get("label") == "contains":
                    continue
                source_id = edge.source
                if source_id not in v_m:
                    source_class_id = _get_class_of_node(self, source_id)
                    if source_class_id is not None:
                        externals.add(source_class_id)

        return float(len(externals))


class CeMetric(ModuleMetricBase):
    # calculate outgoing depedencies
    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] != "module":
            return None

        v_m = self._get_module_nodes(id)
        externals: set[int] = set()
        for n in v_m:
            for edge_id in self.graph_index.out_edge_ids[n]:
                edge = self.graph.es[edge_id]
                if edge.attributes().get("label") == "contains":
                    continue
                target_id = edge.target
                if target_id not in v_m:
                    target_class_id = _get_class_of_node(self, target_id)
                    if target_class_id is not None:
                        externals.add(target_class_id)

        return float(len(externals))


class InstabilityMetric(ModuleMetricBase):
    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] != "module":
            return None

        v = self.graph.vs[id]
        ca = v.attributes().get("Ca", 0.0)
        ce = v.attributes().get("Ce", 0.0)
        total = ca + ce
        if total == 0:
            return None
        return float(ce / total)


class AbstractnessMetric(ModuleMetricBase):
    # calculate the ratio of abstract classes of the module
    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] != "module":
            return None

        classes = set(self.graph_index.get_module_classes(id))
        # exclude data classes
        valid_classes = [
            class_id for class_id in classes if not is_data_class(self.graph, class_id)
        ]
        if len(valid_classes) == 0:
            return None

        abstracts = sum(
            1
            for c in classes
            if self.graph_index.vertex_types[c] in ("abstractclass", "interface")
        )
        return float(abstracts / len(valid_classes))


class DistanceMetric(ModuleMetricBase):
    def calculate(self, id: int) -> float | None:
        # only modules that contain code
        if (
            self.graph_index.vertex_types[id] != "module"
            or get_module_category(self.graph, id) != "code_bearing"
        ):
            return None

        v = self.graph.vs[id]
        a = v.attributes().get("A")
        i = v.attributes().get("I")
        if a is None or i is None:
            return None

        return float(abs(a + i - 1.0))


class ModuleBCMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._all_bc: dict[int, float] | None = None

    def calculate(self, id: int) -> float | None:
        if self.graph_index.vertex_types[id] != "module":
            return None

        if self._all_bc is None:
            # only modelues that contains code
            cb = [
                module_id
                for module_id in self.graph_index.vertices_by_type.get("module", [])
                if get_module_category(self.graph, module_id) == "code_bearing"
            ]

            if not cb:
                self._all_bc = {}
            else:
                # module to module depedency graph
                depgraph = ig.Graph(directed=True)
                depgraph.add_vertices(len(cb))
                mod_to_ids = {m: i for i, m in enumerate(cb)}
                node_to_mod = {n: m for m in cb for n in self._get_module_nodes(m)}

                # aggregate calls references inherits impleemnts into weighted edges
                weights: dict[tuple[int, int], float] = {}
                for src_node, src_mod in node_to_mod.items():
                    for e in self.graph_index.out_edge_ids[src_node]:
                        edge = self.graph.es[e]
                        if edge.attributes().get("label") not in {
                            "calls",
                            "references",
                            "inherits",
                            "implements",
                        }:
                            continue
                        target_n = edge.target
                        if target_n in node_to_mod:
                            target_m = node_to_mod[target_n]
                            if src_mod != target_m:
                                pair = (mod_to_ids[src_mod], mod_to_ids[target_m])
                                weights[pair] = weights.get(pair, 0.0) + 1.0

                edges = list(weights.keys())
                weights = [1.0 / w for w in weights.values()]

                if edges:
                    depgraph.add_edges(edges)

                self._all_bc = {}
                if edges:
                    bc_values = depgraph.betweenness(weights=weights, directed=True)
                    for i, m in enumerate(cb):
                        self._all_bc[m] = float(bc_values[i]) / max(
                            1.0, float((len(cb) - 1) * (len(cb) - 2))
                        )
                else:
                    for m in cb:
                        self._all_bc[m] = 0.0

        return self._all_bc.get(id, 0.0)


class ModuleNRMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._all_nr: dict[int, float] | None = None

    def _get_all_nr(self) -> None:
        # only code-bearing
        modules = [
            module_id
            for module_id in self.graph_index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, module_id) == "code_bearing"
        ]
        if not modules:
            self._all_nr = {}
            return

        # import graph
        g_imp = ig.Graph(directed=True)
        g_imp.add_vertices(len(modules))
        mod_to_id = {module_id: i for i, module_id in enumerate(modules)}

        edges: list[tuple[int, int]] = []
        for edge in self.graph.es:
            if edge.attributes().get("label") != "imports":
                continue
            src_mod = self.graph_index.get_enclosing_module(edge.source)
            tgt_mod = self.graph_index.get_enclosing_module(edge.target)
            if src_mod in mod_to_id and tgt_mod in mod_to_id and src_mod != tgt_mod:
                edges.append((mod_to_id[src_mod], mod_to_id[tgt_mod]))

        if edges:
            g_imp.add_edges(edges)
        pr_values = g_imp.pagerank(damping=CONFIG["params"]["node_rank_damping"])
        self._all_nr = {m: float(pr_values[i]) for i, m in enumerate(modules)}

    def calculate(self, id: int) -> float | None:
        if get_module_category(self.graph, id) != "code_bearing":
            return None

        if self._all_nr is None:
            self._get_all_nr()

        return self._all_nr.get(id, 0.0)


class CorenessMetric(ModuleMetricBase):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self.all_coreness: dict[int, float] | None = None

    def _get_all(self) -> None:
        edges: set[tuple[int, int]] = set()
        # only code bearing modules
        modules = [
            module_id
            for module_id in self.graph_index.vertices_by_type.get("module", [])
            if get_module_category(self.graph, module_id) == "code_bearing"
        ]
        if not modules:
            self.all_coreness = {}
            return
        # undirected graph
        g_undir = ig.Graph(directed=False)
        g_undir.add_vertices(len(modules))
        mod_to_id = {module_id: i for i, module_id in enumerate(modules)}

        for edge in self.graph.es:
            if edge.attributes().get("label") not in (
                "calls",
                "references",
                "inherits",
                "implements",
            ):
                continue
            src_mod = self.graph_index.get_enclosing_module(edge.source)
            tgt_mod = self.graph_index.get_enclosing_module(edge.target)
            if src_mod in mod_to_id and tgt_mod in mod_to_id and src_mod != tgt_mod:
                u, w = sorted((mod_to_id[src_mod], mod_to_id[tgt_mod]))
                edges.add((u, w))

        if edges:
            g_undir.add_edges(list(edges))

        values = g_undir.coreness()
        self.all_coreness = {
            module_id: float(values[i]) for i, module_id in enumerate(modules)
        }

    def calculate(self, id: int) -> float | None:
        if get_module_category(self.graph, id) != "code_bearing":
            return None

        if self.all_coreness is None:
            self._get_all()

        return self.all_coreness.get(id, 0.0)
