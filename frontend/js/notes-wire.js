// notes-wire.js: Notes list wiring that waits for a visit or a click, moved out of notes-list.js (LEDGER
// L-world-class-631): the list's keyboard walk, a shift-click range, the connections rail's listeners and
// the wiki-rename offer. Lazy (`LAZY_MODULES.notesWire`, lazy-entries.js stand-ins); nobody reads a return value.

//: A shift-click range over every row between the two, built or not.
//: By id, as rows folded into a run have no element (L-world-class-873).
function selectNoteRange(list, fromId, toId, on) {
  const ids = listedNoteIds();
  const a = ids.indexOf(Number(fromId));
  const b = ids.indexOf(Number(toId));
  if (a === -1 || b === -1) return;
  for (const id of ids.slice(Math.min(a, b), Math.max(a, b) + 1)) {
    if (on) selectedIds.add(id);
    else selectedIds.delete(id);
    const li = list.querySelector(`:scope > li[data-id="${id}"]:not(.row-shell)`);
    const check = li?.querySelector(":scope > .select-check");
    if (check) check.checked = on;
    li?.classList.toggle("is-selected", on);
  }
  updateBatchCount();
}

//: While notes are being picked, Space and Enter on a row tick it: Space scrolled the list and Enter opened the editor.
initEntryListKeyboardNav.ticks = () => $("entry-list").addEventListener("keydown", (event) => {
  const check = [" ", "Enter"].includes(event.key) && event.target.matches("#entry-list > li") && event.target.querySelector(":scope > .select-check");
  if (!check) return;
  event.preventDefault();
  event.stopPropagation();
  if (!event.repeat) check.click();
}, true);

//: The two ways a note is begun here: the floating button's turn, and the title's Enter.
initEntryListKeyboardNav.adding = () => {
  //: Notes says "Add a note" at the top of its list, so its floating New note waits until that bar has scrolled away:
  //: both in sight were two buttons for one job, and this one lay over a row's date.
  new IntersectionObserver((told) => $("notes-new-note").classList.toggle("bar-in-sight", told.at(-1).isIntersecting)).observe($("capture-bar"));
  //: Enter in the title goes on to the note, as in every editor; Ctrl+Enter still saves (L-general-4672).
  $("entry-title").addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.isComposing || event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    focusCaptureBox();
  });
};

