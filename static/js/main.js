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
                        if (t === "method_definition" || t === "function_declaration" || t === "function_expression") return "#43AA8B";
                        return "#999";
                    },
                    "label": "data(label)",
                    "color": "#fff",
                    "font-size": 12,
                    "text-valign": "center",
                    "text-outline-color": "#333",
                    "text-outline-width": 2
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
            }
        ]
    });

    cy.on("dblclick", () => cy.fit());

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
        cy.layout({ name: "cose", animate: true }).run();
    };
    renderGraph();
    toggleBtn.addEventListener('change', () => {
        renderGraph();
    });
});