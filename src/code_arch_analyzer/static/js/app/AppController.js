import { streamAnalyze } from "../api/analyzeApi.js";
import { GraphFilter } from "../graph/GraphFilter.js";
import { GraphManager } from "../graph/GraphManager.js";
import { normalizeHighlightSelection } from "../graph/highlightSelection.js";
import { MetricsPanel } from "../metrics/MetricsPanel.js";
import { createMetricsViewModel } from "../metrics/viewModel.js";
import { AppState } from "../state/appState.js";
import { ELEMENT_THRESHOLD, PRESETS } from "./configShared.js";
import { UIManager } from "./UIManager.js";

export class AppController {
	constructor() {
		this.state = new AppState();
		this.ui = new UIManager();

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
		// Forrás típus váltás
		this.ui.dom.typeLocal.addEventListener("change", () =>
			this.ui.toggleSourceView(),
		);
		this.ui.dom.typeGithub.addEventListener("change", () =>
			this.ui.toggleSourceView(),
		);

		// Modul szűrés - ez azonnali, mert általában gyors
		this.ui.dom.rootModuleSelect.addEventListener("change", () =>
			this._handleRenderRequest(),
		);

		// Tallózás (Desktop app esetén)
		this.ui.dom.browseBtn.addEventListener("click", async () => {
			if (window.pywebview?.api?.select_folder) {
				const folder = await window.pywebview.api.select_folder();
				if (folder) this.ui.dom.pathInput.value = folder;
			} else {
				this.ui.setUIState(
					"error",
					"A tallózás csak a desktop alkalmazásban érhető el.",
				);
			}
		});

		// Elemzés indítása
		this.ui.dom.uploadForm.addEventListener("submit", async (event) => {
			event.preventDefault();
			if (this.isAnalyzing) return;
			const type = this.ui.dom.typeLocal.checked ? "local" : "github";
			const pathOrUrl =
				type === "local"
					? this.ui.dom.pathInput.value
					: this.ui.dom.githubInput.value;
			await this._analyzeProject(type, pathOrUrl);
		});

		this.ui.dom.downloadBtn.addEventListener("click", () =>
			this._downloadJson(),
		);

		// Preset választás
		this.ui.dom.viewModeSelect.addEventListener("change", (event) => {
			const presetVal = event.target.value;
			if (presetVal !== "CUSTOM") {
				this._applyPreset(presetVal);
			}
			this.ui.dom.btnRenderGraph.classList.add("btn-warning");
		});

		// Kapcsolók (Toggles) eseménykezelése
		const allToggles = [
			this.ui.dom.tglNodeModule,
			this.ui.dom.tglNodeClass,
			this.ui.dom.tglNodeFunc,
			this.ui.dom.tglNodeAttr,
			this.ui.dom.tglNodeExt,
			this.ui.dom.tglEdgeContains,
			this.ui.dom.tglEdgeImport,
			this.ui.dom.tglEdgeInherit,
			this.ui.dom.tglEdgeCall,
			this.ui.dom.tglEdgeRef,
			this.ui.dom.tglEdgeAi,
		];

		allToggles.forEach((toggle) => {
			toggle.addEventListener("change", () => {
				if (this.isSyncing) return;
				this._enforceToggleConstraints();
				this._checkCustomState();
				// Jelezzük, hogy változás történt, amit még nem rendereltünk le
				this.ui.dom.btnRenderGraph.classList.add("btn-warning");
			});
		});

		// Manuális renderelés gomb
		this.ui.dom.btnRenderGraph.addEventListener("click", () =>
			this._handleRenderRequest(),
		);

		// AI beállítások megjelenítése
		this.ui.dom.useAiToggle.addEventListener("change", (event) => {
			this.ui.dom.aiSettingsContainer.classList.toggle(
				"d-none",
				!event.target.checked,
			);
		});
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

		this.ui.dom.renderOverlay.classList.remove("d-none");
		this.ui.dom.renderOverlay.classList.add("d-flex");
		this.ui.dom.btnRenderGraph.classList.remove("btn-warning");
		this.ui.dom.btnRenderGraph.disabled = true;

		// Rövid várakozás, hogy a UI frissülhessen
		await new Promise((resolve) => setTimeout(resolve, 50));

		try {
			await this._updateGraph();
		} finally {
			this.ui.dom.renderOverlay.classList.add("d-none");
			this.ui.dom.renderOverlay.classList.remove("d-flex");
			this.ui.dom.btnRenderGraph.disabled = false;
		}
	}

