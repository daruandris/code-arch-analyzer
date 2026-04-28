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
};

export const RULE_LABELS = {
	Rule_ADP: "Acyclic Dependencies Principle",
	Rule_SDP: "Stable Dependencies Principle",
	Rule_DIP: "Dependency Inversion Principle",
	Rule_ISP: "Interface Segregation Principle",
};

export const ANTIPATTERN_LABELS = {
	Node_Spaghetti_Count: "Spaghetti Code",
	Node_FunctionalDecomp_Count: "Functional Decomposition",
	Node_TheBlob_Count: "The Blob",
	Node_LavaFlow_Count: "Lava Flow",
	Node_SwissArmyKnife_Count: "Swiss Army Knife",
};

export const SUMMARY_GROUPS = [
	{
		id: "P1_Modularity",
		title: "Modularity",
		description:
			"structural decompositionand modular separability",
		metrics: ["P_Q", "P_MQ", "P_ClustCost"],
		penalties: [],
		rules: [],
	},
	{
		id: "P2_StructuralComplexity",
		title: "Structural complexity",
		description: "The complexity of the structure and the intricacy of its relationships",
		metrics: ["P_PC", "P_ClustCoef", "P_ClustCost"],
		penalties: ["Metric_CBO", "Metric_RFC", "Metric_NOM"],
		rules: [],
	},
	{
		id: "P3_OODesignQuality",
		title: "OO design quality",
		description:
			"Cohesion and oo package design",
		metrics: ["P_TCC", "P_LCOM4", "P_D"],
		penalties: ["Metric_DIT", "Metric_NOC", "Rule_DIP", "Rule_ISP"],
		rules: ["Rule_DIP", "Rule_ISP"],
	},
	{
		id: "P4_Resilience",
		title: "Resilience",
		description:
			"The system’s resilience against error propagation, cyclic dependencies, and structural fragility",
		metrics: ["P_Degeneracy", "P_PC"],
		penalties: ["Rule_ADP", "Rule_SDP"],
		rules: ["Rule_ADP", "Rule_SDP"],
	},
];

export const NODE_VIOLATION_MAP = {
	Node_FunctionalDecomp_Count: "AntiPattern_FunctionalDecomp",
	Node_TheBlob_Count: "AntiPattern_TheBlob",
	Node_LavaFlow_Count: "AntiPattern_LavaFlow",
	Node_SwissArmyKnife_Count: "AntiPattern_SwissArmyKnife",
	Node_Spaghetti_Count: "AntiPattern_Spaghetti",
};

export function getScoreState(score) {
	if (score == null || Number.isNaN(score)) return "muted";
	if (score < 50) return "low";
	if (score < 80) return "medium";
	return "high";
}
