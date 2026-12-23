// library-log.js: the Library's Activity as a log: rows under the day they happened, the same thing done again said once.

//: The log's items as the grid draws them: a `{ day }` heading before each day, and runs of the same record folded into the
//: newest one with how many times. By date only: sorted by name or size there is no day to stand under.
function libraryLog(items) {
  const dated = !["az", "biggest"].includes($("library-sort")?.value);
  const rows = [];
  let day = "";
  for (const item of items) {
    const at = parseServerTime(item.updated_at);
    const words = dated && at ? dayWords(at.getTime() / 1000) : "";
    if (words && words !== day) rows.push({ kind: "activity", id: `day-${words}`, day: (day = words) });
    const last = rows.at(-1);
    if (last?.times && last.title === item.title && last.preview === item.preview && last.entry_id === item.entry_id) {
      last.times += 1;
      last.detail = `${last.times} times`;
      continue;
    }
    const clock = words ? at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() }) : "";
    rows.push({ ...item, icon: libraryLog.icons[item.detail], detail: "", times: 1, clock });
  }
  return rows;
}
//: What a record is about, by its own glyph (the kinds' own); anything else keeps the log's.
libraryLog.icons = {
  "a note": "ph:note-pencil", "a document": "ph:file-text", "a chat": "ph:chat-circle", "a tag": "ph:tag", "a file": "ph:paperclip",
  "a bookmark": "ph:bookmark-simple", "a recording": "ph:microphone", "a board": "ph:squares-four", "a board item": "ph:squares-four",
  "a drawing on a board": "ph:squares-four", "a reminder": "ph:bell", "your settings": "ph:gear-six", "the bin": "ph:trash", "the notebook": "ph:lock-open",
};
libraryLog.heading = (item) => {
  const heading = document.createElement("h3");
  heading.className = "library-log-day";
  heading.textContent = item.day;
  return heading;
};

//: **A settings change, said in words.** The log records a preference edit
//: as the server wrote it, `key=value` with the value in Python's own
//: spelling (routes_settings.py `update_preferences`): `disabled_tools=[
//: 'find_contradictions']`, `avatar_style={'variant': 14, ...}`. A reader
//: of their own notebook's history should see "Tools switched off: find
//: contradictions". Rows already in the log are read the same way, so
//: this is done here rather than when the row is written. Anything that
//: is not one `key=value` is returned as it came.
function activityDetailText(detail) {
  const ACTIVITY_SETTING_NAMES = {
    notifications_muted_except_reminders: "Mute notifications except reminders",
    disabled_tools: "Tools switched off",
    avatar_style: "Your look",
    user_profile: "About me",
    display_name: "Your name",
  };

  function activitySettingValue(raw) {
    const value = raw.trim();
    if (value === "True") return "on";
    if (value === "False") return "off";
    if (value === "None" || value === "" || value === "[]" || value === "{}") return "none";
    if (value === "…") return "changed";
    //: A dict is a whole group of choices (a look, a layout): which of them
    //: moved is not in the record, so it says only that it changed.
    if (value.startsWith("{")) return "changed";
    if (value.startsWith("[")) {
      const items = value.slice(1, -1).split(",").map((s) => s.trim().replace(/^['"]|['"]$/g, ""));
      return items.filter(Boolean).map((s) => s.replace(/_/g, " ")).join(", ") || "none";
    }
    return value.replace(/^['"]|['"]$/g, "");
  }

  const text = String(detail || "").trim();
  //: A file's type is said as its short name ("WAV"), as a file row says it.
  const mime = /^(?:audio|image|video|application|text)\/(?:x-)?([\w.+-]+)$/.exec(text);
  if (mime) return mime[1].length <= 5 ? mime[1].toUpperCase() : "";
  const match = /^([a-z][a-z0-9_]*)=([\s\S]*)$/.exec(text);
  if (!match) return text;
  const [, key, raw] = match;
  const words = key.replace(/_/g, " ");
  const name = ACTIVITY_SETTING_NAMES[key] || words.charAt(0).toUpperCase() + words.slice(1);
  return `${name}: ${activitySettingValue(raw)}`;
}

//: "Today", "Yesterday", a weekday, then the date, counted in local midnights.
function dayWords(seconds, now = new Date()) {
  const at = new Date(seconds * 1000);
  const midnight = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((midnight(now) - midnight(at)) / 86400000);
  if (days <= 0) return "Today";
  if (days === 1) return "Yesterday";
  if (days < 7) return at.toLocaleDateString(undefined, { weekday: "long" });
  return at.toLocaleDateString(undefined, { day: "numeric", month: "long", ...(at.getFullYear() === now.getFullYear() ? {} : { year: "numeric" }) });
}
window.dayWords = dayWords;
