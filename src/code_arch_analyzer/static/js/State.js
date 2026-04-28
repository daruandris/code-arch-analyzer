export class State {
	constructor() {
		this.reset();
	}

	reset() {
		this.elements = [];
		this.metrics = null;
		this.highlighted = null;
	}

	setElements(e) {
		this.elements = Array.isArray(e) ? e : [];
	}

	appendElements(e) {
		if (!Array.isArray(e) || e.length === 0) return;
		this.elements.push(...e);
	}

	setMetrics(metrics) {
		this.metrics = metrics || null;
	}

	setHighlighted(selection) {
		this.highlighted = selection || null;
	}
}
