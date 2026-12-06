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
