export function normalizeHighlightSelection(selection) {
	if (!selection || typeof selection !== "object") return null;

	const nodeIds = Array.from(
		new Set(
			(selection.nodeIds || selection.node_ids || [])
				.map((id) => String(id))
				.filter(Boolean),
		),
	);

	const edgeSpecs = normalizeEdgeSpecs(
		selection.edgeSpecs || selection.edge_specs || [],
	);

	const includeEdgesBetweenNodes = !!(
		selection.includeEdgesBetweenNodes ?? selection.include_edges_between_nodes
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

function normalizeEdgeSpecs(items) {
	const seen = new Set();
	const normalized = [];

	for (const item of items || []) {
		if (!item || typeof item !== "object") continue;

		const sourceId =
			item.sourceId ?? item.source_frontend_id ?? item.source_id ?? item.source;
		const targetId =
			item.targetId ?? item.target_frontend_id ?? item.target_id ?? item.target;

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
