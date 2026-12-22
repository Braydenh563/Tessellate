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
