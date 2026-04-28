export class State {
	constructor() {
		this.reset();
	}

	reset() {
		//graph elements
		this.elements = [];
		this.metrics = null;
		this.highlighted = null;
	}

	setElements(elements) {
		this.elements = elements || [];
	}

	appendElements(elements) {
		if (elements?.length) this.elements.push(...elements);
	}

	setMetrics(metrics) {
		this.metrics = metrics || null;
	}

	setHighlighted(selection) {
		this.highlighted = selection || null;
	}
}
