import igraph as ig
from code_arch_analyzer.model.evaluation.metrics.function_metrics import *
from code_arch_analyzer.model.evaluation.metrics.class_metrics import *
from code_arch_analyzer.model.evaluation.metrics.module_metrics import *
from code_arch_analyzer.model.evaluation.metrics.global_metrics import *
from code_arch_analyzer.model.evaluation.rules.rules import *
from code_arch_analyzer.model.evaluation.antipatterns.antipatterns import *
from code_arch_analyzer.model.evaluation.score_calculator import ScoreCalculator
from code_arch_analyzer.model.evaluation.config import METRIC_TARGET_TYPES, THRESHOLDS
from code_arch_analyzer.model.evaluation.graph_index import get_graph_index


RULE_LABELS = {
    "Rule_ADP": "Acyclic Dependencies Principle",
    "Rule_SDP": "Stable Dependencies Principle",
    "Rule_DIP": "Dependency Inversion Principle",
    "Rule_ISP": "Interface Segregation Principle",
    "Rule_LoD": "Law of Demeter",
}

ANTIPATTERN_LABELS = {
    "Global_FunctionalDecomp": "Functional Decomposition",
    "Global_Spaghetti": "Spaghetti Code",
    "Global_StovePipe": "StovePipe System",
    "Node_TheBlob_Count": "The Blob",
    "Node_LavaFlow_Count": "Lava Flow",
    "Node_SwissArmyKnife_Count": "Swiss Army Knife",
}

GROUP_DEFINITIONS = {
    "P1_Modularity": {
        "title": "Modularity",
        "description": "A rendszer tagoltsága, függőségi szerkezete és moduláris leválaszthatósága.",
        "metrics": ["P_Q", "P_MQ", "P_ClustCost", "P_PC"],
        "penalties": ["Rule_ADP", "Rule_SDP"],
        "rules": ["Rule_ADP", "Rule_SDP"],
        "antipatterns": ["Global_StovePipe", "Global_Spaghetti"],
    },
    "P2_StructuralComplexity": {
        "title": "Structural complexity",
        "description": "A szerkezet bonyolultsága és a kapcsolatok összetettsége.",
        "metrics": ["P_ClustCoef", "P_PC", "P_ClustCost"],
        "penalties": ["Metric_CBO", "Metric_RFC", "Metric_NOM"],
        "rules": ["Rule_LoD"],
        "antipatterns": [
            "Global_Spaghetti",
            "Node_TheBlob_Count",
            "Node_SwissArmyKnife_Count",
        ],
    },
    "P3_OODesignQuality": {
        "title": "OO design quality",
        "description": "Kohézió, felelősségszétválasztás és objektumorientált tervezési minőség.",
        "metrics": ["P_LCOM4", "P_TCC", "P_D"],
        "penalties": [
            "Metric_CBO",
            "Metric_RFC",
            "Metric_NOM",
            "Metric_DIT",
            "Metric_NOC",
            "Rule_DIP",
            "Rule_ISP",
            "Rule_LoD",
        ],
        "rules": ["Rule_DIP", "Rule_ISP", "Rule_LoD"],
        "antipatterns": [
            "Global_FunctionalDecomp",
            "Node_LavaFlow_Count",
            "Node_TheBlob_Count",
            "Node_SwissArmyKnife_Count",
        ],
    },
    "P4_SystemRisk": {
        "title": "System risk",
        "description": "Hálózati sérülékenység, architekturális torzulások és hibaterjedési kockázat.",
        "metrics": ["P_Degeneracy", "P_PC", "P_ClustCost"],
        "penalties": ["Rule_ADP", "Rule_SDP", "Rule_DIP"],
        "rules": ["Rule_ADP", "Rule_SDP", "Rule_DIP", "Rule_ISP", "Rule_LoD"],
        "antipatterns": [
            "Global_FunctionalDecomp",
            "Global_Spaghetti",
            "Global_StovePipe",
            "Node_TheBlob_Count",
            "Node_LavaFlow_Count",
        ],
    },
}


