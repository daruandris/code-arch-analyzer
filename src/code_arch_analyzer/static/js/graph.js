import { TYPES, getLayoutConfig, getStyleConfig } from './config.js';

export class GraphManager {
    constructor(containerElement) {
        this.container = containerElement;
        this.cy = null;
        this.activeTippy = null;
        this._initCytoscape();
    }

    render(elements, toggles) {
        return new Promise((resolve) => {
            if (!elements || elements.length === 0) {
                resolve();
                return;
            }

            this.cy.elements().remove();
            
            const elementsToAdd = this._filterElements(elements, toggles);
            this.cy.add(elementsToAdd);

            const nodeCount = elementsToAdd.filter(el => !el.data.source).length;
            const layoutConfig = getLayoutConfig(nodeCount);

            const layout = this.cy.layout(layoutConfig);
            
            layout.one('layoutstop', () => {
                if (!layoutConfig.fit) {
                    this.cy.zoom(1);
                    this.cy.center();
                }
                resolve();
            });

            layout.run();
        });
    }

    _filterElements(elements, toggles) {
        const nodes = elements.filter(el => !el.data.source);
        const edges = elements.filter(el => el.data.source);
        const parentMap = {};
        const visibilityCache = {};

        edges.forEach(edge => {
            if (edge.data.label === 'contains') {
                parentMap[edge.data.target] = edge.data.source;
            }
        });

        const visibleNodes = nodes.filter(node => 
            !this._isHidden(node.data.id, nodes, parentMap, visibilityCache, toggles)
        );
        
        const visibleNodeIds = new Set(visibleNodes.map(n => n.data.id));
        
        const visibleEdges = edges.filter(edge => {
            if (!toggles.showCalls && (edge.data.label === 'calls' || edge.data.label === 'references')) {
                return false;
            }
            return visibleNodeIds.has(edge.data.source) && visibleNodeIds.has(edge.data.target);
        });

        return [...visibleNodes, ...visibleEdges];
    }

    _isHidden(nodeId, nodes, parentMap, visibilityCache, toggles) {
        if (visibilityCache[nodeId] !== undefined) return visibilityCache[nodeId];

        const node = nodes.find(n => n.data.id === nodeId);
        if (!node) return true;

        if (this._isExplicitlyHidden(node, toggles)) {
            visibilityCache[nodeId] = true;
            return true;
        }

        const parentId = parentMap[nodeId];
        if (parentId) {
            const parentHidden = this._isHidden(parentId, nodes, parentMap, visibilityCache, toggles);
            if (parentHidden) {
                visibilityCache[nodeId] = true;
                return true;
            }
        }

        visibilityCache[nodeId] = false;
        return false;
    }

    _isExplicitlyHidden(node, toggles) {
        const type = node.data.type;
        if (!toggles.showFunctions && TYPES.FUNCTIONS.includes(type)) return true;
        if (!toggles.showClasses && TYPES.CLASSES.includes(type)) return true;
        if (!toggles.showExternal && TYPES.EXTERNAL.includes(type)) return true;
        if (!toggles.showAttributes && TYPES.ATTRIBUTES.includes(type)) return true;
        return false;
    }

    _initCytoscape() {
        this.container.innerHTML = "";
        this.cy = cytoscape({
            container: this.container,
            textureOnViewport: true,
            pixelRatio: 1,
            hideEdgesOnViewport: true,
            motionBlur: true,
            elements: [],
            style: getStyleConfig()
        });

        this.cy.on("dblclick", () => this.cy.fit());
        this.cy.on('tap', (evt) => this._handleElementTap(evt));
    }

    _handleElementTap(evt) {
        if (this.activeTippy) {
            this.activeTippy.destroy();
            this.activeTippy = null;
        }
        
        const ele = evt.target;
        if (ele === this.cy) return;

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
                    <b>Weight:</b> ${data.weight || 1}<br>
                </div>`;
        }
        
        this.activeTippy = this._makeTippy(ele, contentHtml);
        if (this.activeTippy) this.activeTippy.show();
    }

    _makeTippy(ele, textContent) {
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
}