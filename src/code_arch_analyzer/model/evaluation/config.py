# Metrika határértékek (Thresholds)
THRESHOLDS = {
    "NOM_max": 14,
    "DIT_max": 4,
    "NOC_max": 28,
    "CBO_max": 9,
    "RFC_max": 40,
    "ISP_NOM_min": 2,
    "ISP_UR_min": 1 / 3,
    "ClustCost_max_ratio": 0.3,
    "SwissArmyKnife_Ca_max": 10,
    "LavaFlow_iterations": 5,
}

PARAMS = {
    "lambda_cost": 2,
    "node_rank_damping": 0.85,
    "rule_weights": {
        "Rule_ADP": 0.9,
        "Rule_SDP": 0.8,
        "Rule_DIP": 0.6,
        "Rule_ISP": 0.4,
        "Rule_LoD": 0.35,
    },
    "mod_weights": (0.4, 0.4, 0.2),
    "lcom4_gamma": 0.5,
    "tcc_k": 4.5,
    "mq_k": 10.0,
    "mq_mu": 0.3,
    "degeneracy_delta": 2.0,
    "q_alpha": 10.0,
    "q_midpoint": 0.15,
    "d_weight_lambda": 0.05,
}

NORMALIZATION_PARAMS = {
    "clustcoef_exponent": 0.8,
    "lcom4_gamma": 0.5,
    "tcc_k": 4.5,
    "mq_k": 10.0,
    "mq_mu": 0.3,
    "degeneracy_delta": 2.0,
    "q_alpha": 10.0,
    "q_midpoint": 0.15,
    "d_weight_lambda": 0.05,
}

CRITICALITY_CONFIG = {
    "alpha_by_type": {
        "function": 0.35,
        "method": 0.35,
        "class": 0.6,
        "abstractclass": 0.6,
        "interface": 0.5,
        "module": 0.5,
    },
    "module_weights": (0.4, 0.4, 0.2),
}

PENALTY_CONFIG = {
    "metric_beta": {
        "NOM": 0.25,
        "NOC": 0.8,
        "DIT": 0.7,
        "CBO": 0.25,
        "RFC": 0.25,
    },
    "rule_beta": {
        "Rule_ADP": 0.9,
        "Rule_SDP": 0.4,
        "Rule_DIP": 0.2,
        "Rule_ISP": 0.2,
        "Rule_LoD": 0.1,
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
            "Rule_LoD": False,
        },
    },
}

QUALITY_ATTRIBUTE_CONFIG = {
    "P1_Modularity": {"P_Q": 0.4, "P_MQ": 0.4, "P_ClustCost": 0.2},
    "P2_StructuralComplexity": {
        "P_PC": 0.2,
        "P_ClustCoef": 0.4,
        "P_ClustCost": 0.4,
    },
    "P3_OODesignQuality": {"P_TCC": 0.4, "P_LCOM4": 0.3, "P_D": 0.3},
    "P4_Resilience": {"P_Degeneracy": 0.4, "P_PC": 0.6},
}

ANTIPATTERN_CONFIG = {
    "FunctionalDecomp": {
        "risk_threshold": 0.7,
        "min_class_methods": 3,
        "theta_nom": THRESHOLDS["NOM_max"],
        "theta_dc": 3,
        "min_used_data_classes": 1,
        "candidate_types": ("class", "abstractclass"),
        "data_class_types": ("class",),
        "data_class_min_attributes": 1,
        "data_class_max_behavior_methods": 0,
        "excluded_data_class_name_tokens": (
            "Exception",
            "Impl",
            "Handler",
            "Parser",
            "Validator",
            "Resolver",
            "Serializer",
            "Factory",
            "Grammar",
            "Symbols",
        ),
    },
    "Spaghetti": {
        "risk_threshold": 0.7,
        "weights": {
            "macro": 0.4,
            "micro": 0.3,
            "cycles": 0.3,
        },
        "fo_absolute_max": 15,  # A kritikus Fan-Out határ
        "fo_density_critical": 0.05,  # Ha a függvények 5%-a átlépi a határt, az maximális rizikó
        "cc_absolute_max": 15,  # Magas komplexitás határa (McCabe szerint 10-15 felett már rossz)
        "cc_density_critical": 0.05,  # Ha a függvények 5%-a átlépi a határt, az maximális rizikó
        "scc_safe_size": 3,  # Megengedett körméret (pl. delegáltak, eventek)
        "scc_critical_size": 15,  # Gigantikus kör, ami azonnali 100% ciklus-rizikót jelent
        "low_clust_threshold": 0.2,
        "class_tcc_threshold": 0.33,
        "class_lcom4_threshold": 2.0,
        "function_weights": {
            "high_fo": 0.30,
            "high_cc": 0.45,
            "low_clust": 0.25,
        },
    },
    "StovePipe": {
        "risk_threshold": 0.7,
        "theta_wide": 4.0,
        "weights": {"density": 0.4, "adhoc": 0.6},
    },
}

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
    "Rule_LoD": "Law of Demeter",
}

ANTIPATTERN_LABELS = {
    "Node_FunctionalDecomp_Count": "Functional Decomposition",
    "Node_Spaghetti_Count": "Spaghetti Code",
    "Global_StovePipe": "StovePipe System",
    "Node_TheBlob_Count": "The Blob",
    "Node_LavaFlow_Count": "Lava Flow",
    "Node_SwissArmyKnife_Count": "Swiss Army Knife",
}

GROUP_DEFINITIONS = {
    "P1_Modularity": {
        "title": "Modularity",
        "description": "A rendszer tagoltsága, függőségi szerkezete és moduláris leválaszthatósága.",
        "metrics": list(QUALITY_ATTRIBUTE_CONFIG["P1_Modularity"].keys()),
        "penalties": [],
        "rules": [],
    },
    "P2_StructuralComplexity": {
        "title": "Structural complexity",
        "description": "A szerkezet bonyolultsága és a kapcsolatok összetettsége.",
        "metrics": list(QUALITY_ATTRIBUTE_CONFIG["P2_StructuralComplexity"].keys()),
        "penalties": ["Metric_CBO", "Metric_RFC", "Metric_NOM"],
        "rules": [],
    },
    "P3_OODesignQuality": {
        "title": "OO design quality",
        "description": "Kohézió, felelősségszétválasztás és objektumorientált tervezési minőség.",
        "metrics": list(QUALITY_ATTRIBUTE_CONFIG["P3_OODesignQuality"].keys()),
        "penalties": [
            "Metric_DIT",
            "Metric_NOC",
            "Rule_DIP",
            "Rule_ISP",
            "Rule_LoD",
        ],
        "rules": ["Rule_DIP", "Rule_ISP", "Rule_LoD"],
    },
    "P4_Resilience": {
        "title": "Resilience",
        "description": "A rendszer ellenállóképessége hibaterjedéssel, ciklikus függőségekkel és strukturális törékenységgel szemben.",
        "metrics": list(QUALITY_ATTRIBUTE_CONFIG["P4_Resilience"].keys()),
        "penalties": ["Rule_ADP", "Rule_SDP"],
        "rules": ["Rule_ADP", "Rule_SDP"],
    },
}
