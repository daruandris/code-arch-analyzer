export const DOM_SELECTORS = {
	cyContainer: "#cy",
	uploadForm: "#upload_form",
	typeLocal: "#typeLocal",
	typeGithub: "#typeGithub",
	localContainer: "#localInputContainer",
	githubContainer: "#githubInputContainer",
	pathInput: "#path_input",
	githubInput: "#github_input",
	browseBtn: "#browse_btn",
	downloadBtn: "#download_json",
	includeInput: "#include_input",
	excludeInput: "#exclude_input",
	defaultExcludesArea: "#default_excludes_area",
	useAiToggle: "#use_ai_toggle",
	aiSettingsContainer: "#aiSettingsContainer",
	aiProvider: "#ai_provider",
	aiModel: "#ai_model",
	aiApiKey: "#ai_api_key",

	emptyState: "#emptyState",
	loadingState: "#loadingState",
	loadingText: "#loadingText",
	loadingSubText: "#loadingSubText",
	progressBar: "#analyzeProgressBar",
	errorState: "#errorState",
	errorText: "#errorText",
	errorDetailsContainer: "#errorDetailsContainer",
	errorDetails: "#errorDetails",
	mainContentArea: "#mainContentArea",

	advancedGraphControls: "#advancedGraphControls",
	nodeControls: "#nodeControls",
	edgeControls: "#edgeControls",
	rootModuleSelect: "#rootModuleSelect",
	viewModeSelect: "#viewModeSelect",

	tglNodeModule: "#tglNodeModule",
	tglNodeClass: "#tglNodeClass",
	tglNodeFunc: "#tglNodeFunc",
	tglNodeAttr: "#tglNodeAttr",
	tglNodeExt: "#tglNodeExt",
	tglEdgeContains: "#tglEdgeContains",
	tglEdgeImport: "#tglEdgeImport",
	tglEdgeInherit: "#tglEdgeInherit",
	tglEdgeCall: "#tglEdgeCall",
	tglEdgeRef: "#tglEdgeRef",
	tglEdgeAi: "#tglEdgeAi",

	btnRenderGraph: "#btnRenderGraph",
	renderOverlay: "#renderOverlay",
	metricsArea: "#metricsArea",
	activeHighlightBadge: "#activeHighlightBadge",
	infoPanel: "#infoPanel",
};

export function bindDom(selectors = DOM_SELECTORS) {
	return Object.fromEntries(
		Object.entries(selectors).map(([key, selector]) => [
			key,
			document.querySelector(selector),
		]),
	);
}
