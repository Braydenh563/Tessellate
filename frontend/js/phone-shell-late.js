// phone-shell-late.js: functions of phone-shell.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

// A row in a sheet: an icon, a name, and the whole width as its target.
function sheetRow(iconClass, label, run) {
  const row = document.createElement("button");
  row.type = "button";
  row.className = "sheet-row";
  //: An icon's classes, or a mark already made (`categoryMark`).
  const icon = iconClass instanceof Element ? iconClass : Object.assign(document.createElement("i"), { className: iconClass, ariaHidden: "true" });
  const text = document.createElement("span");
  row.append(icon, text);
  appName.put(text, label);
  row.addEventListener("click", run);
  return row;
}

//: A change from another device (`followNoteChanges`, notes-list.js) reaches
//: an open note page too: its text is swapped for the fresh card's, in place,
//: so the page keeps its scroll and its action bar.
//: The page is built by phone-gestures.js (lazy), which is already in whenever one is open, so the stand-in
//: only ever runs when a page is up; with none open this returns before touching it.
function refreshNotePage(ids) {
  if (notePageOpenId === null || !ids.includes(notePageOpenId)) return;
  return refreshNotePageNow(ids);
}
