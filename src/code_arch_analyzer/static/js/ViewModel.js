import { streamAnalyze } from "./api/analyzeApi.js";
import { State } from "./State.js";
import {
	ELEMENT_THRESHOLD,
	PERFORMANCE_LIMIT_TOGGLES,
	PRESETS,
	TOGGLE_KEYS,
} from "./config/graphConfig.js";
import { GraphFilter } from "./graph/graphFilter.js";
import { GraphManager } from "./graph/graphManager.js";
import { cleanHighlight } from "./graph/highlight.js";
import { prepareMetricsForDisplay } from "./metrics/metricsMapper.js";
import { MetricsPanel } from "./metrics/MetricsPanel.js";
import { InfoPanel } from "./ui/infoPanel.js";
import { UIManager } from "./ui/UIManager.js";
import {parseCsvInput, waitForUiRefresh} from "./utils/util.js"

const SOURCE_TYPES = {
	LOCAL: "local",
	GITHUB: "github",
};

export class ViewModel {
	constructor() {
		this.state = new State();
		this.ui = new UIManager();
		this.infoPanel = new InfoPanel(this.ui.dom.infoPanel);

		//to not misinterpret when user change toggle, or the program changes
		this.isSyncing = false;
		this.isAnalyzing = false;
		this.graphManager = new GraphManager(this.ui.dom.cyContainer);
		this.metricsPanel = new MetricsPanel(this.ui.dom.metricsArea, {
			onHighlight: (selection, label) =>
				this._handleHighlight(selection, label),
			onClearHighlight: () => this._clearHighlight(),
		});

		this._init();
	}

	_init() {
		this._setupEventListeners();
		this._loadDefaultExcludes();
		this.ui.toggleInputSource();
		this.ui.setUIState("empty");
	}

	_setupEventListeners() {
		this.ui.dom.typeLocal.addEventListener("change", () => this.ui.toggleInputSource());
		this.ui.dom.typeGithub.addEventListener("change", () => this.ui.toggleInputSource());
		this.ui.dom.browseBtn.addEventListener("click", () => this.onBrowse());
		this.ui.dom.uploadForm.addEventListener("submit", (event) =>
			this.onSubmit(event),
		);
		this.ui.dom.downloadBtn.addEventListener("click", () => this._downloadJson());
		this.ui.dom.rootModuleSelect.addEventListener("change", () => this.ui.dom.btnRenderGraph.classList.add("btn-warning")
		);
		this.ui.dom.viewModeSelect.addEventListener("change", (event) =>
			this._onPresetChange(event),
		);
		this.ui.dom.btnRenderGraph.addEventListener("click", () =>
			this._onDraw(),
		);
		Object.values(TOGGLE_KEYS).map((key) => this.ui.dom[key]).forEach((toggle) => {
			toggle.addEventListener("change", () => this._onToggleChange());
		});
		this.ui.dom.useAiToggle.addEventListener("change", (event) => {
			this.ui.dom.aiSettingsContainer.classList.toggle(
				"d-none",
				!event.target.checked,
			);
		});
	}

	//event handlers
	async onBrowse() {
		const folder = await window.pywebview.api.select_folder();
		if (folder) this.ui.dom.pathInput.value = folder;
		return;
	}

	async onSubmit(e) {
		e.preventDefault();
		if (this.isAnalyzing) return;
		const isLocal = this.ui.dom.typeLocal.checked;
		const type = isLocal ? SOURCE_TYPES.LOCAL : SOURCE_TYPES.GITHUB;
		const path = isLocal ? this.ui.dom.pathInput.value : this.ui.dom.githubInput.value;
		await this._analyzeProject(type, path);
	}

	_onPresetChange(event) {
		const presetVal = event.target.value;
		if (presetVal !== "CUSTOM") this._applyPreset(presetVal);
		this.ui.dom.btnRenderGraph.classList.add("btn-warning");
	}

	_onToggleChange() {
		if (this.isSyncing) return;
		this.isSyncing = true;
		const d = this.ui.dom;

		if (
			this.ui.dom.tglEdgeImport.checked &&
			!this.ui.dom.tglNodeModule.checked &&
			!this.ui.dom.tglNodeExt.checked
		) {
			this.ui.dom.tglNodeModule.checked = true;
			this.ui.dom.tglNodeExt.checked = true;
		}

		if (
			this.ui.dom.tglEdgeInherit.checked &&
			!this.ui.dom.tglNodeClass.checked &&
			!this.ui.dom.tglNodeExt.checked
		) {
			this.ui.dom.tglNodeClass.checked = true;
			this.ui.dom.tglNodeExt.checked = true;
		}

		if (
			(this.ui.dom.tglEdgeCall.checked || this.ui.dom.tglEdgeRef.checked || this.ui.dom.tglEdgeAi.checked) &&
			!this.ui.dom.tglNodeFunc.checked &&
			!this.ui.dom.tglNodeClass.checked &&
			!this.ui.dom.tglNodeModule.checked
		) {
			this.ui.dom.tglNodeFunc.checked = true;
		}

		if (
			!this.ui.dom.tglNodeModule.checked &&
			!this.ui.dom.tglNodeClass.checked &&
			!this.ui.dom.tglNodeFunc.checked &&
			!this.ui.dom.tglNodeAttr.checked &&
			!this.ui.dom.tglNodeExt.checked
		) {
			this.ui.dom.tglNodeModule.checked = true;
		}

		this.isSyncing = false;
		this._syncViewMode();
		this.ui.dom.btnRenderGraph.classList.add("btn-warning");
	}

