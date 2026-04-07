import { getLayoutConfig, getStyleConfig } from '../app/configShared.js';

export class GraphManager {
  constructor(containerElement) {
    this.container = containerElement;
    this.cy = null;
    this.activeTippy = null;
    this.activeHighlightIds = [];
    this.onElementTap = null;
    this._initCytoscape();
  }

  async render(processedElements) {
    return new Promise((resolve) => {
      if (!processedElements || processedElements.length === 0) {
        if (this.cy) this.cy.elements().remove();
        resolve();
        return;
      }

      this.clearHighlights();
      this.cy.elements().remove();
      this.cy.add(processedElements);

      const nodeCount = processedElements.filter((el) => !el.data.source).length;
      const layoutConfig = getLayoutConfig(nodeCount);
      const layout = this.cy.layout(layoutConfig);
      layout.one('layoutstop', () => {
        if (!layoutConfig.fit) {
          this.cy.zoom(1);
          this.cy.center();
        }
        if (this.activeHighlightIds.length > 0) {
          this.highlightNodes(this.activeHighlightIds, { fit: false });
        }
        resolve();
      });
      layout.run();
    });
  }

  setElementTapHandler(handler) {
    this.onElementTap = handler;
  }

  highlightNodes(ids = [], options = {}) {
    if (!this.cy) return { visibleIds: [] };

    const fit = options.fit ?? false;
    const idSet = new Set((ids || []).map(String));
    this.activeHighlightIds = Array.from(idSet);

    this.cy.elements().removeClass('highlight-primary muted');
    if (idSet.size === 0) {
      return { visibleIds: [] };
    }

    const nodes = this.cy.nodes().filter((node) => idSet.has(String(node.id())));
    const connectedEdges = nodes.connectedEdges();

    this.cy.elements().not(nodes).not(connectedEdges).addClass('muted');
    nodes.addClass('highlight-primary');
    connectedEdges.addClass('highlight-primary');

    if (fit && nodes.length > 0) {
      this.cy.fit(nodes, 80);
    }

    return { visibleIds: nodes.map((node) => node.id()) };
  }

  clearHighlights() {
    this.activeHighlightIds = [];
    if (!this.cy) return;
    this.cy.elements().removeClass('highlight-primary muted');
  }

  _initCytoscape() {
    this.container.innerHTML = '';
    this.cy = cytoscape({
      container: this.container,
      textureOnViewport: true,
      pixelRatio: 1,
      hideEdgesOnViewport: true,
      motionBlur: true,
      elements: [],
      style: getStyleConfig(),
    });

    this.cy.on('dblclick', () => this.cy.fit());
    this.cy.on('tap', (evt) => this._handleElementTap(evt));
  }

  _handleElementTap(evt) {
    if (this.activeTippy) {
      this.activeTippy.destroy();
      this.activeTippy = null;
    }

    const ele = evt.target;
    if (ele === this.cy) {
      return;
    }

    if (typeof this.onElementTap === 'function') {
      this.onElementTap(ele.data(), ele);
    }

    const contentHtml = ele.isNode() ? this._nodeTooltip(ele.data()) : this._edgeTooltip(ele.data());
    this.activeTippy = this._makeTippy(ele, contentHtml);
    if (this.activeTippy) {
      this.activeTippy.show();
    }
  }

  _nodeTooltip(data) {
    const skipKeys = new Set(['id', 'label', 'type', 'source', 'target', 'parent', 'violations']);
    let metricsHtml = '';
    for (const [key, value] of Object.entries(data)) {
      if (skipKeys.has(key)) continue;
      if (typeof value === 'number' || (!Number.isNaN(parseFloat(value)) && value !== null && value !== '')) {
        const numVal = Number(value);
        const displayValue = Number.isInteger(numVal) ? numVal : numVal.toFixed(2);
        metricsHtml += `<b>${key}:</b> ${displayValue}<br>`;
      }
    }

    const violationsHtml = Array.isArray(data.violations) && data.violations.length > 0
      ? `<hr style="border-color:#555;margin:6px 0;"><strong style="color:#ff6b6b;">Violations:</strong><br>${data.violations.join('<br>')}`
      : metricsHtml
        ? `<hr style="border-color:#555;margin:6px 0;"><span style="color:#51cf66;">✅ No local rule violation.</span>`
        : '';

    return `
      <div style="font-family: monospace; font-size: 12px; line-height: 1.45; max-width: 320px;">
        <strong style="color:#4cc9f0;font-size:14px;">NODE</strong><br>
        <b>Name:</b> ${escapeHtml(data.label || data.id)}<br>
        <b>Type:</b> ${escapeHtml(data.type || '-')}
        ${metricsHtml ? `<hr style="border-color:#555;margin:6px 0;">${metricsHtml}` : ''}
        ${violationsHtml}
      </div>
    `;
  }

  _edgeTooltip(data) {
    return `
      <div style="font-family: monospace; font-size: 12px; line-height: 1.4;">
        <strong style="color:#ffa500;">EDGE</strong><br>
        <b>Type:</b> ${escapeHtml(data.label || 'Rel')}<br>
        <b>Weight:</b> ${Number(data.weight || 1).toFixed(2)}
      </div>
    `;
  }

  _makeTippy(ele, htmlContent) {
    if (typeof ele.popperRef !== 'function') return null;
    const ref = ele.popperRef();
    const dummyDomEle = document.createElement('div');
    return tippy(dummyDomEle, {
      getReferenceClientRect: ref.getBoundingClientRect,
      trigger: 'manual',
      content: () => {
        const div = document.createElement('div');
        div.innerHTML = htmlContent;
        div.style.textAlign = 'left';
        div.style.background = '#333';
        div.style.color = 'white';
        div.style.padding = '6px 8px';
        div.style.borderRadius = '8px';
        return div;
      },
      arrow: true,
      placement: 'bottom',
      hideOnClick: true,
      interactive: true,
      appendTo: document.body,
    });
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}
