import { getScoreState } from "../config/metricsConfig.js";
import { escapeHtml, escapeHtmlAttr } from "../utils/html.js";

const METRIC_INFO_TARGETS = [
	{ target: "metric-mq", regex: /\bmodularity quality\b|\bmq\b|p_mq/ },
	{ target: "metric-q", regex: /q[-\s]?modularity|\bp_q\b|^q$/ },
	{ target: "metric-pc", regex: /propagation cost|\bpc\b|p_pc/ },
	{ target: "metric-clustcost", regex: /clust(?:ering)?\s*cost|p_clustcost/ },
	{
		target: "metric-clustcoef",
		regex: /clust(?:ering)?\s*coef|clustering coefficient|p_clustcoef/,
	},
	{ target: "metric-tcc", regex: /tight class cohesion|\btcc\b|p_tcc/ },
	{ target: "metric-lcom4", regex: /lack of cohesion|\blcom4\b|p_lcom4/ },
	{
		target: "metric-d",
		regex: /distance from (?:the )?main sequence|\bp_d\b|^d$/,
	},
	{ target: "metric-degeneracy", regex: /degeneracy|p_degeneracy/ },
	{ target: "metric-nom", regex: /number of methods|\bnom\b|metric_nom/ },
	{ target: "metric-noc", regex: /number of children|\bnoc\b|metric_noc/ },
	{ target: "metric-dit", regex: /depth of inheritance|\bdit\b|metric_dit/ },
	{
		target: "metric-cbo",
		regex: /coupling between objects|\bcbo\b|metric_cbo/,
	},
	{ target: "metric-rfc", regex: /response for class|\brfc\b|metric_rfc/ },
	{ target: "metric-a", regex: /abstractness|\bp_a\b|^a$/ },
	{ target: "metric-i", regex: /instability|\bp_i\b|^i$/ },
	{ target: "metric-ca", regex: /afferent coupling|\bca\b/ },
	{ target: "metric-ce", regex: /efferent coupling|\bce\b/ },
	{ target: "metric-coreness", regex: /coreness/ },
];

const RULE_INFO_TARGETS = [
	{ target: "rule-adp", regex: /\badp\b|acyclic dependencies/ },
	{ target: "rule-sdp", regex: /\bsdp\b|stable dependencies/ },
	{ target: "rule-dip", regex: /\bdip\b|dependency inversion/ },
	{ target: "rule-isp", regex: /\bisp\b|interface segregation/ },
	{ target: "rule-lod", regex: /\blod\b|law of demeter/ },
];

const ANTIPATTERN_INFO_TARGETS = [
	{
		target: "antipattern-functional-decomposition",
		regex: /functional decomposition/,
	},
	{ target: "antipattern-spaghetti", regex: /spaghetti/ },
	{ target: "antipattern-stovepipe", regex: /stove\s*pipe|stovepipe/ },
	{ target: "antipattern-blob", regex: /\bblob\b|the blob/ },
	{ target: "antipattern-lava-flow", regex: /lava\s*flow|lavaflow/ },
	{ target: "antipattern-swiss-army-knife", regex: /swiss army knife/ },
	{
		target: "antipattern-cut-paste",
		regex: /cut.?and.?paste|duplication|duplicated code/,
	},
];

const PENALTY_INFO_TARGETS = [
	...RULE_INFO_TARGETS,
	{
		target: "metric-cbo",
		regex: /\bcbo\b|coupling between objects|metric_cbo/,
	},
	{ target: "metric-rfc", regex: /\brfc\b|response for class|metric_rfc/ },
	{ target: "metric-nom", regex: /\bnom\b|number of methods|metric_nom/ },
	{ target: "metric-noc", regex: /\bnoc\b|number of children|metric_noc/ },
	{ target: "metric-dit", regex: /\bdit\b|depth of inheritance|metric_dit/ },
	{ target: "metric-lcom4", regex: /\blcom4\b|lack of cohesion|metric_lcom4/ },
	{ target: "metric-tcc", regex: /\btcc\b|tight class cohesion|metric_tcc/ },
	{
		target: "metric-d",
		regex: /\bp_d\b|distance from (?:the )?main sequence|\bd\b/,
	},
];

export function renderEmptyMetrics() {
	return '<div class="empty-metrics">No metrics received.</div>';
}

