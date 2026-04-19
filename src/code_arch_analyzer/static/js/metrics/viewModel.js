import {
	ANTIPATTERN_LABELS,
	getScoreState,
	METRIC_LABELS,
	NODE_VIOLATION_MAP,
	PENALTY_LABELS,
	RULE_LABELS,
	SUMMARY_GROUPS,
} from "../app/configShared.js";

export function createMetricsViewModel(metrics, allElements) {
	const nodeElements = (allElements || []).filter((el) => !el.data?.source);
	const nodeIndex = new Map(
		nodeElements.map((node) => [String(node.data.id), node.data]),
	);
	const nodeViolations = collectNodeViolations(nodeElements);

	// Ezt a részt véletlenül kétszer szerepeltettük az előző verzióban!
	const allAntipatternKeys = Object.keys(ANTIPATTERN_LABELS);
	const antipatterns = allAntipatternKeys.map((apKey) =>
		buildAntipattern(apKey, metrics, nodeIndex, nodeViolations),
	);

	const backendGroups = Object.values(metrics?.group_details || {});
	const groupsSource =
		backendGroups.length > 0 ? backendGroups : SUMMARY_GROUPS;

	return {
		groups: groupsSource.map((group) =>
			buildGroup(group, metrics, nodeIndex, nodeViolations),
		),
		antipatterns: antipatterns,
		topCriticalModules: metrics?.top_critical_modules || [],
		codeDuplication: metrics?.code_duplication || null,
		metadata: metrics?.metadata || { node_count: 0, edge_count: 0 },
	};
}

function buildGroup(group, metrics, nodeIndex, nodeViolations) {
	const metricKeys = extractIds(group.metrics);
	const penaltyKeys = extractIds(group.penalties);
	const ruleKeys = extractIds(group.rules);
	const score = group?.score ?? metrics?.attributes?.[group.id] ?? null;
	const metricsRows = metricKeys.map((metricKey) => ({
		id: metricKey,
		label: METRIC_LABELS[metricKey] || metricKey,
		description: metricKey,
		value: metrics?.percentages?.[metricKey] ?? null,
	}));
	const penalties = penaltyKeys.map((penaltyKey) => {
		const raw = metrics?.penalties?.[penaltyKey] ?? null;
		const value =
			typeof raw === "object" && raw !== null
				? (raw.with_criticality ?? 0)
				: raw;
		const altValue =
			typeof raw === "object" && raw !== null
				? (raw.without_criticality ?? value)
				: value;
		return {
			id: penaltyKey,
			label: PENALTY_LABELS[penaltyKey] || penaltyKey,
			value: value ?? 0,
			altValue: altValue ?? 0,
			hasCriticalityCompare: typeof raw === "object" && raw !== null,
		};
	});

	const rules = ruleKeys.map((ruleKey) =>
		buildRule(ruleKey, metrics, nodeIndex, nodeViolations),
	);

	return {
		...group,
		score,
		scoreState: getScoreState(score),
		metricsRows,
		penalties,
		rules,
		successfulRules: rules.filter((rule) => rule.passed),
		violatedRules: rules.filter((rule) => !rule.passed),
	};
}

function extractIds(items) {
	return (items || [])
		.map((item) => (typeof item === "string" ? item : item?.id))
		.filter(Boolean);
}

