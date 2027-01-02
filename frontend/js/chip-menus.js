// Lazily loaded (LAZY_MODULES.chipMenus in lazy-entries.js): the small menus a note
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
    openMenuAtPoint(items, ariaLabel, x ?? box.left, y ?? box.bottom + 4, null, x === undefined ? "start" : null);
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

  //: The category chip (INBOX 447 (5)): look at the category, move this note,
  //: or manage categories. A click used to jump straight to Move.
  //: Why a note sits where it does, for the menu's first row (L-general-615): the toast named it once and the card kept a
  //: hover title that touch and keyboard cannot reach.
  function categoryWhyHere(entry) {
    const sure = entry.ai_confidence > 0 && !entry.user_filed ? `, ${entry.ai_confidence}% sure` : "";
    if (entry.user_filed) return "You filed it here";
    if (sure) return entry.filing_state === "words" ? `Filed from your words${sure}` : `Filed by Atlas${sure}`;
    //: "Waiting" only while something is on its way: a note nothing could file is not waiting for anything.
    if (entry.category !== "Uncategorised") return "Filed without a score";
    return entry.filing_state === "pending" ? "Waiting for a category" : "Nothing could file it yet";
  }

  function openCategoryChipMenu(chipEl, entry) {
    const name = entry.category;
    const fix = name === "Uncategorised" ? "Choose one" : "Not right? Move it";
    openChipMenu(
      chipEl,
      [
        { label: `ph:info ${categoryWhyHere(entry)}`, title: fix, description: fix, run: () => chooseNoteCategory([entry.id], name) },
        { label: `ph:eye Show notes in ${name}`, title: `Show only the notes in ${name}`, run: () => showCategoryNotes(name, { clearSearch: true }) },
        { label: name === "Uncategorised" ? "ph:folder-open Move to a category…" : "ph:folder-open Move to another category…", title: "Choose this note's category", run: () => chooseNoteCategory([entry.id], name) },
        { label: "ph:copy-simple Also file under…", title: "Also show it in more categories", description: "Show this note in more categories too; the sorting leaves them alone", run: () => openNoteGroupsSheet(entry, "also") },
        { label: "ph:folders Add to a group…", title: "Gather this note with others by hand", run: () => openNoteGroupsSheet(entry, "groups") },
        ...(name === "Uncategorised" || !categoryMeta.has(name) ? [] : [{ label: "ph:palette Colour and icon…", title: `Choose how ${name} looks`, group: "all", run: () => openCategoryLook([categoryMeta.get(name)]) }]),
        { label: "ph:sliders-horizontal Manage categories…", title: "Rename, merge, split, delete categories", description: "Rename, merge, split or delete categories", group: "all", run: () => openManageCategories(name) },
      ],
      `Category ${name}`
    );
  }

  //: "Check this" (L-general-3201): why the app asks, the category it would try next, keep it, or the full choice.
  //: `after` is told once an answer landed, for a surface that draws the note itself (the graph's panel).
  async function openFilingCheckMenu(chipEl, entry, after = () => {}) {
    const { check = "It is not sure where this goes.", categories = [] } = (await filingChoiceChips.of(entry)) || {};
    const answer = (run) => async () => (await run()) && after();
    const choose = () => chooseNoteCategory([entry.id], entry.category);
    openChipMenu(
      chipEl,
      [
        { label: `ph:info ${check}`, title: categories[0]?.why || categoryWhyHere(entry), run: choose },
        ...categories.map((c) => ({ lead: () => categoryMark(c.name), label: `File in ${c.name}`, title: `File it under ${c.name}`, description: c.why, run: answer(() => moveNotesToCategory([entry.id], c.name)) })),
        { lead: () => categoryMark(entry.category), label: `Keep in ${entry.category}`, title: "It is right: do not ask again", run: answer(() => filingChoiceChips.keep(entry)) },
        { label: "ph:folder-open Choose another category…", title: "Move this note to a different category", run: choose },
      ],
      "Check this filing"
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
        { label: "ph:hash Manage tags…", title: "Rename, merge or remove tags", description: "Rename, merge or remove tags across every note", group: "all", run: () => openTagsSheet(tag) },
      ],
      `Tag ${tag}`,
      x,
      y
    );
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { openCategoryChipMenu, openFilingCheckMenu, openTagChipMenu });
})();
