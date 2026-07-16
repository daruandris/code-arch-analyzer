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
		//elrejteni  minden panelt
		GRAPH_STATE_KEYS.forEach((key) => {
			this.dom[key]?.classList.add("d-none");
		});

		if (this.dom.errorDetailsContainer)
			this.dom.errorDetailsContainer.classList.add("d-none");
		if (this.dom.errorDetails) this.dom.errorDetails.innerText = "";

		if (state === "empty") {
			this.dom.emptyState.classList.remove("d-none");
		} else if (state === "loading") {
			this.dom.loadingState.classList.remove("d-none");
			if (this.dom.loadingText)
				this.dom.loadingText.innerText = message || "Loading...";
		} else if (state === "error") {
			this.dom.errorState.classList.remove("d-none");
			if (this.dom.errorText) this.dom.errorText.innerText = message;
			if (details && this.dom.errorDetailsContainer) {
				this.dom.errorDetails.innerText = details;
				this.dom.errorDetailsContainer.classList.remove("d-none");
			}
		} else if (state === "graph") {
			this.dom.mainContentArea.classList.remove("d-none");
			this.dom.mainContentArea.classList.add("d-flex");
			this.dom.advancedGraphControls.classList.remove("d-none");
			this.dom.nodeControls.classList.remove("d-none");
			this.dom.edgeControls.classList.remove("d-none");
		}
	}

	updateProgress(percent, message) {
		const bar = this.dom.progressBar;
		if (bar) {
			bar.style.width = `${percent}%`;
			bar.innerText = `${percent}%`;
			bar.className = `progress-bar progress-bar-striped progress-bar-animated ${percent >= 85 ? "bg-success" : "bg-primary"}`;
		}
		if (this.dom.loadingSubText) this.dom.loadingSubText.innerText = message;
	}

	setAnalyzingState(isAnalyzing) {
		if (this.dom.downloadBtn) this.dom.downloadBtn.disabled = true;

		const submitBtn = this.dom.uploadForm?.querySelector(
			'button[type="submit"]',
		);
		if (submitBtn) {
			submitBtn.disabled = isAnalyzing;
			submitBtn.innerText = isAnalyzing ? "Currently analyzing..." : "Start";
		}
	}
}
