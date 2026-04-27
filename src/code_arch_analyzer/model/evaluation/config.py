CONFIG = {
    "thresholds": {
        "NOM_max": 14,
        "DIT_max": 4,
        "NOC_max": 28,
        "CBO_max": 9,
        "RFC_max": 40,
        "ISP_NOM_min": 2,
        "ISP_UR_min": 1 / 3,
        "ClustCost_max_ratio": 0.3,
        "SwissArmyKnife_Ca_max": 10,
        "LavaFlow_iterations": 20,
    },
    "params": {
        "lambda_cost": 2,
        "node_rank_damping": 0.85,
        "clustcoef_exponent": 2.0,
        "lcom4_gamma": 0.5,
        "tcc_k": 4.5,
        "mq_k": 10.0,
        "mq_mu": 0.3,
        "degeneracy_delta": 2.0,
        "q_alpha": 10.0,
        "q_midpoint": 0.15,
        "d_weight_lambda": 0.05,
    },
    "criticality": {
        "alpha_by_type": {
            "function": 0.35,
            "method": 0.35,
            "class": 0.6,
            "abstractclass": 0.6,
            "interface": 0.5,
            "module": 0.5,
        },
        "module_weights": (0.4, 0.4, 0.2),
    },
    "penalties": {
        "metric_beta": {"NOM": 0.25, "NOC": 0.8, "DIT": 0.7, "CBO": 0.25, "RFC": 0.25},
        "rule_beta": {
            "Rule_ADP": 0.9,
            "Rule_SDP": 0.4,
            "Rule_DIP": 0.2,
            "Rule_ISP": 0.2,
        },
        "criticality_enabled": {
            "metrics": {
                "NOM": False,
                "NOC": False,
                "DIT": False,
                "CBO": True,
                "RFC": True,
            },
            "rules": {
                "Rule_ADP": True,
                "Rule_SDP": True,
                "Rule_DIP": True,
                "Rule_ISP": False,
            },
        },
    },
    "antipatterns": {
        "FunctionalDecomp": {
            "risk_threshold": 0.5,
            "candidate_types": ("class", "abstractclass"),
            "data_class_types": ("class",),
            "use_edge_labels": frozenset({"calls", "references"}),
            "local_inheritance_edge_labels": frozenset({"inherits", "implements"}),
            "project_local_types": frozenset({"class", "abstractclass", "interface"}),
        },
        "Spaghetti": {
            "risk_threshold": 0.7,
            "fo_absolute_max": 15,
            "fo_density_critical": 0.05,
            "cc_absolute_max": 15,
            "cc_density_critical": 0.05,
            "low_clust_threshold": 0.2,
            "class_tcc_threshold": 0.33,
            "class_lcom4_threshold": 2.0,
            "scc_safe_size": 3,
            "scc_critical_size": 15,
            "function_weights": {"high_fo": 0.3, "high_cc": 0.45, "low_clust": 0.25},
            "weights": {"macro": 0.4, "micro": 0.3, "cycles": 0.3},
        },
    },
    "quality_attributes": {
        "P1_Modularity": {"P_Q": 0.4, "P_MQ": 0.4, "P_ClustCost": 0.2},
        "P2_StructuralComplexity": {
            "P_PC": 0.2,
            "P_ClustCoef": 0.4,
            "P_ClustCost": 0.4,
        },
        "P3_OODesignQuality": {"P_TCC": 0.4, "P_LCOM4": 0.3, "P_D": 0.3},
        "P4_Resilience": {"P_Degeneracy": 0.4, "P_PC": 0.6},
    },
}

# Konstans listák
MODULE_DEPENDENCY_EDGE_LABELS = {
    "calls",
    "references",
    "inherits",
    "implements",
    "imports",
    "internal_api_call",
    "interop_call",
    "process_spawn",
    "message_exchange",
}

METRIC_TARGET_TYPES = {
    "FO": {"function", "method"},
    "ClustCoef": {"function", "method"},
    "FunctionNR": {"function", "method"},
    "NOM": {"class", "abstractclass", "interface"},
    "NOC": {"class", "abstractclass", "interface"},
    "DIT": {"class", "abstractclass", "interface"},
    "CBO": {"class", "abstractclass", "interface"},
    "RFC": {"class", "abstractclass", "interface"},
    "LCOM4": {"class", "abstractclass", "interface"},
    "TCC": {"class", "abstractclass", "interface"},
    "ClassBC": {"class", "abstractclass", "interface"},
    "Ca": {"module"},
    "Ce": {"module"},
    "A": {"module"},
    "I": {"module"},
    "D": {"module"},
    "ModuleBC": {"module"},
    "ModuleNR": {"module"},
    "Coreness": {"module"},
}

RULE_LABELS = {
    "Rule_ADP": "Acyclic Dependencies Principle",
    "Rule_SDP": "Stable Dependencies Principle",
    "Rule_DIP": "Dependency Inversion Principle",
    "Rule_ISP": "Interface Segregation Principle",
}

ANTIPATTERN_LABELS = {
    "Node_FunctionalDecomp_Count": "Functional Decomposition",
    "Node_Spaghetti_Count": "Spaghetti Code",
    "Node_TheBlob_Count": "The Blob",
    "Node_LavaFlow_Count": "Lava Flow",
    "Node_SwissArmyKnife_Count": "Swiss Army Knife",
}
