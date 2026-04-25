import { getLayoutConfig, getStyleConfig } from "../config/graphConfig.js";
import { normalizeHighlightSelection } from "./highlightSelection.js";
import { renderEdgeTooltip, renderNodeTooltip } from "./tooltipTemplates.js";

export class GraphManager {
	constructor(containerElement) {
		this.container = containerElement;
		this.cy = null;
		this.activeTippy = null;
		this.activeHighlightSelection = null;
		this.onElementTap = null;
		this._initCytoscape();
	}

	async render(processedElements) {
		return new Promise((resolve) => {
			if (!processedElements || processedElements.length === 0) {
				this._clearGraph();
				resolve();
				return;
			}

			const preservedSelection = this.activeHighlightSelection;
			this._replaceElements(processedElements);
			this._runLayout(processedElements, preservedSelection, resolve);
		});
	}

	setElementTapHandler(handler) {
		this.onElementTap = handler;
	}

	highlightSelection(selection = null, options = {}) {
		if (!this.cy) return emptyHighlightResult();

		const fit = options.fit ?? false;
		const normalized = normalizeHighlightSelection(selection);
		this.activeHighlightSelection = normalized;
		this.cy.elements().removeClass("highlight-primary muted");

		if (!normalized) return emptyHighlightResult();

		const highlighted = this._collectHighlightedElements(normalized);
		this._applyHighlightClasses(highlighted);

		if (fit && highlighted.all.length > 0) {
			this.cy.fit(highlighted.all, 80);
		}

		return {
			visibleNodeIds: highlighted.nodes.map((node) => node.id()),
			visibleEdgeIds: highlighted.edges.map((edge) => edge.id()),
		};
	}

	highlightNodes(ids = [], options = {}) {
		return this.highlightSelection(
			{ nodeIds: ids, edgeSpecs: [], includeEdgesBetweenNodes: false },
			options,
		);
	}

	clearHighlights(options = {}) {
		if (!options.preserveSelection) {
			this.activeHighlightSelection = null;
		}
		if (!this.cy) return;
		this.cy.elements().removeClass("highlight-primary muted");
	}

	_clearGraph() {
		if (this.cy) this.cy.elements().remove();
	}

	_replaceElements(processedElements) {
		this.clearHighlights({ preserveSelection: true });
		this.cy.elements().remove();
		this.cy.add(processedElements);
	}

	_runLayout(processedElements, preservedSelection, resolve) {
		const layoutConfig = getLayoutConfig(countNodes(processedElements));
		const layout = this.cy.layout(layoutConfig);

		layout.one("layoutstop", () => {
			this._afterLayout(layoutConfig, preservedSelection);
			resolve();
		});
		layout.run();
	}

	_afterLayout(layoutConfig, preservedSelection) {
		if (!layoutConfig.fit) {
			this.cy.zoom(1);
			this.cy.center();
		}
		if (preservedSelection) {
			this.highlightSelection(preservedSelection, { fit: false });
		}
	}

	_collectHighlightedElements(selection) {
		const nodeIdSet = new Set(selection.nodeIds);
		const nodes = this.cy
			.nodes()
			.filter((node) => nodeIdSet.has(String(node.id())));
		const explicitEdges = this._explicitHighlightEdges(selection.edgeSpecs);
		const inferredEdges = this._inferredHighlightEdges(selection, nodeIdSet);
		const edges = explicitEdges.union(inferredEdges);

		return {
			nodes,
			edges,
			all: nodes.union(edges),
		};
	}

	_explicitHighlightEdges(edgeSpecs) {
		return this.cy
			.edges()
			.filter((edge) => edgeSpecs.some((spec) => edgeMatchesSpec(edge, spec)));
	}

	_inferredHighlightEdges(selection, nodeIdSet) {
		if (!selection.includeEdgesBetweenNodes || nodeIdSet.size === 0) {
			return this.cy.collection();
		}

		return this.cy.edges().filter((edge) => {
			const src = String(edge.data("source"));
			const tgt = String(edge.data("target"));
			return nodeIdSet.has(src) && nodeIdSet.has(tgt);
		});
	}

	_applyHighlightClasses({ nodes, edges, all }) {
		this.cy.elements().not(all).addClass("muted");
		nodes.addClass("highlight-primary");
		edges.addClass("highlight-primary");
	}

	_initCytoscape() {
		this.container.innerHTML = "";
		this._registerExtensions();
		this.cy = cytoscape({
			container: this.container,
			textureOnViewport: true,
			pixelRatio: 1,
			hideEdgesOnViewport: true,
			motionBlur: true,
			elements: [],
			style: getStyleConfig(),
		});

		this.cy.on("dblclick", () => this.cy.fit());
		this.cy.on("tap", (evt) => this._handleElementTap(evt));
	}

	_registerExtensions() {
		if (window.fcose) {
			cytoscape.use(window.fcose);
		}
		if (window.cytoscapePopper) {
			cytoscape.use(window.cytoscapePopper);
		}
	}

	_handleElementTap(evt) {
		this._destroyTippy();

		const ele = evt.target;
		if (ele === this.cy) return;

		if (typeof this.onElementTap === "function") {
			this.onElementTap(ele.data(), ele);
		}

		const contentHtml = ele.isNode()
			? renderNodeTooltip(ele.data())
			: renderEdgeTooltip(ele.data());
		this.activeTippy = this._makeTippy(ele, contentHtml);
		if (this.activeTippy) this.activeTippy.show();
	}

	_destroyTippy() {
		if (!this.activeTippy) return;
		this.activeTippy.destroy();
		this.activeTippy = null;
	}

	_makeTippy(ele, htmlContent) {
		if (typeof ele.popperRef !== "function") return null;

		const ref = ele.popperRef();
		const dummyDomEle = document.createElement("div");
		return tippy(dummyDomEle, {
			getReferenceClientRect: ref.getBoundingClientRect,
			trigger: "manual",
			content: () => this._makeTooltipDom(htmlContent),
			arrow: true,
			placement: "bottom",
			hideOnClick: true,
			interactive: true,
			appendTo: document.body,
		});
	}

	_makeTooltipDom(htmlContent) {
		const div = document.createElement("div");
		div.innerHTML = htmlContent;
		div.style.textAlign = "left";
		div.style.background = "#333";
		div.style.color = "white";
		div.style.padding = "6px 8px";
		div.style.borderRadius = "8px";
		return div;
	}
}

function countNodes(elements) {
	return elements.filter((el) => !el.data.source).length;
}

function emptyHighlightResult() {
	return { visibleNodeIds: [], visibleEdgeIds: [] };
}

function edgeMatchesSpec(edge, spec) {
	const src = String(edge.data("source"));
	const tgt = String(edge.data("target"));
	const label = edge.data("label");

	const sameDirection = src === spec.sourceId && tgt === spec.targetId;
	const reverseDirection =
		!spec.directed && src === spec.targetId && tgt === spec.sourceId;
	if (!sameDirection && !reverseDirection) return false;

	if (spec.label == null || spec.label === "") return true;
	return label === spec.label;
}
