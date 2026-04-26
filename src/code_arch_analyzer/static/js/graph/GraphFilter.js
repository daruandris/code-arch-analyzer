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
		this.nodeById = new Map(
			this.nodes.map((node) => [String(node.data.id), node]),
		);
		this.parentMap = new Map();
		this.childrenMap = new Map();
		this._buildContainmentMaps();
	}

	process(config) {
		const ctx = this._buildContext(config);
		const visibleNodeIds = this._collectVisibleNodes(ctx);
		const { resultingContains, rolledEdges } = this._processEdges(
			ctx,
			visibleNodeIds,
		);
		const finalNodes = this.nodes.filter((node) =>
			visibleNodeIds.has(String(node.data.id)),
		);

		return [...finalNodes, ...resultingContains, ...rolledEdges.values()];
	}

	_buildContainmentMaps() {
		this.edges.forEach((edge) => {
			const { source, target, label } = edge.data;
			if (label !== "contains") return;

			const src = String(source);
			const tgt = String(target);
			this.parentMap.set(tgt, src);
			if (!this.childrenMap.has(src)) this.childrenMap.set(src, []);
			this.childrenMap.get(src).push(tgt);
		});
	}

	_buildContext(config) {
		const preset = PRESETS[config.presetKey] || PRESETS.ALL;
		const rootModuleId = String(config.rootModuleId || "ALL");
		const toggles = normalizeToggles(config.toggles);
		const focusNodes = this._resolveFocusNodes(rootModuleId);

		return { preset, rootModuleId, toggles, focusNodes };
	}

	_resolveFocusNodes(rootModuleId) {
		if (rootModuleId === "ALL" || !this.nodeById.has(rootModuleId)) {
			return new Set(this.nodes.map((node) => String(node.data.id)));
		}

		const focusNodes = this._getDescendants(rootModuleId);
		focusNodes.add(rootModuleId);
		return focusNodes;
	}

	_collectVisibleNodes({ focusNodes, toggles }) {
		const visibleNodeIds = new Set();
		for (const node of this.nodes) {
			const id = String(node.data.id);
			if (!focusNodes.has(id)) continue;
			if (isNodeVisibleByToggles(node.data.type, toggles))
				visibleNodeIds.add(id);
		}
		return visibleNodeIds;
	}

	_processEdges(ctx, visibleNodeIds) {
		const rolledEdges = new Map();
		const resultingContains = [];

		for (const edge of this.edges) {
			if (edge.data.label === "contains") {
				this._appendVisibleContainment(
					edge,
					ctx,
					visibleNodeIds,
					resultingContains,
				);
				continue;
			}

			this._appendRelationEdge(edge, ctx, visibleNodeIds, rolledEdges);
		}

		return { resultingContains, rolledEdges };
	}

	_appendVisibleContainment(edge, ctx, visibleNodeIds, resultingContains) {
		const { source, target } = edge.data;
		const src = String(source);
		const tgt = String(target);
		if (
			ctx.toggles.edges.contains &&
			visibleNodeIds.has(src) &&
			visibleNodeIds.has(tgt)
		) {
			resultingContains.push(edge);
		}
	}

	_appendRelationEdge(edge, ctx, visibleNodeIds, rolledEdges) {
		const { source, target, label } = edge.data;
		const group = getEdgeGroup(label);
		if (!group || !ctx.toggles.edges[group]) return;

		const displayLevel =
			ctx.preset.edgeDisplayLevel[group] ||
			inferDisplayLevel(group, ctx.toggles);

		const sourceRep = this._resolveRepresentative(
			String(source),
			visibleNodeIds,
			displayLevel,
			ctx,
		);
		const targetRep = this._resolveRepresentative(
			String(target),
			visibleNodeIds,
			displayLevel,
			ctx,
		);

		if (!sourceRep || !targetRep || sourceRep === targetRep) return;

		const sourceAllowed =
			visibleNodeIds.has(sourceRep) ||
			this._allowBoundaryNode(
				sourceRep,
				ctx.rootModuleId,
				ctx.focusNodes,
				ctx.toggles,
			);
		const targetAllowed =
			visibleNodeIds.has(targetRep) ||
			this._allowBoundaryNode(
				targetRep,
				ctx.rootModuleId,
				ctx.focusNodes,
				ctx.toggles,
			);

		if (!sourceAllowed || !targetAllowed) return;

		if (
			ctx.rootModuleId !== "ALL" &&
			!visibleNodeIds.has(sourceRep) &&
			!visibleNodeIds.has(targetRep)
		) {
			return;
		}

		this._addBoundaryNode(sourceRep, ctx, visibleNodeIds);
		this._addBoundaryNode(targetRep, ctx, visibleNodeIds);

		rollEdge(rolledEdges, edge, sourceRep, targetRep, label);
	}

	_addBoundaryNode(nodeId, ctx, visibleNodeIds) {
		if (visibleNodeIds.has(nodeId)) return;
		if (
			this._allowBoundaryNode(
				nodeId,
				ctx.rootModuleId,
				ctx.focusNodes,
				ctx.toggles,
			)
		) {
			visibleNodeIds.add(nodeId);
		}
	}

	_getDescendants(nodeId, outSet = new Set()) {
		const children = this.childrenMap.get(String(nodeId)) || [];
		for (const child of children) {
			outSet.add(child);
			this._getDescendants(child, outSet);
		}
		return outSet;
	}

	_resolveRepresentative(nodeId, visibleNodeIds, displayLevel, ctx) {
		const visibleAncestor = this._getVisibleAncestor(
			nodeId,
			visibleNodeIds,
			displayLevel,
		);
		if (visibleAncestor) return visibleAncestor;

		const fallbackVisibleAncestor = this._getVisibleAncestor(
			nodeId,
			visibleNodeIds,
		);
		if (fallbackVisibleAncestor) return fallbackVisibleAncestor;

		let current = String(nodeId);
		while (current) {
			const node = this.nodeById.get(current);
			if (node && this._isBoundaryCandidate(node, displayLevel, ctx.toggles)) {
				if (
					this._allowBoundaryNode(
						current,
						ctx.rootModuleId,
						ctx.focusNodes,
						ctx.toggles,
					)
				) {
					return current;
				}
			}
			current = this.parentMap.get(current) || null;
		}

		if (
			this._allowBoundaryNode(
				nodeId,
				ctx.rootModuleId,
				ctx.focusNodes,
				ctx.toggles,
			)
		) {
			const node = this.nodeById.get(String(nodeId));
			if (node && isNodeVisibleByToggles(node.data.type, ctx.toggles)) {
				return String(nodeId);
			}
		}
		return null;
	}

	_isBoundaryCandidate(node, displayLevel, toggles) {
		const isVisibleType = isNodeVisibleByToggles(node.data.type, toggles);
		const matchesDisplay =
			!displayLevel || TYPE_LOOKUPS[displayLevel]?.has(node.data.type);
		return isVisibleType && matchesDisplay;
	}

	_getVisibleAncestor(nodeId, visibleNodeIds, displayLevel = null) {
		let current = String(nodeId);
		while (current) {
			if (visibleNodeIds.has(current)) {
				if (!displayLevel) return current;
				const currentNode = this.nodeById.get(current);
				if (
					currentNode &&
					TYPE_LOOKUPS[displayLevel]?.has(currentNode.data.type)
				) {
					return current;
				}
			}
			current = this.parentMap.get(current) || null;
		}
		return null;
	}

	_allowBoundaryNode(nodeId, rootModuleId, focusNodes, toggles) {
		const node = this.nodeById.get(String(nodeId));
		if (!node) return false;
		if (!isNodeVisibleByToggles(node.data.type, toggles)) return false;
		if (focusNodes.has(String(nodeId))) return true;
		return TYPES.EXTERNAL.includes(node.data.type) || rootModuleId === "ALL";
	}
}

