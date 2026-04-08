export async function streamAnalyze(payload, onMessage) {
  const response = await fetch('/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
  const rawText = await response.text();

  try {
    const firstLine = rawText.trim().split("\n")[0];
    throw normalizeAnalysisError(JSON.parse(firstLine));
  } catch (parseErr) {
    if (parseErr?.subsystem) throw parseErr;

    throw normalizeAnalysisError({
      message: rawText || `HTTP ${response.status}`,
      subsystem: "api",
      stage: "http_response",
    });
  }
}

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { value, done } = await reader.read();
    if (value) {
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.type === "error") {
          throw normalizeAnalysisError(event);
        }
        await onMessage(event);
      }
    }
    if (done) break;
  }

  if (buffer.trim()) {
    await onMessage(JSON.parse(buffer));
  }
}

function normalizeAnalysisError(raw) {
  const e = raw?.error ?? raw ?? {};

  return {
    subsystem: e.subsystem ?? "unknown",
    stage: e.stage ?? null,
    message: e.message ?? e.error ?? "Ismeretlen hiba történt.",
    details: e.details ?? "",
  };
}