// Lazily loaded (LAZY_MODULES.chipMenus in app.js): the small menus a note
// card's category chip and tag chips open (INBOX 447), so they stay off the
// boot scripts' gzip budget (tests/test_static_compression.py). The chip's
// press is boot code (note-cards.js); the menu is built here, on first use.
//
//: Both are the menu-at-the-pointer recipe (`openMenuAtPoint`, DESIGN.md's
//: "A menu at the pointer"), which is `kebabMenu` anchored where the press
//: was, or under the chip when a key opened it. Escape gives the focus back
//: to the chip: the menu's own anchor is a transparent pixel, which is
//: nowhere a keyboard user can carry on from.

(() => {
  let chipMenuReturn = null;

  document.addEventListener(
    "keydown",
    (event) => {
      if (event.key !== "Escape" || !chipMenuReturn) return;
      const { menu, chip: chipEl } = chipMenuReturn;
      if (!menu.contains(event.target)) return;
      chipMenuReturn = null;
      setTimeout(() => {
        if (chipEl.isConnected) chipEl.focus({ preventScroll: true });
      });
    },
    true
  );

  function openChipMenu(chipEl, items, ariaLabel, x, y) {
    //: **A second press on the chip closes its menu** (INBOX 681). The menu's own
    //: opener is the transparent anchor, so the press on the chip is "outside"
    //: to the closer in settings-wiring.js unless the menu names its invoker
    //: (`_invoker`, which that closer reads); the click that follows then lands
    //: here and shuts what it finds open. A right-click (x given) is a request
    //: for a menu where the pointer is, so it moves the menu instead.
    if (x === undefined && chipEl.getAttribute("aria-expanded") === "true") {
      closeActionMenus();
      return;
    }
    const box = chipEl.getBoundingClientRect();
    openMenuAtPoint(items, ariaLabel, x ?? box.left, y ?? box.bottom + 4);
    const menu = document.querySelector(".action-menu:not(.hidden)");
    if (menu) {
      //: The chip is the menu's opener as far as the closer is concerned: it is
      //: told `aria-expanded` back to false when the menu closes, and takes the
      //: focus back from a menu that held it (`closeActionMenus`).
      menu._escapedOpener = chipEl;
      chipEl.setAttribute("aria-haspopup", "menu");
      chipEl.setAttribute("aria-expanded", "true");
    }
    chipMenuReturn = menu ? { menu, chip: chipEl } : null;
  }

  //: **Why it is here** (L-general-615): the filing reason was a toast, then a `title` touch and
  //: keyboard could not reach. The server says it again on demand (`GET /entries/{id}/filing`
  //: recomputes it), and who filed it and how sure is the honest fallback when nothing is said.
  async function filingWhyLine(entry) {
    let status = null;
    try {
      status = await apiJson(`/entries/${entry.id}/filing`, { silent: true });
    } catch {
      status = null;
    }
    if (entry.user_filed || status?.filed_by === "user") return "You filed it here.";
    if (status?.filed_by === "none") return status.waits_why || "Nobody has filed it yet.";
    const sure = `${status?.ai_confidence ?? entry.ai_confidence}% sure`;
    const who = status?.filed_by === "words" || entry.filing_state === "words" ? "your notebook's words" : aiNameNow();
    const said = status?.why ? ` ${status.why}` : "";
    return `Filed by ${who}, ${sure}.${said}`;
  }

  //: The category chip (INBOX 447 (5)): the reason first, then look at the category, move this
  //: note, or manage categories. A click used to jump straight to Move.
  async function openCategoryChipMenu(chipEl, entry, needsOne = false) {
    if (needsOne) return openNeedsCategoryMenu(chipEl, entry);
    const name = entry.category;
    const why = await filingWhyLine(entry);
    openChipMenu(
      chipEl,
      [
        { label: `ph:question ${why} Not right? Move`, title: "Move this note to a different category", run: () => chooseNoteCategory([entry.id], name) },
        { label: `ph:eye Show notes in ${name}`, title: `Show only the notes in ${name}`, run: () => showCategoryNotes(name, { clearSearch: true }) },
        { label: "ph:folder-open Move to another category…", title: "Move this note to a different category", run: () => chooseNoteCategory([entry.id], name) },
        { label: "ph:copy-simple Also file under…", title: "Show this note in more categories too; the sorting leaves them alone", run: () => openNoteGroupsSheet(entry, "also") },
        { label: "ph:folders Add to a group…", title: "Gather this note with others by hand", run: () => openNoteGroupsSheet(entry, "groups") },
        { label: "ph:sliders-horizontal Manage categories…", title: "Rename, merge, split or delete categories", group: "all", run: () => openManageCategories(name) },
      ],
      `Category ${name}`
    );
  }

  //: A note waiting for a category (`needs_category`, the card's chip; one left in Uncategorised by hand is `user_filed`, so it never shows): its chip offers the choices the filing call
  //: ranked (the same one-tap rows as the saved line), then the full move.
  async function openNeedsCategoryMenu(chipEl, entry) {
    let status = null;
    try {
      status = await apiJson(`/entries/${entry.id}/filing`, { silent: true });
    } catch {
      status = null;
    }
    await ensureModule("captureSave");
    const picks = status ? filingChoices(status).slice(0, 4) : [];
    const rows = picks.map((pick) => ({ label: `${pick.icon} ${pick.label}`, title: pick.title, run: pick.run }));
    const waits = status?.waits_why || "Atlas could not decide where it goes.";
    openChipMenu(
      chipEl,
      [
        { label: `ph:question ${waits} Choose below`, title: "This note is waiting for a category", run: () => chooseNoteCategory([entry.id], entry.category) },
        ...rows,
        { label: "ph:folder-open Choose another category…", title: "Move this note to a category", run: () => chooseNoteCategory([entry.id], entry.category) },
      ],
      "Choose a category for this note"
    );
  }

  //: A tag chip (INBOX 447 (4)): right-click, or the menu key. `x` and `y` are
  //: the pointer when there was one.
  function openTagChipMenu(chipEl, entry, tag, x, y) {
    openChipMenu(
      chipEl,
      [
        { label: "ph:eye Show notes", title: `Show every note tagged #${tag}`, run: () => filterNotesByTag(tag) },
        { label: "ph:pencil-simple Rename in all notes…", title: `Rename #${tag} on every note that has it`, run: () => renameTagEverywhere(tag) },
        { label: "ph:x Remove from this note", title: `Take #${tag} off this note only`, run: () => removeTagFromNote(entry, tag) },
        { label: "ph:hash Manage tags…", title: "Rename, merge or remove tags across every note", group: "all", run: () => openTagsSheet(tag) },
      ],
      `Tag ${tag}`,
      x,
      y
    );
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { openCategoryChipMenu, openTagChipMenu });
})();
