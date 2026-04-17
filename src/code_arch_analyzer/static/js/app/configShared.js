export const TYPES = {
	FUNCTIONS: ["function", "method"],
	CLASSES: ["class", "abstractclass", "interface"],
	EXTERNAL: ["extmodule", "extclass"],
	MODULES: ["module", "namespace"],
	ATTRIBUTES: ["attribute"],
};

export const EXTERNAL_TYPES = new Set(TYPES.EXTERNAL);

export const WEIGHTED_EDGE_TYPES = [
	"calls",
	"references",
	"internal_api_call",
	"interop_call",
	"message_exchange",
	"process_spawn",
];

export const EDGE_LABEL_GROUPS = {
	imports: ["imports"],
	inherits: ["inherits", "implements"],
	calls: ["calls"],
	refs: ["references"],
	ai: [
		"internal_api_call",
		"interop_call",
		"message_exchange",
		"process_spawn",
	],
};

export const ELEMENT_THRESHOLD = 5000;

export const PRESETS = {
	ALL: {
		id: "ALL",
		label: "Show everything",
		toggles: {
			m: 1,
			c: 1,
			f: 1,
			a: 1,
			x: 1,
			eCon: 1,
			eImp: 1,
			eInh: 1,
			eCal: 1,
			eRef: 1,
			eAi: 1,
		},
		edgeDisplayLevel: {
			imports: "module",
			inherits: "class",
			calls: "function",
			refs: "function",
			ai: "function",
		},
	},
	STRUCTURAL: {
		id: "STRUCTURAL",
		label: "Tartalmazási fa (G_struct)",
		toggles: {
			m: 1,
			c: 1,
			f: 1,
			a: 1,
			x: 0,
			eCon: 1,
			eImp: 0,
			eInh: 0,
			eCal: 0,
			eRef: 0,
			eAi: 0,
		},
		edgeDisplayLevel: {
			imports: "module",
			inherits: "class",
			calls: "function",
			refs: "function",
			ai: "function",
		},
	},
	MODULAR: {
		id: "MODULAR",
		label: "Moduláris függőségi gráf (G_imp)",
		toggles: {
			m: 1,
			c: 0,
			f: 0,
			a: 0,
			x: 1,
			eCon: 0,
			eImp: 1,
			eInh: 0,
			eCal: 0,
			eRef: 0,
			eAi: 0,
		},
		edgeDisplayLevel: {
			imports: "module",
			inherits: "module",
			calls: "module",
			refs: "module",
			ai: "module",
		},
	},
	INHERITANCE: {
		id: "INHERITANCE",
		label: "Öröklési fa (G_hier)",
		toggles: {
			m: 0,
			c: 1,
			f: 0,
			a: 0,
			x: 1,
			eCon: 0,
			eImp: 0,
			eInh: 1,
			eCal: 0,
			eRef: 0,
			eAi: 0,
		},
		edgeDisplayLevel: {
			imports: "class",
			inherits: "class",
			calls: "class",
			refs: "class",
			ai: "class",
		},
	},
	CALL: {
		id: "CALL",
		label: "Hívási gráf (G_call)",
		toggles: {
			m: 0,
			c: 0,
			f: 1,
			a: 0,
			x: 1,
			eCon: 0,
			eImp: 0,
			eInh: 0,
			eCal: 1,
			eRef: 1,
			eAi: 1,
		},
		edgeDisplayLevel: {
			imports: "function",
			inherits: "class",
			calls: "function",
			refs: "function",
			ai: "function",
		},
	},
};

export const METRIC_LABELS = {
	P_Q: "Q-modularity",
	P_MQ: "Modularization Quality",
	P_ClustCost: "Clustered cost",
	P_PC: "Propagation cost",
	P_ClustCoef: "Clustering coefficent",
	P_LCOM4: "LCOM4",
	P_TCC: "Tight class cohesion",
	P_D: "Distance from main sequence",
	P_Degeneracy: "Degeneracy",
};

