import { GraphManager } from './graph.js';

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
            pathInput: document.querySelector("#path_input"),
            output: document.querySelector("#output"),
            downloadBtn: document.querySelector("#download_json"),
            includeInput: document.querySelector("#include_input"),
            excludeInput: document.querySelector("#exclude_input"),
            defaultExcludesArea: document.querySelector("#default_excludes_area")
        };

        this._init();
    }

    _init() {
        this.graphManager = new GraphManager(this.ui.cyContainer);
        this._setupEventListeners();
        this._loadDefaultExcludes()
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

    _setupEventListeners() {
        const triggerRender = () => this._updateGraph();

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
                await this._analyzeProject(this.ui.pathInput.value);
            });
        }

        if (this.ui.downloadBtn) {
            this.ui.downloadBtn.addEventListener('click', () => this._downloadJson());
        }
    }

    async _analyzeProject(folderPath) {
        try {
            if (this.ui.output) this.ui.output.innerText = "Elemzés folyamatban...";

            const parseInput = (inputEle) => {
                if (!inputEle || !inputEle.value) return [];
                return inputEle.value.split(',').map(s => s.trim()).filter(Boolean);
            };

            const includes = parseInput(this.ui.includeInput);
            const customExcludes = parseInput(this.ui.excludeInput);
            const defaultExcludes = parseInput(this.ui.defaultExcludesArea);
            const excludes = [...new Set([...defaultExcludes, ...customExcludes])];
            
            const res = await fetch('/analyze', {
                method: 'POST',
                headers: {'Content-type': 'application/json'},
                body: JSON.stringify({ 
                    path: folderPath,
                    include: includes,
                    exclude: excludes
                })
            });

            const result = await res.json();
            this.allElements = result.elements;
            
            if (this.ui.downloadBtn) this.ui.downloadBtn.disabled = false;
            
            if (this.ui.output) this.ui.output.innerText = `Elemzés kész! ${this.allElements.length} elem betöltve.`;
            
            this._updateGraph();
        } catch (error) {
            console.error(error);
            if (this.ui.output) this.ui.output.innerText = "Hiba az elemzés során!";
        }
    }

    _updateGraph() {
        const toggles = {
            showFunctions: this.ui.funcToggle?.checked ?? true,
            showClasses: this.ui.classToggle?.checked ?? true,
            showExternal: this.ui.extToggle?.checked ?? true,
            showAttributes: this.ui.attrToggle?.checked ?? true,
            showCalls: this.ui.callsToggle?.checked ?? true
        };

        this.graphManager.render(this.allElements, toggles);
    }

    async _downloadJson() {
        if (!this.allElements || this.allElements.length === 0) return;

        const dataStr = JSON.stringify(this.allElements, null, 2);
        
        if (window.pywebview && window.pywebview.api) {
            if (this.ui.output) this.ui.output.innerText = "Mentés folyamatban...";
            
            const success = await window.pywebview.api.save_graph_json(dataStr);
            
            if (success) {
                if (this.ui.output) this.ui.output.innerText = "JSON sikeresen elmentve!";
            } else {
                if (this.ui.output) this.ui.output.innerText = "A mentés megszakítva.";
            }
        } else {
            console.error("Pywebview API nem található.");
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {
    new App();
});