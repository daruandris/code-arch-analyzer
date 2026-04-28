export function cleanHighlight(selection) {
	if (!selection || typeof selection !== "object") return null;

	//backen sends data in snake case, but this function can be called multiple times
	//so it needs to prepare for camel case
	const rawNodes = selection.nodeIds || selection.node_ids || [];
	const nodeIds = rawNodes.map(String).filter(Boolean);

	const rawEdges = selection.edgeSpecs || selection.edge_specs || [];
	const edgeSpecs = rawEdges
		.map((edge) => {
			const sId = edge.sourceId || edge.source_frontend_id;
			const tId = edge.targetId || edge.target_frontend_id;

			if (sId == null || tId == null) return null;

			return {
				sourceId: String(sId),
				targetId: String(tId),
				label: edge.label || null,
				directed: edge.directed !== false,
			};
		})
		.filter(Boolean);

	const includeEdgesBetweenNodes = !!(
		selection.includeEdgesBetweenNodes || selection.include_edges_between_nodes
	);

	if (
		nodeIds.length === 0 &&
		edgeSpecs.length === 0 &&
		!includeEdgesBetweenNodes
	) {
		return null;
	}

	return { nodeIds, edgeSpecs, includeEdgesBetweenNodes };
}
