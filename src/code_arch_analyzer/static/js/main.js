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
            typeLocal: document.querySelector("#typeLocal"),
            typeGithub: document.querySelector("#typeGithub"),
            localContainer: document.querySelector("#localInputContainer"),
            githubContainer: document.querySelector("#githubInputContainer"),
            pathInput: document.querySelector("#path_input"),
            githubInput: document.querySelector("#github_input"),
            browseBtn: document.querySelector("#browse_btn"),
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
        this._loadDefaultExcludes();
        this._toggleSourceView();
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
                    alert("A tallózás csak az asztali alkalmazásban működik.");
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
            if (this.ui.output) this.ui.output.innerText = sourceType === 'github' ? "GitHub repo letöltése és elemzése folyamatban..." : "Elemzés folyamatban...";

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
                    type: sourceType,
                    path: sourcePath,
                    include: includes,
                    exclude: excludes
                })
            });

            const result = await res.json();
            
            if (!res.ok) throw new Error(result.error || "Ismeretlen hiba történt");

            this.allElements = result.elements || result;
            
            if (this.ui.downloadBtn) this.ui.downloadBtn.disabled = false;
            
            if (this.ui.output) this.ui.output.innerText = `Elemzés kész! ${this.allElements.length} elem betöltve.`;
            
            this._updateGraph();
        } catch (error) {
            console.error(error);
            if (this.ui.output) this.ui.output.innerText = `Hiba az elemzés során: ${error.message}`;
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
        
        if (window.pywebview && window.pywebview.api && window.pywebview.api.save_graph_json) {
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