import { escapeHtml } from "../utils/html.js";

const NODE_TOOLTIP_SKIP_KEYS = new Set([
	"id",
	"label",
	"type",
	"source",
	"target",
	"parent",
	"violations",
	"is_entry_point",
]);

export function renderNodeTooltip(data) {
	const metricsHtml = renderNodeMetrics(data);
	const violationsHtml = renderNodeViolations(data, metricsHtml);
	const entryPointHtml = data.is_entry_point ? renderEntryPointBadge() : "";

	return `
      <div style="font-family: monospace; font-size: 12px; line-height: 1.45; max-width: 320px;">
		${entryPointHtml}
        <strong style="color:#4cc9f0;font-size:14px;">NODE</strong><br>
        <b>Name:</b> ${escapeHtml(data.label || data.id)}<br>
        <b>Type:</b> ${escapeHtml(data.type || "-")}
        ${metricsHtml ? `<hr style="border-color:#555;margin:6px 0;">${metricsHtml}` : ""}
        ${violationsHtml}
      </div>
    `;
}

export function renderEdgeTooltip(data) {
	return `
      <div style="font-family: monospace; font-size: 12px; line-height: 1.4;">
        <strong style="color:#ffa500;">EDGE</strong><br>
        <b>Type:</b> ${escapeHtml(data.label || "Rel")}<br>
        <b>Weight:</b> ${Number(data.weight || 1).toFixed(2)}
      </div>
    `;
}

function renderNodeMetrics(data) {
	let html = "";
	for (const [key, value] of Object.entries(data)) {
		if (NODE_TOOLTIP_SKIP_KEYS.has(key) || !isMetricValue(value)) continue;

		const numVal = Number(value);
		const displayValue = Number.isInteger(numVal) ? numVal : numVal.toFixed(2);
		html += `<b>${key}:</b> ${displayValue}<br>`;
	}
	return html;
}

function renderNodeViolations(data, metricsHtml) {
	if (Array.isArray(data.violations) && data.violations.length > 0) {
		return `<hr style="border-color:#555;margin:6px 0;"><strong style="color:#ff6b6b;">Violations:</strong><br>${data.violations.join("<br>")}`;
	}

	return metricsHtml
		? `<hr style="border-color:#555;margin:6px 0;"><span style="color:#51cf66;">✅ No local rule violation.</span>`
		: "";
}

function renderEntryPointBadge() {
	return `<div style="color: #f1c40f; font-size: 14px; font-weight: bold; margin-bottom: 8px; border-bottom: 1px dashed #f1c40f; padding-bottom: 4px;">Entry Point</div>`;
}

function isMetricValue(value) {
	return (
		typeof value === "number" ||
		(!Number.isNaN(parseFloat(value)) && value !== null && value !== "")
	);
}