function buildRule(ruleKey, metrics, nodeIndex, nodeViolations) {
	const backendRule = metrics?.rule_details?.[ruleKey] ?? null;
	const passed = backendRule?.passed ?? !!metrics?.rules?.[ruleKey];
	const penaltyRaw =
		backendRule?.penalty ?? metrics?.penalties?.[ruleKey] ?? null;
	const penaltyValue =
		typeof penaltyRaw === "object" && penaltyRaw !== null
			? (penaltyRaw.with_criticality ?? 0)
			: (penaltyRaw ?? 0);
	const fallbackIds = passed
		? []
		: normalizeBackendNodeIds(backendRule?.affected_frontend_node_ids) ||
			normalizeBackendNodeIds(
				backendRule?.affected_nodes?.map(
					(item) => item.frontend_id ?? item.id ?? item.vertex_index,
				),
			) ||
			Array.from(nodeViolations.get(ruleKey) || []);
	const highlightSelection =
		normalizeHighlightSelection(backendRule?.highlight) ||
		buildNodeOnlySelection(fallbackIds);
	const affectedNodeIds = highlightSelection?.nodeIds || fallbackIds;

	return {
		id: ruleKey,
		label: backendRule?.label || RULE_LABELS[ruleKey] || ruleKey,
		passed,
		penalty: penaltyValue,
		affectedNodeIds,
		affectedNodeLabels: backendRule?.affected_nodes?.length
			? mapBackendNodes(backendRule.affected_nodes)
			: mapNodeLabels(affectedNodeIds, nodeIndex),
		affectedEdgeCount: Number(
			backendRule?.affected_edge_count ??
				highlightSelection?.edgeSpecs?.length ??
				0,
		),
		highlightSelection,
		description: passed
			? "The rule passed for the current analysis."
			: "The rule was violated on one or more nodes.",
	};
}

function buildAntipattern(apKey, metrics, nodeIndex, nodeViolations) {
	const backendAp = metrics?.antipattern_details?.[apKey] ?? null;
	const label = backendAp?.label || ANTIPATTERN_LABELS[apKey] || apKey;

	if (apKey.startsWith("Node_")) {
		const violationName = NODE_VIOLATION_MAP[apKey];
		const fallbackIds =
			normalizeBackendNodeIds(backendAp?.affected_frontend_node_ids) ||
			normalizeBackendNodeIds(
				backendAp?.affected_nodes?.map(
					(item) => item.frontend_id ?? item.id ?? item.vertex_index,
				),
			) ||
			Array.from(nodeViolations.get(violationName) || []);
		const highlightSelection =
			normalizeHighlightSelection(backendAp?.highlight) ||
			buildNodeOnlySelection(fallbackIds);
		const affectedNodeIds = highlightSelection?.nodeIds || fallbackIds;

		return {
			id: apKey,
			label,
			violated: backendAp?.violated ?? affectedNodeIds.length > 0,
			riskPercent:
				backendAp?.risk != null
					? Number(backendAp.risk) * (apKey.startsWith("Node_") ? 1 : 100)
					: affectedNodeIds.length,
			count:
				backendAp?.count ??
				metrics?.antipatterns?.[apKey] ??
				affectedNodeIds.length,
			affectedNodeIds,
			affectedNodeLabels: backendAp?.affected_nodes?.length
				? mapBackendNodes(backendAp.affected_nodes)
				: mapNodeLabels(affectedNodeIds, nodeIndex),
			affectedEdgeCount: Number(
				backendAp?.affected_edge_count ??
					highlightSelection?.edgeSpecs?.length ??
					0,
			),
			highlightSelection,
			description:
				(backendAp?.violated ?? affectedNodeIds.length > 0)
					? "Local antipattern occurrences were found."
					: "No local antipattern occurrence was detected.",
			details: backendAp?.raw || backendAp || null,
		};
	}

	const raw = backendAp?.raw ||
		metrics?.antipatterns?.[apKey] || { violated: false, risk: 0 };
	const detectedIds = new Set(
		normalizeBackendNodeIds(backendAp?.affected_frontend_node_ids) || [],
	);
	const scopeResults = Array.isArray(raw.scope_results)
		? raw.scope_results
		: [];

	for (const moduleInfo of raw.detected_on_modules || []) {
		if (typeof moduleInfo === "object" && moduleInfo !== null) {
			detectedIds.add(String(moduleInfo.module_id ?? moduleInfo.id));
		} else if (moduleInfo != null) {
			detectedIds.add(String(moduleInfo));
		}
	}

	if (detectedIds.size === 0 && scopeResults.length > 0) {
		const maxRisk = Math.max(
			...scopeResults.map((item) => Number(item.risk || 0)),
			0,
		);
		for (const item of scopeResults) {
			const risk = Number(item.risk || 0);
			if (raw.violated ? risk > 0 : risk >= Math.max(0.05, maxRisk * 0.6)) {
				detectedIds.add(String(item.module_id));
			}
		}
	}

	if (apKey === "Global_StovePipe" && detectedIds.size === 0) {
		for (const id of nodeViolations.get("Rule_DIP") || []) {
			const node = nodeIndex.get(String(id));
			if (node?.type === "module" || node?.type === "namespace") {
				detectedIds.add(String(id));
			}
		}
	}

	const fallbackIds = Array.from(detectedIds);
	const highlightSelection =
		normalizeHighlightSelection(backendAp?.highlight) ||
		buildNodeOnlySelection(fallbackIds);
	const affectedNodeIds = highlightSelection?.nodeIds || fallbackIds;

	return {
		id: apKey,
		label,
		violated: backendAp?.violated ?? !!raw.violated,
		riskPercent: Number((backendAp?.risk ?? raw.risk) || 0) * 100,
		count: backendAp?.affected_node_count ?? affectedNodeIds.length,
		affectedNodeIds,
		affectedNodeLabels: backendAp?.affected_nodes?.length
			? mapBackendNodes(backendAp.affected_nodes)
			: mapNodeLabels(affectedNodeIds, nodeIndex),
		affectedEdgeCount: Number(
			backendAp?.affected_edge_count ??
				highlightSelection?.edgeSpecs?.length ??
				0,
		),
		highlightSelection,
		description:
			(backendAp?.violated ?? raw.violated)
				? "The antipattern threshold was exceeded."
				: "The antipattern is monitored but currently below the violation threshold.",
		details: raw,
	};
}

