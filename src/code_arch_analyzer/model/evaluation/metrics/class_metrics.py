import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.base_metric import (
    NodeMetric,
    NodeMetricWithInheritance,
)


def is_regular_method(v: ig.Vertex) -> bool:
    name = str(v.attributes().get("name", "")).lower()
    if not name:
        return True

    short_name = name.split(":")[-1].split(".")[-1]
    if short_name.startswith("get") or short_name.startswith("set"):
        return False
    return short_name not in [
        "__init__",
        "<init>",
        "new",
        "constructor",
        "clinit",
        "<clinit>",
    ]


class NOMMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "interface"]:
            return None

        method_count = 0
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                target_v = self.graph.vs[e.target]
                if target_v["type"] == "method":
                    method_count += 1

        return float(method_count)


class NOCMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "interface"]:
            return None

        child_count = 0
        for edge_id in self.graph.incident(vertex_id, mode="in"):
            e = self.graph.es[edge_id]
            if e["label"] == "inherits":
                child_count += 1

        return float(child_count)


class DITMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "interface"]:
            return None

        max_depth = 0
        queue = [(vertex_id, 0)]
        visited = {vertex_id}

        while queue:
            curr_node, depth = queue.pop(0)
            max_depth = max(max_depth, depth)

            for edge_id in self.graph.incident(curr_node, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "inherits":
                    parent_id = e.target
                    if parent_id not in visited:
                        visited.add(parent_id)
                        queue.append((parent_id, depth + 1))

        return float(max_depth)


class CBOMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "interface"]:
            return None

        sigma_c = {vertex_id}
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                sigma_c.add(e.target)

        coupled_classes = set()

        for node_id in sigma_c:
            for edge_id in self.graph.incident(node_id, mode="all"):
                e = self.graph.es[edge_id]
                if e["label"] in ["contains", "inherits", "implements"]:
                    continue

                other_id = e.target if e.source == node_id else e.source
                other_class_id = self._get_class_of(other_id)

                if other_class_id is not None and other_class_id != vertex_id:
                    coupled_classes.add(other_class_id)

        return float(len(coupled_classes))

    def _get_class_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] in ["class", "abstractclass", "extclass", "interface"]:
            return node_id

        for edge_id in self.graph.incident(node_id, mode="in"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                return self._get_class_of(e.source)
        return None


class RFCMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "interface"]:
            return None

        methods = set()

        # 1. Belső (saját) metódusok begyűjtése (Nincs szűrés, konstruktorok is jönnek!)
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            target_v = self.graph.vs[e.target]
            if e["label"] == "contains" and target_v["type"] == "method":
                methods.add(e.target)

        # 2. Örökölt metódusok (Minh(c)) begyűjtése az 'inherits' élek mentén
        queue = [vertex_id]
        visited = {vertex_id}
        while queue:
            curr = queue.pop(0)
            for edge_id in self.graph.incident(curr, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "inherits":
                    parent_id = e.target
                    if parent_id not in visited:
                        visited.add(parent_id)
                        queue.append(parent_id)
                        # Szülő metódusainak hozzáadása
                        for p_edge_id in self.graph.incident(parent_id, mode="out"):
                            pe = self.graph.es[p_edge_id]
                            ptarget_v = self.graph.vs[pe.target]
                            if (
                                pe["label"] == "contains"
                                and ptarget_v["type"] == "method"
                            ):
                                methods.add(pe.target)

        # 3. Válaszhalmaz felépítése (Saját/Örökölt metódusok + amiket ezek hívnak)
        rfc_set = set(methods)
        for m_id in methods:
            for edge_id in self.graph.incident(m_id, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "calls":
                    target_v = self.graph.vs[e.target]
                    if target_v["type"] in ["method", "function"]:
                        rfc_set.add(e.target)

        return float(len(rfc_set))


class LCOM4Metric(NodeMetricWithInheritance):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass"]:
            return None

        methods = []
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                target_v = self.graph.vs[e.target]
                if target_v["type"] == "method" and is_regular_method(target_v):
                    methods.append(e.target)

        if not methods:
            return None

        attributes = self._get_all_attributes(vertex_id)

        lcom_graph = ig.Graph(directed=False)
        lcom_graph.add_vertices(len(methods))
        method_to_idx = {m_id: i for i, m_id in enumerate(methods)}

        for i in range(len(methods)):
            for j in range(i + 1, len(methods)):
                m1, m2 = methods[i], methods[j]
                connected = False

                edges_between = self.graph.es.select(_between=([m1], [m2]))
                if any(e["label"] == "calls" for e in edges_between):
                    connected = True
                else:
                    m1_refs = {
                        e.target
                        for e in self.graph.es[self.graph.incident(m1, mode="out")]
                        if e["label"] == "references"
                    }
                    m2_refs = {
                        e.target
                        for e in self.graph.es[self.graph.incident(m2, mode="out")]
                        if e["label"] == "references"
                    }

                    if m1_refs.intersection(m2_refs).intersection(attributes):
                        connected = True

                if connected:
                    lcom_graph.add_edges([(method_to_idx[m1], method_to_idx[m2])])

        return float(len(lcom_graph.connected_components()))


class TCCMetric(NodeMetricWithInheritance):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass"]:
            return None

        methods = []
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                target_v = self.graph.vs[e.target]
                if target_v["type"] == "method" and is_regular_method(target_v):
                    methods.append(e.target)

        # Használjuk a kiterjesztett attribútumhalmazt (saját + örökölt) az LCOM4-hez hasonlóan
        attributes = self._get_all_attributes(vertex_id)

        n_m = len(methods)
        np = (n_m * (n_m - 1)) / 2.0

        # Ha 0 vagy 1 metódus van, matematikailag a kohézió tökéletes (1.0).
        if np <= 0:
            return 1.0

        e_share = 0
        for i in range(len(methods)):
            for j in range(i + 1, len(methods)):
                m1, m2 = methods[i], methods[j]

                m1_refs = {
                    e.target
                    for e in self.graph.es[self.graph.incident(m1, mode="out")]
                    if e["label"] == "references"
                }
                m2_refs = {
                    e.target
                    for e in self.graph.es[self.graph.incident(m2, mode="out")]
                    if e["label"] == "references"
                }

                # Ha a két metódus osztozik legalább egy közös (saját vagy örökölt) attribútumon
                if m1_refs.intersection(m2_refs).intersection(attributes):
                    e_share += 1

        return float(e_share / np)


class ClassBCMetric(NodeMetric):
    def __init__(self, graph: ig.Graph):
        super().__init__(graph)
        self._bc_cache = None

    def _get_class_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] in ["class", "abstractclass", "interface"]:
            return node_id

        for edge_id in self.graph.incident(node_id, mode="in"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                return self._get_class_of(e.source)
        return None

    def _build_cache(self):
        self._bc_cache = {}

        # 1. Összes osztály kigyűjtése
        classes = [
            v.index
            for v in self.graph.vs
            if v["type"] in ["class", "abstractclass", "interface"]
        ]
        if len(classes) <= 2:  # <= 2 osztály esetén nincs közvetítő (Betweenness)
            self._bc_cache = {c: None for c in classes}  # 0.0 helyett None
            return

        g_class_dep = ig.Graph(directed=True)
        g_class_dep.add_vertices(len(classes))
        class_to_idx = {c: i for i, c in enumerate(classes)}

        # Optimalizáció: gyorstár a csúcsok osztályhoz rendeléséhez
        node_to_class = {}

        edge_weights = {}
        target_labels = {"calls", "references", "inherits", "implements"}

        # 2. Élek felgöngyölítése
        for e in self.graph.es:
            if e["label"] in target_labels:
                src_node = e.source
                tgt_node = e.target

                # Cache-elt kikeresés
                if src_node not in node_to_class:
                    node_to_class[src_node] = self._get_class_of(src_node)
                if tgt_node not in node_to_class:
                    node_to_class[tgt_node] = self._get_class_of(tgt_node)

                src_class = node_to_class[src_node]
                tgt_class = node_to_class[tgt_node]

                # Ha mindkettő valamilyen osztályhoz tartozik, és nem ugyanaz az osztály
                if (
                    src_class is not None
                    and tgt_class is not None
                    and src_class != tgt_class
                ):
                    pair = (class_to_idx[src_class], class_to_idx[tgt_class])
                    # Összegezzük az interakciókat (ez adja a kapcsolat erősségét)
                    edge_weights[pair] = edge_weights.get(pair, 0.0) + 1.0

        edges = list(edge_weights.keys())

        # 3. Élsúlyok invertálása a legrövidebb út kereséséhez
        # A definíció szerint d(u,v) = 1 / omega(e), vagyis minél több a kapcsolat, annál "közelebb" vannak
        weights = [1.0 / w for w in edge_weights.values()]

        g_class_dep.add_edges(edges)

        # 4. Centralitás számítása és normalizálása
        n = len(classes)
        # Normalizáló faktor irányított gráf esetén: (N-1)*(N-2)
        norm_factor = max(1.0, float((n - 1) * (n - 2)))

        if edges:
            bc_values = g_class_dep.betweenness(weights=weights, directed=True)
            for i, c in enumerate(classes):
                self._bc_cache[c] = float(bc_values[i]) / norm_factor
        else:
            for c in classes:
                self._bc_cache[c] = 0.0

    def calculate(self, vertex_id: int) -> float | None:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "interface"]:
            return None

        if self._bc_cache is None:
            self._build_cache()

        return self._bc_cache.get(vertex_id, 0.0)
