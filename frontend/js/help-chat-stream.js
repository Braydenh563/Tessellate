// help-chat-stream.js: one streamed turn of the Guide's chat and the timed reveal its
// fallback uses. Moved out of help-chat.js whole for the file size cap (L624); loads
// right after it in the helpChat bundle, and nothing here runs at load.

//: One streamed turn of the help chat, written into `pending` as it arrives.
//:
//: Returns the same `{content, badges, sources}` the one-shot route returns,
//: plus `shown`, the text that actually reached the screen (they differ when
//: the reader stopped the answer half way). Falls back to `/help/ask` and the
//: timed reveal on any failure to open or read the stream, so the panel
//: answers even where streaming does not survive the trip.
async function helpChatStreamTurn({ pending, signal, body, line = null }) {
  await ensureModule("ndjson");
  let response;
  try {
    //: Through `api.stream` (F5). It was hand-rolled, and without
    //: `X-Auth-Token` a locked app answered 401, this threw "no stream", and
    //: the fallback below answered in one piece: the owner's "streaming is
    //: also broken" was exactly that, on every locked notebook, while the
    //: streamed route tested green. Silent, so a refusal falls back below.
    response = await api.stream("/help/ask/stream", {
      method: "POST",
      silent: true,
      signal,
      body: JSON.stringify(body),
    });
    if (!response.body) throw new Error("no stream");
  } catch (error) {
    if (signal?.aborted || error?.name === "AbortError") throw error;
    return apiJson("/help/ask", {
      method: "POST",
      signal,
      body: JSON.stringify(body),
    });
  }

  pending.classList.remove("is-pending");
  pending.classList.add("is-streaming");
  pending.replaceChildren(assistantHeadRow(GUIDE_NAME));
  //: **The thinking, on the app's own streamed-reasoning recipe** (INBOX 287,
  //: the owner: "the thinking box doesnt properly render in it either at
  //: least while streaming").
  //:
  //: It used to be a bare `<div>` clipped by CSS to `max-height: 2.6em`.
  //: Measured mid-stream on the running panel: 29px tall, holding 262px of
  //: text, no label and no way to open it, so what was on screen was one and
  //: a half lines from the middle of a sentence in grey. Nothing about that
  //: said "this is the model reasoning", which is what "doesn't properly
  //: render" is describing.
  //:
  //: The app's one Thinking fold (INBOX 457). It folds when the answer
  //: starts, as `foldEarlierThinking` does.
  const think = thinkingFold();
  let thinkRaw = "";
  think.hidden = true;
  const prose = document.createElement("div");
  //: Named so the streaming caret can reach into it. The bubble's last child
  //: is this wrapper, not the paragraph inside it, so the `::after` that draws
  //: the caret landed on a line of its own under the answer (the owner,
  //: 2026-09-21: "the writing caret in the atlas help panel is on the line
  //: below not after the text being streamed"). The rule in
  //: 01-forms-settings.css walks one level further for this class.
  prose.className = "help-chat-prose";
  //: The thinking first, then the phase line, then the answer (the owner,
  //: 2026-10-10: "on the guide the thinking shows below the thinking
  //: indicator and stuff with no gap either"; measured 1px between the line's
  //: foot and the fold). The line says what is happening now, so it sits
  //: next to where the answer will appear, and goes when the answer is
  //: complete (below). The fold's gap is `--space-2` (help-chat-lazy.css).
  pending.append(think);
  if (line) pending.append(line);
  pending.append(prose);
  const list = $("help-chat-messages");
  const follow = () => helpChatFollow(list, pending);

  let text = "";
  let done = null;
  const take = (event) => {
    if (event.type === "thinking") {
      think.hidden = false;
      line?.setPhase("thinking");
      thinkRaw += event.text || "";
      thinkingPaint(think, thinkRaw);
    } else if (event.type === "delta") {
      //: Folded the moment there is an answer to read, not when the turn
      //: ends: by then the reader has already had to scroll past it.
      if (think.open && !text) think.open = false;
      line?.setPhase("writing");
      text += event.text || "";
      renderMarkdown(prose, text);
    } else if (event.type === "done") {
      done = event;
    }
    follow();
  };
  await api.ndjson(response, take, { label: "Guide stream" });
  line?.remove();
  return {
    content: done?.content || text,
    badges: done?.badges || [],
    sources: done?.sources || [],
    system: done?.system || null,
    composed: !!done?.composed,
    answered_by: done?.answered_by || "",
    greeting: !!done?.greeting,
    asks: done?.asks || [],
    asks_to: done?.asks_to || "chat",
    tip: done?.tip || "",
    held: Array.isArray(done?.held) ? done.held : null,
    source: done?.source || null,
    frame: done?.frame || null,
    shown: text,
  };
}

//: Resolves to the text shown so far: the whole answer, or, when the signal
//: fired mid-reveal, the words that had appeared by then. Still the path a
//: fallback to `/help/ask` takes; the streamed turn writes its own text.
function helpChatReveal(row, content, signal = null) {
  return new Promise((resolve) => {
    row.classList.remove("is-pending");
    row.classList.add("is-streaming");
    row.replaceChildren(assistantHeadRow(GUIDE_NAME));
    const prose = document.createElement("div");
    prose.className = "help-chat-prose";
    row.append(prose);
    const still = document.documentElement.dataset.motion === "reduced" || content.length < 40;
    const words = content.split(/(\s+)/);
    let shown = 0;
    const step = () => {
      if (signal?.aborted) {
        resolve(words.slice(0, shown).join(""));
        return;
      }
      shown = still ? words.length : Math.min(words.length, shown + 2);
      renderMarkdown(prose, words.slice(0, shown).join(""));
      helpChatFollow($("help-chat-messages"), row);
      if (shown >= words.length) {
        setTimeout(() => resolve(content), 150);
        return;
      }
      setTimeout(step, 24);
    };
    step();
  });
}
