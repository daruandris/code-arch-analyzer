import { getLayoutConfig, getStyleConfig } from '../app/configShared.js';

export class GraphManager {
  constructor(containerElement) {
    this.container = containerElement;
    this.cy = null;
    this.activeTippy = null;
    this.activeHighlightSelection = null;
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

      const preservedSelection = this.activeHighlightSelection;
      this.clearHighlights({ preserveSelection: true });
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
        if (preservedSelection) {
          this.highlightSelection(preservedSelection, { fit: false });
        }
        resolve();
      });
      layout.run();
    });
  }

  setElementTapHandler(handler) {
    this.onElementTap = handler;
  }

  highlightSelection(selection = null, options = {}) {
    if (!this.cy) return { visibleNodeIds: [], visibleEdgeIds: [] };

    const fit = options.fit ?? false;
    const normalized = normalizeHighlightSelection(selection);
    this.activeHighlightSelection = normalized;

    this.cy.elements().removeClass('highlight-primary muted');
    if (!normalized) {
      return { visibleNodeIds: [], visibleEdgeIds: [] };
    }

    const nodeIdSet = new Set(normalized.nodeIds);
    const nodes = this.cy.nodes().filter((node) => nodeIdSet.has(String(node.id())));

    const explicitEdges = this.cy.edges().filter((edge) => normalized.edgeSpecs.some((spec) => edgeMatchesSpec(edge, spec)));
    let inferredEdges = this.cy.collection();
    if (normalized.includeEdgesBetweenNodes && nodeIdSet.size > 0) {
      inferredEdges = this.cy.edges().filter((edge) => {
        const src = String(edge.data('source'));
        const tgt = String(edge.data('target'));
        return nodeIdSet.has(src) && nodeIdSet.has(tgt);
      });
    }

    const edges = explicitEdges.union(inferredEdges);
    const highlighted = nodes.union(edges);
    this.cy.elements().not(highlighted).addClass('muted');
    nodes.addClass('highlight-primary');
    edges.addClass('highlight-primary');

    if (fit && highlighted.length > 0) {
      this.cy.fit(highlighted, 80);
    }

    return {
      visibleNodeIds: nodes.map((node) => node.id()),
      visibleEdgeIds: edges.map((edge) => edge.id()),
    };
  }

  highlightNodes(ids = [], options = {}) {
    return this.highlightSelection({ nodeIds: ids, edgeSpecs: [], includeEdgesBetweenNodes: false }, options);
  }

  clearHighlights(options = {}) {
    if (!options.preserveSelection) {
      this.activeHighlightSelection = null;
    }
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

function normalizeHighlightSelection(selection) {
  if (!selection || typeof selection !== 'object') return null;

  const nodeIds = Array.from(new Set((selection.nodeIds || selection.node_ids || []).map((id) => String(id)).filter(Boolean)));
  const edgeSpecs = normalizeEdgeSpecs(selection.edgeSpecs || selection.edge_specs || []);
  const includeEdgesBetweenNodes = !!(selection.includeEdgesBetweenNodes ?? selection.include_edges_between_nodes);

  if (nodeIds.length === 0 && edgeSpecs.length === 0 && !includeEdgesBetweenNodes) {
    return null;
  }

  return {
    nodeIds,
    edgeSpecs,
    includeEdgesBetweenNodes,
  };
}

function normalizeEdgeSpecs(items) {
  const seen = new Set();
  const normalized = [];

  for (const item of items || []) {
    if (!item || typeof item !== 'object') continue;
    const sourceId = item.sourceId ?? item.source_frontend_id ?? item.source_id ?? item.source;
    const targetId = item.targetId ?? item.target_frontend_id ?? item.target_id ?? item.target;
    if (sourceId == null || targetId == null) continue;

    const spec = {
      sourceId: String(sourceId),
      targetId: String(targetId),
      label: item.label ?? null,
      directed: item.directed !== false,
    };
    const key = `${spec.sourceId}|${spec.targetId}|${spec.label ?? '*'}|${spec.directed ? '1' : '0'}`;
    if (seen.has(key)) continue;
    seen.add(key);
    normalized.push(spec);
  }

  return normalized;
}

function edgeMatchesSpec(edge, spec) {
  const src = String(edge.data('source'));
  const tgt = String(edge.data('target'));
  const label = edge.data('label');

  const sameDirection = src === spec.sourceId && tgt === spec.targetId;
  const reverseDirection = !spec.directed && src === spec.targetId && tgt === spec.sourceId;
  if (!sameDirection && !reverseDirection) return false;

  if (spec.label == null || spec.label === '') return true;
  return label === spec.label;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}