function mapBackendNodes(items) {
	return (items || []).map((item) => ({
		id: String(item.frontend_id ?? item.id ?? item.vertex_index),
		label:
			item.label ||
			item.name ||
			String(item.frontend_id ?? item.id ?? item.vertex_index),
		type: item.type || "unknown",
	}));
}

function normalizeBackendNodeIds(ids) {
	if (!Array.isArray(ids) || ids.length === 0) return null;
	return ids.map((id) => String(id));
}

function normalizeHighlightSelection(selection) {
	if (!selection || typeof selection !== "object") return null;

	const nodeIds =
		normalizeBackendNodeIds(selection.node_ids || selection.nodeIds || []) ||
		[];
	const edgeSpecs = normalizeBackendEdgeSpecs(
		selection.edge_specs || selection.edgeSpecs || [],
	);
	const includeEdgesBetweenNodes = !!(
		selection.include_edges_between_nodes ?? selection.includeEdgesBetweenNodes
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

function normalizeBackendEdgeSpecs(items) {
	const seen = new Set();
	const normalized = [];

	for (const item of items || []) {
		if (!item || typeof item !== "object") continue;
		const sourceId =
			item.source_frontend_id ?? item.sourceId ?? item.source_id ?? item.source;
		const targetId =
			item.target_frontend_id ?? item.targetId ?? item.target_id ?? item.target;
		if (sourceId == null || targetId == null) continue;

		const spec = {
			sourceId: String(sourceId),
			targetId: String(targetId),
			label: item.label ?? null,
			directed: item.directed !== false,
		};
		const key = `${spec.sourceId}|${spec.targetId}|${spec.label ?? "*"}|${spec.directed ? "1" : "0"}`;
		if (seen.has(key)) continue;
		seen.add(key);
		normalized.push(spec);
	}

	return normalized;
}

function buildNodeOnlySelection(ids) {
	if (!Array.isArray(ids) || ids.length === 0) return null;
	return {
		nodeIds: ids.map((id) => String(id)),
		edgeSpecs: [],
		includeEdgesBetweenNodes: false,
	};
}

function collectNodeViolations(nodeElements) {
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

function mapNodeLabels(ids, nodeIndex) {
	return ids.map((id) => ({
		id: String(id),
		label: nodeIndex.get(String(id))?.label || String(id),
		type: nodeIndex.get(String(id))?.type || "unknown",
	}));
}
