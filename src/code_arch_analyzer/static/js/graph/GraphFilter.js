import {
	EDGE_LABEL_GROUPS,
	PRESETS,
	TYPES,
	WEIGHTED_EDGE_TYPES,
} from "../config/graphConfig.js";

const TYPE_LOOKUPS = {
	module: new Set([...TYPES.MODULES, "extmodule"]),
	class: new Set([...TYPES.CLASSES, "extclass"]),
	function: new Set([...TYPES.FUNCTIONS]),
	attribute: new Set([...TYPES.ATTRIBUTES]),
};

export class GraphFilter {
	constructor(elements) {
		this.nodes = elements.filter((el) => !el.data.source);
		this.edges = elements.filter((el) => el.data.source);
		this.nodeById = new Map(this.nodes.map((n) => [String(n.data.id), n]));
		this.parentMap = new Map();
		this.childrenMap = new Map();

		for (const { data } of this.edges) {
			if (data.label !== "contains") continue;
			const src = String(data.source),
				tgt = String(data.target);
			this.parentMap.set(tgt, src);
			if (!this.childrenMap.has(src)) this.childrenMap.set(src, []);
			this.childrenMap.get(src).push(tgt);
		}
	}

	process(config) {
		const preset = PRESETS[config.presetKey] || PRESETS.ALL;
		const toggles = normalizeToggles(config.toggles);
		const rootId = String(config.rootModuleId || "ALL");

		const focusNodes = this._resolveFocusNodes(rootId);
		const visibleNodeIds = new Set(
			[...focusNodes].filter((id) => {
				const node = this.nodeById.get(id);
				return node && isNodeVisibleByToggles(node.data.type, toggles);
			}),
		);

		const resultingContains = [];
		const rolledEdges = new Map();

		for (const edge of this.edges) {
			const { source, target, label } = edge.data;
			const src = String(source),
				tgt = String(target);

			if (label === "contains") {
				if (
					toggles.edges.contains &&
					visibleNodeIds.has(src) &&
					visibleNodeIds.has(tgt)
				) {
					resultingContains.push(edge);
				}
				continue;
			}

			const group = getEdgeGroup(label);
			if (!group || !toggles.edges[group]) continue;

			const displayLevel =
				preset.edgeDisplayLevel[group] || inferDisplayLevel(group, toggles);
			const sourceRep = this._resolveRepresentative(
				src,
				visibleNodeIds,
				displayLevel,
				toggles,
				rootId,
				focusNodes,
			);
			const targetRep = this._resolveRepresentative(
				tgt,
				visibleNodeIds,
				displayLevel,
				toggles,
				rootId,
				focusNodes,
			);

			if (!sourceRep || !targetRep || sourceRep === targetRep) continue;

			const isSourceAllowed =
				visibleNodeIds.has(sourceRep) ||
				this._allowBoundaryNode(sourceRep, toggles, rootId, focusNodes);
			const isTargetAllowed =
				visibleNodeIds.has(targetRep) ||
				this._allowBoundaryNode(targetRep, toggles, rootId, focusNodes);

			if (!isSourceAllowed || !isTargetAllowed) continue;
			if (
				rootId !== "ALL" &&
				!visibleNodeIds.has(sourceRep) &&
				!visibleNodeIds.has(targetRep)
			)
				continue;

			visibleNodeIds.add(sourceRep);
			visibleNodeIds.add(targetRep);
			rollEdge(rolledEdges, edge, sourceRep, targetRep, label);
		}

		return [
			...this.nodes.filter((node) => visibleNodeIds.has(String(node.data.id))),
			...resultingContains,
			...rolledEdges.values(),
		];
	}

	_resolveFocusNodes(rootId) {
		if (rootId === "ALL" || !this.nodeById.has(rootId)) {
			return new Set(this.nodes.map((n) => String(n.data.id)));
		}
		const focusNodes = this._getDescendants(rootId);
		focusNodes.add(rootId);
		return focusNodes;
	}

