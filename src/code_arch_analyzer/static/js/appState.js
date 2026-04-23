export class AppState {
	constructor() {
		this.reset();
	}

	reset() {
		this.allElements = [];
		this.metricsRaw = null;
		this.activeHighlight = null;
	}

	setElements(elements) {
		this.allElements = Array.isArray(elements) ? elements : [];
	}

	appendElements(elements) {
		if (!Array.isArray(elements) || elements.length === 0) return;
		this.allElements.push(...elements);
	}

	setMetricsRaw(metricsRaw) {
		this.metricsRaw = metricsRaw || null;
	}

	setActiveHighlight(selection) {
		this.activeHighlight = selection || null;
	}
}
