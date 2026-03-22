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
            output: document.querySelector("#output")
        };

        this._init();
    }

    _init() {
        this.graphManager = new GraphManager(this.ui.cyContainer);
        this._setupEventListeners();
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
    }

    async _analyzeProject(folderPath) {
        try {
            if (this.ui.output) this.ui.output.innerText = "Elemzés folyamatban...";
            
            const res = await fetch('/analyze', {
                method: 'POST',
                headers: {'Content-type': 'application/json'},
                body: JSON.stringify({path: folderPath})
            });

            const result = await res.json();
            this.allElements = result.elements;
            console.log(JSON.stringify(this.allElements, null, 2));
            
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
}

document.addEventListener("DOMContentLoaded", () => {
    new App();
});