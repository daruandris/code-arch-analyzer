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

const PROGRESS_TITLES = [
	{ max: 5, title: "Letöltés és előkészítés..." },
	{ max: 50, title: "Kód olvasása és elemzése..." },
	{ max: 70, title: "Kapcsolatok feltérképezése..." },
	{ max: 86, title: "Metrikák és minőségelemzés..." },
];

export class UIManager {
	constructor() {
		this.dom = bindDom();
	}

	toggleSourceView() {
		const d = this.dom;
		const isLocal = d.typeLocal.checked;

		d.localContainer.classList.toggle("d-none", !isLocal);
		d.githubContainer.classList.toggle("d-none", isLocal);
		d.pathInput.required = isLocal;
		d.githubInput.required = !isLocal;
	}

	setUIState(state, message = "", details = "") {
		this._hideGraphStates();
		this._resetErrorDetails();

		if (state === "empty") {
			this._showEmptyState();
			return;
		}

		if (state === "loading") {
			this._showLoadingState(message);
			return;
		}

		if (state === "error") {
			this._showErrorState(message, details);
			return;
		}

		if (state === "graph") {
			this._showGraphState();
		}
	}

	updateProgress(percent, message) {
		this._updateProgressBar(percent);
		if (this.dom.loadingSubText) this.dom.loadingSubText.innerText = message;
		if (this.dom.loadingText)
			this.dom.loadingText.innerText = progressTitle(percent);
	}

	setAnalyzingState(isAnalyzing) {
		const submitBtn = this.dom.uploadForm.querySelector(
			'button[type="submit"]',
		);

		// Csak akkor tiltjuk le a gombot, ha épp elkezdődik az elemzés.
		// A visszakapcsolást az AppController végzi sikeres elemzés esetén.
		if (isAnalyzing) {
			this.dom.downloadBtn.disabled = true;
		}

		if (submitBtn) {
			submitBtn.disabled = isAnalyzing;
			submitBtn.innerText = isAnalyzing ? "Elemzés folyamatban..." : "Start";
		}
	}

	_hideGraphStates() {
		GRAPH_STATE_KEYS.forEach((key) => this.dom[key]?.classList.add("d-none"));
	}

	_resetErrorDetails() {
		this.dom.errorDetailsContainer?.classList.add("d-none");
		if (this.dom.errorDetails) this.dom.errorDetails.innerText = "";
	}

	_showEmptyState() {
		this.dom.emptyState.classList.remove("d-none");
	}

	_showLoadingState(message) {
		this.dom.loadingState.classList.remove("d-none");
		this.dom.loadingText.innerText = message || "Betöltés...";
	}

	_showErrorState(message, details) {
		this.dom.errorState.classList.remove("d-none");
		this.dom.errorText.innerText = message;
		if (!details) return;

		this.dom.errorDetails.innerText = details;
		this.dom.errorDetailsContainer.classList.remove("d-none");
	}

	_showGraphState() {
		const d = this.dom;
		d.mainContentArea.classList.remove("d-none");
		d.mainContentArea.classList.add("d-flex");
		d.advancedGraphControls.classList.remove("d-none");
		d.nodeControls.classList.remove("d-none");
		d.edgeControls.classList.remove("d-none");
	}

	_updateProgressBar(percent) {
		const bar = this.dom.progressBar;
		if (!bar) return;

		bar.style.width = `${percent}%`;
		bar.innerText = `${percent}%`;
		bar.className = `progress-bar progress-bar-striped progress-bar-animated ${percent >= 85 ? "bg-success" : "bg-primary"}`;
	}
}

function progressTitle(percent) {
	const item = PROGRESS_TITLES.find(({ max }) => percent < max);
	return item?.title || "Gráf elrendezése és kirajzolása...";
}
