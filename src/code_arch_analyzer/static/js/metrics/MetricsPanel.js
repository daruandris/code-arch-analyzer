import { getScoreState } from "../app/configShared.js";

export class MetricsPanel {
	constructor(container, callbacks = {}) {
		this.container = container;
		this.callbacks = callbacks;
		this.container.addEventListener("click", (event) =>
			this._handleClick(event),
		);
	}

	clear() {
		this.container.innerHTML = "";
		this.container.classList.add("d-none");
	}

	render(viewModel) {
		if (!viewModel || !Array.isArray(viewModel.groups)) {
			this.container.innerHTML =
				'<div class="empty-metrics">No metrics were received yet.</div>';
			this.container.classList.remove("d-none");
			return;
		}

		this.container.innerHTML = `
      <div class="metrics-panel">
        <div class="metrics-toolbar">
          <div>
            <h5 class="mb-1">Quality overview</h5>
            <div class="text-muted small">A négy fő minőségi csoport látszik alapból. Kattintással lenyithatók a részletek, szabályok és antiminták.</div>
          </div>
          <div class="legend-inline">
            <span class="legend-chip low">0–49</span>
            <span class="legend-chip medium">50–79</span>
            <span class="legend-chip high">80–100</span>
          </div>
        </div>
        <div class="summary-grid">
          ${viewModel.groups.map((group) => renderSummaryCard(group)).join("")}
        </div>
        <div class="d-flex flex-column gap-3">
          ${viewModel.groups.map((group) => renderGroupDetails(group)).join("")}
        </div>
      </div>
    `;
		this.container.classList.remove("d-none");
	}

	_handleClick(event) {
		const trigger = event.target.closest("[data-action]");
		if (!trigger) return;

		const action = trigger.dataset.action;
		const ids = (trigger.dataset.ids || "")
			.split(",")
			.map((item) => item.trim())
			.filter(Boolean);

		let highlightSelection = null;
		if (trigger.dataset.highlight) {
			try {
				highlightSelection = JSON.parse(trigger.dataset.highlight);
			} catch (error) {
				console.warn(
					"Failed to parse highlight payload from metrics panel.",
					error,
				);
			}
		}

		if (
			action === "highlight" &&
			typeof this.callbacks.onHighlight === "function"
		) {
			this.callbacks.onHighlight(
				highlightSelection || {
					nodeIds: ids,
					edgeSpecs: [],
					includeEdgesBetweenNodes: false,
				},
				trigger.dataset.label || "Selection",
			);
		}

		if (
			action === "clear-highlight" &&
			typeof this.callbacks.onClearHighlight === "function"
		) {
			this.callbacks.onClearHighlight();
		}
	}
}

function renderSummaryCard(group) {
	const score = group.score;
	const safeScore =
		score == null ? 0 : Math.max(0, Math.min(100, Number(score)));
	const scoreState = getScoreState(score);
	return `
    <div class="summary-card">
      <div class="summary-header">
        <div>
          <div class="fw-bold">${escapeHtml(group.title)}</div>
          <div class="summary-caption">${escapeHtml(group.description)}</div>
        </div>
        <div class="summary-score ${scoreClass(scoreState)}">${formatPercent(score)}</div>
      </div>
      <div class="score-bar">
        <div class="score-bar-fill ${barClass(scoreState)}" style="width:${safeScore}%;"></div>
      </div>
    </div>
  `;
}

