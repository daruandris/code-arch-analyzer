import { streamAnalyze } from "./api/analyzeApi.js";
import { AppState } from "./appState.js";
import {
	ELEMENT_THRESHOLD,
	PERFORMANCE_LIMIT_TOGGLES,
	PRESETS,
	TOGGLE_KEYS,
} from "./config/graphConfig.js";
import { GraphFilter } from "./graph/graphFilter.js";
import { GraphManager } from "./graph/graphManager.js";
import { normalizeHighlightSelection } from "./graph/highlightSelection.js";
import { createMetricsViewModel } from "./metrics/metricsMapper.js";
import { MetricsPanel } from "./metrics/metricsPanel.js";
import { InfoPanel } from "./ui/infoPanel.js";
import { UIManager } from "./ui/UIManager.js";

const SOURCE_TYPES = {
	LOCAL: "local",
	GITHUB: "github",
};

export class AppController {
	constructor() {
		this.state = new AppState();
		this.ui = new UIManager();
		this.infoPanel = new InfoPanel(this.ui.dom.infoPanel);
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
		this.ui.toggleSourceView();
		this.ui.setUIState("empty");
	}

	_setupEventListeners() {
		this._bindSourceEvents();
		this._bindAnalyzeEvents();
		this._bindGraphEvents();
		this._bindAiEvents();
	}

	_bindSourceEvents() {
		const d = this.ui.dom;
		d.typeLocal.addEventListener("change", () => this.ui.toggleSourceView());
		d.typeGithub.addEventListener("change", () => this.ui.toggleSourceView());
		d.browseBtn.addEventListener("click", () => this._handleBrowseClick());
	}

	_bindAnalyzeEvents() {
		const d = this.ui.dom;
		d.uploadForm.addEventListener("submit", (event) =>
			this._handleAnalyzeSubmit(event),
		);
		d.downloadBtn.addEventListener("click", () => this._downloadJson());
	}

	_bindGraphEvents() {
		const d = this.ui.dom;
		d.rootModuleSelect.addEventListener("change", () =>
			this._markRenderDirty(),
		);
		d.viewModeSelect.addEventListener("change", (event) =>
			this._handlePresetChange(event),
		);
		d.btnRenderGraph.addEventListener("click", () =>
			this._handleRenderRequest(),
		);
		this._graphToggleElements().forEach((toggle) => {
			toggle.addEventListener("change", () => this._handleToggleChange());
		});
	}

	_bindAiEvents() {
		this.ui.dom.useAiToggle.addEventListener("change", (event) => {
			this.ui.dom.aiSettingsContainer.classList.toggle(
				"d-none",
				!event.target.checked,
			);
		});
	}

	async _handleBrowseClick() {
		if (window.pywebview?.api?.select_folder) {
			const folder = await window.pywebview.api.select_folder();
			if (folder) this.ui.dom.pathInput.value = folder;
			return;
		}

		this.ui.setUIState(
			"error",
			"A tallózás csak a desktop alkalmazásban érhető el.",
		);
	}

	async _handleAnalyzeSubmit(event) {
		event.preventDefault();
		if (this.isAnalyzing) return;

		const type = this._selectedSourceType();
		await this._analyzeProject(type, this._selectedSourceValue(type));
	}

	_handlePresetChange(event) {
		const presetVal = event.target.value;
		if (presetVal !== "CUSTOM") this._applyPreset(presetVal);
		this._markRenderDirty();
	}

	_handleToggleChange() {
		if (this.isSyncing) return;
		this._enforceToggleConstraints();
		this._checkCustomState();
		this._markRenderDirty();
	}

	async _loadDefaultExcludes() {
		try {
			const response = await fetch("/default-excludes");
			const data = await response.json();
			if (Array.isArray(data.excludes)) {
				this.ui.dom.defaultExcludesArea.value = data.excludes.join(", ");
			}
		} catch (error) {
			console.error(
				"Nem sikerült betölteni az alapértelmezett kizárásokat:",
				error,
			);
		}
	}

	async _handleRenderRequest() {
		if (!this.state.allElements.length || this.isAnalyzing) return;

		this._setRenderBusy(true);
		await waitForUiRefresh();

		try {
			await this._updateGraph();
		} finally {
			this._setRenderBusy(false);
		}
	}

	async _analyzeProject(sourceType, sourcePath) {
		this._startAnalysis();

		try {
			this.ui.setUIState("loading", "Analyzing");
			this.ui.updateProgress(0, "Connecting...");

			const payload = this._buildAnalyzePayload(sourceType, sourcePath);
			await streamAnalyze(payload, (data) => this._handleStreamEvent(data));
		} catch (error) {
			console.error("Analysis failed:", error);
			this.ui.setUIState(
				"error",
				error.message || "Ismeretlen hiba",
				error.details || "",
			);
		} finally {
			this._finishAnalysis();
		}
	}