	async _onDraw() {
		if (!this.state.elements.length || this.isAnalyzing) return;

		this._setDrawingScreen(true);

		//have time to show the drawing screen
		await waitForUiRefresh();

		try {
			await this._updateGraph();
		} finally {
			this._setDrawingScreen(false);
		}
	}

	async _onChunkReceived(data) {
		// receivied updateReport message
		if (data.type === "progress") {
			this.ui.updateProgress(data.progress, data.message);
			return;
		}

		//received metrics
		if (data.type === "metrics") {
			this.state.setMetrics(data.data);
			this._renderMetrics();
			return;
		}
		
		//received a chunk of the graph
		if (data.type === "result_chunk") {
			this.state.appendElements(data.data.elements || data.data);
			this.ui.updateProgress(
				85,
				`Receiving files... (${this.state.elements.length} elements)`,
			);
			return;
		}
		
		//stream ended
		if (data.type === "result" || data.type === "result_done") {
			// if result came in one chunk
			if (data.type === "result") {
				this.state.setElements(data.data.elements || data.data);
			}

			if (this.state.elements.length === 0) {
				throw new Error("No code were found.");
			}
			this.ui.updateProgress(90, "Preparing graph data...");

			//making select root module topdown
			this.ui.dom.rootModuleSelect.innerHTML = '<option value="ALL">Everything</option>';
			this.state.elements
			.filter((e) => !e.data.source && e.data.type === "module")
			.sort((a, b) => (a.data.label || "").localeCompare(b.data.label || "")).forEach((mod) => {
				const o = document.createElement("option");
				o.value = mod.data.id;
				o.textContent = `📦 ${mod.data.label}`;
				this.ui.dom.rootModuleSelect.appendChild(o);
			});
			this._applyPreset("ALL");
			this.ui.dom.viewModeSelect.value = "ALL";

			// if graph is too big, only draw modules, imports, contains
			if (this.state.elements.length > ELEMENT_THRESHOLD) {
				PERFORMANCE_LIMIT_TOGGLES.forEach((key) => {
					this.ui.dom[key].checked = false;
				});
				this._syncViewMode();
			}
			
			//rendering the graph
			this.ui.dom.downloadBtn.disabled = false;
			this.ui.updateProgress(95, "Rendering graph layout...");
			await this._updateGraph();
			this._renderMetrics();
			this.ui.updateProgress(100, "Rendering complete");
			setTimeout(() => this.ui.setUIState("graph"), 250);
		}
	}

	_handleHighlight(s, label = "Highlight") {
		// 1. Kijelölés normalizálása
		const selection = Array.isArray(s)
			? {
					nodeIds: s.map(String),
					edgeSpecs: [],
					includeEdgesBetweenNodes: false,
				}
			: cleanHighlight(s);

		if (!selection) {
			this._clearHighlight();
			return;
		}
		this.state.setHighlighted(selection);
		const result = this.graphManager.highlightSelection(selection, { fit: false });

		// update badge
		const badge = this.ui.dom.highlightedBadge;
		if (result.visibleNodeIds.length > 0 || result.visibleEdgeIds.length > 0) {
			badge.textContent = `${label}: ${result.visibleNodeIds.length} node, ${result.visibleEdgeIds.length} edges visible`;
		} else {
			badge.textContent = `${label}: no elements visible currently`;
		}
		badge.classList.remove("d-none");
	}

	// main emthods
	async _loadDefaultExcludes() {
		try {
			const response = await fetch("/default-excludes");
			const data = await response.json();
			if (Array.isArray(data.excludes)) {
				this.ui.dom.defaultExcludesArea.value = data.excludes.join(", ");
			}
		} catch (error) {
			console.error(
				"Couldnt load default exlcudes:",
				error,
			);
		}
	}


	async _analyzeProject(sourceType, sourcePath) {
		this.isAnalyzing = true;
		this.state.reset();
		this.ui.setAnalyzingState(true);

		try {
			this.ui.setUIState("loading", "Analyzing");
			this.ui.updateProgress(0, "Connecting...");
			const config = {
				type: sourceType,
				path: sourcePath,
				include: parseCsvInput(this.ui.dom.includeInput),
				exclude: [
					...new Set([
						...parseCsvInput(this.ui.dom.defaultExcludesArea),
						...parseCsvInput(this.ui.dom.excludeInput),
					]),
				],
				use_ai: this.ui.dom.useAiToggle.checked,
				ai_provider: this.ui.dom.aiProvider.value,
				ai_model: this.ui.dom.aiModel.value,
				ai_api_key: this.ui.dom.aiApiKey.value,
			};
			await streamAnalyze(config, (d) => this._onChunkReceived(d));

		} catch (error) {
			this.ui.setUIState(
				"error",
				error.message || "Unknown error",
				error.details || "",
			);
		} finally {
			this.isAnalyzing = false;
			this.ui.setAnalyzingState(false);
			if (this.state.elements && this.state.elements.length > 0) {
				this.ui.dom.downloadBtn.disabled = false;
			}
		}
	}

