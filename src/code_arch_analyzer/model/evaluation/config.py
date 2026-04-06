# Metrika határértékek (Thresholds)
THRESHOLDS = {
    "NOM_max": 14,
    "DIT_max": 4,
    "NOC_max": 28,
    "CBO_max": 9,
    "RFC_max": 40,
    "ISP_NOM_min": 2,
    "ISP_UR_min": 1 / 3,
    "ClustCost_max_ratio": 0.3,  # A maximálisan elfogadható ClustCost aránya az elméleti maximumhoz képest
    "SwissArmyKnife_Ca_max": 10,  # Maximális afferent coupling interfészeknél
    "LavaFlow_iterations": 5,  # Propagációs lépések száma
}

PARAMS = {
    "lambda_cost": 2,
    "node_rank_damping": 0.85,
    "rule_weights": {
        "Rule_SDP": 0.8,
        "Rule_DIP": 0.6,
        "Rule_ISP": 0.5,
        "Rule_LoD": 0.4,
    },
    "mod_weights": (0.4, 0.4, 0.2),  # w1, w2, w3 a modul kritikussághoz
    "lcom4_gamma": 0.5,
    "tcc_k": 4.5,
    "degeneracy_delta": 1.0,
    "q_alpha": 10.0,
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