	_getDescendants(nodeId, outSet = new Set()) {
		for (const child of this.childrenMap.get(String(nodeId)) || []) {
			outSet.add(child);
			this._getDescendants(child, outSet);
		}
		return outSet;
	}

	_resolveRepresentative(
		nodeId,
		visibleNodeIds,
		displayLevel,
		toggles,
		rootId,
		focusNodes,
	) {
		let current = String(nodeId);
		let fallback = null;

		while (current) {
			const node = this.nodeById.get(current);
			if (visibleNodeIds.has(current)) {
				if (!fallback) fallback = current;
				if (
					!displayLevel ||
					(node && TYPE_LOOKUPS[displayLevel]?.has(node.data.type))
				) {
					return current;
				}
			} else if (node && isNodeVisibleByToggles(node.data.type, toggles)) {
				const matchesDisplay =
					!displayLevel || TYPE_LOOKUPS[displayLevel]?.has(node.data.type);
				if (
					matchesDisplay &&
					this._allowBoundaryNode(current, toggles, rootId, focusNodes)
				) {
					return current;
				}
			}
			current = this.parentMap.get(current) || null;
		}

		if (fallback) return fallback;

		if (this._allowBoundaryNode(nodeId, toggles, rootId, focusNodes)) {
			const node = this.nodeById.get(String(nodeId));
			if (node && isNodeVisibleByToggles(node.data.type, toggles))
				return String(nodeId);
		}
		return null;
	}

	_allowBoundaryNode(nodeId, toggles, rootId, focusNodes) {
		const node = this.nodeById.get(String(nodeId));
		if (!node || !isNodeVisibleByToggles(node.data.type, toggles)) return false;
		if (focusNodes.has(String(nodeId))) return true;
		return TYPES.EXTERNAL.includes(node.data.type) || rootId === "ALL";
	}
}

function rollEdge(rolledEdges, edge, sourceRep, targetRep, label) {
	const edgeKey = `${sourceRep}_${targetRep}_${label}`;
	const isWeighted = WEIGHTED_EDGE_TYPES.includes(label);
	const weight = Number(edge.data.weight || 1);

	if (isWeighted && rolledEdges.has(edgeKey)) {
		rolledEdges.get(edgeKey).data.weight += weight;
		return;
	}

	rolledEdges.set(edgeKey, {
		data: {
			id: edgeKey,
			source: sourceRep,
			target: targetRep,
			label,
			weight: isWeighted ? weight : 1,
		},
	});
}

function isNodeVisibleByToggles(type, toggles) {
	const n = toggles.nodes;
	return (
		(n.module && TYPES.MODULES.includes(type)) ||
		(n.class && TYPES.CLASSES.includes(type)) ||
		(n.func && TYPES.FUNCTIONS.includes(type)) ||
		(n.attr && TYPES.ATTRIBUTES.includes(type)) ||
		(n.ext && TYPES.EXTERNAL.includes(type))
	);
}

function getEdgeGroup(label) {
	for (const [group, labels] of Object.entries(EDGE_LABEL_GROUPS)) {
		if (labels.includes(label)) return group;
	}
	return null;
}

function inferDisplayLevel(group, toggles) {
	if (group === "imports") return "module";
	if (group === "inherits") return toggles.nodes.class ? "class" : "module";
	return toggles.nodes.func
		? "function"
		: toggles.nodes.class
			? "class"
			: "module";
}

function normalizeToggles(toggles) {
	return {
		nodes: {
			module: !!toggles?.nodes?.module,
			class: !!toggles?.nodes?.class,
			func: !!toggles?.nodes?.func,
			attr: !!toggles?.nodes?.attr,
			ext: !!toggles?.nodes?.ext,
		},
		edges: {
			contains: !!toggles?.edges?.contains,
			imports: !!toggles?.edges?.imports,
			inherits: !!toggles?.edges?.inherits,
			calls: !!toggles?.edges?.calls,
			refs: !!toggles?.edges?.refs,
			ai: !!toggles?.edges?.ai,
		},
	};
}