export const PENALTY_LABELS = {
	Metric_CBO: "CBO penalty",
	Metric_RFC: "RFC penalty",
	Metric_NOM: "NOM penalty",
	Metric_DIT: "DIT penalty",
	Metric_NOC: "NOC penalty",
	Rule_ADP: "ADP rule penalty",
	Rule_SDP: "SDP rule penalty",
	Rule_DIP: "DIP rule penalty",
	Rule_ISP: "ISP rule penalty",
	Rule_LoD: "LoD rule penalty",
};

export const RULE_LABELS = {
	Rule_ADP: "Acyclic Dependencies Principle",
	Rule_SDP: "Stable Dependencies Principle",
	Rule_DIP: "Dependency Inversion Principle",
	Rule_ISP: "Interface Segregation Principle",
	Rule_LoD: "Law of Demeter",
};

export const ANTIPATTERN_LABELS = {
	Global_FunctionalDecomp: "Functional Decomposition",
	Global_Spaghetti: "Spaghetti Code",
	Global_StovePipe: "StovePipe System",
	Node_TheBlob_Count: "The Blob",
	Node_LavaFlow_Count: "Lava Flow",
	Node_SwissArmyKnife_Count: "Swiss Army Knife",
};

export const SUMMARY_GROUPS = [
	{
		id: "P1_Modularity",
		title: "Modularity",
		description:
			"A rendszer tagoltsága, függőségi szerkezete és moduláris leválaszthatósága.",
		metrics: ["P_Q", "P_MQ", "P_ClustCost"],
		penalties: [],
		rules: [],
		antipatterns: ["Global_StovePipe"],
	},
	{
		id: "P2_StructuralComplexity",
		title: "Structural complexity",
		description: "A szerkezet bonyolultsága és a kapcsolatok összetettsége.",
		metrics: ["P_PC", "P_ClustCoef", "P_ClustCost"],
		penalties: ["Metric_DIT", "Metric_NOC", "Metric_NOM"],
		rules: [],
		antipatterns: ["Global_Spaghetti"],
	},
	{
		id: "P3_OODesignQuality",
		title: "OO design quality",
		description:
			"Kohézió, felelősségszétválasztás és objektumorientált tervezési minőség.",
		metrics: ["P_TCC", "P_LCOM4", "P_D"],
		penalties: [
			"Metric_CBO",
			"Metric_RFC",
			"Metric_DIT",
			"Metric_NOC",
			"Rule_DIP",
			"Rule_ISP",
			"Rule_LoD",
		],
		rules: ["Rule_DIP", "Rule_ISP", "Rule_LoD"],
		antipatterns: [
			"Global_FunctionalDecomp",
			"Node_LavaFlow_Count",
			"Node_SwissArmyKnife_Count",
		],
	},
	{
		id: "P4_DefectProneness",
		title: "Defect-Proneness",
		description:
			"Hálózati sérülékenység, architekturális torzulások és hibaterjedési kockázat.",
		metrics: ["P_Degeneracy", "P_PC"],
		penalties: ["Rule_ADP", "Rule_SDP"],
		rules: ["Rule_ADP", "Rule_SDP"],
		antipatterns: ["Node_LavaFlow_Count"],
	},
];

export const NODE_VIOLATION_MAP = {
	Node_TheBlob_Count: "AntiPattern_TheBlob",
	Node_LavaFlow_Count: "AntiPattern_LavaFlow",
	Node_SwissArmyKnife_Count: "AntiPattern_SwissArmyKnife",
};

export function getScoreState(score) {
	if (score == null || Number.isNaN(score)) return "muted";
	if (score < 50) return "low";
	if (score < 80) return "medium";
	return "high";
}

