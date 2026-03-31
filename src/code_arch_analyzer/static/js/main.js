import { GraphManager } from './graph.js';
import { GraphFilter } from './graphFilter.js';
import { ELEMENT_TRESHOLD, TYPES } from './config.js';

// NÉZETEK DEFINÍCIÓJA (1 = bekapcsolva, 0 = kikapcsolva)
const PRESETS = {
    ALL:         { m:1, c:1, f:1, a:1, x:1, eCon:1, eImp:1, eInh:1, eCal:1 },
    STRUCTURAL:  { m:1, c:1, f:1, a:1, x:0, eCon:1, eImp:0, eInh:0, eCal:0 }, 
    MODULAR:     { m:1, c:0, f:0, a:0, x:1, eCon:0, eImp:1, eInh:0, eCal:0 }, 
    INHERITANCE: { m:1, c:1, f:0, a:0, x:1, eCon:1, eImp:0, eInh:1, eCal:0 }, 
    CALL:        { m:0, c:0, f:1, a:0, x:0, eCon:0, eImp:0, eInh:0, eCal:1 }  
};

class App {
    constructor() {
        this.allElements = [];
        this.graphManager = null;
        this.isSyncing = false;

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
                res = await fetch('/analyze', {
                    method: 'POST',
                    headers: {'Content-type': 'application/json'},
                    body: JSON.stringify({ type: sourceType, path: sourcePath, include: includes, exclude: excludes })
                });
            } catch (networkError) {
                throw new Error("Hálózati hiba: Nem sikerült kapcsolódni a szerverhez.");
            }

            const result = await res.json();
            if (!res.ok) {
                const err = new Error(result.error || "Ismeretlen API hiba történt");
                err.details = result.details || ""; 
                throw err;
            }

            this.allElements = result.elements || result;
            if (this.allElements.length === 0) throw new Error("Az elemzés sikeres, de nem található kód a megadott mappában/szűrőkkel.");

            this._populateModuleDropdown();
            this._applyPreset("ALL"); 
            this.ui.viewModeSelect.value = "ALL";

            if (this.allElements.length > ELEMENT_TRESHOLD) {
                this.ui.tglNodeAttr.checked = false;
                this.ui.tglEdgeCall.checked = false;
                this._checkCustomState();
            }
            this.ui.downloadBtn.disabled = false;
            
            this._setUIState('loading', "Gráf elrendezése és kirajzolása (ez nagy projekteknél beletelhet egy kis időbe)...");
            
            await this._updateGraph();
            this._setUIState('graph');

        } catch (error) {
            console.error(error);
            this._setUIState('error', error.message, error.details);
            this.ui.downloadBtn.disabled = true;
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
}

document.addEventListener("DOMContentLoaded", () => {
    new App();
});