	async _analyzeProject(sourceType, sourcePath) {
		this.isAnalyzing = true;
		this.state.reset();
		this.ui.setAnalyzingState(true);

		try {
			this.ui.setUIState("loading", "Kapcsolódás a szerverhez...");
			this.ui.updateProgress(0, "Kapcsolódás...");

			const payload = this._buildAnalyzePayload(sourceType, sourcePath);

			await streamAnalyze(payload, async (data) => {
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
					this.state.appendElements(data.data.elements || data.data);
					this.ui.updateProgress(
						85,
						`Adatok letöltése... (${this.state.allElements.length} elem)`,
					);
					return;
				}

				if (data.type === "result" || data.type === "result_done") {
					if (data.type === "result") {
						this.state.setElements(data.data.elements || data.data);
					}

					if (this.state.allElements.length === 0) {
						throw new Error(
							"Az elemzés sikeres volt, de nem található kód elem.",
						);
					}

					this.ui.updateProgress(90, "Gráf előkészítése...");
					this._populateModuleDropdown();
					this._applyPreset("ALL");
					this.ui.dom.viewModeSelect.value = "ALL";

					// Automatikus szűrés nagyon nagy projekteknél
					if (this.state.allElements.length > ELEMENT_THRESHOLD) {
						this._applyPerformanceLimits();
					}

					this.ui.dom.downloadBtn.disabled = false;
					this.ui.updateProgress(95, "Renderelés...");
					await this._updateGraph();
					this._renderMetricsIfPossible();
					this.ui.updateProgress(100, "Kész");
					setTimeout(() => this.ui.setUIState("graph"), 250);
				}
			});
		} catch (error) {
			console.error("Analysis failed:", error);
			this.ui.setUIState(
				"error",
				error.message || "Ismeretlen hiba",
				error.details || "",
			);
		} finally {
			this.isAnalyzing = false;
			this.ui.setAnalyzingState(false);
			this.ui.updateProgress(0, "");
			if (this.state.allElements && this.state.allElements.length > 0) {
				this.ui.dom.downloadBtn.disabled = false;
			}
		}
	}

	_applyPerformanceLimits() {
		this.ui.dom.tglNodeAttr.checked = false;
		this.ui.dom.tglNodeFunc.checked = false;
		this.ui.dom.tglNodeClass.checked = false;
		this.ui.dom.tglEdgeInherit.checked = false;
		this.ui.dom.tglEdgeCall.checked = false;
		this.ui.dom.tglEdgeRef.checked = false;
		this.ui.dom.tglEdgeAi.checked = false;
		this.ui.dom.tglNodeExt.checked = false;
		this._checkCustomState();
	}

	_buildAnalyzePayload(sourceType, sourcePath) {
		const parseInput = (el) =>
			el?.value
				? el.value
						.split(",")
						.map((i) => i.trim())
						.filter(Boolean)
				: [];

		return {
			type: sourceType,
			path: sourcePath,
			include: parseInput(this.ui.dom.includeInput),
			exclude: [
				...new Set([
					...parseInput(this.ui.dom.defaultExcludesArea),
					...parseInput(this.ui.dom.excludeInput),
				]),
			],
			use_ai: this.ui.dom.useAiToggle.checked,
			ai_provider: this.ui.dom.aiProvider.value,
			ai_model: this.ui.dom.aiModel.value,
			ai_api_key: this.ui.dom.aiApiKey.value,
		};
	}

	_populateModuleDropdown() {
		this.ui.dom.rootModuleSelect.innerHTML =
			'<option value="ALL">Teljes rendszer</option>';
		const modules = this.state.allElements
			.filter((el) => !el.data.source && el.data.type === "module")
			.sort((a, b) => (a.data.label || "").localeCompare(b.data.label || ""));

		modules.forEach((mod) => {
			const opt = document.createElement("option");
			opt.value = mod.data.id;
			opt.textContent = `📦 ${mod.data.label}`;
			this.ui.dom.rootModuleSelect.appendChild(opt);
		});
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
		const preset = PRESETS[presetKey] || PRESETS.ALL;
		const t = preset.toggles;
		const d = this.ui.dom;

		d.tglNodeModule.checked = !!t.m;
		d.tglNodeClass.checked = !!t.c;
		d.tglNodeFunc.checked = !!t.f;
		d.tglNodeAttr.checked = !!t.a;
		d.tglNodeExt.checked = !!t.x;
		d.tglEdgeContains.checked = !!t.eCon;
		d.tglEdgeImport.checked = !!t.eImp;
		d.tglEdgeInherit.checked = !!t.eInh;
		d.tglEdgeCall.checked = !!t.eCal;
		d.tglEdgeRef.checked = !!t.eRef;
		d.tglEdgeAi.checked = !!t.eAi;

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
		const d = this.ui.dom;
		const current = {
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

		let matched = "CUSTOM";
		for (const p of Object.values(PRESETS)) {
			const t = p.toggles;
			if (
				t.m === current.m &&
				t.c === current.c &&
				t.f === current.f &&
				t.a === current.a &&
				t.x === current.x &&
				t.eCon === current.eCon &&
				t.eImp === current.eImp &&
				t.eInh === current.eInh &&
				t.eCal === current.eCal &&
				t.eRef === current.eRef &&
				t.eAi === current.eAi
			) {
				matched = p.id;
				break;
			}
		}
		this.ui.dom.viewModeSelect.value = matched;
	}

	async _updateGraph() {
		if (!this.state.allElements.length) return;

		const filter = new GraphFilter(this.state.allElements);
		const processed = filter.process({
			rootModuleId: this.ui.dom.rootModuleSelect.value || "ALL",
			toggles: this._currentToggles(),
			presetKey: this.ui.dom.viewModeSelect.value || "ALL",
		});

		await this.graphManager.render(processed);

		if (this.state.activeHighlight) {
			this.graphManager.highlightSelection(this.state.activeHighlight, {
				fit: false,
			});
		}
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
		const res = this.graphManager.highlightSelection(selection, { fit: false });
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
}
