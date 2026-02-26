// Frissített típusok az új gráfmodell alapján
const FUNCTION_TYPES = ["function", "method"];
const CLASS_TYPES = ["class", "abstract_class"];
const EXTERNAL_TYPES = ["external_module", "external_class"];
const MODULE_TYPES = ["module"];

let allElements = [];
let cy = null;

// DOM elemek
const funcToggleBtn = document.querySelector("#showFunctionsToggle");
const classToggleBtn = document.querySelector("#showClassesToggle");
const extToggleBtn = document.querySelector("#showExternalToggle"); 
const cyContainer = document.querySelector("#cy");
const uploadForm = document.querySelector("#upload_form");
const pathInput = document.querySelector("#path_input");

//függvények
function makeTippy(ele, textContent){
    if (typeof ele.popperRef !== 'function') return null;
    const ref = ele.popperRef();
    const dummyDomEle = document.createElement('div');
    return tippy(dummyDomEle, {
        getReferenceClientRect: ref.getBoundingClientRect,
        trigger: 'manual',
        content: () => {
            const div = document.createElement('div');
            div.innerHTML = textContent;
            div.style.textAlign = 'left';
            div.style.background = '#333';
            div.style.color = 'white';
            div.style.padding = '5px';
            div.style.borderRadius = '4px';
            return div;
        },
        arrow: true,
        placement: 'bottom',
        hideOnClick: false,
        interactive: true,
        appendTo: document.body
    });
}

function isExplicitlyHidden(node, showFunctions, showClasses, showExternal){
    const type = node.data.type;
    if (!showFunctions && FUNCTION_TYPES.includes(type)) return true;
    if (!showClasses && CLASS_TYPES.includes(type)) return true;
    if (!showExternal && EXTERNAL_TYPES.includes(type)) return true;
    return false;
}

function isHidden(nodeId, nodes, parentMap, visibilityCache, showFunctions, showClasses, showExternal){
    if (visibilityCache[nodeId] !== undefined) return visibilityCache[nodeId];

    const node = nodes.find(n => n.data.id === nodeId);
    if (!node) return true;

    if (isExplicitlyHidden(node, showFunctions, showClasses, showExternal)) {
        visibilityCache[nodeId] = true;
        return true;
    }

    const parentId = parentMap[nodeId];
    if (parentId) {
        const parentHidden = isHidden(parentId, nodes, parentMap, visibilityCache, showFunctions, showClasses, showExternal);
        if (parentHidden) {
            visibilityCache[nodeId] = true;
            return true;
        }
    }

    visibilityCache[nodeId] = false;
    return false;
}

function filterElements(elements, showFunctions, showClasses, showExternal){
    const nodes = elements.filter(el => !el.data.source);
    const edges = elements.filter(el => el.data.source);

    const parentMap = {};
    edges.forEach(edge => {
        if (edge.data.label === 'CONTAINS') {
            parentMap[edge.data.target] = edge.data.source;
        }
    });

    const visibilityCache = {};
    const visibleNodes = nodes.filter(node => 
        !isHidden(node.data.id, nodes, parentMap, visibilityCache, showFunctions, showClasses, showExternal)
    );

    const visibleNodeIds = new Set(visibleNodes.map(n => n.data.id));
    
    const visibleEdges = edges.filter(edge => 
        visibleNodeIds.has(edge.data.source) && visibleNodeIds.has(edge.data.target)
    );

    return [...visibleNodes, ...visibleEdges];
}

