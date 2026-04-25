import { renderEmptyMetrics, renderMetricsPanel } from "./metricsTemplates.js";

export class MetricsPanel {
	constructor(container, callbacks = {}) {
		this.container = container;
		this.callbacks = callbacks;
		this.container.addEventListener("click", (event) =>
			this._handleClick(event),
		);
	}

	clear() {
		this.container.innerHTML = "";
		this.container.classList.add("d-none");
	}

	render(viewModel) {
		this.container.innerHTML = isValidViewModel(viewModel)
			? renderMetricsPanel(viewModel)
			: renderEmptyMetrics();
		this.container.classList.remove("d-none");
	}

	_handleClick(event) {
		const trigger = event.target.closest("[data-action]");
		if (!trigger) return;

		const action = trigger.dataset.action;
		if (action === "highlight") {
			this._handleHighlightClick(trigger);
			return;
		}

		if (action === "clear-highlight") {
			this._handleClearHighlightClick();
		}
	}

	_handleHighlightClick(trigger) {
		if (typeof this.callbacks.onHighlight !== "function") return;

		this.callbacks.onHighlight(
			this._readHighlightSelection(trigger),
			trigger.dataset.label || "Selection",
		);
	}

	_handleClearHighlightClick() {
		if (typeof this.callbacks.onClearHighlight === "function") {
			this.callbacks.onClearHighlight();
		}
	}

	_readHighlightSelection(trigger) {
		const ids = readIds(trigger.dataset.ids);
		const parsedSelection = parseHighlightPayload(trigger.dataset.highlight);

		return (
			parsedSelection || {
				nodeIds: ids,
				edgeSpecs: [],
				includeEdgesBetweenNodes: false,
			}
		);
	}
}

function isValidViewModel(viewModel) {
	return viewModel && Array.isArray(viewModel.groups);
}

function readIds(rawIds = "") {
	return rawIds
		.split(",")
		.map((item) => item.trim())
		.filter(Boolean);
}

function parseHighlightPayload(rawPayload) {
	if (!rawPayload) return null;

	try {
		return JSON.parse(rawPayload);
	} catch (error) {
		console.warn(
			"Failed to parse highlight payload from metrics panel.",
			error,
		);
		return null;
	}
}
