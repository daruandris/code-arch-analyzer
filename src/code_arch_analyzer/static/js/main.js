import { GraphManager } from './graph.js';
import { GraphFilter } from './graphFilter.js';
import { ELEMENT_TRESHOLD, TYPES, PRESETS } from './config.js';

class App {
    constructor() {
        this.allElements = [];
        this.graphManager = null;
        this.isSyncing = false;
        this.isAnalyzing = false;

        this.ui = {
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
            
            emptyState: document.querySelector("#emptyState"),
            loadingState: document.querySelector("#loadingState"),
            loadingText: document.querySelector("#loadingText"),
            errorState: document.querySelector("#errorState"),
            errorText: document.querySelector("#errorText"),
            mainContentArea: document.querySelector("#mainContentArea"),
            
            advancedGraphControls: document.querySelector("#advancedGraphControls"),
            nodeControls: document.querySelector("#nodeControls"),
            edgeControls: document.querySelector("#edgeControls"),

            rootModuleSelect: document.querySelector("#rootModuleSelect"),
            viewModeSelect: document.querySelector("#viewModeSelect"),
            
            tglNodeModule: document.querySelector("#tglNodeModule"),
            tglNodeClass: document.querySelector("#tglNodeClass"),
            tglNodeFunc: document.querySelector("#tglNodeFunc"),
            tglNodeAttr: document.querySelector("#tglNodeAttr"),
            tglNodeExt: document.querySelector("#tglNodeExt"),
            
            tglEdgeContains: document.querySelector("#tglEdgeContains"),
            tglEdgeImport: document.querySelector("#tglEdgeImport"),
            tglEdgeInherit: document.querySelector("#tglEdgeInherit"),
            tglEdgeCall: document.querySelector("#tglEdgeCall")
        };

        this._init();
    }

    _init() {
        this.graphManager = new GraphManager(this.ui.cyContainer);
        this._setupEventListeners();
        this._loadDefaultExcludes();
        this._toggleSourceView();
        this._setUIState('empty');
    }

    async _loadDefaultExcludes() {
        try {
            const res = await fetch('/default-excludes');
            const data = await res.json();
            if (data.excludes) {
                this.ui.defaultExcludesArea.value = data.excludes.join(', ');
            }
        } catch (error) {
            console.error("Nem sikerült betölteni az exclude listát:", error);
        }
    }

    _toggleSourceView() {
        if (this.ui.typeLocal.checked) {
            this.ui.localContainer.classList.remove('d-none');
            this.ui.githubContainer.classList.add('d-none');
            this.ui.pathInput.required = true;
            this.ui.githubInput.required = false;
        } else if (this.ui.typeGithub) {
            this.ui.localContainer.classList.add('d-none');
            this.ui.githubContainer.classList.remove('d-none');
            this.ui.pathInput.required = false;
            this.ui.githubInput.required = true;
        }
    }

    _setUIState(state, message = "", details = "") {
        [this.ui.emptyState, this.ui.loadingState, this.ui.errorState, this.ui.mainContentArea, 
         this.ui.advancedGraphControls, this.ui.nodeControls, this.ui.edgeControls]
            .forEach(el => el.classList.add('d-none'));

        if (state === 'empty') {
            this.ui.emptyState.classList.remove('d-none');
        } else if (state === 'loading') {
            this.ui.loadingState.classList.remove('d-none');
            this.ui.loadingText.innerText = message || "Betöltés...";
        } else if (state === 'error') {
            this.ui.errorState.classList.remove('d-none');
            this.ui.errorText.innerText = message;
            const detailsContainer = document.querySelector("#errorDetailsContainer");
            const detailsEl = document.querySelector("#errorDetails");
            
            if (details) {
                detailsEl.innerText = details;
                detailsContainer.classList.remove('d-none');
            } else {
                detailsContainer.classList.add('d-none');
            }
        } else if (state === 'graph' || state === 'main') {
            this.ui.mainContentArea.classList.remove('d-none');
            this.ui.mainContentArea.classList.add('d-flex');
            this.ui.advancedGraphControls.classList.remove('d-none');
            this.ui.nodeControls.classList.remove('d-none');
            this.ui.edgeControls.classList.remove('d-none');
        }
    }