export function renderMetricsPanel(viewModel) {
	const detectedAps = viewModel.antipatterns.filter((ap) => ap.violated);
	const monitoredAps = viewModel.antipatterns.filter((ap) => !ap.violated);

	return `
      <div class="metrics-panel">
        <div class="metrics-toolbar mb-3">
          <div>
            <h5 class="mb-1">Architecture Dashboard</h5>
            <div class="text-muted small">Code quality, architecture metrics and detected design issues.</div>
          </div>
          <button type="button" class="btn btn-outline-secondary btn-sm" data-info-target="info-results">
            How to read results
          </button>
        </div>

        ${renderAntipatternSection(detectedAps, monitoredAps)}

        <h6 class="mt-2 mb-2 fw-bold text-secondary">Quality Categories</h6>
        <div class="summary-grid mb-3">
          ${viewModel.groups.map((group) => renderSummaryCard(group)).join("")}
        </div>
        <div class="d-flex flex-column gap-3 mb-4">
          ${viewModel.groups.map((group) => renderGroupDetails(group)).join("")}
        </div>

        <h6 class="mt-4 mb-2 fw-bold text-secondary">Additional Analysis</h6>
        <div class="row g-3">
            <div class="col-md-6">${renderCodeDuplicationCard(viewModel.codeDuplication)}</div>
            <div class="col-md-6">${renderTopModulesCard(viewModel.topCriticalModules)}</div>
        </div>

        ${renderGraphStats(viewModel.metadata)}
      </div>
    `;
}

function renderAntipatternSection(detectedAps, monitoredAps) {
	return `
        <div class="antipattern-section mb-4 p-3 border rounded bg-white shadow-sm" style="border-left: 4px solid #dc3545 !important;">
            <h5 class="text-danger mb-3 d-flex align-items-center gap-2">
               Detected Antipatterns
               ${infoButton("info-antipatterns", "Antipattern explanation")}
               ${infoButton("info-antipattern-highlights", "Highlight explanation")}
            </h5>
            ${
							detectedAps.length > 0
								? `<div class="d-flex flex-column gap-2">${detectedAps.map(renderAntipatternDetails).join("")}</div>`
								: `<div class="alert alert-success py-2 small mb-0">No antipattern was detected in the system.</div>`
						}
            ${renderMonitoredAntipatterns(monitoredAps)}
        </div>`;
}

function renderMonitoredAntipatterns(monitoredAps) {
	if (monitoredAps.length === 0) return "";

	return `
                <details class="mt-3">
                    <summary class="text-muted small cursor-pointer">Additional monitored patterns without violations</summary>
                    <div class="d-flex flex-column gap-2 mt-2">${monitoredAps.map(renderAntipatternDetails).join("")}</div>
                </details>
            `;
}

function renderGraphStats(metadata) {
	return `
        <div class="mt-5 pt-3 border-top d-flex justify-content-between align-items-center text-muted">
            <div class="small fw-bold">Graph Statistics:</div>
            <div class="d-flex gap-4">
                <div class="small">Nodes: <span class="badge bg-secondary">${metadata.node_count}</span></div>
                <div class="small">Edges: <span class="badge bg-secondary">${metadata.edge_count}</span></div>
            </div>
        </div>`;
}

function renderTopModulesCard(modules) {
	if (!modules || modules.length === 0) {
		return `
        <div class="summary-card h-100">
            <h6 class="fw-bold mb-3 d-flex align-items-center gap-2">Top 5 Critical Modules</h6>
            <div class="empty-metrics text-center py-3">No critical module data is available yet.</div>
        </div>`;
	}

	return `
    <div class="summary-card h-100">
        <h6 class="fw-bold mb-3 d-flex align-items-center gap-2">Top 5 Critical Modules</h6>
        <div class="critical-modules-list">
            ${modules
							.map(
								(m, i) => `
                <div class="critical-module-item">
                    <div class="text-truncate fw-medium" title="${escapeHtml(m.label)}" style="max-width: 70%; font-size: 0.85rem;">
                        <span class="text-muted me-1">#${i + 1}</span> ${escapeHtml(m.label)}
                    </div>
                    <span class="badge bg-danger rounded-pill">Critical</span>
                </div>
            `,
							)
							.join("")}
        </div>
    </div>`;
}

