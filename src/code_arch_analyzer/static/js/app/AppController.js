import { ELEMENT_THRESHOLD, PRESETS } from './configShared.js';
import { streamAnalyze } from '../api/analyzeApi.js';
import { AppState } from '../state/appState.js';
import { GraphManager } from '../graph/GraphManager.js';
import { GraphFilter } from '../graph/GraphFilter.js';
import { MetricsPanel } from '../metrics/MetricsPanel.js';
import { createMetricsViewModel } from '../metrics/viewModel.js';

export class AppController {
  constructor() {
    this.state = new AppState();
    this.isSyncing = false;
    this.isAnalyzing = false;

    this.ui = {
      cyContainer: document.querySelector('#cy'),
      uploadForm: document.querySelector('#upload_form'),
      typeLocal: document.querySelector('#typeLocal'),
      typeGithub: document.querySelector('#typeGithub'),
      localContainer: document.querySelector('#localInputContainer'),
      githubContainer: document.querySelector('#githubInputContainer'),
      pathInput: document.querySelector('#path_input'),
      githubInput: document.querySelector('#github_input'),
      browseBtn: document.querySelector('#browse_btn'),
      downloadBtn: document.querySelector('#download_json'),
      includeInput: document.querySelector('#include_input'),
      excludeInput: document.querySelector('#exclude_input'),
      defaultExcludesArea: document.querySelector('#default_excludes_area'),
      useAiToggle: document.querySelector('#use_ai_toggle'),
      aiSettingsContainer: document.querySelector('#aiSettingsContainer'),
      aiProvider: document.querySelector('#ai_provider'),
      aiModel: document.querySelector('#ai_model'),
      aiApiKey: document.querySelector('#ai_api_key'),
      emptyState: document.querySelector('#emptyState'),
      loadingState: document.querySelector('#loadingState'),
      loadingText: document.querySelector('#loadingText'),
      errorState: document.querySelector('#errorState'),
      errorText: document.querySelector('#errorText'),
      mainContentArea: document.querySelector('#mainContentArea'),
      advancedGraphControls: document.querySelector('#advancedGraphControls'),
      nodeControls: document.querySelector('#nodeControls'),
      edgeControls: document.querySelector('#edgeControls'),
      rootModuleSelect: document.querySelector('#rootModuleSelect'),
      viewModeSelect: document.querySelector('#viewModeSelect'),
      tglNodeModule: document.querySelector('#tglNodeModule'),
      tglNodeClass: document.querySelector('#tglNodeClass'),
      tglNodeFunc: document.querySelector('#tglNodeFunc'),
      tglNodeAttr: document.querySelector('#tglNodeAttr'),
      tglNodeExt: document.querySelector('#tglNodeExt'),
      tglEdgeContains: document.querySelector('#tglEdgeContains'),
      tglEdgeImport: document.querySelector('#tglEdgeImport'),
      tglEdgeInherit: document.querySelector('#tglEdgeInherit'),
      tglEdgeCall: document.querySelector('#tglEdgeCall'),
      metricsArea: document.querySelector('#metricsArea'),
      activeHighlightBadge: document.querySelector('#activeHighlightBadge'),
      errorDetailsContainer: document.querySelector('#errorDetailsContainer'),
      errorDetails: document.querySelector('#errorDetails'),
    };

    this.graphManager = new GraphManager(this.ui.cyContainer);
    this.metricsPanel = new MetricsPanel(this.ui.metricsArea, {
      onHighlight: (selection, label) => this._handleHighlight(selection, label),
      onClearHighlight: () => this._clearHighlight(),
    });

    this._init();
  }

  _init() {
    this._setupEventListeners();
    this._loadDefaultExcludes();
    this._toggleSourceView();
    this._setUIState('empty');
  }