	_startAnalysis() {
		this.isAnalyzing = true;
		this.state.reset();
		this.ui.setAnalyzingState(true);
	}

	_finishAnalysis() {
		this.isAnalyzing = false;
		this.ui.setAnalyzingState(false);
		if (this.state.allElements && this.state.allElements.length > 0) {
			this.ui.dom.downloadBtn.disabled = false;
		}
	}

	async _handleStreamEvent(data) {
		if (data.type === "progress") {
			this.ui.updateProgress(data.progress, data.message);
			return;
		}

		if (data.type === "metrics") {
			this.state.setMetricsRaw(data.data);
			this._renderMetricsIfPossible();
			return;
		}

		if (data.type === "result_chunk") {
			this._appendResultChunk(data);
			return;
		}

		if (data.type === "result" || data.type === "result_done") {
			await this._handleResultEvent(data);
		}
	}

	_appendResultChunk(data) {
		this.state.appendElements(data.data.elements || data.data);
		this.ui.updateProgress(
			85,
			`Receiving files... (${this.state.allElements.length} elements)`,
		);
	}

	async _handleResultEvent(data) {
		if (data.type === "result") {
			this.state.setElements(data.data.elements || data.data);
		}

		if (this.state.allElements.length === 0) {
			throw new Error("Az elemzés sikeres volt, de nem található kód elem.");
		}

		await this._prepareResultView();
	}

	async _prepareResultView() {
		this.ui.updateProgress(90, "Preparing graph data...");
		this._populateModuleDropdown();
		this._applyPreset("ALL");
		this.ui.dom.viewModeSelect.value = "ALL";

		if (this.state.allElements.length > ELEMENT_THRESHOLD) {
			this._applyPerformanceLimits();
		}

		this.ui.dom.downloadBtn.disabled = false;
		this.ui.updateProgress(95, "Rendering graph layout...");
		await this._updateGraph();
		this._renderMetricsIfPossible();
		this.ui.updateProgress(100, "Rendering complete");
		setTimeout(() => this.ui.setUIState("graph"), 250);
	}

	_applyPerformanceLimits() {
		const d = this.ui.dom;
		PERFORMANCE_LIMIT_TOGGLES.forEach((key) => {
			d[key].checked = false;
		});
		this._checkCustomState();
	}

	_buildAnalyzePayload(sourceType, sourcePath) {
		const d = this.ui.dom;
		return {
			type: sourceType,
			path: sourcePath,
			include: parseCsvInput(d.includeInput),
			exclude: uniqueItems([
				...parseCsvInput(d.defaultExcludesArea),
				...parseCsvInput(d.excludeInput),
			]),
			use_ai: d.useAiToggle.checked,
			ai_provider: d.aiProvider.value,
			ai_model: d.aiModel.value,
			ai_api_key: d.aiApiKey.value,
		};
	}

	_populateModuleDropdown() {
		const select = this.ui.dom.rootModuleSelect;
		select.innerHTML = '<option value="ALL">Teljes rendszer</option>';
		this._moduleElements().forEach((mod) => {
			select.appendChild(moduleOption(mod));
		});
	}

	_moduleElements() {
		return this.state.allElements
			.filter((el) => !el.data.source && el.data.type === "module")
			.sort((a, b) => (a.data.label || "").localeCompare(b.data.label || ""));
	}

