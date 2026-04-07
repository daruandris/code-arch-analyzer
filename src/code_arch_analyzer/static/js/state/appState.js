export class AppState {
  constructor() {
    this.reset();
  }

  reset() {
    this.allElements = [];
    this.metricsRaw = null;
    this.metricsViewModel = null;
    this.processedElements = [];
    this.activeHighlightIds = [];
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

  setMetricsViewModel(viewModel) {
    this.metricsViewModel = viewModel || null;
  }

  setProcessedElements(elements) {
    this.processedElements = Array.isArray(elements) ? elements : [];
  }

  setActiveHighlightIds(ids) {
    this.activeHighlightIds = Array.isArray(ids) ? ids : [];
  }
}
