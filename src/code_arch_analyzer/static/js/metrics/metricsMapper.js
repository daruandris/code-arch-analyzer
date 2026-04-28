import {
	ANTIPATTERN_LABELS,
	getScoreState,
	METRIC_LABELS,
	PENALTY_LABELS,
	RULE_LABELS,
	SUMMARY_GROUPS,
} from "../config/metricsConfig.js";

export function prepareMetricsForDisplay(metrics) {
	if (!metrics) return null;

	return {
		groups: SUMMARY_GROUPS.map((group) => prepareGroup(group, metrics)),
		antipatterns: Object.keys(ANTIPATTERN_LABELS).map((k) =>
			prepareAntipattern(k, metrics),
		),
		topCriticalModules: metrics.top_critical_modules || [],
		codeDuplication: metrics.code_duplication || null,
		metadata: metrics.metadata || { node_count: 0, edge_count: 0 },
	};
}

function prepareGroup(group, metrics) {
	const score = metrics.groups?.[group.id] ?? null;

	const metricsRows = (group.metrics || []).map((k) => ({
		id: k,
		label: METRIC_LABELS[k] || k,
		value: metrics.metrics?.[k] ?? null,
	}));

	const penalties = (group.penalties || []).map((k) => ({
		id: k,
		label: PENALTY_LABELS[k] || k,
		...(metrics.penalties?.[k] || { value: 0, baseline: 0 }),
	}));

	const rules = (group.rules || []).map((k) => {
		const rule = metrics.rules?.[k] || {};

		// highlight fallback
		let highlight = rule.highlight || { node_ids: [], edge_specs: [] };
		if (
			(!highlight.node_ids || highlight.node_ids.length === 0) &&
			(!highlight.edge_specs || highlight.edge_specs.length === 0)
		) {
			highlight = {
				node_ids: rule.affected_frontend_node_ids || [],
				edge_specs: [],
				include_edges_between_nodes: false,
			};
		}

		return {
			id: k,
			label: RULE_LABELS[k] || k,
			passed: rule.passed ?? false,
			penalty: rule.penalty?.with_criticality ?? rule.penalty ?? 0,
			affectedNodes: rule.affected_nodes || [],
			affectedEdgeCount: rule.affected_edge_count ?? 0,
			highlight: highlight,
			description: rule.passed ? "The rule passed." : "The rule was violated.",
		};
	});

	return {
		...group,
		score,
		scoreState: getScoreState(score),
		metricsRows,
		penalties,
		rules,
		successfulRules: rules.filter((r) => r.passed),
		violatedRules: rules.filter((r) => !r.passed),
	};
}

function prepareAntipattern(apKey, metrics) {
	const ap = metrics.antipatterns?.[apKey] || {};
	const violated = ap.violated ?? false;

	// higlight falback
	let highlight = ap.highlight || { node_ids: [], edge_specs: [] };
	if (
		(!highlight.node_ids || highlight.node_ids.length === 0) &&
		(!highlight.edge_specs || highlight.edge_specs.length === 0)
	) {
		highlight = {
			node_ids: ap.affected_frontend_node_ids || [],
			edge_specs: [],
			include_edges_between_nodes: false,
		};
	}

	return {
		id: apKey,
		label: ANTIPATTERN_LABELS[apKey] || apKey,
		violated,
		riskPercent: ap.risk != null ? Number(ap.risk) : 0,
		count: ap.count ?? 0,
		affectedNodes: ap.affected_nodes || [],
		affectedEdgeCount: ap.affected_edge_count ?? 0,
		highlight: highlight,
		description: violated
			? "Local antipattern occurrences were found"
			: "No local antipattern occurrence was detected.",
		details: ap,
	};
}
