import igraph as ig
from code_arch_analyzer.model.evaluation.score_calculator import ScoreCalculator
from code_arch_analyzer.model.evaluation.config import (
    METRIC_TARGET_TYPES,
    CONFIG,
    RULE_LABELS,
    ANTIPATTERN_LABELS,
)
from code_arch_analyzer.model.evaluation.registry import EvaluationRegistry
from code_arch_analyzer.model.evaluation.graph_index import get_graph_index


class Evaluator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.graph_index = get_graph_index(graph)
        self.score_calculator = ScoreCalculator(graph)

        # Registry-ből töltjük be a komponenseket
        self.node_metrics = EvaluationRegistry.get_node_metrics(graph)
        self.global_metrics = EvaluationRegistry.get_global_metrics(graph)
        self.rules = EvaluationRegistry.get_rules(graph)
        self.antipatterns_node = EvaluationRegistry.get_antipatterns(graph)

    def evaluate(self, use_ai: bool = False, progress_callback=None):
        self._rule_violations = {rule_name: [] for rule_name in self.rules}
        self._rule_violation_details = {rule_name: [] for rule_name in self.rules}
        self._node_antipattern_occurrences = {
            ap_name: [] for ap_name in self.antipatterns_node
        }
        self._node_antipattern_details = {
            ap_name: [] for ap_name in self.antipatterns_node
        }

        if progress_callback:
            progress_callback(65, "Evaluating node metrics...")
        self._calculate_node_metrics()

        self.score_calculator.refresh_criticality_cache()

        if progress_callback:
            progress_callback(68, "Evaluating global metrics...")
        self._calculate_global_metrics()

        if progress_callback:
            progress_callback(71, "Evaluating architecture rules...")
        self._evaluate_rules()

        if progress_callback:
            progress_callback(73, "Evaluating anti-patterns...")
        self._evaluate_antipatterns(use_ai)

    def _evaluate_rules(self):
        for rule_name, rule_instance in self.rules.items():
            violations = sorted(set(rule_instance.get_violations() or []))
            details = (
                rule_instance.get_violation_details()
                if hasattr(rule_instance, "get_violation_details")
                else []
            )
            self._rule_violations[rule_name] = violations
            self._rule_violation_details[rule_name] = details or []
            self.graph[f"{rule_name}_passed"] = len(violations) == 0

            for v_index in violations:
                v = self.graph.vs[v_index]
                existing_violations = v.attributes().get("violations") or []
                v["violations"] = list(set([*existing_violations, rule_name]))

    def _evaluate_antipatterns(self, use_ai: bool = False):
        for ap_name, ap_instance in self.antipatterns_node.items():
            if not use_ai and ap_name in (
                "AntiPattern_LavaFlow",
                "AntiPattern_FunctionalDecomp",
            ):
                continue

            violations = sorted(set(ap_instance.detect() or []))
            details = (
                ap_instance.get_occurrence_details()
                if hasattr(ap_instance, "get_occurrence_details")
                else []
            )
            self._node_antipattern_occurrences[ap_name] = violations
            self._node_antipattern_details[ap_name] = details or []

            for v_index in violations:
                v = self.graph.vs[v_index]
                existing_violations = v.attributes().get("violations") or []
                v["violations"] = list(set([*existing_violations, ap_name]))

    def _calculate_node_metrics(self):
        for metric_name, metric_calculator in self.node_metrics.items():
            valid_types = METRIC_TARGET_TYPES.get(metric_name, set())
            target_vertex_ids = self.graph_index.get_vertices_of_types(valid_types)
            for vertex_id in target_vertex_ids:
                val = metric_calculator.calculate(vertex_id)
                if val is not None:
                    self.graph.vs[vertex_id][metric_name] = val
        self.score_calculator.mark_criticality_cache_dirty()

    def _calculate_global_metrics(self):
        for metric_name, metric_calculator in self.global_metrics.items():
            self.graph[metric_name] = metric_calculator.calculate()

    def _build_penalty_bundle(
        self,
        metric_or_rule_name: str,
        *,
        metric_threshold: float | None = None,
        node_types: list[str],
    ) -> dict:
        sc = self.score_calculator
        method = (
            sc.get_global_metric_penalty
            if metric_threshold is not None
            else sc.get_global_rule_penalty
        )
        args = (
            [metric_or_rule_name, metric_threshold, node_types]
            if metric_threshold is not None
            else [metric_or_rule_name, node_types]
        )

        return {
            "with_criticality": method(
                *args, apply_criticality=True, as_percentage=True
            ),
            "without_criticality": method(
                *args, apply_criticality=False, as_percentage=True
            ),
        }

    @staticmethod
    def _to_float(value, default: float = 0.0) -> float:
        try:
            return float(value) if value is not None else default
        except (TypeError, ValueError):
            return default

    def _get_frontend_node_id(self, vertex_id: int):
        return self.graph.vs[vertex_id].attributes().get("id", vertex_id)

    def _get_enclosing_module_id(self, vertex_id: int):
        return self.graph_index.get_enclosing_module(vertex_id)

    def _get_vertex_payload(self, vertex_id: int) -> dict:
        vertex = self.graph.vs[vertex_id]
        attrs = vertex.attributes()
        frontend_id = self._get_frontend_node_id(vertex_id)
        module_vertex_id = self._get_enclosing_module_id(vertex_id)

        module_payload = None
        if module_vertex_id is not None and 0 <= module_vertex_id < self.graph.vcount():
            m_attrs = self.graph.vs[module_vertex_id].attributes()
            module_payload = {
                "vertex_index": module_vertex_id,
                "frontend_id": m_attrs.get("id", module_vertex_id),
                "name": str(
                    m_attrs.get("name") or m_attrs.get("label") or module_vertex_id
                ),
            }

        try:
            criticality = self.score_calculator._get_x_value(vertex)
        except Exception:
            criticality = None

        return {
            "vertex_index": vertex_id,
            "frontend_id": frontend_id,
            "name": str(attrs.get("name") or attrs.get("label") or frontend_id),
            "label": str(attrs.get("label") or attrs.get("name") or frontend_id),
            "type": attrs.get("type"),
            "criticality": criticality,
            "module": module_payload,
        }

    def _summarize_vertices(self, vertex_ids: list[int]) -> list[dict]:
        unique_ids = list(
            set(vid for vid in vertex_ids if 0 <= vid < self.graph.vcount())
        )
        return [self._get_vertex_payload(vid) for vid in unique_ids]

    def _build_edge_payload(self, spec: dict) -> dict | None:
        src, tgt = spec.get("source_vertex_index"), spec.get("target_vertex_index")
        if (
            not isinstance(src, int)
            or not isinstance(tgt, int)
            or not (0 <= src < self.graph.vcount())
            or not (0 <= tgt < self.graph.vcount())
        ):
            return None
        return {
            "source_vertex_index": src,
            "target_vertex_index": tgt,
            "source_frontend_id": self._get_frontend_node_id(src),
            "target_frontend_id": self._get_frontend_node_id(tgt),
            "label": spec.get("label"),
            "directed": bool(spec.get("directed", True)),
        }

    def _merge_occurrence_details(self, details: list[dict]) -> dict:
        merged_nodes, merged_edges, seen_edges = set(), [], set()
        for detail in details or []:
            merged_nodes.update(
                vid
                for vid in detail.get("node_ids", [])
                if isinstance(vid, int) and 0 <= vid < self.graph.vcount()
            )
            for spec in detail.get("edge_specs", []):
                payload = self._build_edge_payload(spec)
                if payload:
                    key = (
                        payload["source_vertex_index"],
                        payload["target_vertex_index"],
                        payload.get("label"),
                        payload.get("directed", True),
                    )
                    if key not in seen_edges:
                        seen_edges.add(key)
                        merged_edges.append(payload)

        return {
            "node_ids": list(merged_nodes),
            "edge_specs": merged_edges,
            "include_edges_between_nodes": any(
                bool(d.get("include_edges_between_nodes", False))
                for d in (details or [])
            ),
        }

    def _build_highlight_payload(self, selection: dict) -> dict:
        return {
            "node_ids": [
                self._get_frontend_node_id(vid) for vid in selection.get("node_ids", [])
            ],
            "edge_specs": selection.get("edge_specs", []),
            "include_edges_between_nodes": bool(
                selection.get("include_edges_between_nodes", False)
            ),
        }

    def _build_rule_details(self, penalties: dict) -> dict:
        details = {}
        for rule_name in self.rules:
            selection = self._merge_occurrence_details(
                self._rule_violation_details.get(rule_name, [])
            )
            affected_ids = selection["node_ids"] or self._rule_violations.get(
                rule_name, []
            )

            # JAVÍTÁS: Itt lekezeltük az igraph gráf szintű attribútum hívását!
            passed = (
                self.graph[f"{rule_name}_passed"]
                if f"{rule_name}_passed" in self.graph.attributes()
                else False
            )

            details[rule_name] = {
                "id": rule_name,
                "label": RULE_LABELS.get(rule_name, rule_name),
                "passed": passed,
                "penalty": penalties.get(
                    rule_name, {"with_criticality": 0.0, "without_criticality": 0.0}
                ),
                "affected_node_count": len(affected_ids),
                "affected_frontend_node_ids": [
                    self._get_frontend_node_id(vid) for vid in affected_ids
                ],
                "affected_nodes": self._summarize_vertices(affected_ids),
                "affected_edge_count": len(selection["edge_specs"]),
                "affected_edges": selection["edge_specs"],
                "highlight": self._build_highlight_payload(selection),
            }
        return details

    def _build_antipattern_details(self) -> dict:
        mapping = {
            "Node_FunctionalDecomp_Count": "AntiPattern_FunctionalDecomp",
            "Node_TheBlob_Count": "AntiPattern_TheBlob",
            "Node_LavaFlow_Count": "AntiPattern_LavaFlow",
            "Node_SwissArmyKnife_Count": "AntiPattern_SwissArmyKnife",
            "Node_Spaghetti_Count": "AntiPattern_Spaghetti",
        }
        details = {}
        for front_name, int_name in mapping.items():
            occurrences = self._node_antipattern_occurrences.get(int_name, [])
            selection = self._merge_occurrence_details(
                self._node_antipattern_details.get(int_name, [])
            )
            affected_ids = selection["node_ids"] or occurrences

            details[front_name] = {
                "id": front_name,
                "label": ANTIPATTERN_LABELS.get(front_name, front_name),
                "violated": len(occurrences) > 0,
                "risk": float(len(occurrences)),
                "count": len(occurrences),
                "affected_node_count": len(affected_ids),
                "affected_frontend_node_ids": [
                    self._get_frontend_node_id(vid) for vid in affected_ids
                ],
                "affected_nodes": self._summarize_vertices(affected_ids),
                "affected_edge_count": len(selection["edge_specs"]),
                "affected_edges": selection["edge_specs"],
                "highlight": self._build_highlight_payload(selection),
            }
        return details

    def _build_percentage_scores(self) -> dict:
        sc = self.score_calculator
        return {
            "P_ClustCoef": sc.calculate_p_clustcoef(),
            "P_LCOM4": sc.calculate_p_lcom4(),
            "P_TCC": sc.calculate_p_tcc(),
            "P_D": sc.calculate_p_d(),
            "P_PC": sc.calculate_p_pc(),
            "P_ClustCost": sc.calculate_p_clustcost(),
            "P_MQ": sc.calculate_p_mq(),
            "P_Degeneracy": sc.calculate_p_degeneracy(),
            "P_Q": sc.calculate_p_q(),
        }

    def _build_penalties(self) -> dict:
        t = CONFIG["thresholds"]
        return {
            "Metric_CBO": self._build_penalty_bundle(
                "CBO", metric_threshold=t["CBO_max"], node_types=["class"]
            ),
            "Metric_RFC": self._build_penalty_bundle(
                "RFC", metric_threshold=t["RFC_max"], node_types=["class"]
            ),
            "Metric_NOM": self._build_penalty_bundle(
                "NOM",
                metric_threshold=t["NOM_max"],
                node_types=["class", "interface", "abstractclass"],
            ),
            "Metric_DIT": self._build_penalty_bundle(
                "DIT", metric_threshold=t["DIT_max"], node_types=["class"]
            ),
            "Metric_NOC": self._build_penalty_bundle(
                "NOC", metric_threshold=t["NOC_max"], node_types=["class"]
            ),
            "Rule_ADP": self._build_penalty_bundle("Rule_ADP", node_types=["module"]),
            "Rule_SDP": self._build_penalty_bundle("Rule_SDP", node_types=["module"]),
            "Rule_DIP": self._build_penalty_bundle(
                "Rule_DIP", node_types=["class", "module"]
            ),
            "Rule_ISP": self._build_penalty_bundle(
                "Rule_ISP", node_types=["interface", "abstractclass"]
            ),
        }

    def _build_group_scores(
        self, *, apply_criticality: bool = True, store_on_graph: bool = True
    ) -> dict:
        sc = self.score_calculator
        groups = {
            "P1_Modularity": sc.calculate_p1_modularity(),
            "P2_StructuralComplexity": sc.calculate_p2_structural_complexity(
                apply_criticality=apply_criticality
            ),
            "P3_OODesignQuality": sc.calculate_p3_oo_design_quality(
                apply_criticality=apply_criticality
            ),
            "P4_Resilience": sc.calculate_p4_resilience(
                apply_criticality=apply_criticality
            ),
        }
        if store_on_graph:
            for key, value in groups.items():
                self.graph[key] = value
        return groups

    def get_frontend_metrics(self) -> dict:
        self.score_calculator.refresh_criticality_cache()
        penalties = self._build_penalties()

        return {
            "schema_version": 2,
            "groups": self._build_group_scores(
                apply_criticality=True, store_on_graph=True
            ),
            "metrics": self._build_percentage_scores(),
            "penalties": {
                k: {
                    "value": self._to_float(v.get("with_criticality")),
                    "baseline": self._to_float(v.get("without_criticality")),
                }
                for k, v in penalties.items()
            },
            "rules": {
                k: {
                    "passed": bool(v.get("passed", False)),
                    "penalty": self._to_float(
                        v.get("penalty", {}).get("with_criticality", 0.0)
                    ),
                    "affected_node_count": v.get("affected_node_count", 0),
                    "affected_edge_count": v.get("affected_edge_count", 0),
                    "highlight": v.get("highlight", {}),
                }
                for k, v in self._build_rule_details(penalties).items()
            },
            "antipatterns": {
                k: {
                    "violated": bool(v.get("violated", False)),
                    "risk": self._to_float(v.get("risk")),
                    "count": v.get("count", 0),
                    "affected_node_count": v.get("affected_node_count", 0),
                    "affected_edge_count": v.get("affected_edge_count", 0),
                    "highlight": v.get("highlight", {}),
                }
                for k, v in self._build_antipattern_details().items()
            },
            "top_critical_modules": self.score_calculator.get_top_critical_modules(
                limit=5
            ),
            "metadata": {
                "node_count": self.graph.vcount(),
                "edge_count": self.graph.ecount(),
            },
        }
