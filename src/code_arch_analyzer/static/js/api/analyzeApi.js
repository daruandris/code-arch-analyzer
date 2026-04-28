export async function streamAnalyze(payload, callback) {
	const response = await fetch("/analyze", {
		method: "POST",
		headers: { "Content-Type": "application/json" },
		body: JSON.stringify(payload),
	});

	if (!response.ok) {
		const text = await response.text();

		try {
			const firstLine = text.trim().split("\n")[0];
			throw cleanError(JSON.parse(firstLine));
		} catch (parseErr) {
			if (parseErr?.subsystem) throw parseErr;

			throw cleanError({
				message: text || `HTTP ${response.status}`,
				subsystem: "api",
				stage: "http_response",
			});
		}
	}

	const reader = response.body.getReader();
	const decoder = new TextDecoder();
	let buffer = "";

	while (true) {
		const { value, done } = await reader.read();
		if (value) {
			buffer += decoder.decode(value, { stream: true });
			const lines = buffer.split("\n");
			buffer = lines.pop() || "";
			for (const line of lines) {
				if (!line.trim()) continue;
				const event = JSON.parse(line);
				if (event.type === "error") {
					throw cleanError(event);
				}
				await callback(event);
			}
		}
		if (done) break;
	}

	if (buffer.trim()) {
		await callback(JSON.parse(buffer));
	}
}

function cleanError(raw) {
	const e = raw?.error ?? raw ?? {};

	return {
		subsystem: e.subsystem ?? "unknown",
		stage: e.stage ?? null,
		message: e.message ?? e.error ?? "Unkown erro.",
		details: e.details ?? "",
	};
}
