import { bindDom } from "./domSelectors.js";

const GRAPH_STATE_KEYS = [
	"emptyState",
	"loadingState",
	"errorState",
	"mainContentArea",
	"advancedGraphControls",
	"nodeControls",
	"edgeControls",
];

export class UIManager {
	constructor() {
		this.dom = bindDom();
	}

	toggleInputSource() {
		const isLocal = this.dom.typeLocal.checked;
		this.dom.localContainer.classList.toggle("d-none", !isLocal);
		this.dom.githubContainer.classList.toggle("d-none", isLocal);
		this.dom.pathInput.required = isLocal;
		this.dom.githubInput.required = !isLocal;
	}

	setUIState(state, message = "", details = "") {
		GRAPH_STATE_KEYS.forEach((key) => {
			this.dom[key]?.classList.add("d-none");
		});
		this.dom.errorDetailsContainer?.classList.add("d-none");
		if (this.dom.errorDetails) this.dom.errorDetails.innerText = "";

		if (state === "empty") {
			this.dom.emptyState.classList.remove("d-none");
			return;
		}

		if (state === "loading") {
			this.dom.loadingState.classList.remove("d-none");
			this.dom.loadingText.innerText = message || "Loading...";
			return;
		}

		if (state === "error") {
			this.dom.errorState.classList.remove("d-none");
			this.dom.errorText.innerText = message;
			if (!details) return;

			this.dom.errorDetails.innerText = details;
			this.dom.errorDetailsContainer.classList.remove("d-none");
			return;
		}

		if (state === "graph") {
			this.dom.mainContentArea.classList.remove("d-none");
			this.dom.mainContentArea.classList.add("d-flex");
			this.dom.advancedGraphControls.classList.remove("d-none");
			this.dom.nodeControls.classList.remove("d-none");
			this.dom.edgeControls.classList.remove("d-none");
		}
	}

	updateProgress(percent, message) {
		this._updateProgressBar(percent);
		if (this.dom.loadingSubText) this.dom.loadingSubText.innerText = message;
	}

	setAnalyzingState(isAnalyzing) {
		const submitBtn = this.dom.uploadForm.querySelector(
			'button[type="submit"]',
		);
		if (isAnalyzing) {
			this.dom.downloadBtn.disabled = true;
		}

		if (submitBtn) {
			submitBtn.disabled = isAnalyzing;
			submitBtn.innerText = isAnalyzing ? "Currently analyzing..." : "Start";
		}
	}

	_updateProgressBar(percent) {
		const bar = this.dom.progressBar;
		if (!bar) return;

		bar.style.width = `${percent}%`;
		bar.innerText = `${percent}%`;
		bar.className = `progress-bar progress-bar-striped progress-bar-animated ${percent >= 85 ? "bg-success" : "bg-primary"}`;
	}
}