function initEntryListKeyboardNav() {
  const list = $("entry-list");
  //: The card a Tab or an arrow moved the focus onto in the same task, else null: a click, or the focus put back
  //: after a dialog or a save, is not the keyboard choosing it (read by the Enter branch).
  let chosen = null;
  let navKeyAt = -Infinity;
  const navKeys = ["Tab", "ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight", "Home", "End"];
  document.addEventListener("keydown", (e) => { if (navKeys.includes(e.key)) navKeyAt = e.timeStamp; }, true);
  list.addEventListener("pointerdown", () => { chosen = null; navKeyAt = -Infinity; }, true);
  list.addEventListener("focusin", (e) => { chosen = e.target.matches?.("#entry-list > li") && e.timeStamp - navKeyAt < 300 ? e.target : null; });
  list.addEventListener("keydown", (event) => {
    //: Home/End, Delete (to the bin, with Undo) and F2 (edit) on a focused
    //: row, as a notes list answers them everywhere else (INBOX 432: only
    //: the arrows and Enter did anything).
    const keys = ["ArrowDown", "ArrowUp", "Enter", "Home", "End", "Delete", "F2"];
    //: Left and Right step through the gallery (below), from the card itself only.
    const across = (event.key === "ArrowLeft" || event.key === "ArrowRight") && event.target.matches?.("#entry-list > li");
    if (!keys.includes(event.key) && !across) return;
    //: A note's own ⋯ menu lives inside its row, so its arrow keys bubble
    //: here too: ArrowDown in the menu moved to the next item and then this
    //: moved the focus out of the menu onto the row (measured, menus.js).
    if (event.target.closest('.action-menu, [role="menu"], [role="listbox"]')) return;
    //: **A text field keeps its own keys.** A note's edit form lives inside
    //: its row, so the title box, the tags box and the body editor sent their
    //: Home, End and arrow keys here: the caret never moved, the focus jumped
    //: to another row, and what was typed next went nowhere (found by the
    //: deepflows sweep: click into the editor, press End, type). Checkboxes
    //: and buttons are not fields, so the row's arrows still work from them.
    if (event.target.closest('textarea, select, [contenteditable], .cm-editor, input:not([type="checkbox"]):not([type="radio"]):not([type="button"])')) return;
    const items = entryListItems(list);
    const current = event.target.closest("li");
    const index = current ? items.indexOf(current) : -1;
    if (index === -1) return;

    if (event.target === current && (event.key === "Delete" || event.key === "F2")) {
      const entry = allEntries.find((e) => e.id === Number(current.dataset.id));
      if (!entry || appState.get("note") === entry.id) return;
      event.preventDefault();
      const ids = listedNoteIds();
      const at = ids.indexOf(entry.id);
      const next = ids[at + 1] ?? ids[at - 1];
      if (event.key === "F2") openNoteEditor(entry.id);
      else binNoteWithUndo(entry).then(() => {
        const again = noteRowFor(next);
        if (again) noteWindow.fill(again).focus();
      });
      return;
    }
    //: **In the gallery** (L-ui-modernisation-414) Left and Right step one card and Up and Down go to the card
    //: above or below in the same column (a run, every column's, counts); one column keeps Up and Down.
    const col = noteWindow.masonry?.colOf(current);
    if (col && ["ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight"].includes(event.key)) {
      event.preventDefault();
      const step = event.key === "ArrowDown" || event.key === "ArrowRight" ? 1 : -1;
      let at = index + step;
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        while (at >= 0 && at < items.length && ![col, 0].includes(noteWindow.masonry.colOf(items[at]))) at += step;
      }
      if (at < 0 || at >= items.length) return;
      const target = noteWindow.fill(items[at], step < 0);
      entryListSetStop(entryListItems(list), target);
      target.focus();
      target.scrollIntoView({ block: "nearest" });
      return;
    }
    if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
      event.preventDefault();
      const nextIndex =
        event.key === "Home" ? 0
          : event.key === "End" ? items.length - 1
            : Math.min(Math.max(index + (event.key === "ArrowDown" ? 1 : -1), 0), items.length - 1);
      //: Into a run from below (ArrowUp, End) builds its last row; Home is the list's first.
      const target = noteWindow.fill(items[nextIndex], ["ArrowUp", "End"].includes(event.key));
      entryListSetStop(entryListItems(list), target);
      target.focus();
      // .focus() alone scrolls in most browsers, but not predictably, 
      // explicit and consistent with the same fix on the command palette's
      // own arrow-key nav, which has no focus to lean on at all.
      target.scrollIntoView({ block: "nearest" });
    } else if (event.key === "Enter" && event.target === current) {
      // Only when the <li> itself has focus, not a button/link/textarea
      // inside it: those already handle their own Enter behaviour, and
      // this app has no separate "note view" to open: editing in place is
      // what opening a note means here.
      //: **Only a card the keyboard chose** (the owner, 2026-12-14: "I pressed enter and it started editing a
      //: note"): a click focuses the `<li>` too, and so does the focus put back after a dialog or a save.
      //: `:focus-visible` cannot tell (Chrome sets it at the Enter keydown), hence `chosen`; `repeat` is a held key.
      if (event.repeat || chosen !== current) return;
      event.preventDefault();
      current.querySelector(".entry-actions [title='Edit this note']")?.click();
    }
  });
}

