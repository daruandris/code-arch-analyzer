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
    "Mr": {"module"},
    "ModuleBC": {"module"},
    "ModuleNR": {"module"},
    "Coreness": {"module"},
}
