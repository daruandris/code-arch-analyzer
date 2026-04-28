export function escapeHtml(value) {
	return String(value)
		.replaceAll("&", "&amp;")
		.replaceAll("<", "&lt;")
		.replaceAll(">", "&gt;")
		.replaceAll('"', "&quot;")
		.replaceAll("'", "&#039;");
}

export function escapeHtmlAttr(value) {
	return escapeHtml(value).replaceAll(",", "&#44;");
}

export function parseCsvInput(e) {
	return e?.value
		? e.value
				.split(",")
				.map((item) => item.trim())
				.filter(Boolean)
		: [];
}

export function waitForUiRefresh() {
	return new Promise((resolve) => setTimeout(resolve, 50));
}