window.wireNotesRail = function wireNotesRail() {
    initEntryListKeyboardNav.adding();
    initEntryListKeyboardNav.ticks();
    const rail = $("notes-rail");
    const list = $("entry-list");
    if (!rail || !list) return;
    //: Selecting a row is focusing it: a click on a card's body focuses its
    //: `<li>` (the list's roving tabindex), and so does every arrow key.
    list.addEventListener("focusin", (event) => {
      const li = event.target.closest?.("li[data-id]");
      if (!li || li.parentElement !== list) return;
      //: **Not a card's menu.** Its ⋯ is a button inside the row, so pressing it
      //: is focus in the row, and the rail opened 120ms later: the column takes
      //: 318px from the list and its dock wraps to two lines, so the row moved
      //: 318px left and 44px down under a menu already placed beside where the
      //: ⋯ had been (the review, 2026-09-27, `anchorsmotion.js`: 118px from its
      //: opener at 1440x600, over the rail). A menu acts on a note; it does not
      //: choose one to read.
      if (event.target.closest?.(".menu-wrap, .action-menu")) return;
      //: INBOX 571: a card chosen by hand is the subject (it is pinned in
      //: notes-rail-spy.js); the rail is already drawn, so nothing moves.
      const id = Number(li.dataset.id);
      if (!Number.isFinite(id) || id === notesRailId) return;
      notesRailId = id;
      scheduleNotesRail();
    });
    $("notes-rail-close")?.addEventListener("click", () => {
      notesRailFocusSubject();
      setNotesRailHidden(true);
      toast("Connections hidden. The notes list's More menu brings them back.");
    });
    $("notes-rail-toggle")?.addEventListener("click", () => {
      setNotesRailHidden(!notesRailHiddenByChoice());
      $("notes-more-menu")?.removeAttribute("open");
    });
    //: The keys every list here keeps (WORLD_CLASS_PLAN 1.6): arrows walk the
    //: rows, Enter opens one (they are buttons), Escape goes back to the list.
    rail.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        notesRailFocusSubject();
        return;
      }
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
      const rows = [...rail.querySelectorAll("button.connection-row")];
      const at = rows.indexOf(document.activeElement);
      if (at < 0) return;
      event.preventDefault();
      const next = rows[Math.min(rows.length - 1, Math.max(0, at + (event.key === "ArrowDown" ? 1 : -1)))];
      next?.focus();
    });
    notesRailWide.addEventListener("change", renderNotesRail);
    //: A sidebar dragged or collapsed changes the list's room, which decides whether the rail fits; the window
    //: does not change then, so the sidebar is observed (and the list, for the rail's own width check).
    if (typeof ResizeObserver === "function" && $("sidebar")) {
      let last = 0;
      renderNotesRail.ro = new ResizeObserver((entries) => {
        for (const { target, contentRect, borderBoxSize } of entries) {
          //: L705: read after layout. The entry's own border box, not a read: the list grows as the row window
          //: builds rows, and a box read here paid a style pass on every scroll step, 199 to 283 ms
          //: in ten wheel steps at 4x CPU (L-ui-modernisation-334).
          if (target.id === "entry-list") {
            //: A width of 0 is the list not drawn (Notes left), not a cramped one (L-general-527): taking the column then made
            //: every return lay the list out four times (1114 px, 4 columns, the column back at 804 px, 2 columns).
            const width = borderBoxSize?.[0]?.inlineSize ?? contentRect.width;
            if (!width || width >= NOTES_RAIL_MIN_READING) continue;
            const rail = $("notes-rail");
            rail.hidden = true;
            rail.dataset.cramped = "1";
            window.notesRailMark?.();
          } else if (last !== (last = Math.round(contentRect.width))) scheduleNotesRail();
        }
      });
      renderNotesRail.ro.observe($("sidebar"));
    }
    syncNotesRailToggle();
};

//: What a rewrite leaves as it is: said beside the offer and again after it.
function wikiLeftAlone(found) {
  const kept = [found.private && nounCount(found.private, "private item"), found.boxes && nounCount(found.boxes, "board text box", "board text boxes")].filter(Boolean);
  const locked = found.locked ? "Locked private notes were not looked through." : "";
  const already = found.already ? `[[${found.new}]] is already written in ${nounCount(found.already, "other place")}; those will point here too.` : "";
  return [kept.length ? `Left as written: ${kept.join(" and ")}.` : "", locked, already].filter(Boolean).join(" ");
}

