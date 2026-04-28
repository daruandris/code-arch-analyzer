import {
	ANTIPATTERN_LABELS,
	getScoreState,
	METRIC_LABELS,
	NODE_VIOLATION_MAP,
	PENALTY_LABELS,
	RULE_LABELS,
	SUMMARY_GROUPS,
} from "../config/metricsConfig.js";

import { cleanHighlight } from "../graph/highlight.js";

export function prepareMetricsForDisplay(metrics, elements) {
	const nodeElements = (elements || []).filter((e) => !e.data?.source);
	const nodeMap = new Map(
		nodeElements.map((n) => [String(n.data.id), n.data]),
	);
	const violations = collectViolations(nodeElements);

	const keys = Object.keys(ANTIPATTERN_LABELS);
	const antipatterns = keys.map((k) =>
		prepareAntipattern(k, metrics, nodeMap, violations),
	);

	return {
		groups: SUMMARY_GROUPS.map((group) =>
			prepareGroup(group, metrics, nodeMap, violations),
		),
		antipatterns,
		topCriticalModules: metrics?.top_critical_modules || [],
		codeDuplication: metrics?.code_duplication || null,
		metadata: metrics?.metadata || { node_count: 0, edge_count: 0 },
	};
}

function prepareGroup(group, metrics, nodeMap, violations) {
	const mKeys = getIDs(group.metrics);
	const pKeys = getIDs(group.penalties);
	const rKeys = getIDs(group.rules);
	const score = metrics?.groups?.[group.id] ?? null;

	const metricsRows = mKeys.map((k) => ({
		id: k,
		label: METRIC_LABELS[k] || k,
		description: k,
		value: metrics?.metrics?.[k] ?? null,
	}));

	const penalties = pKeys.map((k) => {
		const raw = metrics?.penalties?.[k] || { value: 0, baseline: 0 };
		return {
			id: k,
			label: PENALTY_LABELS[k] || k,
			value: raw.value,
			altValue: raw.baseline,
			hasCriticalityCompare: raw.baseline != null,
		};
	});

	const rules = rKeys.map((k) =>
		buildRule(k, metrics, nodeMap, violations),
	);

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

function getIDs(items) {
	return (items || [])
		.map((e) => (typeof e === "string" ? e : e?.id))
		.filter(Boolean);
}

function buildRule(ruleKey, metrics, nodeMap, violations) {
	const rule = metrics?.rules?.[ruleKey] || {};
	const passed = rule.passed ?? false;
	const penaltyValue = rule.penalty ?? 0;

	const safeId = passed ? [] : Array.from(violations.get(ruleKey) || []);

	const highlighted =
		normalizeHighlightForMetrics(rule.highlight) ||
		buildNodeOnlySelection(safeId);

	const affectedNodeIds = highlighted?.nodeIds || safeId;

	return {
		id: ruleKey,
		label: RULE_LABELS[ruleKey] || ruleKey,
		passed,
		penalty: penaltyValue,
		affectedNodeIds,
		affectedNodeLabels: mapNodeLabels(affectedNodeIds, nodeMap),
		affectedEdgeCount: Number(
			rule.affected_edge_count ?? highlighted?.edgeSpecs?.length ?? 0,
		),
		highlighted,
		description: passed ? "The rule passed." : "The rule was violated.",
	};
}

function prepareAntipattern(apKey, metrics, nodeMap, violations) {
	const apFound = metrics?.antipatterns?.[apKey] || {};
	const label = ANTIPATTERN_LABELS[apKey] || apKey;

	const name = NODE_VIOLATION_MAP[apKey];
	const fallbackIds = Array.from(violations.get(name) || []);

	const highlighted =
		normalizeHighlightForMetrics(apFound.highlight) ||
		buildNodeOnlySelection(fallbackIds);

	const affectedNodeIds = highlighted?.nodeIds || fallbackIds;
	const violated = apFound.violated ?? affectedNodeIds.length > 0;

	return {
		id: apKey,
		label,
		violated,
		riskPercent:
			apFound.risk != null ? Number(apFound.risk) : affectedNodeIds.length,
		count: apFound.count ?? affectedNodeIds.length,
		affectedNodeIds,
		affectedNodeLabels: mapNodeLabels(affectedNodeIds, nodeMap),
		affectedEdgeCount: Number(
			apFound.affected_edge_count ?? highlighted?.edgeSpecs?.length ?? 0,
		),
		highlighted,
		description: violated
			? "Local antipattern occurrences were found."
			: "No local antipattern occurrence was detected.",
		details: apFound,
	};
}

function buildNodeOnlySelection(ids) {
	if (!Array.isArray(ids) || ids.length === 0) return null;
	return {
		nodeIds: ids.map((id) => String(id)),
		edgeSpecs: [],
		includeEdgesBetweenNodes: false,
	};
}

function collectViolations(nodeElements) {
	const violations = new Map();
	for (const node of nodeElements) {
		const list = node.data?.violations;
		if (!Array.isArray(list)) continue;
		for (const item of list) {
			if (!violations.has(item)) violations.set(item, new Set());
			violations.get(item).add(String(node.data.id));
		}
	}
	return violations;
}

function mapNodeLabels(ids, nodeMap) {
	return ids.map((id) => ({
		id: String(id),
		label: nodeMap.get(String(id))?.label || String(id),
		type: nodeMap.get(String(id))?.type || "unknown",
	}));
}


function normalizeHighlightForMetrics(selection) {
	if (
		!selection ||
		typeof selection !== "object" ||
		Object.keys(selection).length === 0
	) {
		return null;
	}

	const nodeIds = normalizeBackendNodeIds(
		selection.node_ids ?? selection.nodeIds ?? [],
	);

	const edgeSpecs = normalizeBackendEdgeSpecs(
		selection.edge_specs ?? selection.edgeSpecs ?? [],
	);

	const includeEdgesBetweenNodes = !!(
		selection.include_edges_between_nodes ??
		selection.includeEdgesBetweenNodes
	);

	if (
		nodeIds.length === 0 &&
		edgeSpecs.length === 0 &&
		!includeEdgesBetweenNodes
	) {
		return null;
	}

	return {
		nodeIds,
		edgeSpecs,
		includeEdgesBetweenNodes,
	};
}

function normalizeBackendNodeIds(ids) {
	if (!Array.isArray(ids)) return [];
	return ids.filter((id) => id != null).map((id) => String(id));
}

function normalizeBackendEdgeSpecs(items) {
	const seen = new Set();
	const normalized = [];

	for (const item of items || []) {
		if (!item || typeof item !== "object") continue;

		const sourceId =
			item.sourceId ??
			item.source_id ??
			item.source_frontend_id ??
			item.source_index ??
			item.source_vertex_index ??
			item.source;

		const targetId =
			item.targetId ??
			item.target_id ??
			item.target_frontend_id ??
			item.target_index ??
			item.target_vertex_index ??
			item.target;

		if (sourceId == null || targetId == null) continue;

		const spec = {
			sourceId: String(sourceId),
			targetId: String(targetId),
			label: item.label ?? null,
			directed: item.directed !== false,
		};

		const key = `${spec.sourceId}|${spec.targetId}|${spec.label ?? "*"}|${
			spec.directed ? "1" : "0"
		}`;

		if (seen.has(key)) continue;
		seen.add(key);
		normalized.push(spec);
	}

	return normalized;
}