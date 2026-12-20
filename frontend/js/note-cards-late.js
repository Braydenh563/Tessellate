// note-cards-late.js: functions of note-cards.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

// The row menu's "Move to bin", as one function, because the phone's swipe
// (`initRowSwipe`) is the same action from a different gesture and must not
// carry a second copy of it. Instant + one-click Undo, soft delete
// underneath (Wave J). Also on the global undo stack (status bar / Ctrl+Z),
// so it survives past the toast's own timeout.
//: Move to bin keeps keyboard focus (W8): the neighbour is taken before the delete and focused only if focus was lost.
async function binNoteWithUndo(entry) {
  const list = document.getElementById("entry-list");
  const rows = list ? entryListItems(list) : [];
  const at = rows.findIndex((row) => row.dataset.id === String(entry.id));
  //: A neighbour folded into a run (L-world-class-873) is opened for its edge row.
  const near = rows[at + 1] || rows[at - 1];
  const heirId = near && (near.dataset.id ?? noteWindow.fill(near, near === rows[at - 1]).dataset.id);
  //: **A row that goes fades out first** (L462, the removal half of ledger
  //: 1538): the list redraws whole, so the row it is leaving fades while the
  //: delete is sent, and the redraw takes it away. `--ui-slow` is 0s under
  //: reduced motion, so there nothing plays. Script, not a class: the boot
  //: sheet is at its cap.
  const leaving = rows[at];
  const leaveMs = leaving ? parseFloat(getComputedStyle(leaving).getPropertyValue("--ui-slow")) * 1000 || 0 : 0;
  const faded = leaveMs ? leaving.animate([{ opacity: 1 }, { opacity: 0 }], { duration: leaveMs, easing: "ease-in", fill: "forwards" }).finished.catch(() => {}) : null;
  await api(`/entries/${entry.id}`, { method: "DELETE" });
  await faded;
  await refreshEntries([entry.id]);
  const held = document.activeElement;
  if (at >= 0 && (!held || held === document.body || !held.isConnected)) {
    const heir = heirId && list.querySelector(`:scope > li[data-id="${heirId}"]`);
    //: The last row of a filtered list leaves the list's own empty state to focus, not the capture box: a text
    //: field keeps Ctrl+Z for itself, so the undo could not be reached from there (L-general-463).
    const empty = ["no-match-message", "empty-message"].map((id) => document.getElementById(id)).find((el) => el && !el.classList.contains("hidden"));
    if (empty && !heir) empty.tabIndex = -1;
    (heir || empty || document.getElementById("capture-bar-input"))?.focus();
  }
  const restoreIt = async () => {
    await api(`/entries/${entry.id}/restore`, { method: "POST" });
    await refreshEntries([entry.id]);
  };
  const binIt = async () => {
    await api(`/entries/${entry.id}`, { method: "DELETE" });
    await refreshEntries([entry.id]);
  };
  const action = pushUndo("Moved a note to the bin", restoreIt, binIt);
  window.nameMarkBuddyReact?.("binned");
  toastAction(`Moved “${noteNamePlain(entry.content, 40) || "a note"}” to the bin.`, "Undo", async () => {
    settleUndoFromToast(action);
    await restoreIt();
    toast(`Restored “${noteNamePlain(entry.content, 40) || "a note"}”.`);
  }, { also: GO_TO_BIN });
}

//: **The star that says a note is a favourite, in both states.**
//:
//: Reported with a screenshot: the active one rendered as an **empty circle**
//:, no glyph at all. The cause is worth stating because it is a whole class
//: of bug, not one icon: the off state asked for `ph:star` and the on state
//: for `ph:star-slash`, and **`star-slash` is not in this app's vendored
//: Phosphor subset.** A missing glyph in an icon font is not an error, the
//: character simply has nothing to draw, so it fails silently, looks like a
//: styling problem, and nothing in the suite could see it. One icon name out
//: of 176 was wrong and there was no way to know. `tests/test_icon_names.py`
//: now checks every one against the font.
//:
//: The fix is also the better design. A slashed star means "remove", which is
//: a *verb* on a control whose job is to show *state*; every app the user has
//: ever used shows a favourite as a star that has changed colour. So both
//: states draw `ph:star` and the difference is `is-favourite`, plus
//: `aria-pressed`, which is what makes the state readable without the colour.
//: A meeting note (INBOX 644): typed Meeting, or tagged `meeting` as every
//: meeting is (`entry/meetings.py`'s `is_meeting`, the same two tests).
function noteIsMeeting(entry) {
  return entry.tags.includes("meeting") || /^meeting$/i.test(entry.properties?.type?.[0] || "");
}

//: A deduced link reason's confidence as a word, not a percentage (ledger
//: 943): a percentage claimed a precision the guess does not have. Used
//: by the card's link chips and the graph's line tooltip and peek.
function deducedStrength(confidence) {
  if (confidence >= 0.75) return "a strong guess";
  if (confidence >= 0.5) return "a fair guess";
  return "a loose guess";
}

//: Take, discard or restore a suggested tag: tag-suggest.js's
//: `answerSuggestedTags` (lazy: the boot gzip ratchet), fetched on the press.
function answerTags(entry, body) {
  ensureModule("tagSuggest").then(() => answerSuggestedTags(entry, body));
}

//: True when a card's gist is just the note's own opening (compared as plain words), so it is drawn once (L-ui-modernisation-495).
function gistRepeatsOpening(gist, content) {
  const plain = (t) => stripMarkdownPreview(String(t || "")).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const g = plain(gist);
  const opens = (text) => plain(text.slice(0, g.length * 3 + 40)).startsWith(g);
  //: The card draws a titled note's body without its title line, so the text under that line is an opening too (L-chat-711).
  const whole = stripFrontmatter(String(content || "")).trimStart();
  return g.length > 0 && (opens(whole) || opens(whole.replace(/^[^\n]*\n+/, "")));
}
