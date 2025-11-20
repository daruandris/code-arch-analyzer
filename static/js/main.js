document.querySelector("#upload_form").addEventListener("submit", async (e) => {
    e.preventDefault()
    const folderPath = document.querySelector("#path_input").value
    const toggleBtn = document.querySelector("#showFunctionsToggle");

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
        elements: [],
        style: [
            {
                selector: "node",
                style: {
                    "background-color": ele => {
                        const t = ele.data("type");
                        if (t === "class" || t === "class_declaration") return "#4CC9F0";
                        if (t === "external_class") return "#FFA500";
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
                    "text-wrap": "wrap",
                    "text-max-width": "120px"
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

    const renderGraph = () => {
        const showFunctions = toggleBtn.checked;
        cy.elements().remove();

        let elementsToAdd = [];

        if (showFunctions) {
            elementsToAdd = allElements;
        } else {
            const functionTypes = ["function_declaration", "function_expression", "method_definition", "arrow_function"];
            const validNodes = allElements.filter(ele => {
                if (ele.data.source) return false;

                const type = ele.data.type;
                return !functionTypes.includes(type);
            });
            const validNodeIds = new Set(validNodes.map(n => n.data.id));
            const validEdges = allElements.filter(ele => {
                if (!ele.data.source) return false;

                return validNodeIds.has(ele.data.source) && validNodeIds.has(ele.data.target);
            });
            elementsToAdd = [...validNodes, ...validEdges];
        }
        cy.add(elementsToAdd);
        cy.layout(
            { 
                name: "cose", 
                animate: true,
                nodeOverlap: 20,
                componentSpacing: 100,
                gravity: 0.25,
            }).run();
    };
    renderGraph();
    toggleBtn.addEventListener('change', () => {
        renderGraph();
    });
});