function renderCodeDuplicationCard(dupData) {
	if (!dupData) {
		return `
        <div class="summary-card h-100">
            <h6 class="fw-bold mb-3 d-flex align-items-center gap-2"> Code Duplication (Lizard)</h6>
            <div class="empty-metrics text-center py-3">A duplikációs elemzés eredményeire várunk...</div>
        </div>`;
	}

	const percentage =
		dupData.percentage != null ? Number(dupData.percentage).toFixed(2) : "0.00";
	const bgClass =
		percentage > 15
			? "bg-danger"
			: percentage > 5
				? "bg-warning"
				: "bg-success";

	return `
    <div class="summary-card h-100">
        <h6 class="fw-bold mb-3 d-flex align-items-center gap-2"> Code Duplication</h6>
        <div class="d-flex align-items-center gap-3">
            <div class="duplication-gauge d-flex flex-column align-items-center justify-content-center text-white ${bgClass} rounded-circle shadow-sm" style="width: 70px; height: 70px;">
                <span class="fw-bold fs-5">${percentage}%</span>
            </div>
            <div class="d-flex flex-column">
                <span class="small text-muted fw-bold">Duplikált kódsorok:</span>
                <span class="fs-6 fw-semibold">${dupData.duplicated_lines || 0} sor</span>
            </div>
        </div>
        ${renderDuplicationBlocks(dupData.blocks)}
    </div>`;
}