function renderGroupDetails(group) {
	return `
    <details class="summary-group">
      <summary>
        <div>
          <div class="fw-bold">${escapeHtml(group.title)}</div>
          <div class="item-subtle">${escapeHtml(group.description)}</div>
        </div>
        <span class="value-pill ${valueClass(group.scoreState)}">${formatPercent(group.score)}</span>
      </summary>
      <div class="summary-group-body">
        <section class="group-section">
          <h6>1. Milyen metrikák számítottak bele?</h6>
          ${group.metricsRows
						.map(
							(row) => `
            <div class="metric-row">
              <div class="metric-meta">
                <span class="metric-label">${escapeHtml(row.label)}</span>
                <span class="metric-description">${escapeHtml(row.description)}</span>
              </div>
              <span class="value-pill ${valueClass(getScoreState(row.value))}">${formatPercent(row.value)}</span>
            </div>
          `,
						)
						.join("")}
        </section>

        <section class="group-section">
          <h6>2. Milyen metrika büntetések voltak?</h6>
          ${group.penalties
						.map(
							(penalty) => `
            <div class="penalty-row">
              <div class="metric-meta">
                <span class="metric-label">${escapeHtml(penalty.label)}</span>
                ${penalty.hasCriticalityCompare ? `<span class="metric-description">without criticality: -${formatPercentRaw(penalty.altValue)}</span>` : ""}
              </div>
              <span class="value-pill ${penalty.value > 0 ? "value-danger" : "value-muted"}">-${formatPercentRaw(penalty.value)}</span>
            </div>
          `,
						)
						.join("")}
        </section>

        <section class="group-section">
          <h6>3. Milyen szabályok sérültek?</h6>
          <div class="mb-2 fw-semibold text-danger">Failed rules</div>
          ${group.violatedRules.length > 0 ? group.violatedRules.map(renderRuleDetails).join("") : '<div class="item-subtle">No failed rule in this group.</div>'}
          <div class="mt-3 mb-2 fw-semibold text-success">Successful rules</div>
          ${group.successfulRules.length > 0 ? group.successfulRules.map(renderRuleDetails).join("") : '<div class="item-subtle">No successful rule available in this group.</div>'}
        </section>

        <section class="group-section">
          <h6>4. Kapcsolódó antipatternök</h6>
          ${group.antipatterns.map(renderAntipatternDetails).join("")}
        </section>
      </div>
    </details>
  `;
}

function renderRuleDetails(rule) {
	const idsAttr = rule.affectedNodeIds.join(",");
	const highlightAttr = escapeHtmlAttr(
		JSON.stringify(
			rule.highlightSelection || {
				nodeIds: rule.affectedNodeIds,
				edgeSpecs: [],
				includeEdgesBetweenNodes: false,
			},
		),
	);
	return `
    <details class="nested-detail">
      <summary>
        <div class="rule-meta">
          <span class="rule-label">${escapeHtml(rule.label)}</span>
          <span class="item-subtle">${escapeHtml(rule.description)}</span>
        </div>
        <div class="d-flex align-items-center gap-2">
          <span class="rule-status ${rule.passed ? "text-success" : "text-danger"}">${rule.passed ? "✅ passed" : "❌ violated"}</span>
          <span class="value-pill ${rule.penalty > 0 ? "value-danger" : "value-success"}">-${formatPercentRaw(rule.penalty)}</span>
        </div>
      </summary>
      <div class="nested-body">
        <div class="item-subtle">Affected nodes: ${rule.affectedNodeLabels.length}</div>
        <div class="item-subtle">Affected edges: ${Number(rule.affectedEdgeCount || 0)}</div>
        ${
					rule.affectedNodeLabels.length > 0
						? `
          <ul class="entity-list">
            ${rule.affectedNodeLabels.map((item) => `<li><strong>${escapeHtml(item.label)}</strong> <span class="item-subtle">(${escapeHtml(item.type)})</span></li>`).join("")}
          </ul>
          <div class="metric-actions">
            <button type="button" class="btn btn-outline-warning" data-action="highlight" data-label="${escapeHtmlAttr(rule.label)}" data-ids="${escapeHtmlAttr(idsAttr)}" data-highlight="${highlightAttr}">Highlight on graph</button>
            <button type="button" class="btn btn-outline-secondary" data-action="clear-highlight">Clear highlight</button>
          </div>
        `
						: '<div class="item-subtle mt-2">A backend currently does not expose more precise affected nodes for this rule, or the current analysis found none.</div>'
				}
      </div>
    </details>
  `;
}