function renderGraph(){
    if (allElements.length === 0) return;

    const showFunctions = funcToggleBtn.checked;
    const showClasses = classToggleBtn.checked;
    const showExternal = extToggleBtn ? extToggleBtn.checked : true; 

    if (!cy) {
        initCytoscape();
    }

    cy.elements().remove();
    const elementsToAdd = filterElements(allElements, showFunctions, showClasses, showExternal);
    
    const nodeCount = elementsToAdd.filter(el => !el.data.source).length;

    cy.add(elementsToAdd);

    let layoutConfig = {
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

    console.log(`Aktív node-ok száma: ${nodeCount}`);

    if (nodeCount < 50) {
        layoutConfig.fit = true;
        layoutConfig.nodeRepulsion = node => 4500;
        layoutConfig.idealEdgeLength = edge => 50;
        layoutConfig.gravity = 0.5;
        layoutConfig.numIter = 1000;
    } else if (nodeCount < 100) {
        layoutConfig.fit = false;
        layoutConfig.nodeRepulsion = node => 15000; 
        layoutConfig.idealEdgeLength = edge => 100;
        layoutConfig.gravity = 0.2;
        layoutConfig.numIter = 2500;
    } else {
        layoutConfig.fit = false;
        layoutConfig.nodeRepulsion = node => 45000;
        layoutConfig.idealEdgeLength = edge => 200;
        layoutConfig.gravity = 0.1;
        layoutConfig.numIter = 5000;
    }

    cy.layout(layoutConfig).run();
    
    if (!layoutConfig.fit) {
        cy.zoom(1);
        cy.center();
    }
}

function initCytoscape(){
    cyContainer.innerHTML = "";
    cy = cytoscape({
        container: cyContainer,
        textureOnViewport: true,
        pixelRatio: 1,
        hideEdgesOnViewport: true,
        motionBlur: true,
        elements: [],
        style: [
            {
                selector: "node",
                style: {
                    "width": ele => 20 + (ele.degree() * 1.1),
                    "height": ele => 20 + (ele.degree() * 1.1),
                    "shape": ele => {
                        const t = ele.data("type");
                        if (t === "abstract_class") return "diamond"; // Az Interface-ek / Absztrakt osztályok rombuszok
                        if (t === "module" || t === "external_module") return "round-rectangle"; // Modulok téglaalapok
                        return "ellipse"; // Minden más (osztály, függvény) kör
                    },
                    "background-color": ele => {
                        const t = ele.data("type");
                        if (CLASS_TYPES.includes(t)) return "#4CC9F0";
                        if (MODULE_TYPES.includes(t)) return "#FFA500";
                        if (FUNCTION_TYPES.includes(t)) return "#43AA8B";
                        if (EXTERNAL_TYPES.includes(t)) return "#FF0000";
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
                    "width": 2,
                    "curve-style": "bezier",
                    "target-arrow-shape": "triangle",
                    // Él színek az új típusok alapján
                    "line-color": ele => {
                        const l = ele.data("label");
                        if (l === "IMPORT") return "#3498db";      // Kék az import
                        if (l === "IMPLEMENTS") return "#9b59b6";  // Lila az öröklődés
                        if (l === "CALLS") return "#e74c3c";       // Piros a hívás (későbbre)
                        return "#888";                             // Szürke a CONTAINS
                    },
                    "target-arrow-color": ele => {
                        const l = ele.data("label");
                        if (l === "IMPORT") return "#3498db";
                        if (l === "IMPLEMENTS") return "#9b59b6";
                        if (l === "CALLS") return "#e74c3c";
                        return "#888";
                    },
                    // Szaggatott vonal az Import és Implements élekhez
                    "line-style": ele => {
                        const l = ele.data("label");
                        if (l === "IMPORT" || l === "IMPLEMENTS") return "dashed";
                        return "solid";
                    }
                }
            },
            {
                selector: ":selected",
                style : { "border-width" : 3, "border-color" : "#FFD700" }
            }
        ]
    });

    cy.on("dblclick", () => cy.fit());

    let activeTippy = null;
    cy.on('tap', (evt) => {
        if (activeTippy) {
            activeTippy.destroy();
            activeTippy = null;
        }
        const ele = evt.target;
        if (ele === cy) return;

        const data = ele.data();
        let contentHtml = "";

        if (ele.isNode()) {
            contentHtml = `
                <div style="font-family: monospace; font-size: 12px;">
                    <strong style="color: #4CC9F0;">NODE</strong><br>
                    <b>Name:</b> ${data.label}<br>
                    <b>Type:</b> ${data.type}<br>
                </div>`;
        } else if (ele.isEdge()) {
            contentHtml = `
                <div style="font-family: monospace; font-size: 12px;">
                    <strong style="color: #FFA500;">EDGE</strong><br>
                    <b>Type:</b> ${data.label || 'Rel'}<br>
                </div>`;
        }
        activeTippy = makeTippy(ele, contentHtml);
        activeTippy.show();
    });
}

//eseménykezelők hozzáadása
funcToggleBtn.addEventListener('change', () => {
    if (funcToggleBtn.checked && !classToggleBtn.checked) {
        classToggleBtn.checked = true;
    }
    renderGraph();
});

classToggleBtn.addEventListener('change', () => {
    if (!classToggleBtn.checked) {
        funcToggleBtn.checked = false;
    }
    renderGraph();
});

extToggleBtn.addEventListener('change', () => {
    renderGraph();
});

uploadForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const folderPath = pathInput.value;
    try {
        const res = await fetch('/analyze', {
            method: 'POST',
            headers: {'Content-type' : 'application/json'},
            body: JSON.stringify({path : folderPath})
        });

        const result = await res.json();        
        allElements = result.elements;
        renderGraph();
    } catch (error) {
        console.error("Hiba történt:", error);
        document.querySelector("#output").innerText = "Hiba az elemzés során!";
    }
});