import { renderEmptyMetrics, renderMetricsPanel } from "./metricsTemplates.js";

export class MetricsPanel {
	constructor(container, callbacks = {}) {
		this.container = container;
		this.callbacks = callbacks;
		this.container.addEventListener("click", (e) => this._onClick(e));
	}

	render(viewModel) {
		this.container.innerHTML = viewModel?.groups
			? renderMetricsPanel(viewModel)
			: renderEmptyMetrics();
		this.container.classList.remove("d-none");
	}

	_onClick(event) {
		const trigger = event.target.closest("[data-action]");
		if (!trigger) return;

		const action = trigger.dataset.action;

		if (
			action === "highlight" &&
			typeof this.callbacks.onHighlight === "function"
		) {
			let highlightPayload = null;
			try {
				highlightPayload = JSON.parse(trigger.dataset.highlight || "null");
			} catch (err) {
				console.warn("Failed to parse highlight payload", err);
			}
			this.callbacks.onHighlight(
				highlightPayload,
				trigger.dataset.label || "Selection",
			);
		} else if (
			action === "clear-highlight" &&
			typeof this.callbacks.onClearHighlight === "function"
		) {
			this.callbacks.onClearHighlight();
		}
	}
}