	async _updateGraph() {
		if (!this.state.elements.length) return;
		await waitForUiRefresh();
		const d = this.ui.dom;
		const currentToggles = {
			nodes: {
				module: d.tglNodeModule.checked,
				class: d.tglNodeClass.checked,
				func: d.tglNodeFunc.checked,
				attr: d.tglNodeAttr.checked,
				ext: d.tglNodeExt.checked,
			},
			edges: {
				contains: d.tglEdgeContains.checked,
				imports: d.tglEdgeImport.checked,
				inherits: d.tglEdgeInherit.checked,
				calls: d.tglEdgeCall.checked,
				refs: d.tglEdgeRef.checked,
				ai: d.tglEdgeAi.checked,
			},
		};

		const filter = new GraphFilter(this.state.elements);
		const processed = filter.process({
			rootModuleId: this.ui.dom.rootModuleSelect.value || "ALL",
			toggles: currentToggles,
			presetKey: this.ui.dom.viewModeSelect.value || "ALL",
		});

		await waitForUiRefresh();

		await this.graphManager.render(processed);

		
		if (!this.state.highlighted) return;
		this.graphManager.highlightSelection(this.state.highlighted, {
			fit: false,
		});
	}

	_renderMetrics() {
		if (!this.state.metrics || this.state.elements.length === 0) return;
		const model = prepareMetricsForDisplay(
			this.state.metrics,
			this.state.elements,
		);
		this.metricsPanel.render(model);
	}

	//helpers
	_applyPreset(presetKey) {
		this.isSyncing = true;
		const toggles = (PRESETS[presetKey] || PRESETS.ALL).toggles;
		Object.entries(TOGGLE_KEYS).forEach(([toggleKey, domKey]) => {
			this.ui.dom[domKey].checked = !!toggles[toggleKey];
		});
		this.isSyncing = false;
	}

	_syncViewMode() {
    const d = this.ui.dom;
    const currentToggles = {
        m: this.ui.dom.tglNodeModule.checked ? 1 : 0,
        c: this.ui.dom.tglNodeClass.checked ? 1 : 0,
        f: this.ui.dom.tglNodeFunc.checked ? 1 : 0,
        a: this.ui.dom.tglNodeAttr.checked ? 1 : 0,
        x: this.ui.dom.tglNodeExt.checked ? 1 : 0,
        eCon: this.ui.dom.tglEdgeContains.checked ? 1 : 0,
        eImp: this.ui.dom.tglEdgeImport.checked ? 1 : 0,
        eInh: this.ui.dom.tglEdgeInherit.checked ? 1 : 0,
        eCal: this.ui.dom.tglEdgeCall.checked ? 1 : 0,
        eRef: this.ui.dom.tglEdgeRef.checked ? 1 : 0,
        eAi: this.ui.dom.tglEdgeAi.checked ? 1 : 0,
    };
    const isSamePreset = Object.values(PRESETS).find(p => 
        Object.keys(TOGGLE_KEYS).every(key => p.toggles[key] === currentToggles[key])
    );
    this.ui.dom.viewModeSelect.value = isSamePreset ? isSamePreset.id : "CUSTOM";
	}

	_presetComparableToggles() {
		const d = this.ui.dom;
		return {
			m: d.tglNodeModule.checked ? 1 : 0,
			c: d.tglNodeClass.checked ? 1 : 0,
			f: d.tglNodeFunc.checked ? 1 : 0,
			a: d.tglNodeAttr.checked ? 1 : 0,
			x: d.tglNodeExt.checked ? 1 : 0,
			eCon: d.tglEdgeContains.checked ? 1 : 0,
			eImp: d.tglEdgeImport.checked ? 1 : 0,
			eInh: d.tglEdgeInherit.checked ? 1 : 0,
			eCal: d.tglEdgeCall.checked ? 1 : 0,
			eRef: d.tglEdgeRef.checked ? 1 : 0,
			eAi: d.tglEdgeAi.checked ? 1 : 0,
		};
	}

	

	_clearHighlight() {
		this.state.setHighlighted(null);
		this.graphManager.clearHighlights();
		this.ui.dom.highlightedBadge.classList.add("d-none");
	}

	async _downloadJson() {
		if (!this.state.elements.length) return;
		const data = JSON.stringify(this.state.elements, null, 2);
		//bridgge controller call
		await window.pywebview.api.save_graph_json(data);
	}

	_setDrawingScreen(isBusy) {
		this.ui.dom.renderOverlay.classList.toggle("d-none", !isBusy);
		this.ui.dom.renderOverlay.classList.toggle("d-flex", isBusy);
		this.ui.dom.btnRenderGraph.classList.toggle("btn-warning", false);
		this.ui.dom.btnRenderGraph.disabled = isBusy;
	}
}