class Evaluator:
    def __init__(self, graph: ig.Graph):
        self.graph = graph
        self.graph_index = get_graph_index(graph)
        self.score_calculator = ScoreCalculator(self.graph)
        self._rule_violations = {rule_name: [] for rule_name in RULE_LABELS}
        self._rule_violation_details = {rule_name: [] for rule_name in RULE_LABELS}
        self._node_antipattern_occurrences = {
            "AntiPattern_TheBlob": [],
            "AntiPattern_LavaFlow": [],
            "AntiPattern_SwissArmyKnife": [],
        }
        self._node_antipattern_details = {
            "AntiPattern_TheBlob": [],
            "AntiPattern_LavaFlow": [],
            "AntiPattern_SwissArmyKnife": [],
        }
        self._global_antipattern_results = {}

        self.node_metrics = {
            "FO": FOMetric(self.graph),
            "ClustCoef": ClustCoefMetric(self.graph),
            "FunctionNR": FunctionNRMetric(self.graph),
            "NOM": NOMMetric(self.graph),
            "NOC": NOCMetric(self.graph),
            "DIT": DITMetric(self.graph),
            "CBO": CBOMetric(self.graph),
            "RFC": RFCMetric(self.graph),
            "LCOM4": LCOM4Metric(self.graph),
            "TCC": TCCMetric(self.graph),
            "ClassBC": ClassBCMetric(self.graph),
            "Ca": CaMetric(self.graph),
            "Ce": CeMetric(self.graph),
            "A": AbstractnessMetric(self.graph),
            "I": InstabilityMetric(self.graph),
            "D": DistanceMetric(self.graph),
            "ModuleBC": ModuleBCMetric(self.graph),
            "ModuleNR": ModuleNRMetric(self.graph),
            "Coreness": CorenessMetric(self.graph),
        }
        self.global_metrics = {
            "PC": PCMetric(self.graph),
            "ClustCost": ClustCostMetric(self.graph),
            "MQ": MQMetric(self.graph),
            "Degeneracy": DegeneracyMetric(self.graph),
            "Q": QMetric(self.graph),
        }

        self.rules = {
            "Rule_ADP": ADPRule(self.graph),
            "Rule_SDP": SDPRule(self.graph),
            "Rule_DIP": DIPRule(self.graph),
            "Rule_ISP": ISPRule(self.graph),
            "Rule_LoD": LoDRule(self.graph),
        }

        self.antipatterns_node = {
            "AntiPattern_TheBlob": TheBlobAntiPattern(self.graph),
            "AntiPattern_LavaFlow": LavaFlowAntiPattern(self.graph),
            "AntiPattern_SwissArmyKnife": SwissArmyKnifeAntiPattern(self.graph),
        }

        self.antipatterns_global = {
            "AntiPattern_FunctionalDecomp": FunctionalDecompositionAntiPattern(
                self.graph
            ),
            "AntiPattern_Spaghetti": SpaghettiCodeAntiPattern(self.graph),
            "AntiPattern_StovePipe": StovePipeSystemAntiPattern(self.graph),
        }

    def evaluate(self, use_ai: bool = False):
        self._rule_violations = {rule_name: [] for rule_name in self.rules}
        self._rule_violation_details = {rule_name: [] for rule_name in self.rules}
        self._node_antipattern_occurrences = {
            ap_name: [] for ap_name in self.antipatterns_node
        }
        self._node_antipattern_details = {
            ap_name: [] for ap_name in self.antipatterns_node
        }
        self._global_antipattern_results = {}

        self._calculate_node_metrics()
        self.score_calculator.refresh_criticality_cache()
        self._calculate_global_metrics()
        self._evaluate_rules()
        self._evaluate_antipatterns(use_ai)

    def _evaluate_rules(self):
        for rule_name, rule_instance in self.rules.items():
            violations = sorted(set(rule_instance.get_violations() or []))
            detail_getter = getattr(rule_instance, "get_violation_details", None)
            details = detail_getter() if callable(detail_getter) else []
            self._rule_violations[rule_name] = violations
            self._rule_violation_details[rule_name] = details or []
            self.graph[f"{rule_name}_passed"] = len(violations) == 0

            for v_index in violations:
                v = self.graph.vs[v_index]
                current = list(v.attributes().get("violations") or [])
                if rule_name not in current:
                    current.append(rule_name)
                v["violations"] = current

    def _evaluate_antipatterns(self, use_ai: bool = False):
        for ap_name, ap_instance in self.antipatterns_node.items():
            if not use_ai and ap_name == "AntiPattern_LavaFlow":
                self._node_antipattern_occurrences[ap_name] = []
                self._node_antipattern_details[ap_name] = []
                continue

            violations = sorted(set(ap_instance.detect() or []))
            detail_getter = getattr(ap_instance, "get_occurrence_details", None)
            details = detail_getter() if callable(detail_getter) else []
            self._node_antipattern_occurrences[ap_name] = violations
            self._node_antipattern_details[ap_name] = details or []
            for v_index in violations:
                v = self.graph.vs[v_index]
                current = list(v.attributes().get("violations") or [])
                if ap_name not in current:
                    current.append(ap_name)
                v["violations"] = current

        for ap_name, ap_instance in self.antipatterns_global.items():
            result = ap_instance.detect() or {"violated": False, "risk": 0.0}
            self._global_antipattern_results[ap_name] = result
            self.graph[f"{ap_name}_violated"] = bool(result.get("violated", False))
            self.graph[f"{ap_name}_risk"] = float(result.get("risk", 0.0) or 0.0)

    def _calculate_node_metrics(self):
        for metric_name, metric_calculator in self.node_metrics.items():
            valid_types = METRIC_TARGET_TYPES.get(metric_name, set())
            target_vertex_ids = self.graph_index.get_vertices_of_types(valid_types)
            for vertex_id in target_vertex_ids:
                vertex = self.graph.vs[vertex_id]
                val = metric_calculator.calculate(vertex_id)
                if val is not None:
                    vertex[metric_name] = val
        self.score_calculator.mark_criticality_cache_dirty()

    def _calculate_global_metrics(self):
        for metric_name, metric_calculator in self.global_metrics.items():
            val = metric_calculator.calculate()
            self.graph[metric_name] = val

    def _build_penalty_bundle(
        self,
        metric_or_rule_name: str,
        *,
        metric_threshold: float | None = None,
        node_types: list[str],
    ) -> dict:
        sc = self.score_calculator

        if metric_threshold is not None:
            with_criticality = sc.get_global_metric_penalty(
                metric_or_rule_name,
                metric_threshold,
                node_types,
                apply_criticality=True,
                as_percentage=True,
            )
            without_criticality = sc.get_global_metric_penalty(
                metric_or_rule_name,
                metric_threshold,
                node_types,
                apply_criticality=False,
                as_percentage=True,
            )
        else:
            with_criticality = sc.get_global_rule_penalty(
                metric_or_rule_name,
                node_types,
                apply_criticality=True,
                as_percentage=True,
            )
            without_criticality = sc.get_global_rule_penalty(
                metric_or_rule_name,
                node_types,
                apply_criticality=False,
                as_percentage=True,
            )

        return {
            "with_criticality": with_criticality,
            "without_criticality": without_criticality,
        }

    @staticmethod
    def _to_float(value, default: float = 0.0) -> float:
        try:
            if value is None:
                return default
            return float(value)
        except (TypeError, ValueError):
            return default

    def _get_frontend_node_id(self, vertex_id: int):
        attrs = self.graph.vs[vertex_id].attributes()
        return attrs.get("id", vertex_id)

    def _get_enclosing_module_id(self, vertex_id: int):
        getter = getattr(self.graph_index, "get_enclosing_module", None)
        if callable(getter):
            return getter(vertex_id)
        return None

    def _get_vertex_payload(self, vertex_id: int) -> dict:
        vertex = self.graph.vs[vertex_id]
        attrs = vertex.attributes()
        frontend_id = self._get_frontend_node_id(vertex_id)
        module_vertex_id = self._get_enclosing_module_id(vertex_id)
        module_payload = None
        if module_vertex_id is not None and 0 <= module_vertex_id < self.graph.vcount():
            module_vertex = self.graph.vs[module_vertex_id]
            module_payload = {
                "vertex_index": module_vertex_id,
                "frontend_id": self._get_frontend_node_id(module_vertex_id),
                "name": str(
                    module_vertex.attributes().get("name")
                    or module_vertex.attributes().get("label")
                    or module_vertex_id
                ),
            }

        criticality = None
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
        unique_ids = []
        seen = set()
        for vertex_id in vertex_ids:
            if vertex_id in seen:
                continue
            if not (0 <= vertex_id < self.graph.vcount()):
                continue
            seen.add(vertex_id)
            unique_ids.append(vertex_id)
        return [self._get_vertex_payload(vertex_id) for vertex_id in unique_ids]

    def _build_edge_payload(self, spec: dict) -> dict | None:
        source_id = spec.get("source_vertex_index")
        target_id = spec.get("target_vertex_index")
        if (
            not isinstance(source_id, int)
            or not isinstance(target_id, int)
            or not (0 <= source_id < self.graph.vcount())
            or not (0 <= target_id < self.graph.vcount())
        ):
            return None

        return {
            "source_vertex_index": source_id,
            "target_vertex_index": target_id,
            "source_frontend_id": self._get_frontend_node_id(source_id),
            "target_frontend_id": self._get_frontend_node_id(target_id),
            "label": spec.get("label"),
            "directed": bool(spec.get("directed", True)),
        }

    def _merge_occurrence_details(self, details: list[dict]) -> dict:
        merged_node_ids = []
        seen_node_ids = set()
        for detail in details or []:
            for node_id in detail.get("node_ids", []):
                if not isinstance(node_id, int):
                    continue
                if not (0 <= node_id < self.graph.vcount()):
                    continue
                if node_id in seen_node_ids:
                    continue
                seen_node_ids.add(node_id)
                merged_node_ids.append(node_id)

        merged_edges = []
        seen_edges = set()
        for detail in details or []:
            for spec in detail.get("edge_specs", []):
                payload = self._build_edge_payload(spec)
                if payload is None:
                    continue
                key = (
                    payload["source_vertex_index"],
                    payload["target_vertex_index"],
                    payload.get("label"),
                    payload.get("directed", True),
                )
                if key in seen_edges:
                    continue
                seen_edges.add(key)
                merged_edges.append(payload)

        return {
            "node_ids": merged_node_ids,
            "edge_specs": merged_edges,
            "include_edges_between_nodes": any(
                bool(detail.get("include_edges_between_nodes", False))
                for detail in (details or [])
            ),
        }

    def _build_highlight_payload(self, selection: dict) -> dict:
        node_ids = selection.get("node_ids", []) if isinstance(selection, dict) else []
        edge_specs = (
            selection.get("edge_specs", []) if isinstance(selection, dict) else []
        )
        include_edges_between_nodes = (
            bool(selection.get("include_edges_between_nodes", False))
            if isinstance(selection, dict)
            else False
        )

        return {
            "node_ids": [
                self._get_frontend_node_id(vertex_id) for vertex_id in node_ids
            ],
            "edge_specs": edge_specs,
            "include_edges_between_nodes": include_edges_between_nodes,
        }

    def _build_global_antipattern_selection(self, result: dict) -> dict:
        selection = {
            "node_ids": self._resolve_global_antipattern_vertex_ids(result),
            "edge_specs": [],
            "include_edges_between_nodes": bool(
                result.get("include_edges_between_nodes", False)
            ),
        }
        for spec in result.get("affected_edge_specs", []) or []:
            payload = self._build_edge_payload(spec)
            if payload is not None:
                selection["edge_specs"].append(payload)
        return self._merge_occurrence_details([selection])

    def _resolve_global_antipattern_vertex_ids(self, result: dict) -> list[int]:
        ids: list[int] = []

        explicit_ids = result.get("affected_node_ids") or result.get(
            "detected_on_module_ids"
        )
        if explicit_ids:
            ids.extend(item for item in explicit_ids if isinstance(item, int))

        highlight_ids = result.get("highlight_node_ids") or []
        if highlight_ids:
            ids.extend(item for item in highlight_ids if isinstance(item, int))

        for item in result.get("detected_on_modules") or []:
            if isinstance(item, int):
                ids.append(item)
            elif isinstance(item, dict):
                module_id = item.get("module_id", item.get("id"))
                if isinstance(module_id, int):
                    ids.append(module_id)

        return sorted(set(ids))

    def _build_rule_details(self, penalties: dict) -> dict:
        details = {}
        for rule_name in self.rules:
            occurrences = self._rule_violation_details.get(rule_name, []) or []
            selection = self._merge_occurrence_details(occurrences)
            affected_ids = selection["node_ids"] or self._rule_violations.get(
                rule_name, []
            )
            affected_edges = selection["edge_specs"]
            details[rule_name] = {
                "id": rule_name,
                "label": RULE_LABELS.get(rule_name, rule_name),
                "passed": self.graph[f"{rule_name}_passed"]
                if f"{rule_name}_passed" in self.graph.attributes()
                else False,
                "penalty": penalties.get(
                    rule_name, {"with_criticality": 0.0, "without_criticality": 0.0}
                ),
                "affected_node_count": len(affected_ids),
                "affected_frontend_node_ids": [
                    self._get_frontend_node_id(vertex_id) for vertex_id in affected_ids
                ],
                "affected_nodes": self._summarize_vertices(affected_ids),
                "affected_edge_count": len(affected_edges),
                "affected_edges": affected_edges,
                "highlight": self._build_highlight_payload(selection),
            }
        return details

    def _build_antipattern_details(self, antipatterns: dict) -> dict:
        details = {}

        local_mapping = {
            "Node_TheBlob_Count": "AntiPattern_TheBlob",
            "Node_LavaFlow_Count": "AntiPattern_LavaFlow",
            "Node_SwissArmyKnife_Count": "AntiPattern_SwissArmyKnife",
        }
        for frontend_name, internal_name in local_mapping.items():
            occurrences = self._node_antipattern_details.get(internal_name, []) or []
            selection = self._merge_occurrence_details(occurrences)
            affected_ids = selection[
                "node_ids"
            ] or self._node_antipattern_occurrences.get(internal_name, [])
            affected_edges = selection["edge_specs"]
            details[frontend_name] = {
                "id": frontend_name,
                "label": ANTIPATTERN_LABELS.get(frontend_name, frontend_name),
                "violated": len(
                    self._node_antipattern_occurrences.get(internal_name, [])
                )
                > 0,
                "risk": float(
                    len(self._node_antipattern_occurrences.get(internal_name, []))
                ),
                "count": len(self._node_antipattern_occurrences.get(internal_name, [])),
                "affected_node_count": len(affected_ids),
                "affected_frontend_node_ids": [
                    self._get_frontend_node_id(vertex_id) for vertex_id in affected_ids
                ],
                "affected_nodes": self._summarize_vertices(affected_ids),
                "affected_edge_count": len(affected_edges),
                "affected_edges": affected_edges,
                "highlight": self._build_highlight_payload(selection),
                "raw": {
                    "count": antipatterns.get(
                        frontend_name,
                        len(self._node_antipattern_occurrences.get(internal_name, [])),
                    ),
                },
            }

        global_mapping = {
            "Global_FunctionalDecomp": "AntiPattern_FunctionalDecomp",
            "Global_Spaghetti": "AntiPattern_Spaghetti",
            "Global_StovePipe": "AntiPattern_StovePipe",
        }
        for frontend_name, internal_name in global_mapping.items():
            raw_result = self._global_antipattern_results.get(internal_name, {})
            selection = self._build_global_antipattern_selection(raw_result)
            affected_ids = selection["node_ids"]
            affected_edges = selection["edge_specs"]
            details[frontend_name] = {
                "id": frontend_name,
                "label": ANTIPATTERN_LABELS.get(frontend_name, frontend_name),
                "violated": bool(raw_result.get("violated", False)),
                "risk": float(raw_result.get("risk", 0.0) or 0.0),
                "scope": raw_result.get("scope", "project"),
                "affected_node_count": len(affected_ids),
                "affected_frontend_node_ids": [
                    self._get_frontend_node_id(vertex_id) for vertex_id in affected_ids
                ],
                "affected_nodes": self._summarize_vertices(affected_ids),
                "affected_edge_count": len(affected_edges),
                "affected_edges": affected_edges,
                "highlight": self._build_highlight_payload(selection),
                "raw": raw_result,
            }
        return details

    def _build_group_details(
        self, percentages: dict, penalties: dict, antipatterns: dict
    ) -> dict:
        group_details = {}
        antipattern_details = self._build_antipattern_details(antipatterns)
        rule_details = self._build_rule_details(penalties)

        for group_id, definition in GROUP_DEFINITIONS.items():
            group_details[group_id] = {
                "id": group_id,
                "title": definition["title"],
                "description": definition["description"],
                "score": self.graph[group_id]
                if group_id in self.graph.attributes()
                else None,
                "metrics": [
                    {
                        "id": metric_id,
                        "value": percentages.get(metric_id),
                    }
                    for metric_id in definition["metrics"]
                ],
                "penalties": [
                    {
                        "id": penalty_id,
                        "value": penalties.get(penalty_id),
                    }
                    for penalty_id in definition["penalties"]
                ],
                "rules": [rule_details[rule_id] for rule_id in definition["rules"]],
                "antipatterns": [
                    antipattern_details[ap_id] for ap_id in definition["antipatterns"]
                ],
            }
        return group_details, rule_details, antipattern_details

    def get_frontend_metrics(self) -> dict:
        self.score_calculator.refresh_criticality_cache()
        sc = self.score_calculator

        percentages = {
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

        rules_status = {
            rule_name: self.graph[f"{rule_name}_passed"]
            if f"{rule_name}_passed" in self.graph.attributes()
            else False
            for rule_name in self.rules
        }

        penalties = {
            "Metric_CBO": self._build_penalty_bundle(
                "CBO", metric_threshold=THRESHOLDS["CBO_max"], node_types=["class"]
            ),
            "Metric_RFC": self._build_penalty_bundle(
                "RFC", metric_threshold=THRESHOLDS["RFC_max"], node_types=["class"]
            ),
            "Metric_NOM": self._build_penalty_bundle(
                "NOM",
                metric_threshold=THRESHOLDS["NOM_max"],
                node_types=["class", "interface", "abstractclass"],
            ),
            "Metric_DIT": self._build_penalty_bundle(
                "DIT", metric_threshold=THRESHOLDS["DIT_max"], node_types=["class"]
            ),
            "Metric_NOC": self._build_penalty_bundle(
                "NOC", metric_threshold=THRESHOLDS["NOC_max"], node_types=["class"]
            ),
            "Rule_ADP": self._build_penalty_bundle("Rule_ADP", node_types=["module"]),
            "Rule_SDP": self._build_penalty_bundle("Rule_SDP", node_types=["module"]),
            "Rule_DIP": self._build_penalty_bundle(
                "Rule_DIP", node_types=["class", "module"]
            ),
            "Rule_ISP": self._build_penalty_bundle(
                "Rule_ISP", node_types=["interface", "abstractclass"]
            ),
            "Rule_LoD": self._build_penalty_bundle("Rule_LoD", node_types=["class"]),
        }

        antipatterns = {
            "Global_FunctionalDecomp": self._global_antipattern_results.get(
                "AntiPattern_FunctionalDecomp", {"violated": False, "risk": 0.0}
            ),
            "Global_Spaghetti": self._global_antipattern_results.get(
                "AntiPattern_Spaghetti", {"violated": False, "risk": 0.0}
            ),
            "Global_StovePipe": self._global_antipattern_results.get(
                "AntiPattern_StovePipe", {"violated": False, "risk": 0.0}
            ),
            "Node_TheBlob_Count": len(
                self._node_antipattern_occurrences.get("AntiPattern_TheBlob", [])
            ),
            "Node_LavaFlow_Count": len(
                self._node_antipattern_occurrences.get("AntiPattern_LavaFlow", [])
            ),
            "Node_SwissArmyKnife_Count": len(
                self._node_antipattern_occurrences.get("AntiPattern_SwissArmyKnife", [])
            ),
        }

        attributes = {
            "P1_Modularity": sc.calculate_p1_modularity(),
            "P2_StructuralComplexity": sc.calculate_p2_structural_complexity(),
            "P3_OODesignQuality": sc.calculate_p3_oo_design_quality(
                apply_criticality=True
            ),
            "P4_SystemRisk": sc.calculate_p4_system_risk(apply_criticality=True),
        }
        for key, value in attributes.items():
            self.graph[key] = value

        attributes_without_criticality = {
            "P1_Modularity": sc.calculate_p1_modularity(),
            "P2_StructuralComplexity": sc.calculate_p2_structural_complexity(),
            "P3_OODesignQuality": sc.calculate_p3_oo_design_quality(
                apply_criticality=False
            ),
            "P4_SystemRisk": sc.calculate_p4_system_risk(apply_criticality=False),
        }

        group_details, rule_details, antipattern_details = self._build_group_details(
            percentages, penalties, antipatterns
        )
        print(
            {
                "percentages": percentages,
                "rules": rules_status,
                "penalties": penalties,
                "antipatterns": antipatterns,
                "attributes": attributes,
                "attributes_without_criticality": attributes_without_criticality,
                "rule_details": rule_details,
                "antipattern_details": antipattern_details,
                "group_details": group_details,
                "metadata": {
                    "node_count": self.graph.vcount(),
                    "edge_count": self.graph.ecount(),
                },
            }
        )
        return {
            "percentages": percentages,
            "rules": rules_status,
            "penalties": penalties,
            "antipatterns": antipatterns,
            "attributes": attributes,
            "attributes_without_criticality": attributes_without_criticality,
            "rule_details": rule_details,
            "antipattern_details": antipattern_details,
            "group_details": group_details,
            "metadata": {
                "node_count": self.graph.vcount(),
                "edge_count": self.graph.ecount(),
            },
        }
