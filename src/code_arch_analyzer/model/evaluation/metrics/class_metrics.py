# evaluation/metrics/class_metrics.py
import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.base_metric import NodeMetric


class NOMMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "interface"]:
            return 0.0

        method_count = 0
        # Kifok vizsgálata a contains élek mentén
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
        if v["type"] not in ["class", "abstractclass", "extclass", "interface"]:
            return 0.0

        child_count = 0
        # Befok vizsgálata (akik erre az osztályra mutatnak) az implements/inherits éleken
        for edge_id in self.graph.incident(vertex_id, mode="in"):
            e = self.graph.es[edge_id]
            if e["label"] in ["inherits", "implements"]:
                child_count += 1

        return float(child_count)


class DITMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "extclass", "interface"]:
            return 0.0

        # Szélességi bejárás (BFS) "felfelé" az öröklési fán az inherits/implements élek mentén
        max_depth = 0
        queue = [(vertex_id, 0)]
        visited = {vertex_id}

        while queue:
            curr_node, depth = queue.pop(0)
            max_depth = max(max_depth, depth)

            for edge_id in self.graph.incident(curr_node, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] in ["inherits", "implements"]:
                    parent_id = e.target
                    if parent_id not in visited:
                        visited.add(parent_id)
                        queue.append((parent_id, depth + 1))

        return float(max_depth)


class CBOMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "extclass", "interface"]:
            return 0.0

        # sigma_c = {c} U M(c) U A(c) - A teljes belső tartalom
        sigma_c = {vertex_id}
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                sigma_c.add(e.target)

        coupled_classes = set()

        for node_id in sigma_c:
            for edge_id in self.graph.incident(node_id, mode="all"):
                e = self.graph.es[edge_id]
                # A 'contains' élek a belső szerkezetet adják, ezek nem kifelé mutató csatolások
                if e["label"] == "contains":
                    continue

                other_id = e.target if e.source == node_id else e.source
                other_class_id = self._get_class_of(other_id)

                # Ha a kapcsolat egy másik osztályra (vagy annak elemére) mutat
                if other_class_id is not None and other_class_id != vertex_id:
                    coupled_classes.add(other_class_id)

        return float(len(coupled_classes))

    def _get_class_of(self, node_id: int) -> int | None:
        node = self.graph.vs[node_id]
        if node["type"] in ["class", "abstractclass", "extclass", "interface"]:
            return node_id

        # Visszafelé haladunk a contains éleken
        for edge_id in self.graph.incident(node_id, mode="in"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                return self._get_class_of(e.source)
        return None


class RFCMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "extclass", "interface"]:
            return 0.0

        methods = set()
        # M(c) meghatározása
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains" and self.graph.vs[e.target]["type"] == "method":
                methods.add(e.target)

        rfc_set = set(methods)
        # Az összes metódus által hívott (calls) egyéb metódusok/függvények hozzáadása
        for m_id in methods:
            for edge_id in self.graph.incident(m_id, mode="out"):
                e = self.graph.es[edge_id]
                if e["label"] == "calls":
                    rfc_set.add(e.target)

        return float(len(rfc_set))


class LCOM4Metric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "extclass", "interface"]:
            return 0.0

        methods = []
        attributes = set()

        # M(c) és A(c) kinyerése
        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                target_type = self.graph.vs[e.target]["type"]
                if target_type == "method":
                    methods.append(e.target)
                elif target_type == "attribute":
                    attributes.add(e.target)

        if not methods:
            return 0.0

        # Részgráf építése a metódusokra
        lcom_graph = ig.Graph(directed=False)
        lcom_graph.add_vertices(len(methods))
        method_to_idx = {m_id: i for i, m_id in enumerate(methods)}

        for i in range(len(methods)):
            for j in range(i + 1, len(methods)):
                m1, m2 = methods[i], methods[j]
                connected = False

                # 1. Hívják-e egymást?
                edges_between = self.graph.es.select(_between=([m1], [m2]))
                if any(e["label"] == "calls" for e in edges_between):
                    connected = True
                else:
                    # 2. Közös attribútumot használnak-e?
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

                    shared = m1_refs.intersection(m2_refs).intersection(attributes)
                    if shared:
                        connected = True

                if connected:
                    lcom_graph.add_edges([(method_to_idx[m1], method_to_idx[m2])])

        # Az összefüggő komponensek száma
        return float(len(lcom_graph.connected_components()))


class TCCMetric(NodeMetric):
    def calculate(self, vertex_id: int) -> float:
        v = self.graph.vs[vertex_id]
        if v["type"] not in ["class", "abstractclass", "extclass", "interface"]:
            return 0.0

        methods = []
        attributes = set()

        for edge_id in self.graph.incident(vertex_id, mode="out"):
            e = self.graph.es[edge_id]
            if e["label"] == "contains":
                target_type = self.graph.vs[e.target]["type"]
                if target_type == "method":
                    methods.append(e.target)
                elif target_type == "attribute":
                    attributes.add(e.target)

        n_m = len(methods)
        np = (n_m * (n_m - 1)) / 2.0  # Összes lehetséges metóduspár száma

        # Ha NP(c) <= 0 (pl. 0 vagy 1 metódus van), TCC=1 az elmélet alapján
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

                shared = m1_refs.intersection(m2_refs).intersection(attributes)
                if shared:
                    e_share += 1

        return float(e_share / np)
