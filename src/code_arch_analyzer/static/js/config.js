export const TYPES = {
    FUNCTIONS: ["function", "method"],
    CLASSES: ["class", "abstractclass", "interface"],
    EXTERNAL: ["extmodule", "extclass"],
    MODULES: ["module"],
    ATTRIBUTES: ["attribute"]
};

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
                "line-color": ele => {
                    const l = ele.data("label");
                    if (l === "imports") return "#3498db";
                    if (l === "implements" || l === "inherits") return "#9b59b6";
                    if (l === "calls") return "#e74c3c";
                    if (l === "references") return "#F9C74F";
                    return "#888";
                },
                "target-arrow-color": ele => {
                    const l = ele.data("label");
                    if (l === "imports") return "#3498db";
                    if (l === "implements" || l === "inherits") return "#9b59b6";
                    if (l === "calls") return "#e74c3c";
                    if (l === "references") return "#F9C74F";
                    return "#888";
                },
                "line-style": ele => {
                    const l = ele.data("label");
                    if (["imports", "implements", "inherits"].includes(l)) return "dashed";
                    if (l === "references") return "dotted";
                    return "solid";
                }
            }
        },
        {
            selector: ":selected",
            style : { "border-width" : 3, "border-color" : "#FFD700" }
        }
    ];
};

export const ELEMENT_TRESHOLD = 5000;