function renderDuplicationBlocks(blocks) {
	if (!blocks || blocks.length === 0) return "";

	return `
            <div class="mt-3">
                <div class="small fw-bold text-secondary mb-2">Legnagyobb ismétlődések:</div>
                <div class="duplication-blocks" style="max-height: 100px; overflow-y: auto;">
                    ${blocks
											.slice(0, 10)
											.map(
												(b) => `
                        <div class="dup-block-item small mb-1 border-bottom pb-1">
                            <span class="text-primary text-truncate d-inline-block" style="max-width: 60%; vertical-align: bottom;">${escapeHtml(b.file)}</span>
                            <span class="text-muted ms-1">(${escapeHtml(b.lines)} sor)</span>
                        </div>
                    `,
											)
											.join("")}
                </div>
            </div>
        `;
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
        ${renderMetricSection(group.metricsRows)}
        ${renderPenaltySection(group.penalties)}
        ${renderRuleSection(group.violatedRules)}
      </div>
    </details>
  `;
}

function renderMetricSection(metricsRows) {
	return `
        <section class="group-section">
          <h6>1. Relevant metrics</h6>
          ${metricsRows
						.map(
							(row) => `
            <div class="metric-row">
              <div class="metric-meta">
                <span class="metric-label d-inline-flex align-items-center gap-2">
                  ${escapeHtml(row.label)}
                  ${infoButton(metricInfoTarget(row.label), "Metric explanation")}
                </span>
              </div>
              <span class="value-pill ${valueClass(getScoreState(row.value))}">${formatPercent(row.value)}</span>
            </div>
          `,
						)
						.join("")}
        </section>`;
}

function renderPenaltySection(penalties) {
	return `
        <section class="group-section">
          <h6 class="d-flex align-items-center gap-2">
            2. Penalties
            ${infoButton("info-penalties", "Penalty explanation")}
          </h6>
          ${penalties
						.map(
							(p) => `
            <div class="penalty-row">
              <span class="metric-label d-inline-flex align-items-center gap-2">
                ${escapeHtml(p.label)}
                ${infoButton(penaltyInfoTarget(p.label), "Penalty source explanation")}
              </span>
              <span class="value-pill ${p.value > 0 ? "value-danger" : "value-muted"}">-${formatPercentRaw(p.value)}</span>
            </div>
          `,
						)
						.join("")}
        </section>`;
}

function renderRuleSection(violatedRules) {
	return `
        <section class="group-section mb-0">
          <h6 class="d-flex align-items-center gap-2">
            3. Rules
            ${infoButton("info-rules", "Architectural rule explanation")}
          </h6>
          ${violatedRules.length > 0 ? violatedRules.map(renderRuleDetails).join("") : '<div class="item-subtle">No violated rule.</div>'}
        </section>`;
}

function renderRuleDetails(rule) {
	const idsAttr = rule.affectedNodeIds.join(",");
	const highlightAttr = highlightPayloadAttr(
		rule.highlightSelection,
		rule.affectedNodeIds,
	);
	return `
    <details class="nested-detail">
      <summary>
        <div class="rule-meta">
          <span class="rule-label d-inline-flex align-items-center gap-2">
            ${escapeHtml(rule.label)}
            ${infoButton(ruleInfoTarget(rule.label), "Rule explanation")}
          </span>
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
        ${renderAffectedNodes(rule, idsAttr, highlightAttr)}
      </div>
    </details>
  `;
}

function renderAntipatternDetails(ap) {
	const idsAttr = ap.affectedNodeIds.join(",");
	const highlightAttr = highlightPayloadAttr(
		ap.highlightSelection,
		ap.affectedNodeIds,
	);

	// LETISZTÍTOTT SZÖVEG GENERÁLÁS (Minden antiminta darabszám alapú lett)
	let scoreText = "";
	if (ap.id === "Node_FunctionalDecomp_Count") {
		scoreText = `${ap.count} class(es)`;
	} else if (ap.id === "Node_Spaghetti_Count") {
		scoreText = `${ap.count} module(s)`;
	} else {
		scoreText = `${ap.count} node(s)`;
	}

	const statusClass = ap.violated ? "text-danger" : "text-success";
	const badgeClass = ap.violated ? "value-danger" : "value-success";
	const scopeText = ap.details?.scope ? `Scope: ${ap.details.scope}` : null;

	return `
    <details class="nested-detail">
      <summary>
        <div class="antipattern-meta">
          <span class="antipattern-label d-inline-flex align-items-center gap-2">
            ${escapeHtml(ap.label)}
            ${infoButton(antipatternInfoTarget(ap.label), "Antipattern explanation")}
          </span>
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
        ${renderAffectedNodes(ap, idsAttr, highlightAttr, true)}
      </div>
    </details>
  `;
}

function renderAffectedNodes(
	item,
	idsAttr,
	highlightAttr,
	isAntipattern = false,
) {
	if (item.affectedNodeLabels.length === 0) {
		return isAntipattern
			? '<div class="item-subtle mt-2">No concrete affected node was found for this antipattern in the current analysis.</div>'
			: '<div class="item-subtle mt-2">The backend did not provide a precise affected node list for this rule, or there is no affected element.</div>';
	}

	return `
          <ul class="entity-list">
            ${item.affectedNodeLabels.map((node) => renderAffectedNode(node)).join("")}
          </ul>
          <div class="metric-actions">
            <button type="button" class="btn btn-outline-warning" data-action="highlight" data-label="${escapeHtmlAttr(item.label)}" data-ids="${escapeHtmlAttr(idsAttr)}" data-highlight="${highlightAttr}">Highlight on graph</button>
            ${infoButton(isAntipattern ? "info-antipattern-highlights" : "info-results", "Highlight explanation")}
            <button type="button" class="btn btn-outline-secondary" data-action="clear-highlight">Clear highlight</button>
          </div>`;
}

function renderAffectedNode(item) {
	return `<li><strong>${escapeHtml(item.label)}</strong> <span class="item-subtle">(${escapeHtml(item.type)})</span></li>`;
}

function highlightPayloadAttr(selection, affectedNodeIds) {
	return escapeHtmlAttr(
		JSON.stringify(
			selection || {
				nodeIds: affectedNodeIds,
				edgeSpecs: [],
				includeEdgesBetweenNodes: false,
			},
		),
	);
}

function infoButton(target, title) {
	if (!target) return "";

	return `
        <button type="button" class="info-help-btn" data-info-target="${escapeHtmlAttr(target)}" title="${escapeHtmlAttr(title)}" aria-label="${escapeHtmlAttr(title)}" style="border: none; background: transparent; padding: 0; display: inline-flex; align-items: center; justify-content: center; color: currentColor;">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" viewBox="0 0 16 16" style="opacity: 0.6; cursor: pointer;">
              <path d="M8 15A7 7 0 1 1 8 1a7 7 0 0 1 0 14zm0 1A8 8 0 1 0 8 0a8 8 0 0 0 0 16z"/>
              <path d="m8.93 6.588-2.29.287-.082.38.45.083c.294.07.352.176.288.469l-.738 3.468c-.194.897.105 1.319.808 1.319.545 0 1.178-.252 1.465-.598l.088-.416c-.2.176-.492.246-.686.246-.275 0-.375-.193-.304-.533L8.93 6.588zM9 4.5a1 1 0 1 1-2 0 1 1 0 0 1 2 0z"/>
            </svg>
        </button>
    `;
}

function normalizeInfoLabel(label = "") {
	return String(label)
		.toLowerCase()
		.replace(/[()]/g, " ")
		.replace(/_/g, " ")
		.replace(/\s+/g, " ")
		.trim();
}

function findInfoTarget(label, mappings, fallback) {
	const normalized = normalizeInfoLabel(label);
	return (
		mappings.find((item) => item.regex.test(normalized))?.target || fallback
	);
}

function metricInfoTarget(label = "") {
	return findInfoTarget(label, METRIC_INFO_TARGETS, "info-metrics");
}

function penaltyInfoTarget(label = "") {
	return findInfoTarget(label, PENALTY_INFO_TARGETS, "info-penalties");
}

function ruleInfoTarget(label = "") {
	return findInfoTarget(label, RULE_INFO_TARGETS, "info-rules");
}

function antipatternInfoTarget(label = "") {
	return findInfoTarget(label, ANTIPATTERN_INFO_TARGETS, "info-antipatterns");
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
