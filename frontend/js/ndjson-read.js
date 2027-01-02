// Loaded on first use (lazy-entries.js `LAZY_MODULES.ndjson`): every caller runs
// `await ensureModule("ndjson")` before `api.ndjson`, because a streamed
// answer is never on the boot path (tests/test_static_compression.py).
// The streamed callers (Ask, the Guide, the writing desk) load it BEFORE their
// request (L-ui-modernisation-390): a load that failed between the answer and
// its reading left the body unread, and the companion's work on it
// (avatars-work.js) never ended.

//: **The one NDJSON stream reader** (L170): Ask, Chat, the Guide, the digest and the writing desk each
//: kept their own `getReader` loop, five copies of the same split on newlines. `onEvent` gets each
//: parsed line; a line that does not parse is logged and skipped, so one bad frame cannot lose an answer
//: that is half written. `idleMs` rejects with `idleMessage` when nothing at all arrives for that long
//: (a stalled backend has nothing else to catch it) and cancels the fetch.
api.ndjson = async (response, onEvent, { idleMs = 0, idleMessage = "The answer stopped arriving. Try again.", label = "Stream" } = {}) => {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffered = "";
  const take = (raw) => {
    if (!raw.trim()) return;
    let event;
    try {
      event = JSON.parse(raw);
    } catch {
      recordBrowserLog("WARN", [`[${label}] Unparseable line: ${raw.slice(0, 80)}`]);
      return;
    }
    return onEvent(event);
  };
  //: The app gone in the middle: "network error" is the browser's own wording. Still a `TypeError`, which is how a caller knows it.
  const read = () => reader.read().catch((err) => {
    if (err instanceof TypeError) err.message = "The app stopped answering before this was finished. Try again.";
    throw err;
  });
  const next = () => {
    if (!idleMs) return read();
    let timer;
    const idle = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("stream_idle_timeout")), idleMs); });
    return Promise.race([read(), idle]).catch((err) => {
      if (err.message !== "stream_idle_timeout") throw err;
      reader.cancel().catch(() => {});
      throw new Error(idleMessage);
    }).finally(() => clearTimeout(timer));
  };
  //: **A handler that throws cancels the stream** (L-ui-modernisation-390). The server's `error` line and its Stop
  //: (`stopped`) throw out of `onEvent` on purpose, and the loop used to leave the body half read and locked: the
  //: companion's fetch hook (avatars-work.js) ends its work only on the body's end, error or cancel, so it held
  //: `nmb-think` and the tail loop for good. Cancelling with the reason hands that end on.
  try {
    for (;;) {
      const { done, value } = await next();
      if (done) break;
      buffered += decoder.decode(value, { stream: true });
      const lines = buffered.split("\n");
      buffered = lines.pop();
      for (const line of lines) take(line);
    }
  } catch (err) {
    reader.cancel(err).catch(() => {});
    throw err;
  }
  take(buffered);
};
