import { getLayoutConfig, getStyleConfig } from './config.js';

export class GraphManager {
    constructor(containerElement) {
        this.container = containerElement;
        this.cy = null;
        this.activeTippy = null;
        this._initCytoscape();
    }

    render(processedElements) {
        return new Promise((resolve) => {
            if (!processedElements || processedElements.length === 0) {
                if (this.cy) this.cy.elements().remove();
                resolve();
                return;
            }

            this.cy.elements().remove();
            this.cy.add(processedElements);

            const nodeCount = processedElements.filter(el => !el.data.source).length;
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
            contentHtml = `<div style="font-family: monospace; font-size: 12px;"><strong style="color: #4CC9F0;">NODE</strong><br><b>Name:</b> ${data.label}<br><b>Type:</b> ${data.type}<br></div>`;
        } else if (ele.isEdge()) {
            contentHtml = `<div style="font-family: monospace; font-size: 12px;"><strong style="color: #FFA500;">EDGE</strong><br><b>Type:</b> ${data.label || 'Rel'}<br><b>Weight:</b> ${data.weight || 1}<br></div>`;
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
            arrow: true, placement: 'bottom', hideOnClick: false, interactive: true, appendTo: document.body
        });
    }
}