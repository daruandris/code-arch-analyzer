import { GraphManager } from './graph.js';
import { ELEMENT_TRESHOLD } from './config.js';

class App {
    constructor() {
        this.allElements = [];
        this.graphManager = null;

        this.ui = {
            funcToggle: document.querySelector("#showFunctionsToggle"),
            classToggle: document.querySelector("#showClassesToggle"),
            extToggle: document.querySelector("#showExternalToggle"),
            callsToggle: document.querySelector("#showCallsToggle"),
            attrToggle: document.querySelector("#showAttributesToggle"),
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
            emptyState: document.querySelector("#emptyState"),
            loadingState: document.querySelector("#loadingState"),
            loadingText: document.querySelector("#loadingText"),
            errorState: document.querySelector("#errorState"),
            errorText: document.querySelector("#errorText"),
            graphControls: document.querySelector("#graphControls"),
            mainContentArea: document.querySelector("#mainContentArea")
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
            
            if (data.excludes && this.ui.defaultExcludesArea) {
                this.ui.defaultExcludesArea.value = data.excludes.join(', ');
            }
        } catch (error) {
            console.error("Nem sikerült betölteni az alapértelmezett exclude listát:", error);
        }
    }

    _toggleSourceView() {
        if (this.ui.typeLocal && this.ui.typeLocal.checked) {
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
        // Mindent elrejtünk először (cyContainer helyett a mainContentArea-t rejtjük!)
        [this.ui.emptyState, this.ui.loadingState, this.ui.errorState, this.ui.mainContentArea, this.ui.graphControls]
            .forEach(el => el && el.classList.add('d-none'));

        if (state === 'empty') {
            this.ui.emptyState?.classList.remove('d-none');
        } else if (state === 'loading') {
            this.ui.loadingState?.classList.remove('d-none');
            if (this.ui.loadingText) this.ui.loadingText.innerText = message || "Betöltés...";
        } else if (state === 'error') {
            this.ui.errorState?.classList.remove('d-none');
            if (this.ui.errorText) this.ui.errorText.innerText = message;
            
            const detailsContainer = document.querySelector("#errorDetailsContainer");
            const detailsEl = document.querySelector("#errorDetails");
            
            if (detailsContainer && detailsEl) {
                if (details) {
                    detailsEl.innerText = details;
                    detailsContainer.classList.remove('d-none');
                } else {
                    detailsContainer.classList.add('d-none');
                }
            }
        } else if (state === 'graph' || state === 'main') {
            this.ui.mainContentArea?.classList.remove('d-none');
            this.ui.mainContentArea?.classList.add('d-flex');
            this.ui.graphControls?.classList.remove('d-none');
        }
    }

    _setupEventListeners() {
        const triggerRender = () => this._updateGraph();

        if (this.ui.typeLocal) this.ui.typeLocal.addEventListener('change', () => this._toggleSourceView());
        if (this.ui.typeGithub) this.ui.typeGithub.addEventListener('change', () => this._toggleSourceView());
        
        if (this.ui.browseBtn) {
            this.ui.browseBtn.addEventListener('click', async () => {
                if (window.pywebview && window.pywebview.api && window.pywebview.api.select_folder) {
                    const folder = await window.pywebview.api.select_folder();
                    if (folder) {
                        this.ui.pathInput.value = folder;
                    }
                } else {
                    this._setUIState("error", "A tallózás csak az asztali alkalmazásban működik.")
                }
            });
        }

        if (this.ui.funcToggle) {
            this.ui.funcToggle.addEventListener('change', () => {
                if (this.ui.funcToggle.checked && !this.ui.classToggle.checked) {
                    this.ui.classToggle.checked = true;
                }
                triggerRender();
            });
        }

        if (this.ui.classToggle) {
            this.ui.classToggle.addEventListener('change', () => {
                if (!this.ui.classToggle.checked) {
                    this.ui.funcToggle.checked = false;
                    if (this.ui.attrToggle) this.ui.attrToggle.checked = false;
                }
                triggerRender();
            });
        }

        if (this.ui.attrToggle) this.ui.attrToggle.addEventListener('change', triggerRender);
        if (this.ui.extToggle) this.ui.extToggle.addEventListener('change', triggerRender);
        if (this.ui.callsToggle) this.ui.callsToggle.addEventListener('change', triggerRender);
        
        if (this.ui.uploadForm) {
            this.ui.uploadForm.addEventListener("submit", async (e) => {
                e.preventDefault();
                const type = this.ui.typeLocal.checked ? 'local' : 'github';
                const pathOrUrl = type === 'local' ? this.ui.pathInput.value : this.ui.githubInput.value;
                await this._analyzeProject(type, pathOrUrl);
            });
        }

        if (this.ui.downloadBtn) {
            this.ui.downloadBtn.addEventListener('click', () => this._downloadJson());
        }
    }

    async _analyzeProject(sourceType, sourcePath) {
        try {
            const loadingMsg = sourceType === 'github' ? "GitHub repo letöltése és elemzése folyamatban..." : "Kód elemzése folyamatban...";
            this._setUIState('loading', loadingMsg);
            const parseInput = (inputEle) => {
                if (!inputEle || !inputEle.value) return [];
                return inputEle.value.split(',').map(s => s.trim()).filter(Boolean);
            };

            const includes = parseInput(this.ui.includeInput);
            const customExcludes = parseInput(this.ui.excludeInput);
            const defaultExcludes = parseInput(this.ui.defaultExcludesArea);
            const excludes = [...new Set([...defaultExcludes, ...customExcludes])];
            
            let res;
            try {
                // Külön try-catch a nyers hálózati hibákhoz (pl. nem fut a szerver)
                res = await fetch('/analyze', {
                    method: 'POST',
                    headers: {'Content-type': 'application/json'},
                    body: JSON.stringify({ 
                        type: sourceType,
                        path: sourcePath,
                        include: includes,
                        exclude: excludes
                    })
                });
            } catch (networkError) {
                throw new Error("Hálózati hiba: Nem sikerült kapcsolódni a szerverhez. Ellenőrizd, hogy fut-e az alkalmazás!");
            }

            const result = await res.json();
            
            if (!res.ok) {
                // Csomagoljuk be az emberi és technikai hibaüzenetet egy Error objektumba
                const err = new Error(result.error || "Ismeretlen API hiba történt");
                err.details = result.details || ""; 
                throw err;
            }

            this.allElements = result.elements || result;
            
            if (this.allElements.length === 0) {
                throw new Error("Az elemzés sikeres, de nem található kód a megadott mappában/szűrőkkel.");
            }

            if (this.allElements.length > ELEMENT_TRESHOLD) {
                if (this.ui.attrToggle) this.ui.attrToggle.checked = false;
                if (this.ui.callsToggle) this.ui.callsToggle.checked = false;
            }
            if (this.ui.downloadBtn) this.ui.downloadBtn.disabled = false;
            this._setUIState('loading', "Gráf elrendezése és kirajzolása (ez nagy projekteknél beletelhet egy kis időbe)...");
            
            await this._updateGraph();
            this._setUIState('graph');

        } catch (error) {
            console.error(error);
            this._setUIState('error', error.message, error.details);
            if (this.ui.downloadBtn) this.ui.downloadBtn.disabled = true;
        }
    }

    async _updateGraph() {
        const toggles = {
            showFunctions: this.ui.funcToggle?.checked ?? true,
            showClasses: this.ui.classToggle?.checked ?? true,
            showExternal: this.ui.extToggle?.checked ?? true,
            showAttributes: this.ui.attrToggle?.checked ?? true,
            showCalls: this.ui.callsToggle?.checked ?? true
        };

        await this.graphManager.render(this.allElements, toggles);
    }

    async _downloadJson() {
        if (!this.allElements || this.allElements.length === 0) return;

        const dataStr = JSON.stringify(this.allElements, null, 2);
        
        if (window.pywebview && window.pywebview.api && window.pywebview.api.save_graph_json) {            
            await window.pywebview.api.save_graph_json(dataStr);
        } else {
            const msg = "A fájl mentése csak az asztali alkalmazásban (PyWebview) működik, böngészőből nem elérhető.";
            console.warn(msg);
            this._setUIState("error", msg);
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {
    new App();
});