// status-late.js: functions of status.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

//: One insight sentence with its pair on the same row: the words take the
//: room, the pair sits at the end and wraps under them on a narrow screen.
function insightLine(insight, text, onDone, extraClass = "", send = insightSend) {
  const line = document.createElement("p");
  line.className = `insight-line ${extraClass}`.trim();
  const words = document.createElement("span");
  words.className = "insight-text";
  words.textContent = text;
  //: A plan confirmed in place keeps its Done, as after a reload (the
  //: surfaces replace the row's words on Confirm, which drops the pair).
  const attach = (about) =>
    line.append(
      insightVerdicts(about, (verdict, result) => {
        onDone?.(line, verdict, result);
        if (verdict === "confirmed" && about.rule === "drift") attach({ ...about, confirmed: true });
      }, send)
    );
  line.append(words);
  attach(insight);
  return line;
}

//: **A run's "Started:" row becomes its ending** (INBOX 811 item 4, the
//: transparency agent's half): "Finished: Warming up the filing model, took
//: 4 s" or the failure, in the same row and place, under the history's key so
//: the finished list does not add a second row. Returns whether it settled.
function settleNotification(id, { key, kind, title, detail = "" }) {
  const items = storedNotifications();
  if (items.some((n) => n.id === key)) return true;
  const row = items.find((n) => n.id === id);
  if (!row) return false;
  Object.assign(row, { id: key, kind, title, detail, at: Date.now() });
  delete row.runId;
  if (!prefs.set(NOTIFICATIONS_KEY, JSON.stringify(items))) return false;
  renderNotificationBadge();
  if (!$("notif-panel")?.classList.contains("hidden")) openNotifications({ keepWatermark: true });
  return true;
}

//: `send` is where the verdict goes: an insight's own route by default; a
//: cited line's peek (B31, B32) sends it to `/learned/verdict` instead.
function insightVerdicts(insight, onDone, send = insightSend) {
  const group = document.createElement("span");
  group.className = "insight-verdicts";
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", "Is this right?");
  for (const item of insightVerdictItems(insight)) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `insight-verdict is-${item.verdict}`;
    if (item.title) button.title = item.title;
    setLabel(button, item.label);
    button.addEventListener("click", () =>
      send(insight, item.verdict)
        .then((result) => onDone?.(item.verdict === "confirm" ? "confirmed" : item.verdict === "done" ? "done" : "dismissed", result))
        .catch((error) => toast(error.message, true))
    );
    group.appendChild(button);
  }
  return group;
}

//: "Finished: X, took 4 s", "Failed: X" with the reason, "Stopped: X".
function taskEndingWords(ended, label) {
  const took = ended ? jobDurationWords(ended.duration_ms) : "";
  const name = ended?.label || label;
  if (ended?.outcome === "failed") return { kind: "error", title: `Failed: ${name}`, detail: ended.detail || "" };
  if (ended?.outcome === "cancelled") return { kind: "task", title: `Stopped: ${name}`, detail: ended.detail || "" };
  return { kind: "task", title: `Finished: ${name}${took ? `, took ${took}` : ""}`, detail: ended?.detail || "" };
}

//: **An answer that finished while its panel was shut** (the owner,
//: 2026-09-23: "if an AI response is started in the popup agent or the Atlas
//: guide and the user closes the panel before it finishes, post a
//: notification"). Closing either panel never stopped the run, the answer was
//: still written into a transcript nobody could see, and nothing said it had
//: arrived. Called by both panels at the end of a turn, only when that panel
//: is closed at that moment: a panel that is open is its own notice.
//:
//: The action is plain data because notifications live in localStorage: the
//: panel's name and the answer's id, which `reopenAnswerPanel` turns back
//: into "open the panel on that answer". After a reload the transcript is
//: gone and the id finds nothing, so it opens the panel and stops there.
const ANSWER_PANEL_NAMES = { agent: "Popup agent", guide: "Atlas" };

function reopenAnswerPanel({ panel, answer } = {}) {
  let list = null;
  if (panel === "agent") {
    surfaceBuild("palette");
    if (cmdPaletteOverlay.classList.contains("hidden")) toggleAgentPalette();
    list = cmdPaletteResults;
  } else if (panel === "guide") {
    openHelpChat();
    list = $("help-chat-messages");
  }
  if (!list || !answer) return;
  const row = [...list.querySelectorAll("[data-answer-id]")].find((el) => el.dataset.answerId === answer);
  if (!row) return;
  //: The list's own scrollTop, never `scrollIntoView`, which walks every
  //: scrolling ancestor and moves the page under the panel (DESIGN.md's
  //: recipe for a list that says where you are). After a frame, because the
  //: guide's sheet is built by the call above and has no size until then.
  requestAnimationFrame(() => {
    list.scrollTop += row.getBoundingClientRect().top - list.getBoundingClientRect().top;
  });
}
