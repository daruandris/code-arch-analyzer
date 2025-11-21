document.querySelector("#upload_form").addEventListener("submit", async (e) => {
    e.preventDefault()
    const folderPath = document.querySelector("#path_input").value
    
    const funcToggleBtn = document.querySelector("#showFunctionsToggle");
    const classToggleBtn = document.querySelector("#showClassesToggle");

    const res = await fetch('/analyze', {
        method: 'POST',
        headers: {'Content-type' : 'application/json'},
        body: JSON.stringify({path : folderPath})
    })

    const result = await res.json()
    const allElements = result.elements;

    const cyContainer = document.querySelector("#cy");

    cyContainer.innerHTML = "";
    const cy = cytoscape({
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
                    "background-color": ele => {
                        const t = ele.data("type");
                        if (t === "class" || t === "class_declaration") return "#4CC9F0";
                        if (t === "module") return "#FFA500";
                        if (t === "method_definition" || 
                            t === "function_declaration" || 
                            t === "function_expression" || 
                            t === "arrow_function") return "#43AA8B";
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
                    "line-color": "#888",
                    "target-arrow-color": "#888",
                    "target-arrow-shape": "triangle",
                    "curve-style": "bezier"
                }
            },
            {
                selector: ":selected",
                style : {
                    "border-width" : 3,
                    "border-color" : "#FFD700",
                    "line-color": "#333",
                    "target-arrow-color": "#333"
                }
            }
        ]
    });

    cy.on("dblclick", () => cy.fit());

    let activeTippy = null;

    const makeTippy = (ele, textContent) => {
        if (typeof ele.popperRef !== 'function') {
            console.error("Cytoscape Popper kiegészítő nincs betöltve!");
            return null;
        }
        const ref = ele.popperRef();
        const dummyDomEle = document.createElement('div');
        const tip = tippy(dummyDomEle, {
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

        return tip;
    };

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
                </div>
            `;
        } else if (ele.isEdge()) {
            contentHtml = `
                <div style="font-family: monospace; font-size: 12px;">
                    <strong style="color: #FFA500;">EDGE</strong><br>
                    <b>Type:</b> ${data.label || 'Rel'}<br>
                </div>
            `;
        }

        activeTippy = makeTippy(ele, contentHtml);
        activeTippy.show();
    });

    const filterElements = (elements, showFunctions, showClasses) => {
        const nodes = elements.filter(el => !el.data.source);
        const edges = elements.filter(el => el.data.source);

        const parentMap = {};
        edges.forEach(edge => {
            if (edge.data.label === 'CONTAINS') {
                parentMap[edge.data.target] = edge.data.source;
            }
        });

        const functionTypes = ["function_declaration", "function_expression", "method_definition", "arrow_function"];
        const classTypes = ["class", "class_declaration"];

        const isExplicitlyHidden = (node) => {
            const type = node.data.type;
            
            if (!showFunctions && functionTypes.includes(type)) {
                return true;
            }
            
            if (!showClasses && classTypes.includes(type)) {
                return true;
            }

            return false;
        };

        const visibilityCache = {};

        const isHidden = (nodeId) => {
            if (visibilityCache[nodeId] !== undefined) {
                return visibilityCache[nodeId];
            }

            const node = nodes.find(n => n.data.id === nodeId);
            if (!node) return true;

            if (isExplicitlyHidden(node)) {
                visibilityCache[nodeId] = true;
                return true;
            }
            const parentId = parentMap[nodeId];
            if (parentId) {
                const parentHidden = isHidden(parentId);
                if (parentHidden) {
                    visibilityCache[nodeId] = true;
                    return true;
                }
            }

            visibilityCache[nodeId] = false;
            return false;
        };

        const visibleNodes = nodes.filter(node => !isHidden(node.data.id));
        const visibleNodeIds = new Set(visibleNodes.map(n => n.data.id));

        const visibleEdges = edges.filter(edge => 
            visibleNodeIds.has(edge.data.source) && visibleNodeIds.has(edge.data.target)
        );

        return [...visibleNodes, ...visibleEdges];
    };

    const renderGraph = () => {
        const showFunctions = funcToggleBtn.checked;
        const showClasses = classToggleBtn.checked;

        cy.elements().remove();
        const elementsToAdd = filterElements(allElements, showFunctions, showClasses);
        
        cy.add(elementsToAdd);
        cy.layout(
            { 
                name: 'fcose',
                quality: "proof",
                randomize: true, 
                animate: false,
                fit: true,
                nodeDimensionsIncludeLabels: true,
            }).run();
    };
    
    renderGraph();
    
    funcToggleBtn.addEventListener('change', renderGraph);
    classToggleBtn.addEventListener('change', renderGraph);
});