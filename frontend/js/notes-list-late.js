// notes-list-late.js: functions of notes-list.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

// "Why this result", in words rather than a number, from the three scores the
// engine returns with every hit (`search/engine.py`). Asked for by Brief 11
// directly: the list says *matched the title*, *similar meaning*, *linked to
// the open note*, and the exact percentages sit in the tooltip for anyone who
// disagrees with the order. The chip recipe is the one the chat results
// already use (`.chip.result-reason-chip`), not a new look.
function whyThisResultChip(entry) {
  const hit = noteSearchWhy.get(entry.id);
  const words = hit?.explain?.join(" · ");
  if (!words) return null;
  const badge = chip(`ph:sparkle ${words}`, "result-reason-chip result-reason-why");
  const percent = (value) => Math.round((value || 0) * 100);
  badge.title =
    `Why this result: words ${percent(hit.scores?.bm25)}%, ` +
    `meaning ${percent(hit.scores?.cosine)}%, ` +
    `links ${percent(hit.scores?.graph)}%.`;
  return badge;
}

//: The keyboard back on a note's row after a redraw, unless it went somewhere.
function focusNoteRow(id) {
  restoreFocusTo(() => {
    const row = noteRowFor(id);
    if (!row) return null;
    for (const other of document.querySelectorAll("#entry-list > li[tabindex='0']")) other.tabIndex = -1;
    row.tabIndex = 0;
    return row;
  });
}

//: The index nearly always names the notes the rows already matched: those are on screen, so nothing is drawn. Until this
//: file is in, `noteEngine.ask` draws the list instead.
noteEngine.bodyAnswered = () => {
  const { shown } = noteEngine;
  const corrected = noteSearchCorrectionShown;
  const rows = libraryVisibleRows();
  const same = shown?.length === rows.length && corrected === noteSearchCorrectionShown && rows.every((entry, i) => entry === shown[i]);
  if (!same || $("entry-list").dataset.stale) renderEntries.again();
};

//: The board index is in. Every page of a load asks for it, so one index is looked at once: each look was a whole draw.
//: Only a link on screen that turns out to name a board draws the list again. This file comes with the card's, so
//: before it is in no card is drawn, and the first draw reads the index itself.
ensureMapChipsFor.landed = (generation) => {
  if (generation !== _entriesLoadGeneration || ensureMapChipsFor.seen === mapBoardIndexCache) return;
  ensureMapChipsFor.seen = mapBoardIndexCache;
  const named = (link) => resolveWikiTarget(link.dataset.wiki)?.kind === "board";
  if ([...$("entry-list").querySelectorAll(".wiki-link")].some(named)) renderEntriesWhenShown();
};
