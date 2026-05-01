import igraph as ig

# import json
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
        # utility index to quickly query specific node types or relationships
        self.graph_index = get_graph_index(graph)
        self.score_calculator = ScoreCalculator(graph)

        self.node_metrics = EvaluationRegistry.get_node_metrics(graph)
        self.global_metrics = EvaluationRegistry.get_global_metrics(graph)
        self.rules = EvaluationRegistry.get_rules(graph)
        self.antipatterns_node = EvaluationRegistry.get_antipatterns(graph)

    def evaluate(self, use_ai: bool = False, progress_callback=None):
        self._rule_violations = {rule_name: [] for rule_name in self.rules}
        self._rule_violation_details = {rule_name: [] for rule_name in self.rules}
        self._antipattern_count = {ap_name: [] for ap_name in self.antipatterns_node}
        self._node_antipattern_details = {
            ap_name: [] for ap_name in self.antipatterns_node
        }

        if progress_callback:
            progress_callback(65, "Evaluating node metrics...")
        self._calculate_node_metrics()

        # Refresh criticality cache after beacuse we need it later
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
        for rule, rule_instance in self.rules.items():
            violations = sorted(set(rule_instance.get_violations() or []))
            self._rule_violations[rule] = violations

            details = (
                rule_instance.get_violation_details()
                if hasattr(rule_instance, "get_violation_details")
                else []
            )
            self._rule_violation_details[rule] = details or []
            self.graph[f"{rule}_passed"] = len(violations) == 0

            for v in violations:
                node = self.graph.vs[v]
                existing_violations = node.attributes().get("violations") or []
                node["violations"] = list(set([*existing_violations, rule]))

    def _evaluate_antipatterns(self, use_ai: bool = False):
        for ap_name, ap_instance in self.antipatterns_node.items():
            # lava flow and fd are ai dependent
            if not use_ai and ap_name in (
                "AntiPattern_LavaFlow",
                "AntiPattern_FunctionalDecomp",
            ):
                continue

            violations = sorted(set(ap_instance.detect() or []))
            details = (
                ap_instance._get_details()
                if hasattr(ap_instance, "_get_details")
                else []
            )
            self._antipattern_count[ap_name] = violations
            self._node_antipattern_details[ap_name] = details or []

            for v in violations:
                node = self.graph.vs[v]
                existing_violations = node.attributes().get("violations") or []
                node["violations"] = list(set([*existing_violations, ap_name]))

    def _calculate_node_metrics(self):
        for metric, metric_calculator in self.node_metrics.items():
            types = METRIC_TARGET_TYPES.get(metric, set())
            targets = self.graph_index.get_vertices_of_types(types)
            for id in targets:
                value = metric_calculator.calculate(id)
                if value is not None:
                    self.graph.vs[id][metric] = value
        # so cache gets refreshed before global metrics/rules use it
        self.score_calculator.mark_criticality_cache_dirty()

    def _calculate_global_metrics(self):
        for metric, metric_calculator in self.global_metrics.items():
            self.graph[metric] = metric_calculator.calculate()

    def get_penalty(
        self,
        name: str,
        *,
        threshold: float | None = None,
        node_types: list[str],
    ) -> dict:
        method = (
            self.score_calculator.get_global_metric_penalty
            if threshold is not None
            else self.score_calculator.get_global_rule_penalty
        )
        args = (
            [name, threshold, node_types]
            if threshold is not None
            else [name, node_types]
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

    def _get_id(self, id: int):
        return self.graph.vs[id].attributes().get("id", id)

    def _get_nodes(self, ids: list[int]) -> list[dict]:
        # get payload of nodes
        unique_ids = list(set(vid for vid in ids if 0 <= vid < self.graph.vcount()))

        result = []
        for vid in unique_ids:
            v = self.graph.vs[vid]
            attrs = v.attributes()

            frontend_id = self._get_id(vid)
            mid = self.graph_index.get_enclosing_module(vid)

            module_payload = None
            if mid is not None and 0 <= mid < self.graph.vcount():
                m_attrs = self.graph.vs[mid].attributes()
                module_payload = {
                    "vertex_index": mid,
                    "frontend_id": m_attrs.get("id", mid),
                    "name": str(m_attrs.get("name") or m_attrs.get("label") or mid),
                }

            try:
                criticality = self.score_calculator._get_x_value(v)
            except Exception:
                criticality = None

            result.append(
                {
                    "vertex_index": vid,
                    "frontend_id": frontend_id,
                    "name": str(attrs.get("name") or attrs.get("label") or frontend_id),
                    "label": str(
                        attrs.get("label") or attrs.get("name") or frontend_id
                    ),
                    "type": attrs.get("type"),
                    "criticality": criticality,
                    "module": module_payload,
                }
            )

        return result

    def _merge_details(self, details: list[dict]) -> dict:
        merged_nodes, merged_edges, seen_edges = set(), [], set()
        vcount = self.graph.vcount()

        for detail in details or []:
            merged_nodes.update(
                vid
                for vid in detail.get("node_ids", [])
                if isinstance(vid, int) and 0 <= vid < vcount
            )

            for spec in detail.get("edge_specs", []):
                src = spec.get("source_vertex_index")
                tgt = spec.get("target_vertex_index")
                if (
                    not isinstance(src, int)
                    or not isinstance(tgt, int)
                    or not (0 <= src < vcount)
                    or not (0 <= tgt < vcount)
                ):
                    continue

                label = spec.get("label")
                directed = bool(spec.get("directed", True))
                key = (src, tgt, label, directed)

                if key not in seen_edges:
                    seen_edges.add(key)
                    merged_edges.append(
                        {
                            "source_vertex_index": src,
                            "target_vertex_index": tgt,
                            "source_frontend_id": self._get_id(src),
                            "target_frontend_id": self._get_id(tgt),
                            "label": label,
                            "directed": directed,
                        }
                    )

        return {
            "node_ids": list(merged_nodes),
            "edge_specs": merged_edges,
            "include_edges_between_nodes": any(
                bool(d.get("include_edges_between_nodes", False))
                for d in (details or [])
            ),
        }

    def _get_highlights(self, selection: dict) -> dict:
        return {
            "node_ids": [self._get_id(vid) for vid in selection.get("node_ids", [])],
            "edge_specs": selection.get("edge_specs", []),
            "include_edges_between_nodes": bool(
                selection.get("include_edges_between_nodes", False)
            ),
        }

    def get_frontend_metrics(self) -> dict:
        self.score_calculator.refresh_criticality_cache()
        sc = self.score_calculator
        t = CONFIG["thresholds"]
        ap_mapping = {
            "Node_FunctionalDecomp_Count": "AntiPattern_FunctionalDecomp",
            "Node_TheBlob_Count": "AntiPattern_TheBlob",
            "Node_LavaFlow_Count": "AntiPattern_LavaFlow",
            "Node_SwissArmyKnife_Count": "AntiPattern_SwissArmyKnife",
            "Node_Spaghetti_Count": "AntiPattern_Spaghetti",
        }

        # groups
        groups = {
            "P1_Modularity": sc.calculate_p1_modularity(),
            "P2_StructuralComplexity": sc.calculate_p2_structural_complexity(
                apply_criticality=True
            ),
            "P3_OODesignQuality": sc.calculate_p3_oo_design_quality(
                apply_criticality=True
            ),
            "P4_Resilience": sc.calculate_p4_resilience(apply_criticality=True),
        }
        for key, value in groups.items():
            self.graph[key] = value

        # normalized metrics
        metrics = {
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

        # penalties

        penalties = {
            "Metric_CBO": self.get_penalty(
                "CBO", threshold=t["CBO_max"], node_types=["class"]
            ),
            "Metric_RFC": self.get_penalty(
                "RFC", threshold=t["RFC_max"], node_types=["class"]
            ),
            "Metric_NOM": self.get_penalty(
                "NOM",
                threshold=t["NOM_max"],
                node_types=["class", "interface", "abstractclass"],
            ),
            "Metric_DIT": self.get_penalty(
                "DIT", threshold=t["DIT_max"], node_types=["class"]
            ),
            "Metric_NOC": self.get_penalty(
                "NOC", threshold=t["NOC_max"], node_types=["class"]
            ),
            "Rule_ADP": self.get_penalty("Rule_ADP", node_types=["module"]),
            "Rule_SDP": self.get_penalty("Rule_SDP", node_types=["module"]),
            "Rule_DIP": self.get_penalty("Rule_DIP", node_types=["class", "module"]),
            "Rule_ISP": self.get_penalty(
                "Rule_ISP", node_types=["interface", "abstractclass"]
            ),
        }

        penalties_formatted = {
            k: {
                "value": self._to_float(v.get("with_criticality")),
                "baseline": self._to_float(v.get("without_criticality")),
            }
            for k, v in penalties.items()
        }

        # rules
        rules = {}
        for rule_name in self.rules:
            selection = self._merge_details(
                self._rule_violation_details.get(rule_name, [])
            )
            affected_ids = selection["node_ids"] or self._rule_violations.get(
                rule_name, []
            )
            passed = (
                self.graph[f"{rule_name}_passed"]
                if f"{rule_name}_passed" in self.graph.attributes()
                else False
            )

            rules[rule_name] = {
                "id": rule_name,
                "label": RULE_LABELS.get(rule_name, rule_name),
                "passed": passed,
                "penalty": penalties.get(
                    rule_name, {"with_criticality": 0.0, "without_criticality": 0.0}
                ),
                "affected_node_count": len(affected_ids),
                "affected_frontend_node_ids": [
                    self._get_id(vid) for vid in affected_ids
                ],
                "affected_nodes": self._get_nodes(affected_ids),
                "affected_edge_count": len(selection["edge_specs"]),
                "affected_edges": selection["edge_specs"],
                "highlight": self._get_highlights(selection),
            }

        # --- antipatterns

        antipatterns = {}
        for front_name, int_name in ap_mapping.items():
            occurrences = self._antipattern_count.get(int_name, [])
            selection = self._merge_details(
                self._node_antipattern_details.get(int_name, [])
            )
            affected_ids = selection["node_ids"] or occurrences

            antipatterns[front_name] = {
                "id": front_name,
                "label": ANTIPATTERN_LABELS.get(front_name, front_name),
                "violated": len(occurrences) > 0,
                "risk": float(len(occurrences)),
                "count": len(occurrences),
                "affected_node_count": len(affected_ids),
                "affected_frontend_node_ids": [
                    self._get_id(vid) for vid in affected_ids
                ],
                "affected_nodes": self._get_nodes(affected_ids),
                "affected_edge_count": len(selection["edge_specs"]),
                "affected_edges": selection["edge_specs"],
                "highlight": self._get_highlights(selection),
            }

        # final
        return {
            "schema_version": 2,
            "groups": groups,
            "metrics": metrics,
            "penalties": penalties_formatted,
            "rules": rules,
            "antipatterns": antipatterns,
            "top_critical_modules": self.score_calculator.get_top_critical_modules(
                limit=5
            ),
            "metadata": {
                "node_count": self.graph.vcount(),
                "edge_count": self.graph.ecount(),
            },
        }