function renderAntipatternDetails(ap) {
	const idsAttr = ap.affectedNodeIds.join(",");
	const highlightAttr = escapeHtmlAttr(
		JSON.stringify(
			ap.highlightSelection || {
				nodeIds: ap.affectedNodeIds,
				edgeSpecs: [],
				includeEdgesBetweenNodes: false,
			},
		),
	);
	const scoreText = ap.id.startsWith("Node_")
		? `${ap.count} node(s)`
		: `${formatPercentRaw(ap.riskPercent)} risk`;
	const statusClass = ap.violated ? "text-danger" : "text-success";
	const badgeClass = ap.violated ? "value-danger" : "value-success";
	const scopeText = ap.details?.scope ? `Scope: ${ap.details.scope}` : null;

	return `
    <details class="nested-detail">
      <summary>
        <div class="antipattern-meta">
          <span class="antipattern-label">${escapeHtml(ap.label)}</span>
          <span class="item-subtle">${escapeHtml(ap.description)}</span>
        </div>
        <div class="d-flex align-items-center gap-2">
          <span class="rule-status ${statusClass}">${ap.violated ? "⚠️ violated" : "✅ monitored"}</span>
          <span class="value-pill ${badgeClass}">${escapeHtml(scoreText)}</span>
        </div>
      </summary>
      <div class="nested-body">
        ${scopeText ? `<div class="item-subtle mb-2">${escapeHtml(scopeText)}</div>` : ""}
        <div class="item-subtle">Affected nodes: ${ap.affectedNodeLabels.length}</div>
        <div class="item-subtle">Affected edges: ${Number(ap.affectedEdgeCount || 0)}</div>
        ${
					ap.affectedNodeLabels.length > 0
						? `
          <ul class="entity-list">
            ${ap.affectedNodeLabels.map((item) => `<li><strong>${escapeHtml(item.label)}</strong> <span class="item-subtle">(${escapeHtml(item.type)})</span></li>`).join("")}
          </ul>
          <div class="metric-actions">
            <button type="button" class="btn btn-outline-warning" data-action="highlight" data-label="${escapeHtmlAttr(ap.label)}" data-ids="${escapeHtmlAttr(idsAttr)}" data-highlight="${highlightAttr}">Highlight on graph</button>
            <button type="button" class="btn btn-outline-secondary" data-action="clear-highlight">Clear highlight</button>
          </div>
        `
						: '<div class="item-subtle mt-2">No concrete node list is available yet for this global antipattern in the current backend response.</div>'
				}
      </div>
    </details>
  `;
}

function formatPercent(value) {
	if (value == null || Number.isNaN(value)) return "N/A";
	return `${Number(value).toFixed(2)}%`;
}

function formatPercentRaw(value) {
	if (value == null || Number.isNaN(value)) return "0.00%";
	return `${Number(value).toFixed(2)}%`;
}

function valueClass(scoreState) {
	if (scoreState === "low") return "value-danger";
	if (scoreState === "medium") return "value-warning";
	if (scoreState === "high") return "value-success";
	return "value-muted";
}

function scoreClass(scoreState) {
	if (scoreState === "low") return "text-danger";
	if (scoreState === "medium") return "text-warning";
	if (scoreState === "high") return "text-success";
	return "text-muted";
}

function barClass(scoreState) {
	if (scoreState === "low") return "score-low";
	if (scoreState === "medium") return "score-medium";
	if (scoreState === "high") return "score-high";
	return "score-low";
}

function escapeHtml(value) {
	return String(value)
		.replaceAll("&", "&amp;")
		.replaceAll("<", "&lt;")
		.replaceAll(">", "&gt;")
		.replaceAll('"', "&quot;")
		.replaceAll("'", "&#039;");
}

function escapeHtmlAttr(value) {
	return escapeHtml(value).replaceAll(",", "&#44;");
}
