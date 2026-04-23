export class UIManager {
	constructor() {
		this.dom = this._bindUI();
	}

	_bindUI() {
		return {
			cyContainer: document.querySelector("#cy"),
			uploadForm: document.querySelector("#upload_form"),
			typeLocal: document.querySelector("#typeLocal"),
			typeGithub: document.querySelector("#typeGithub"),
			localContainer: document.querySelector("#localInputContainer"),
			githubContainer: document.querySelector("#githubInputContainer"),
			pathInput: document.querySelector("#path_input"),
			githubInput: document.querySelector("#github_input"),
			browseBtn: document.querySelector("#browse_btn"),
			downloadBtn: document.querySelector("#download_json"),
			includeInput: document.querySelector("#include_input"),
			excludeInput: document.querySelector("#exclude_input"),
			defaultExcludesArea: document.querySelector("#default_excludes_area"),
			useAiToggle: document.querySelector("#use_ai_toggle"),
			aiSettingsContainer: document.querySelector("#aiSettingsContainer"),
			aiProvider: document.querySelector("#ai_provider"),
			aiModel: document.querySelector("#ai_model"),
			aiApiKey: document.querySelector("#ai_api_key"),

			// Állapot konténerek
			emptyState: document.querySelector("#emptyState"),
			loadingState: document.querySelector("#loadingState"),
			loadingText: document.querySelector("#loadingText"),
			errorState: document.querySelector("#errorState"),
			errorText: document.querySelector("#errorText"),
			errorDetailsContainer: document.querySelector("#errorDetailsContainer"),
			errorDetails: document.querySelector("#errorDetails"),
			mainContentArea: document.querySelector("#mainContentArea"),

			// Gráf vezérlők
			advancedGraphControls: document.querySelector("#advancedGraphControls"),
			nodeControls: document.querySelector("#nodeControls"),
			edgeControls: document.querySelector("#edgeControls"),
			rootModuleSelect: document.querySelector("#rootModuleSelect"),
			viewModeSelect: document.querySelector("#viewModeSelect"),

			// Kapcsolók (Toggles)
			tglNodeModule: document.querySelector("#tglNodeModule"),
			tglNodeClass: document.querySelector("#tglNodeClass"),
			tglNodeFunc: document.querySelector("#tglNodeFunc"),
			tglNodeAttr: document.querySelector("#tglNodeAttr"),
			tglNodeExt: document.querySelector("#tglNodeExt"),
			tglEdgeContains: document.querySelector("#tglEdgeContains"),
			tglEdgeImport: document.querySelector("#tglEdgeImport"),
			tglEdgeInherit: document.querySelector("#tglEdgeInherit"),
			tglEdgeCall: document.querySelector("#tglEdgeCall"),
			tglEdgeRef: document.querySelector("#tglEdgeRef"),
			tglEdgeAi: document.querySelector("#tglEdgeAi"),

			// Egyéb UI elemek
			btnRenderGraph: document.querySelector("#btnRenderGraph"),
			renderOverlay: document.querySelector("#renderOverlay"),
			metricsArea: document.querySelector("#metricsArea"),
			activeHighlightBadge: document.querySelector("#activeHighlightBadge"),
		};
	}

	toggleSourceView() {
		const isLocal = this.dom.typeLocal.checked;
		this.dom.localContainer.classList.toggle("d-none", !isLocal);
		this.dom.githubContainer.classList.toggle("d-none", isLocal);
		this.dom.pathInput.required = isLocal;
		this.dom.githubInput.required = !isLocal;
	}

	setUIState(state, message = "", details = "") {
		const states = [
			this.dom.emptyState,
			this.dom.loadingState,
			this.dom.errorState,
			this.dom.mainContentArea,
			this.dom.advancedGraphControls,
			this.dom.nodeControls,
			this.dom.edgeControls,
		];

		states.forEach((el) => {
			el?.classList.add("d-none");
		});

		if (state === "empty") {
			this.dom.emptyState.classList.remove("d-none");
		} else if (state === "loading") {
			this.dom.loadingState.classList.remove("d-none");
			this.dom.loadingText.innerText = message || "Betöltés...";
		} else if (state === "error") {
			this.dom.errorState.classList.remove("d-none");
			this.dom.errorText.innerText = message;
			if (details) {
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
		const bar = document.querySelector("#analyzeProgressBar");
		const subText = document.querySelector("#loadingSubText");
		const titleText = document.querySelector("#loadingText");

		if (bar) {
			bar.style.width = `${percent}%`;
			bar.innerText = `${percent}%`;
			bar.className = `progress-bar progress-bar-striped progress-bar-animated ${percent >= 85 ? "bg-success" : "bg-primary"}`;
		}

		if (subText) subText.innerText = message;
		if (titleText) {
			if (percent < 5) titleText.innerText = "Letöltés és előkészítés...";
			else if (percent < 50)
				titleText.innerText = "Kód olvasása és elemzése...";
			else if (percent < 70)
				titleText.innerText = "Kapcsolatok feltérképezése...";
			else if (percent <= 85)
				titleText.innerText = "Metrikák és minőségelemzés...";
			else titleText.innerText = "Gráf elrendezése és kirajzolása...";
		}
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
}
