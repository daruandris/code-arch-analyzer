export const TYPES = {
    FUNCTIONS: ["function", "method"],
    CLASSES: ["class", "abstractclass", "interface"],
    EXTERNAL: ["extmodule", "extclass"],
    MODULES: ["module", "namespace"],
    ATTRIBUTES: ["attribute"]
};

export const WEIGHTED_EDGE_TYPES = [
    "calls", 
    "references", 
    "internal_api_call", 
    "interop_call", 
    "message_exchange",
    "process_spawn"
];

export const getLayoutConfig = (nodeCount) => {
    let config = {
        name: 'fcose',
        quality: "proof",
        randomize: true, 
        animate: false,
        nodeDimensionsIncludeLabels: true,
        fit: true,
        nodeRepulsion: node => 4500,
        idealEdgeLength: edge => 50,
        nodeSeparation: 75,
        gravity: 0.25,
        numIter: 2500
    };

    if (nodeCount < 50) {
        config.gravity = 0.5;
        config.numIter = 1000;
    } else if (nodeCount < 100) {
        config.fit = false;
        config.nodeRepulsion = node => 15000; 
        config.idealEdgeLength = edge => 100;
        config.gravity = 0.2;
    } else {
        config.fit = false;
        config.nodeRepulsion = node => 45000;
        config.idealEdgeLength = edge => 200;
        config.gravity = 0.1;
        config.numIter = 5000;
    }

    return config;
};

export const getStyleConfig = () => {
    return [
        {
            selector: "node[label]", 
            style: {
                "width": ele => 20 + (ele.degree() * 1.1),
                "height": ele => 20 + (ele.degree() * 1.1),
                "shape": ele => {
                    const t = ele.data("type");
                    if (TYPES.ATTRIBUTES.includes(t)) return "diamond";
                    return "ellipse";
                },
                "background-color": ele => {
                    const t = ele.data("type");
                    if (TYPES.CLASSES.includes(t)) return "#4CC9F0";
                    if (TYPES.MODULES.includes(t)) return "#FFA500";
                    if (TYPES.FUNCTIONS.includes(t)) return "#43AA8B";
                    if (TYPES.EXTERNAL.includes(t)) return "#FF0000";
                    if (TYPES.ATTRIBUTES.includes(t)) return "#F9C74F";
                    return "#999";
                },
                "label": "data(label)",
                "color": "#fff",
                "font-size": 12,
                "text-valign": "center",
                "text-outline-color": "#333",
                "text-outline-width": 2,
                "min-zoomed-font-size": 10,
            }
        },
        {
            selector: "edge",
            style: {
                "width": ele => 1 + ((ele.data("weight") || 1) * 0.8),
                "curve-style": "bezier",
                "target-arrow-shape": "triangle",
                "line-color": ele => getEdgeColor(ele.data("label")),
                "target-arrow-color": ele => getEdgeColor(ele.data("label")),
                "line-style": ele => getEdgeStyle(ele.data("label")),
                "label": ele => {
                    // Ha a súly nagyobb mint 1, kiírjuk az élre
                    const w = ele.data("weight");
                    return w > 1 ? `${ele.data("label")} (${w})` : "";
                },
                "font-size": 8,
                "text-rotation": "none",
                "text-margin-y": -10,
                "text-background-opacity": 0.8,
                "text-background-color": "#333",
                "color": "#fff"
            }
        },
        {
            selector: ":selected",
            style : { "border-width" : 3, "border-color" : "#FFD700" }
        }
    ];
};

function getEdgeColor(label) {
    if (label === "imports") return "#3498db";
    if (label === "implements" || label === "inherits") return "#9b59b6";
    if (["calls", "internal_api_call", "interop_call"].includes(label)) return "#e74c3c";
    if (label === "references") return "#F9C74F";
    if (["process_spawn", "message_exchange"].includes(label)) return "#2ecc71";
    if (label === "contains") return "#555";
    return "#888";
}

function getEdgeStyle(label) {
    if (["imports", "implements", "inherits", "process_spawn"].includes(label)) return "dashed";
    if (["references", "message_exchange"].includes(label)) return "dotted";
    return "solid";
}

export const ELEMENT_TRESHOLD = 5000;