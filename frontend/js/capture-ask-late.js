// capture-ask-late.js: functions of capture-ask.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: **A cited note's pictures beside its citation** (INBOX 502): up to three
//: lazy thumbnails after the chip; one opens the note's pictures in the
//: lightbox. Alt: the caption or reading (`picture_alts`), else the Markdown's.
const pictureItems = (pictures) =>
  pictures.map((p) => ({ filename: p.url.split("/").pop(), getUrl: () => mediaSrc(p.url) }));

//: **Pictures inside the answer** (INBOX 526): the model writes `[picture N]` (N = the note's prompt number, `.2` for
//: its second picture); the token becomes a figure after its block. No token: a cited note whose pictures are the
//: point gets one after its first citation. Three at most; run after the citations, on every answer surface.
const PICTURE_TOKEN = /\[picture (\d{1,3})(?:\.(\d{1,2}))?\]/gi;

//: **The citation peek** (INBOX 80): what a numbered mark stands for, next
//: to the mark. A `.help-popover` in everything but its content: lifted to
//: `<body>`, placed and flipped by `placeHelpPopover`, the shared popover
//: shell, caret and tier (DESIGN.md, "A preview of a cited source"). One at a
//: time, so moving along a line of marks swaps the preview rather than
//: stacking them.
//:
//: The body is the passage the sentence was grounded on, marked, with a
//: little of the note either side so it reads as part of something; a mark
//: with no passage (a note a tool read mid-turn) shows the note's opening
//: words. Characters, never rendered Markdown: the slice is taken at
//: character offsets and can begin mid-emphasis.
function evidenceSpan(className, text = "", tag = "span") {
  const el = document.createElement(tag);
  el.className = className;
  el.textContent = text;
  return el;
}

//: After a reload the Ask box is empty: the answer this tab last asked comes back from
//: Ask history, sources and all (L-chat-554). Nothing is asked again. Called with the
//: question when an answer lands (ask-compose.js), and without one when Ask is shown.
async function askReloadAnswer(asked) {
  try {
    if (asked) return sessionStorage.setItem("ask-open-question", JSON.stringify({ q: asked, at: Date.now() }));
  } catch {
    return;
  }
  let kept = null;
  try { kept = JSON.parse(sessionStorage.getItem("ask-open-question") || "null"); } catch {}
  const question = kept?.q;
  //: Nor over a question typed or failed since (the box says it).
  const busy = () => $("ai-answer")?.textContent.trim() || $("question")?.value?.trim();
  if (!question || busy()) return;
  const body = await apiJson(`/ask-history?${new URLSearchParams({ q: question, limit: "5" })}`, { silent: true }).catch(() => null);
  //: Only a turn written for this ask: an answer that was never saved (a quiz reply, a private turn) must not
  //: bring back an older turn that asked the same words, which read "asked 13h ago" under a fresh answer
  //: (L-chat-694). A minute of slack for the clocks of the page and the server.
  const since = (kept.at || 0) - 60000;
  const turn = body?.turns?.find((row) => row.question === question && (parseServerTime(row.created_at)?.getTime() || 0) >= since);
  if (turn && !busy() && (await ensureModule("askHistory"))) viewAskHistoryTurn(turn.id);
}

//: The night pass, now, from a button (Questions, Still open): what it answered, or null when nothing was read. It runs
//: unattended only with background tasks on, which is off by default (INBOX 551).
async function readNotesNow(button, what) {
  setBusy(button, true, "Reading\u2026");
  const reply = await apiJson("/night/run", { method: "POST", body: JSON.stringify({ budget: 20000 }) }).catch((error) => {
    toast(voiceLine("failed", `read for ${what}`, error.message), true);
    return null;
  });
  setBusy(button, false);
  if (reply?.paused) toast("Reading is paused in Settings, What it knows about you.", "info");
  return reply?.paused ? null : reply;
}
