/** Read small request or response bodies with one total deadline. */
export async function readBoundedBody(
  stream: ReadableStream<Uint8Array> | null,
  maxBytes: number,
  timeoutMs = 5000,
): Promise<string | null> {
  if (!stream) return "";
  const reader = stream.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let size = 0;
  let content = "";
  let finished = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const deadline = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error("Body deadline exceeded")), timeoutMs);
  });
  try {
    while (true) {
      const { done, value } = await Promise.race([reader.read(), deadline]);
      if (done) {
        finished = true;
        return content + decoder.decode();
      }
      size += value.byteLength;
      if (size > maxBytes) return null;
      content += decoder.decode(value, { stream: true });
    }
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
    // A malicious or stalled stream must not delay the refusal while cancellation settles.
    if (finished) reader.releaseLock();
    else void reader.cancel().catch(() => undefined).then(() => reader.releaseLock()).catch(() => undefined);
  }
}