export function getLayoutConfig(nodeCount) {
	const config = {
		name: "fcose",
		quality: "proof",
		randomize: true,
		animate: false,
		nodeDimensionsIncludeLabels: true,
		fit: true,
		nodeRepulsion: () => 4500,
		idealEdgeLength: () => 60,
		nodeSeparation: 75,
		gravity: 0.25,
		numIter: 2500,
	};

	if (nodeCount < 50) {
		config.gravity = 0.5;
		config.numIter = 900;
	} else if (nodeCount < 100) {
		config.fit = false;
		config.nodeRepulsion = () => 15000;
		config.idealEdgeLength = () => 100;
		config.gravity = 0.2;
	} else {
		config.fit = false;
		config.nodeRepulsion = () => 42000;
		config.idealEdgeLength = () => 180;
		config.gravity = 0.1;
		config.numIter = 5000;
	}

	return config;
}

function getEdgeColor(label) {
	if (label === "imports") return "#3498db";
	if (label === "implements" || label === "inherits") return "#9b59b6";
	if (["calls", "internal_api_call", "interop_call"].includes(label))
		return "#e74c3c";
	if (label === "references") return "#f9c74f";
	if (["process_spawn", "message_exchange"].includes(label)) return "#2ecc71";
	if (label === "contains") return "#6c757d";
	return "#888";
}

function getEdgeStyle(label) {
	if (["imports", "implements", "inherits", "process_spawn"].includes(label))
		return "dashed";
	if (["references", "message_exchange"].includes(label)) return "dotted";
	return "solid";
}

export function getStyleConfig() {
	return [
		{
			selector: "node",
			style: {
				width: (ele) => 20 + ele.degree() * 1.1,
				height: (ele) => 20 + ele.degree() * 1.1,
				shape: (ele) => {
					const t = ele.data("type");
					if (TYPES.ATTRIBUTES.includes(t)) return "diamond";
					return "ellipse";
				},
				"background-color": (ele) => {
					const t = ele.data("type");
					if (TYPES.CLASSES.includes(t)) return "#4cc9f0";
					if (TYPES.MODULES.includes(t)) return "#ffa500";
					if (TYPES.FUNCTIONS.includes(t)) return "#43aa8b";
					if (TYPES.EXTERNAL.includes(t)) return "#ef476f";
					if (TYPES.ATTRIBUTES.includes(t)) return "#f9c74f";
					return "#999";
				},
				label: "data(label)",
				color: "#fff",
				"font-size": 12,
				"text-valign": "center",
				"text-outline-color": "#333",
				"text-outline-width": 2,
				"min-zoomed-font-size": 10,
				"border-width": 0,
				opacity: 1,
			},
		},
		{
			selector: "edge",
			style: {
				width: (ele) => 1 + (ele.data("weight") || 1) * 0.35,
				"curve-style": "bezier",
				"target-arrow-shape": "triangle",
				"line-color": (ele) => getEdgeColor(ele.data("label")),
				"target-arrow-color": (ele) => getEdgeColor(ele.data("label")),
				"line-style": (ele) => getEdgeStyle(ele.data("label")),
				label: (ele) => {
					const w = ele.data("weight");
					return w > 1 ? `${ele.data("label")} (${w})` : "";
				},
				"font-size": 8,
				"text-rotation": "none",
				"text-margin-y": -10,
				"text-background-opacity": 0.8,
				"text-background-color": "#333",
				color: "#fff",
				opacity: 0.95,
			},
		},
		{
			selector: "node.highlight-primary",
			style: {
				"border-width": 4,
				"border-color": "#ff922b",
				"overlay-color": "#ff922b",
				"overlay-opacity": 0.18,
				"z-index": 999,
			},
		},
		{
			selector: "edge.highlight-primary",
			style: {
				width: 4,
				"line-color": "#ff922b",
				"target-arrow-color": "#ff922b",
				opacity: 1,
				"z-index": 998,
			},
		},
		{
			selector: ".muted",
			style: {
				opacity: 0.18,
			},
		},
		{
			selector: ":selected",
			style: {
				"border-width": 3,
				"border-color": "#ffd700",
			},
		},
		{
			selector: "node[is_entry_point]",
			style: {
				"border-width": 3,
				"border-color": "#f1c40f",
				"border-style": "dashed",
			},
		},
	];
}