	_currentToggles() {
		const d = this.ui.dom;
		return {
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
	}

	_applyPreset(presetKey) {
		this.isSyncing = true;
		const toggles = (PRESETS[presetKey] || PRESETS.ALL).toggles;
		Object.entries(TOGGLE_KEYS).forEach(([toggleKey, domKey]) => {
			this.ui.dom[domKey].checked = !!toggles[toggleKey];
		});
		this.isSyncing = false;
	}

	_enforceToggleConstraints() {
		this.isSyncing = true;
		const d = this.ui.dom;

		if (
			d.tglEdgeImport.checked &&
			!d.tglNodeModule.checked &&
			!d.tglNodeExt.checked
		) {
			d.tglNodeModule.checked = true;
			d.tglNodeExt.checked = true;
		}

		if (
			d.tglEdgeInherit.checked &&
			!d.tglNodeClass.checked &&
			!d.tglNodeExt.checked
		) {
			d.tglNodeClass.checked = true;
			d.tglNodeExt.checked = true;
		}

		if (
			(d.tglEdgeCall.checked || d.tglEdgeRef.checked || d.tglEdgeAi.checked) &&
			!d.tglNodeFunc.checked &&
			!d.tglNodeClass.checked &&
			!d.tglNodeModule.checked
		) {
			d.tglNodeFunc.checked = true;
		}

		if (
			!d.tglNodeModule.checked &&
			!d.tglNodeClass.checked &&
			!d.tglNodeFunc.checked &&
			!d.tglNodeAttr.checked &&
			!d.tglNodeExt.checked
		) {
			d.tglNodeModule.checked = true;
		}

		this.isSyncing = false;
	}

	_checkCustomState() {
		const current = this._presetComparableToggles();
		let matched = "CUSTOM";

		for (const p of Object.values(PRESETS)) {
			if (samePresetToggles(p.toggles, current)) {
				matched = p.id;
				break;
			}
		}
		this.ui.dom.viewModeSelect.value = matched;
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

	async _updateGraph() {
		if (!this.state.allElements.length) return;

		await waitForUiRefresh();

		const filter = new GraphFilter(this.state.allElements);
		const processed = filter.process({
			rootModuleId: this.ui.dom.rootModuleSelect.value || "ALL",
			toggles: this._currentToggles(),
			presetKey: this.ui.dom.viewModeSelect.value || "ALL",
		});

		await waitForUiRefresh();

		await this.graphManager.render(processed);
		this._restoreGraphHighlight();
	}

	_restoreGraphHighlight() {
		if (!this.state.activeHighlight) return;
		this.graphManager.highlightSelection(this.state.activeHighlight, {
			fit: false,
		});
	}

	_renderMetricsIfPossible() {
		if (!this.state.metricsRaw || !this.state.allElements.length) return;
		const model = createMetricsViewModel(
			this.state.metricsRaw,
			this.state.allElements,
		);
		this.metricsPanel.render(model);
	}

	_handleHighlight(selectionOrIds, label = "Kijelölés") {
		const selection = Array.isArray(selectionOrIds)
			? {
					nodeIds: selectionOrIds.map(String),
					edgeSpecs: [],
					includeEdgesBetweenNodes: false,
				}
			: normalizeHighlightSelection(selectionOrIds);

		if (!selection) {
			this._clearHighlight();
			return;
		}

		this.state.setActiveHighlight(selection);
		this._updateHighlightBadge(
			label,
			this.graphManager.highlightSelection(selection, { fit: false }),
		);
	}

	_updateHighlightBadge(label, res) {
		const badge = this.ui.dom.activeHighlightBadge;
		if (res.visibleNodeIds.length > 0 || res.visibleEdgeIds.length > 0) {
			badge.textContent = `${label}: ${res.visibleNodeIds.length} csomópont, ${res.visibleEdgeIds.length} él látható`;
		} else {
			badge.textContent = `${label}: nincs látható elem a jelenlegi szűrés mellett`;
		}
		badge.classList.remove("d-none");
	}

	_clearHighlight() {
		this.state.setActiveHighlight(null);
		this.graphManager.clearHighlights();
		this.ui.dom.activeHighlightBadge.classList.add("d-none");
	}

	async _downloadJson() {
		if (!this.state.allElements.length) return;
		const data = JSON.stringify(this.state.allElements, null, 2);
		if (window.pywebview?.api?.save_graph_json) {
			await window.pywebview.api.save_graph_json(data);
		} else {
			alert("A mentés csak a desktop alkalmazásban érhető el.");
		}
	}

	_graphToggleElements() {
		return Object.values(TOGGLE_KEYS).map((key) => this.ui.dom[key]);
	}

	_markRenderDirty() {
		this.ui.dom.btnRenderGraph.classList.add("btn-warning");
	}

	_setRenderBusy(isBusy) {
		const d = this.ui.dom;
		d.renderOverlay.classList.toggle("d-none", !isBusy);
		d.renderOverlay.classList.toggle("d-flex", isBusy);
		d.btnRenderGraph.classList.toggle("btn-warning", false);
		d.btnRenderGraph.disabled = isBusy;
	}

	_selectedSourceType() {
		return this.ui.dom.typeLocal.checked
			? SOURCE_TYPES.LOCAL
			: SOURCE_TYPES.GITHUB;
	}

	_selectedSourceValue(sourceType) {
		return sourceType === SOURCE_TYPES.LOCAL
			? this.ui.dom.pathInput.value
			: this.ui.dom.githubInput.value;
	}
}

function parseCsvInput(el) {
	return el?.value
		? el.value
				.split(",")
				.map((item) => item.trim())
				.filter(Boolean)
		: [];
}

function uniqueItems(items) {
	return [...new Set(items)];
}

function moduleOption(mod) {
	const opt = document.createElement("option");
	opt.value = mod.data.id;
	opt.textContent = `📦 ${mod.data.label}`;
	return opt;
}

function samePresetToggles(a, b) {
	return Object.keys(TOGGLE_KEYS).every((key) => a[key] === b[key]);
}

function waitForUiRefresh() {
	return new Promise((resolve) => setTimeout(resolve, 50));
}
