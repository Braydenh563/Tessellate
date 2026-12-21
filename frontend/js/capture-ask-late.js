// capture-ask-late.js: functions of capture-ask.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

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

//: **More variables, and fields** (L-world-class-22). `{{title}}` is the
//: Capture title field's text, `{{weekday}}` the day's name, `{{space}}` the
//: space the window is in (empty under All spaces). `${Label}` is a prompted
//: field, the documents' `${Name}` (`docSectionFill`) for a note: asked for
//: once and filled at every place it stands (`noteTemplateForUse`).
function noteTemplateText(raw, clipboard = "[clipboard]", fields = {}) {
  const now = new Date();
  return String(raw || "")
    .replace(/\{\{?date\}\}?/g, stampDate(now))
    .replace(/\{\{?time\}\}?/g, now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", ...clockOptions() }))
    //: One brace or two, as {date} is: the Journal's `{weekday}` came out as written from the "/" menu.
    .replace(/\{\{?weekday\}\}?/g, now.toLocaleDateString(undefined, { weekday: "long" }))
    .replaceAll("{{title}}", document.getElementById("entry-title")?.value.trim() || "")
    .replaceAll("{{space}}", activeSpaceId() === SPACE_ALL ? "" : (spacesCache.find((space) => space.id === activeSpaceId())?.name || ""))
    .replaceAll("{{clipboard}}", clipboard)
    //: Last, so an answer is text and never a variable.
    .replace(/\$\{([^}]+)\}/g, (whole, label) => (Object.hasOwn(fields, label.trim()) ? fields[label.trim()] : whole));
}