function rollEdge(rolledEdges, edge, sourceRep, targetRep, label) {
	const edgeKey = `${sourceRep}_${targetRep}_${label}`;
	const isWeighted = WEIGHTED_EDGE_TYPES.includes(label);
	const edgeWeight = Number(edge.data.weight || 1);

	if (rolledEdges.has(edgeKey) && isWeighted) {
		rolledEdges.get(edgeKey).data.weight += edgeWeight;
		return;
	}

	rolledEdges.set(edgeKey, {
		data: {
			id: edgeKey,
			source: sourceRep,
			target: targetRep,
			label,
			weight: isWeighted ? edgeWeight : 1,
		},
	});
}

function isNodeVisibleByToggles(type, toggles) {
	const n = toggles.nodes;
	if (n.module && TYPES.MODULES.includes(type)) return true;
	if (n.class && TYPES.CLASSES.includes(type)) return true;
	if (n.func && TYPES.FUNCTIONS.includes(type)) return true;
	if (n.attr && TYPES.ATTRIBUTES.includes(type)) return true;
	if (n.ext && TYPES.EXTERNAL.includes(type)) return true;
	return false;
}

function getEdgeGroup(label) {
	if (EDGE_LABEL_GROUPS.imports.includes(label)) return "imports";
	if (EDGE_LABEL_GROUPS.inherits.includes(label)) return "inherits";
	if (EDGE_LABEL_GROUPS.calls.includes(label)) return "calls";
	if (EDGE_LABEL_GROUPS.refs.includes(label)) return "refs";
	if (EDGE_LABEL_GROUPS.ai.includes(label)) return "ai";
	return null;
}

function inferDisplayLevel(group, toggles) {
	if (group === "imports") return "module";
	if (group === "inherits") return toggles.nodes.class ? "class" : "module";
	if (toggles.nodes.func) return "function";
	if (toggles.nodes.class) return "class";
	return "module";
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
