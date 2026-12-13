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