//: The offer's words, `{ count, line }`; or, with nothing to offer, why (or what is
//: still written elsewhere) is said and nothing comes back.
function wikiRenameWords(offer) {
  //: Why a rename's links may not be rewritten at all (`wiki_names.offer`).
  const why = {
    private: "a private name is not written into other notes.",
    unwritable: "a link can't hold a name with |, # or brackets in it.",
    taken: "something else already has the new name.",
  };
  const count = (n, d) => [n && nounCount(n, "note"), d && nounCount(d, "document")].filter(Boolean).join(" and ");
  const notes = offer.notes || 0;
  const documents = offer.documents || 0;
  const left = wikiLeftAlone(offer);
  //: A note linked by its first few words is named as those links were written.
  const was = offer.old_link || offer.old;
  if (offer.blocked) toast(`Links to [[${was}]] were left: ${why[offer.blocked]}`);
  else if (notes + documents) {
    const still = `${count(notes, documents)} still ${notes + documents === 1 ? "links" : "link"}`;
    return { count, many: notes + documents > 200, line: `${still} to [[${was}]]. ${left}`.trim() };
  } else if (offer.locked && !offer.private && !offer.boxes) toast(`Private notes are locked, so any that write [[${was}]] keep the old name.`);
  else if (left) toast(`[[${was}]] is still written elsewhere. ${left}`);
}

//: A day written again moved the reminder made from it: said, with the way back.
function reminderFollowed({ id, text, was, due_at }) {
  const back = () => apiJson(`/reminders/${id}`, { method: "PUT", body: JSON.stringify({ due_at: was, restore: true }) })
    .then(() => loadReminders())
    .catch((error) => toast(error.message, true));
  toastAction(`Its reminder moved too: ${text}, ${reminderDueText(due_at)}.`, "Keep the old time", back);
}

//: GRAPH_PLAN 518: a rename that leaves notes or documents writing the old
//: [[name]] offers to rewrite them as the new one. `saved.wiki_rename` comes
//: with a note's save; a board or document rename passes `saved.renamed_from`
//: and the server is asked. One offer and one Undo for both kinds.
async function offerWikiRename(entryId, saved, base = `/entries/${entryId}`) {
  //: A task line of the note took its reminder along (`entry/task_follow.py`).
  if (saved?.reminders_moved) loadReminders().catch(() => {});
  for (const time of saved?.reminder_times || []) reminderFollowed(time);
  const offer = saved?.renamed_from
    ? await apiJson(`${base}/wiki-rename`, { method: "POST", body: JSON.stringify({ old: saved.renamed_from, preview: true }) }).catch((error) => toast(error.message, true))
    : saved?.wiki_rename;
  const words = offer && wikiRenameWords(offer); // no offer: nothing renamed, or the preview said why
  if (!words) return;
  const { count, many, line } = words;
  toastAction(line, `Rename to [[${offer.new_link || offer.new}]]`, async () => {
    const progress = many ? toastProgress(`Updating links in ${count(offer.notes, offer.documents)}. You can keep working.`) : null; // seconds, at thousands
    const say = (text) => (progress ? progress.done(text) : toast(text));
    try {
      const done = await apiJson(`${base}/wiki-rename`, { method: "POST", body: JSON.stringify({ old: offer.old }) });
      const who = count(done.notes.length, done.documents.length);
      pushWikiRenameUndo(base, offer.old, done, who);
      say(`Updated ${who}. ${wikiLeftAlone(done)}`.trim());
      await refreshEntries([entryId, ...done.notes.map((note) => note.id)]).catch(() => {});
      document.dispatchEvent(new CustomEvent("links-rewritten"));
    } catch (error) {
      if (progress) progress.done(error.message, { isError: true });
      else toast(error.message || voiceLine("failed", "update those links"), true);
    }
  });
}
