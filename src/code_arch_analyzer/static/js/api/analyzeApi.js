export async function streamAnalyze(payload, onMessage) {
  const response = await fetch('/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || 'Network error during analysis request.');
  }

  if (!response.body) {
    throw new Error('Streaming response is not available in this environment.');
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
        onMessage(JSON.parse(line));
      }
    }
    if (done) break;
  }

  if (buffer.trim()) {
    onMessage(JSON.parse(buffer));
  }
}