  _setupEventListeners() {
    this.ui.typeLocal.addEventListener('change', () => this._toggleSourceView());
    this.ui.typeGithub.addEventListener('change', () => this._toggleSourceView());
    this.ui.rootModuleSelect.addEventListener('change', () => this._updateGraph());

    this.ui.browseBtn.addEventListener('click', async () => {
      if (window.pywebview?.api?.select_folder) {
        const folder = await window.pywebview.api.select_folder();
        if (folder) this.ui.pathInput.value = folder;
      } else {
        this._setUIState('error', 'Browsing works only in the desktop application.');
      }
    });

    this.ui.uploadForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (this.isAnalyzing) return;
      const type = this.ui.typeLocal.checked ? 'local' : 'github';
      const pathOrUrl = type === 'local' ? this.ui.pathInput.value : this.ui.githubInput.value;
      await this._analyzeProject(type, pathOrUrl);
    });

    this.ui.downloadBtn.addEventListener('click', () => this._downloadJson());

    this.ui.viewModeSelect.addEventListener('change', (event) => {
      const presetVal = event.target.value;
      if (presetVal !== 'CUSTOM') {
        this._applyPreset(presetVal);
      }
      this._updateGraph();
    });

    const allToggles = [
      this.ui.tglNodeModule,
      this.ui.tglNodeClass,
      this.ui.tglNodeFunc,
      this.ui.tglNodeAttr,
      this.ui.tglNodeExt,
      this.ui.tglEdgeContains,
      this.ui.tglEdgeImport,
      this.ui.tglEdgeInherit,
      this.ui.tglEdgeCall,
    ];

    allToggles.forEach((toggle) => {
      toggle.addEventListener('change', () => {
        if (this.isSyncing) return;
        this._enforceToggleConstraints();
        this._checkCustomState();
        this._updateGraph();
      });
    });

    this.ui.useAiToggle.addEventListener('change', (event) => {
      this.ui.aiSettingsContainer.classList.toggle('d-none', !event.target.checked);
    });
  }

  async _loadDefaultExcludes() {
    try {
      const response = await fetch('/default-excludes');
      const data = await response.json();
      if (Array.isArray(data.excludes)) {
        this.ui.defaultExcludesArea.value = data.excludes.join(', ');
      }
    } catch (error) {
      console.error('Could not load default exclude list:', error);
    }
  }

  _toggleSourceView() {
    if (this.ui.typeLocal.checked) {
      this.ui.localContainer.classList.remove('d-none');
      this.ui.githubContainer.classList.add('d-none');
      this.ui.pathInput.required = true;
      this.ui.githubInput.required = false;
      return;
    }

    this.ui.localContainer.classList.add('d-none');
    this.ui.githubContainer.classList.remove('d-none');
    this.ui.pathInput.required = false;
    this.ui.githubInput.required = true;
  }

  _setUIState(state, message = '', details = '') {
    [
      this.ui.emptyState,
      this.ui.loadingState,
      this.ui.errorState,
      this.ui.mainContentArea,
      this.ui.advancedGraphControls,
      this.ui.nodeControls,
      this.ui.edgeControls,
    ].forEach((element) => element.classList.add('d-none'));

    if (state === 'empty') {
      this.ui.emptyState.classList.remove('d-none');
      this.metricsPanel.clear();
      return;
    }

    if (state === 'loading') {
      this.ui.loadingState.classList.remove('d-none');
      this.ui.loadingText.innerText = message || 'Loading...';
      this.metricsPanel.clear();
      return;
    }

    if (state === 'error') {
      this.ui.errorState.classList.remove('d-none');
      this.ui.errorText.innerText = message;
      if (details) {
        this.ui.errorDetails.innerText = details;
        this.ui.errorDetailsContainer.classList.remove('d-none');
      } else {
        this.ui.errorDetailsContainer.classList.add('d-none');
      }
      return;
    }

    this.ui.mainContentArea.classList.remove('d-none');
    this.ui.mainContentArea.classList.add('d-flex');
    this.ui.advancedGraphControls.classList.remove('d-none');
    this.ui.nodeControls.classList.remove('d-none');
    this.ui.edgeControls.classList.remove('d-none');
  }

  async _analyzeProject(sourceType, sourcePath) {
    if (this.isAnalyzing) return;
    const toStructuredError = (raw) => {
      const src = raw?.error ?? raw ?? {};
      const message =
        src.message ||
        src.error ||
        'Unknown error occurred during analysis.';

      const error = new Error(message);
      error.subsystem = src.subsystem || 'unknown';
      error.stage = src.stage || null;
      error.details = src.details || '';
      return error;
    };

    const formatErrorMessage = (error) => {
      const subsystem = error?.subsystem ? `[${error.subsystem}] ` : '';
      return `${subsystem}${error.message || 'Unknown error occurred.'}`;
    };

    const formatErrorDetails = (error) => {
      const parts = [];

      if (error?.stage) parts.push(`Stage: ${error.stage}`);
      if (error?.details) parts.push(error.details);

      return parts.join('\n\n');
    };
    this.isAnalyzing = true;
    this.state.reset();
    this.ui.downloadBtn.disabled = true;

    const submitBtn = this.ui.uploadForm.querySelector('button[type="submit"]');
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.innerText = 'Analysis in progress...';
    }

    try {
      this._setUIState('loading');
      this._updateProgress(0, 'Connecting to the server...');

      const payload = this._buildAnalyzePayload(sourceType, sourcePath);
      await streamAnalyze(payload, async (data) => {
        if (data.type === 'progress') {
          this._updateProgress(data.progress, data.message);
          return;
        }

        if (data.type === 'error') {
           throw toStructuredError(data);
        }

        if (data.type === 'metrics') {
          this.state.setMetricsRaw(data.data);
          this._renderMetricsIfPossible();
          return;
        }

        if (data.type === 'result_chunk') {
          const chunkElements = data.data.elements || data.data;
          this.state.appendElements(chunkElements);
          this._updateProgress(85, `Downloading graph data... (${this.state.allElements.length} elements so far)`);
          return;
        }

        if (data.type === 'result' || data.type === 'result_done') {
          if (data.type === 'result') {
            this.state.setElements(data.data.elements || data.data);
          }

          if (this.state.allElements.length === 0) {
            throw toStructuredError({
              subsystem: 'graph_building',
              stage: 'result_processing',
              message:
                'The analysis finished successfully, but no code element was found.',
              details: '',
            });
          }

          this._updateProgress(90, 'Preparing graph on client side...');
          this._populateModuleDropdown();
          this._applyPreset('ALL');
          this.ui.viewModeSelect.value = 'ALL';

          if (this.state.allElements.length > ELEMENT_THRESHOLD) {
            this.ui.tglNodeAttr.checked = false;
            this.ui.tglNodeFunc.checked = false;
            this.ui.tglNodeClass.checked = false;
            this.ui.tglEdgeInherit.checked = false;
            this.ui.tglEdgeCall.checked = false;
            this.ui.tglNodeExt.checked = false;
            this._checkCustomState();
          }

          this.ui.downloadBtn.disabled = false;
          this._updateProgress(95, 'Calculating Cytoscape layout...');
          await this._updateGraph();
          this._renderMetricsIfPossible();
          this._updateProgress(100, 'Done');
          setTimeout(() => this._setUIState('graph'), 250);
        }
      });
    } catch (rawError) {
      const error = toStructuredError(rawError);
      console.error('Analysis failed:', error);

      this._setUIState(
        'error',
        formatErrorMessage(error),
        formatErrorDetails(error)
      );

      this.ui.downloadBtn.disabled = true;
    } finally {
      this.isAnalyzing = false;
      this._updateProgress(0, '');
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.innerText = 'Start';
      }
    }
  }

  _buildAnalyzePayload(sourceType, sourcePath) {
    const parseInput = (inputElement) => {
      if (!inputElement?.value) return [];
      return inputElement.value.split(',').map((item) => item.trim()).filter(Boolean);
    };

    const includes = parseInput(this.ui.includeInput);
    const customExcludes = parseInput(this.ui.excludeInput);
    const defaultExcludes = parseInput(this.ui.defaultExcludesArea);
    const excludes = [...new Set([...defaultExcludes, ...customExcludes])];

    return {
      type: sourceType,
      path: sourcePath,
      include: includes,
      exclude: excludes,
      use_ai: this.ui.useAiToggle.checked,
      ai_provider: this.ui.aiProvider.value,
      ai_model: this.ui.aiModel.value,
      ai_api_key: this.ui.aiApiKey.value,
    };
  }

  _populateModuleDropdown() {
    this.ui.rootModuleSelect.innerHTML = '<option value="ALL">Teljes rendszer</option>';
    const modules = this.state.allElements
      .filter((el) => !el.data.source && el.data.type === 'module')
      .sort((left, right) => (left.data.label || '').localeCompare(right.data.label || ''));

    modules.forEach((moduleNode) => {
      const option = document.createElement('option');
      option.value = moduleNode.data.id;
      option.textContent = `📦 ${moduleNode.data.label}`;
      this.ui.rootModuleSelect.appendChild(option);
    });
  }

  _currentToggles() {
    return {
      nodes: {
        module: this.ui.tglNodeModule.checked,
        class: this.ui.tglNodeClass.checked,
        func: this.ui.tglNodeFunc.checked,
        attr: this.ui.tglNodeAttr.checked,
        ext: this.ui.tglNodeExt.checked,
      },
      edges: {
        contains: this.ui.tglEdgeContains.checked,
        imports: this.ui.tglEdgeImport.checked,
        inherits: this.ui.tglEdgeInherit.checked,
        calls: this.ui.tglEdgeCall.checked,
      },
    };
  }

  _applyPreset(presetKey) {
    this.isSyncing = true;
    const preset = PRESETS[presetKey] || PRESETS.ALL;
    const toggles = preset.toggles;
    this.ui.tglNodeModule.checked = !!toggles.m;
    this.ui.tglNodeClass.checked = !!toggles.c;
    this.ui.tglNodeFunc.checked = !!toggles.f;
    this.ui.tglNodeAttr.checked = !!toggles.a;
    this.ui.tglNodeExt.checked = !!toggles.x;
    this.ui.tglEdgeContains.checked = !!toggles.eCon;
    this.ui.tglEdgeImport.checked = !!toggles.eImp;
    this.ui.tglEdgeInherit.checked = !!toggles.eInh;
    this.ui.tglEdgeCall.checked = !!toggles.eCal;
    this.isSyncing = false;
  }

  _enforceToggleConstraints() {
    this.isSyncing = true;

    if (this.ui.tglEdgeImport.checked && !this.ui.tglNodeModule.checked && !this.ui.tglNodeExt.checked) {
      this.ui.tglNodeModule.checked = true;
      this.ui.tglNodeExt.checked = true;
    }

    if (this.ui.tglEdgeInherit.checked && !this.ui.tglNodeClass.checked && !this.ui.tglNodeExt.checked) {
      this.ui.tglNodeClass.checked = true;
      this.ui.tglNodeExt.checked = true;
    }

    if (this.ui.tglEdgeCall.checked && !this.ui.tglNodeFunc.checked && !this.ui.tglNodeClass.checked && !this.ui.tglNodeModule.checked) {
      this.ui.tglNodeFunc.checked = true;
    }

    if (!this.ui.tglNodeModule.checked && !this.ui.tglNodeClass.checked && !this.ui.tglNodeFunc.checked && !this.ui.tglNodeAttr.checked && !this.ui.tglNodeExt.checked) {
      this.ui.tglNodeModule.checked = true;
    }

    if (!this.ui.tglEdgeContains.checked && !this.ui.tglEdgeImport.checked && !this.ui.tglEdgeInherit.checked && !this.ui.tglEdgeCall.checked) {
      if (this.ui.viewModeSelect.value === 'STRUCTURAL') {
        this.ui.tglEdgeContains.checked = true;
      } else {
        this.ui.tglEdgeImport.checked = true;
      }
    }

    this.isSyncing = false;
  }

  _checkCustomState() {
    const current = {
      m: this.ui.tglNodeModule.checked ? 1 : 0,
      c: this.ui.tglNodeClass.checked ? 1 : 0,
      f: this.ui.tglNodeFunc.checked ? 1 : 0,
      a: this.ui.tglNodeAttr.checked ? 1 : 0,
      x: this.ui.tglNodeExt.checked ? 1 : 0,
      eCon: this.ui.tglEdgeContains.checked ? 1 : 0,
      eImp: this.ui.tglEdgeImport.checked ? 1 : 0,
      eInh: this.ui.tglEdgeInherit.checked ? 1 : 0,
      eCal: this.ui.tglEdgeCall.checked ? 1 : 0,
    };

    let matchedPreset = 'CUSTOM';
    for (const preset of Object.values(PRESETS)) {
      const toggles = preset.toggles;
      if (
        toggles.m === current.m &&
        toggles.c === current.c &&
        toggles.f === current.f &&
        toggles.a === current.a &&
        toggles.x === current.x &&
        toggles.eCon === current.eCon &&
        toggles.eImp === current.eImp &&
        toggles.eInh === current.eInh &&
        toggles.eCal === current.eCal
      ) {
        matchedPreset = preset.id;
        break;
      }
    }
    this.ui.viewModeSelect.value = matchedPreset;
  }

  async _updateGraph() {
    if (!this.state.allElements.length) return;

    const filter = new GraphFilter(this.state.allElements);
    const processedElements = filter.process({
      rootModuleId: this.ui.rootModuleSelect.value || 'ALL',
      toggles: this._currentToggles(),
      presetKey: this.ui.viewModeSelect.value || 'ALL',
    });

    this.state.setProcessedElements(processedElements);
    await this.graphManager.render(processedElements);

    if (this.state.activeHighlight) {
      this._handleHighlight(this.state.activeHighlight);
    }
  }

  _renderMetricsIfPossible() {
    if (!this.state.metricsRaw || !this.state.allElements.length) return;
    const viewModel = createMetricsViewModel(this.state.metricsRaw, this.state.allElements);
    this.state.setMetricsViewModel(viewModel);
    this.metricsPanel.render(viewModel);
  }

  _handleHighlight(selectionOrIds, label = 'Selection') {
    const selection = Array.isArray(selectionOrIds)
      ? {
          nodeIds: Array.from(new Set((selectionOrIds || []).map(String))),
          edgeSpecs: [],
          includeEdgesBetweenNodes: false,
        }
      : normalizeHighlightSelection(selectionOrIds);

    if (!selection) {
      this._clearHighlight();
      return;
    }

    this.state.setActiveHighlight(selection);
    const result = this.graphManager.highlightSelection(selection, { fit: false });
    if (result.visibleNodeIds.length > 0 || result.visibleEdgeIds.length > 0) {
      this.ui.activeHighlightBadge.textContent = `${label}: ${result.visibleNodeIds.length} visible node(s), ${result.visibleEdgeIds.length} visible edge(s) highlighted`;
    } else {
      this.ui.activeHighlightBadge.textContent = `${label}: no affected node or edge is visible in the current graph view`;
    }
    this.ui.activeHighlightBadge.classList.remove('d-none');
  }

  _clearHighlight() {
    this.state.setActiveHighlight(null);
    this.graphManager.clearHighlights();
    this.ui.activeHighlightBadge.classList.add('d-none');
  }

  async _downloadJson() {
    if (!this.state.allElements.length) return;
    const dataStr = JSON.stringify(this.state.allElements, null, 2);
    if (window.pywebview?.api?.save_graph_json) {
      await window.pywebview.api.save_graph_json(dataStr);
      return;
    }
    this._setUIState('error', 'Saving the JSON file works only in the desktop application.');
  }

  _updateProgress(percent, message) {
    const bar = document.querySelector('#analyzeProgressBar');
    const subText = document.querySelector('#loadingSubText');
    const titleText = document.querySelector('#loadingText');

    if (bar) {
      bar.style.width = `${percent}%`;
      bar.innerText = `${percent}%`;
      bar.className = `progress-bar progress-bar-striped progress-bar-animated ${percent >= 85 ? 'bg-success' : 'bg-primary'}`;
    }

    if (subText) subText.innerText = message;
    if (titleText) {
      if (percent < 5) titleText.innerText = 'Downloading and preparing...';
      else if (percent < 50) titleText.innerText = 'Reading and parsing code...';
      else if (percent < 70) titleText.innerText = 'Finding relationships...';
      else if (percent <= 85) titleText.innerText = 'Metrics and quality analysis...';
      else titleText.innerText = 'Arranging and rendering graph...';
    }
  }
}


function normalizeHighlightSelection(selection) {
  if (!selection || typeof selection !== 'object') return null;

  const nodeIds = Array.from(new Set((selection.nodeIds || selection.node_ids || []).map((id) => String(id)).filter(Boolean)));
  const edgeSpecs = Array.from(new Set((selection.edgeSpecs || selection.edge_specs || []).map((item) => {
    if (!item || typeof item !== 'object') return null;
    const sourceId = item.sourceId ?? item.source_frontend_id ?? item.source_id ?? item.source;
    const targetId = item.targetId ?? item.target_frontend_id ?? item.target_id ?? item.target;
    if (sourceId == null || targetId == null) return null;
    return JSON.stringify({
      sourceId: String(sourceId),
      targetId: String(targetId),
      label: item.label ?? null,
      directed: item.directed !== false,
    });
  }).filter(Boolean))).map((value) => JSON.parse(value));
  const includeEdgesBetweenNodes = !!(selection.includeEdgesBetweenNodes ?? selection.include_edges_between_nodes);

  if (nodeIds.length === 0 && edgeSpecs.length === 0 && !includeEdgesBetweenNodes) {
    return null;
  }

  return {
    nodeIds,
    edgeSpecs,
    includeEdgesBetweenNodes,
  };
}