    _setupEventListeners() {
        this.ui.typeLocal.addEventListener('change', () => this._toggleSourceView());
        this.ui.typeGithub.addEventListener('change', () => this._toggleSourceView());
        
        this.ui.browseBtn.addEventListener('click', async () => {
            if (window.pywebview && window.pywebview.api && window.pywebview.api.select_folder) {
                const folder = await window.pywebview.api.select_folder();
                if (folder) this.ui.pathInput.value = folder;
            } else {
                this._setUIState("error", "A tallózás csak az asztali alkalmazásban működik.")
            }
        });

        this.ui.uploadForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            if (this.isAnalyzing) return; 
            const type = this.ui.typeLocal.checked ? 'local' : 'github';
            const pathOrUrl = type === 'local' ? this.ui.pathInput.value : this.ui.githubInput.value;
            await this._analyzeProject(type, pathOrUrl);
        });

        this.ui.downloadBtn.addEventListener('click', () => this._downloadJson());

        this.ui.viewModeSelect.addEventListener('change', (e) => {
            const presetVal = e.target.value;
            if (presetVal === "CUSTOM") return;
            this._applyPreset(presetVal);
            this._updateGraph();
        });

        this.ui.rootModuleSelect.addEventListener('change', () => this._updateGraph());

        const allToggles = [
            this.ui.tglNodeModule, this.ui.tglNodeClass, this.ui.tglNodeFunc, 
            this.ui.tglNodeAttr, this.ui.tglNodeExt, this.ui.tglEdgeContains, 
            this.ui.tglEdgeImport, this.ui.tglEdgeInherit, this.ui.tglEdgeCall
        ];

        allToggles.forEach(toggle => {
            toggle.addEventListener('change', () => {
                if (this.isSyncing) return;
                this._checkCustomState();
                this._updateGraph();
            });
        });

        this.ui.useAiToggle.addEventListener('change', (e) => {
            if (e.target.checked) {
                this.ui.aiSettingsContainer.classList.remove('d-none');
            } else {
                this.ui.aiSettingsContainer.classList.add('d-none');
            }
        });
    }

    _applyPreset(presetKey) {
        this.isSyncing = true;
        const p = PRESETS[presetKey];
        if (p) {
            this.ui.tglNodeModule.checked = !!p.m;
            this.ui.tglNodeClass.checked = !!p.c;
            this.ui.tglNodeFunc.checked = !!p.f;
            this.ui.tglNodeAttr.checked = !!p.a;
            this.ui.tglNodeExt.checked = !!p.x;
            
            this.ui.tglEdgeContains.checked = !!p.eCon;
            this.ui.tglEdgeImport.checked = !!p.eImp;
            this.ui.tglEdgeInherit.checked = !!p.eInh;
            this.ui.tglEdgeCall.checked = !!p.eCal;
        }
        this.isSyncing = false;
    }

    _checkCustomState() {
        const current = {
            m: this.ui.tglNodeModule.checked ? 1:0,
            c: this.ui.tglNodeClass.checked ? 1:0,
            f: this.ui.tglNodeFunc.checked ? 1:0,
            a: this.ui.tglNodeAttr.checked ? 1:0,
            x: this.ui.tglNodeExt.checked ? 1:0,
            eCon: this.ui.tglEdgeContains.checked ? 1:0,
            eImp: this.ui.tglEdgeImport.checked ? 1:0,
            eInh: this.ui.tglEdgeInherit.checked ? 1:0,
            eCal: this.ui.tglEdgeCall.checked ? 1:0
        };

        let matchedPreset = "CUSTOM";
        for (const [key, p] of Object.entries(PRESETS)) {
            if (p.m === current.m && p.c === current.c && p.f === current.f && 
                p.a === current.a && p.x === current.x && p.eCon === current.eCon && 
                p.eImp === current.eImp && p.eInh === current.eInh && p.eCal === current.eCal) {
                matchedPreset = key;
                break;
            }
        }
        this.ui.viewModeSelect.value = matchedPreset;
    }

    _populateModuleDropdown() {
        this.ui.rootModuleSelect.innerHTML = '<option value="ALL">Teljes rendszer</option>';

        const nodes = this.allElements.filter(el => !el.data.source);
        
        const modules = nodes.filter(n => n.data.type === 'module');
        
        modules.sort((a, b) => (a.data.label || "").localeCompare(b.data.label || ""));

        modules.forEach(mod => {
            const opt = document.createElement('option');
            opt.value = mod.data.id;
            const prefix = mod.data.type === 'extmodule' ? "🌐 " : "📦 ";
            opt.textContent = `${prefix}${mod.data.label}`;
            this.ui.rootModuleSelect.appendChild(opt);
        });
    }

    async _analyzeProject(sourceType, sourcePath) {
        if (this.isAnalyzing) return;
        this.isAnalyzing = true;
        this.allElements = []; 
        const submitBtn = this.ui.uploadForm.querySelector('button[type="submit"]');
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerText = "Elemzés folyamatban...";
        }
        try {
            this._setUIState('loading');
            this._updateProgress(0, "Kapcsolódás a szerverhez...");
            
            const parseInput = (inputEle) => {
                if (!inputEle || !inputEle.value) return [];
                return inputEle.value.split(',').map(s => s.trim()).filter(Boolean);
            };

            const includes = parseInput(this.ui.includeInput);
            const customExcludes = parseInput(this.ui.excludeInput);
            const defaultExcludes = parseInput(this.ui.defaultExcludesArea);
            const excludes = [...new Set([...defaultExcludes, ...customExcludes])];
            
            // Lekérés (Fetch) a Stream API-hoz
            const res = await fetch('/analyze', {
                method: 'POST',
                headers: {'Content-type': 'application/json'},
                body: JSON.stringify({ 
                    type: sourceType, 
                    path: sourcePath, 
                    include: includes, 
                    exclude: excludes, 
                    use_ai: this.ui.useAiToggle.checked,
                    ai_provider: this.ui.aiProvider.value,
                    ai_model: this.ui.aiModel.value,
                    ai_api_key: this.ui.aiApiKey.value })
            });

            if (!res.ok) {
                const errorData = await res.json().catch(() => ({}));
                throw new Error(errorData.error || "Hálózati hiba a kérés során.");
            }

            // Stream Olvasó beállítása
            const reader = res.body.getReader();
            const decoder = new TextDecoder();
            let buffer = "";

            while (true) {
                const { value, done } = await reader.read();
                if (value) {
                    buffer += decoder.decode(value, { stream: true });
                    const lines = buffer.split("\n");
                    buffer = lines.pop(); // Az utolsó, még esetleg befejezetlen sort megtartjuk

                    for (const line of lines) {
                        if (!line.trim()) continue;
                        const data = JSON.parse(line);

                        if (data.type === "progress") {
                            this._updateProgress(data.progress, data.message);
                        } 
                        else if (data.type === "error") {
                            const err = new Error(data.message);
                            err.details = data.details || "";
                            throw err;
                        } 
                        else if (data.type === "metrics") {
                            this._renderGlobalMetrics(data.data);
                        }
                        else if (data.type === "result_chunk") {
                            // 1. CHUNKOK GYŰJTÉSE
                            const chunkElements = data.data.elements || data.data;
                            
                            // Spread operátorral gyorsan a memóriába fűzzük (a backend 2000-es batch mérete itt biztonságos)
                            this.allElements.push(...chunkElements);
                            
                            // Opcionális: Szép UI visszajelzés streamelés közben
                            this._updateProgress(85, `Gráf adatainak letöltése... (${this.allElements.length} elem eddig)`);
                        }
                        else if (data.type === "result_done" || data.type === "result") {
                            // 2. FELDOLGOZÁS ÉS RENDERELÉS A VÉGÉN
                            // (A "result" típust meghagytuk a visszamenőleges kompatibilitás miatt)
                            if (data.type === "result") {
                                this.allElements = data.data.elements || data.data;
                            }

                            if (this.allElements.length === 0) {
                                throw new Error("Az elemzés sikeres, de nem található kód a megadott mappában/szűrőkkel.");
                            }

                            // 85-100% Kliens oldali generálás fázisa
                            this._updateProgress(90, "Adatok feldolgozása kliens oldalon...");
                            this._populateModuleDropdown();
                            this._applyPreset("ALL"); 
                            this.ui.viewModeSelect.value = "ALL";

                            // Nagyon hasznos funkció, amit beépítettél! Automatikus egyszerűsítés nagy gráfoknál.
                            if (this.allElements.length > ELEMENT_TRESHOLD) {
                                this.ui.tglNodeAttr.checked = false;
                                this.ui.tglEdgeCall.checked = false;
                                this.ui.tglNodeExt.checked = false;
                                this.ui.tglNodeFunc.checked = false;
                                this.ui.tglNodeClass.checked = false;
                                this.ui.tglEdgeInherit.checked = false;
                                this._checkCustomState();
                            }
                            this.ui.downloadBtn.disabled = false;
                            
                            this._updateProgress(95, "Cytoscape layout kiszámítása (ez nagy gráfoknál időt vehet igénybe)...");
                            
                            // Itt fut le a GraphFilter és a render
                            await this._updateGraph();
                            
                            this._updateProgress(100, "Kész!");
                            setTimeout(() => {
                                this._setUIState('graph');
                            }, 400);
                        }
                    }
                }
                if (done) break;
            }

        } catch (error) {
            console.error(error);
            this._setUIState('error', error.message, error.details);
            this.ui.downloadBtn.disabled = true;
        }
        finally {
            this.isAnalyzing = false;
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerText = "Elemzés indítása";
            }
        }
    }

    async _updateGraph() {
        const toggles = {
            nodes: {
                module: this.ui.tglNodeModule.checked,
                class: this.ui.tglNodeClass.checked,
                func: this.ui.tglNodeFunc.checked,
                attr: this.ui.tglNodeAttr.checked,
                ext: this.ui.tglNodeExt.checked
            },
            edges: {
                contains: this.ui.tglEdgeContains.checked,
                imports: this.ui.tglEdgeImport.checked,
                inherits: this.ui.tglEdgeInherit.checked,
                calls: this.ui.tglEdgeCall.checked
            }
        };

        const config = {
            rootModuleId: this.ui.rootModuleSelect.value || "ALL",
            toggles: toggles
        };

        const filter = new GraphFilter(this.allElements);
        const processedElements = filter.process(config);
        
        await this.graphManager.render(processedElements);
    }

    async _downloadJson() {
        if (!this.allElements || this.allElements.length === 0) return;
        const dataStr = JSON.stringify(this.allElements, null, 2);
        if (window.pywebview && window.pywebview.api && window.pywebview.api.save_graph_json) {            
            await window.pywebview.api.save_graph_json(dataStr);
        } else {
            this._setUIState("error", "A fájl mentése csak az asztali alkalmazásban (PyWebview) működik.");
        }
    }

    _updateProgress(percent, message) {
        const bar = document.querySelector("#analyzeProgressBar");
        const subText = document.querySelector("#loadingSubText");
        const titleText = document.querySelector("#loadingText");

        if (bar) {
            bar.style.width = `${percent}%`;
            bar.innerText = `${percent}%`;
            
            // Színváltás fázisonként, hogy még jobban nézzen ki
            bar.className = `progress-bar progress-bar-striped progress-bar-animated ${percent >= 85 ? 'bg-success' : 'bg-primary'}`;
        }
        
        if (subText) subText.innerText = message;
        
        if (titleText) {
            if (percent < 5) titleText.innerText = "Downloading and preparing...";
            else if (percent < 50) titleText.innerText = "Reading and parsing code...";
            else if (percent < 70) titleText.innerText = "Finding relationships...";
            else if (percent <= 85) titleText.innerText = "Metrics and quality analysis...";
            else titleText.innerText = "Arranging and rendering graph...";
        }
    }

    _renderGlobalMetrics(metrics) {
        const container = document.querySelector("#metricsArea");
        if (!container) return;

        let html = `<div class="row g-4" style="font-family: monospace; font-size: 0.9rem;">`;

        // 1. Szoftverminőségi Attribútumok (P1-P7)
        html += `<div class="col-md-12 mb-2">
                    <h6 class="fw-bold text-primary border-bottom pb-2">Quality attributes (P1-P7)</h6>
                    <div class="row">`;
        for (const [key, val] of Object.entries(metrics.attributes || {})) {
            let displayVal = "-";
            let colorClass = "text-muted fw-bold"; // Alapértelmezett, ha null

            if (val !== null && val !== undefined) {
                displayVal = `${val.toFixed(2)}%`;
                colorClass = val >= 80 ? "text-success fw-bold" : (val < 50 ? "text-danger fw-bold" : "text-warning fw-bold");
            }

            html += `<div class="col-md-4 mb-1"><span>${key.replace('_', ' ')}:</span> <span class="${colorClass} float-end">${displayVal}</span></div>`;
        }
        html += `</div></div>`;

        // 2. Alapmetrikák (P_)
        html += `<div class="col-md-6">
                    <h6 class="fw-bold text-secondary border-bottom pb-2">Normalized metrics (P_)</h6>
                    <ul class="list-unstyled">`;
        for (const [key, val] of Object.entries(metrics.percentages || {})) {
            let displayVal = "-";
            let colorClass = "text-muted";

            if (val !== null && val !== undefined) {
                displayVal = `${val.toFixed(2)}%`;
                colorClass = val >= 80 ? "text-success" : (val < 50 ? "text-danger" : "text-warning");
            }

            html += `<li><strong>${key}:</strong> <span class="${colorClass} float-end">${displayVal}</span></li>`;
        }
        html += `</ul></div>`;

        // 3. Szabályok és Antiminták
        html += `<div class="col-md-6">
                    <h6 class="fw-bold text-secondary border-bottom pb-2">Rules and antipatterns</h6>
                    <ul class="list-unstyled">`;
        for (const [rule, passed] of Object.entries(metrics.rules || {})) {
            const icon = passed ? '✅' : '❌';
            const colorClass = passed ? 'text-success' : 'text-danger';
            const statusText = passed ? 'PASSED' : 'VIOLATED';
            html += `<li>${icon} <strong>${rule.replace('Rule_', '')}:</strong> <span class="${colorClass} float-end">${statusText}</span></li>`;
        }
        
        html += `<li class="mt-3 text-muted fw-bold border-bottom mb-1">Global antipatterns:</li>`;
        for (const [ap, data] of Object.entries(metrics.antipatterns || {})) {
            if (ap.startsWith("Global_")) {
                // Biztosítjuk, hogy a risk számként viselkedjen, még ha null is (bár az ap logikánál beállítottuk alapértelmezett 0.0-ra)
                const riskVal = data.risk != null ? data.risk : 0.0;
                const icon = data.violated ? '⚠️' : '✅';
                const colorClass = data.violated ? 'text-danger fw-bold' : 'text-success';
                html += `<li>${icon} <strong>${ap.replace('Global_', '')}:</strong> <span class="${colorClass} float-end">Kockázat: ${(riskVal * 100).toFixed(1)}%</span></li>`;
            }
        }
        
        html += `<li class="mt-3 text-muted fw-bold border-bottom mb-1">Node antipatterns:</li>`;
        for (const [ap, count] of Object.entries(metrics.antipatterns || {})) {
            if (ap.startsWith("Node_")) {
                const colorClass = count > 0 ? 'text-warning fw-bold' : 'text-success';
                html += `<li>🔍 <strong>${ap.replace('Node_', '').replace('_Count', '')}:</strong> <span class="${colorClass} float-end">${count} db</span></li>`;
            }
        }
        html += `</ul></div>`;

        // 4. Büntetések (Penalties)
        html += `<div class="col-md-12 mt-2">
                    <h6 class="fw-bold text-secondary border-bottom pb-2">Global penalties used in the equation</h6>
                    <div class="row">`;
        for (const [key, val] of Object.entries(metrics.penalties || {})) {
            const safeVal = val !== null && val !== undefined ? val : 0.0;
            if (safeVal > 0) {
                html += `<div class="col-md-4 mb-1 text-danger"><span>${key.replace('Metric_', '').replace('Rule_', '')}:</span> <span class="float-end">-${safeVal.toFixed(2)}%</span></div>`;
            } else {
                html += `<div class="col-md-4 mb-1 text-muted"><span>${key.replace('Metric_', '').replace('Rule_', '')}:</span> <span class="float-end">0.00%</span></div>`;
            }
        }
        html += `</div></div>`;

        html += `</div>`;
        container.innerHTML = html;
        container.classList.remove('d-none');
    }
}

document.addEventListener("DOMContentLoaded", () => {
    new App();
});