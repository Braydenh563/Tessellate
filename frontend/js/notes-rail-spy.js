(() => {
  // notes-rail-spy.js: the Connections rail follows the note you are reading
  // (INBOX 571, after 546). The owner: "what constitutes opening a note
  // if I can see a whole note in the notes section, Id just scroll to it and see
  // it yk??" Notes are read in the list, so there is no "open" moment for the
  // rail to wait for; the decision taken:
  //
  // - a card you click, focus or press a key on is the subject, as before
  //   (notes-list.js's own `focusin`), and stays it until the list has scrolled
  //   more than one viewport from where it was chosen;
  // - otherwise, as the list scrolls, the card whose top is nearest the upper
  //   third of the list's visible part is the subject: an IntersectionObserver
  //   keeps the set of cards on screen, and a scroll settles for 150ms before
  //   the few of those are measured (reads only, no writes between, so no
  //   layout thrash);
  // - the subject card wears `.rail-subject`, a left accent hairline, so it is
  //   plain which note the column is about; the column cross-fades on a change.
  //
  // A lazy piece (lazy-entries.js `LAZY_MODULES.notesRail`), loaded by `renderNotesRail`
  // at 1280px and wider, where the rail is drawn: the boot scripts are at their
  // gzip cap. Phones keep the note's Connections sheet; nothing here runs there.

  const NOTES_SPY_SETTLE_MS = 150;
  const notesSpyVisible = new Set();
  const notesSpy = { timer: 0, last: null };
  //: The card chosen by hand (a click, a focus, an edit, a jump to it), held
  //: until it is more than a viewport out of sight. Measured from the card, not
  //: from where the list was when it was chosen: a jump scrolls to its note
  //: after choosing it, and that scroll must not undo the choice.
  let notesSpyPin = null;
  //: The subject this file chose, so a subject chosen anywhere else (notes-list
  //: sets `notesRailId` for an edit, a jump and a focus) is known to be a pin.

  function notesSpyActive() {
    return (
      notesRailWide.matches &&
      !notesRailHiddenByChoice() &&
      prefs.get("activeTab", null) === "notes" &&
      !$("browse")?.classList.contains("hidden")
    );
  }

  //: The card nearest the upper third of what is visible of the list, from the
  //: cards the observer says are on screen. A pinned card holds until the list
  //: has moved more than a viewport from where it was pinned.
  function notesSpyPick() {
    const list = $("entry-list");
    if (!list || !notesSpyActive()) return;
    const box = list.getBoundingClientRect();
    if (notesRailId != null && notesRailId !== notesSpy.last && notesSpyPin?.id !== String(notesRailId)) {
      notesSpyPin = { id: String(notesRailId) };
    }
    if (notesSpyPin) {
      const card = noteRowFor(notesSpyPin.id)?.getBoundingClientRect();
      const far = window.innerHeight;
      if (card && card.bottom > -far && card.top < 2 * far) return;
      notesSpyPin = null;
    }
    const top = Math.max(box.top, 0);
    const bottom = Math.min(box.bottom, window.innerHeight);
    if (bottom <= top) return;
    const line = top + (bottom - top) / 3;
    let best = null;
    let bestGap = Infinity;
    const seen = notesSpyVisible.size ? notesSpyVisible : new Set(list.querySelectorAll(":scope > li[data-id]"));
    for (const li of seen) {
      if (!li.isConnected || li.parentElement !== list) continue;
      const gap = Math.abs(li.getBoundingClientRect().top - line);
      if (gap < bestGap) {
        bestGap = gap;
        best = li;
      }
    }
    //: An empty list (a filter that matched nothing) has no subject, so the
    //: column goes rather than keep talking about a note that is not shown.
    const id = best ? Number(best.dataset.id) : null;
    if (id !== notesRailId && (id == null || Number.isFinite(id))) {
      notesRailId = id;
      notesSpy.last = id;
      window.notesRailScrollPick = id; // drawNotesRail waits for the scroll to rest before asking about it (L-general-508)
      scheduleNotesRail();
    }
  }

  function notesSpySchedule() {
    clearTimeout(notesSpy.timer);
    //: Read after the frame that draws what changed: its layout is then done, and the pick's reads are free.
    notesSpy.timer = setTimeout(() => afterFrames(() => (notesSpy.timer = setTimeout(notesSpyPick)), 1), NOTES_SPY_SETTLE_MS);
  }

  //: Called by `renderNotesRail` with the note it is drawing (or null): the
  //: hairline goes on that card and off every other, and the column fades
  //: across when the note changes.
  function notesRailMark(entry) {
    if (notesRail.handle) notesRail.handle.hidden = !entry; // the drag handle follows the rail
    if (entry && notesRail.restore) notesRail.restore();
    notesRailText(entry);
    const list = $("entry-list");
    if (!list) return;
    const id = entry ? String(entry.id) : "";
    for (const li of list.querySelectorAll(":scope > li.rail-subject")) {
      if (li.dataset.id !== id) li.classList.remove("rail-subject");
    }
    if (!id) return;
    noteRowFor(id)?.classList.add("rail-subject");
    const body = $("notes-rail-body");
    if (body && body.dataset.subject !== id) {
      body.dataset.subject = id;
      body.classList.add("is-switching");
      setTimeout(() => body.classList.remove("is-switching"), NOTES_SPY_SETTLE_MS);
    }
  }

  // **The open note, whole, over its connections on a wide window** (L-general-5701), only where the list shows it cut:
  // a note the list shows in full is not said twice. A row that holds only a preview is read once the subject has rested,
  // and without `?open=1`: scrolled past is not opened.
  // It lands in the same frame as the connections under it (`notesRailText.draw`, asked by `drawNotesRail`), so they
  // never move after they are drawn; a column already drawn takes the text as soon as it is read.
  let railText = null;
  function notesRailText(entry) {
    $("notes-rail").parentElement.classList.toggle("has-aside", pageAside.wide.matches); // the wider column of the three pages
    const mine = (railText = { entry });
    //: After the frame that measures the list's clamps (`noteClampFit`): what they cut is known, and the reads are free.
    mine.read = new Promise((done) => setTimeout(() => afterFrames(() => done(railTextRead(mine))), 1));
    mine.read.then((whole) => mine === railText && !$("notes-rail-body").hasAttribute("aria-busy") && drawRailText(entry, whole));
  }
  notesRailText.draw = async () => {
    let mine, whole;
    do {
      mine = railText;
      whole = await mine?.read;
    } while (mine !== railText);
    if (mine) drawRailText(mine.entry, whole);
  };

  //: What the list shows of the note, asked at each use: Show more may have been pressed.
  function railTextCut(entry) {
    const shown = noteRowFor(entry?.id)?.querySelector(".entry-content");
    return Boolean(entry) && !entry.is_private && pageAside.wide.matches && !(shown?.offsetParent && !shown.classList.contains("entry-clamped"));
  }
  const railTextSaid = (entry) => `${entry.id} ${entry.updated_at}`;

  async function railTextRead(mine) {
    const { entry } = mine;
    if (!entry?.content_truncated || !railTextCut(entry) || document.getElementById("notes-rail-text")?.dataset.said === railTextSaid(entry)) return null;
    await new Promise((rested) => setTimeout(rested, NOTES_SPY_SETTLE_MS));
    if (mine !== railText || !notesSpyActive()) return null;
    return apiJson(`/entries/${entry.id}`, { silent: true }).catch(() => null);
  }

  //: `whole`: the note as read just now, for a row that holds only a preview.
  function drawRailText(entry, whole) {
    if (entry && entry.id !== notesRailId) return;
    const cut = railTextCut(entry);
    let box = document.getElementById("notes-rail-text");
    const said = cut && railTextSaid(entry);
    const drawn = cut && box?.dataset.said === said;
    if (box) box.hidden = !drawn;
    if (!cut || drawn || (!whole && entry.content_truncated)) return;
    if (!box) {
      box = Object.assign(document.createElement("div"), { id: "notes-rail-text", className: "notes-rail-text" });
      $("notes-rail-body").before(box);
    }
    const note = whole || entry;
    box.dataset.said = said;
    renderNoteInline.files = note.attachments;
    renderNoteText(box, note.title ? bodyWithoutTitleLine(note.content) : stripFrontmatter(note.content));
    renderNoteInline.files = null;
    box.hidden = !box.childNodes.length;
  }

  (function wireNotesRailSpy() {
    const list = $("entry-list");
    if (!list) return;
    const seen = typeof IntersectionObserver === "function"
      ? new IntersectionObserver((entries) => {
          for (const entry of entries) {
            if (entry.isIntersecting) notesSpyVisible.add(entry.target);
            else notesSpyVisible.delete(entry.target);
          }
          notesSpySchedule();
        })
      : null;
    const observeAll = () => {
      if (!seen) return;
      notesSpyVisible.clear();
      seen.disconnect();
      for (const li of list.querySelectorAll(":scope > li[data-id]")) seen.observe(li);
    };
    //: A render replaces the cards: observe the new ones and pick again, so a
    //: filter or a sort never leaves the column on a note that has gone.
    //: Only the rows that changed: the windowed list (notes-list.js) swaps a
    //: few rows on every scroll, and observing all three hundred again each
    //: time was a measured 0.8s of a long scroll.
    new MutationObserver((records) => {
      for (const record of records) {
        for (const node of record.removedNodes) {
          notesSpyVisible.delete(node);
          if (node.nodeType === 1) seen?.unobserve(node);
        }
        for (const node of record.addedNodes) if (node.dataset?.id) seen?.observe(node);
      }
      notesSpySchedule();
    }).observe(list, { childList: true });
    //: Capture, so a scroll of whichever element holds the list is heard.
    //: Only a scroller that holds the list: the capture box's own scroller, a code
    //: block in a card or the palette scrolling is not the list moving, and each
    //: one paid for a pick (a rect per visible card) on a dirty layout.
    document.addEventListener("scroll", (event) => {
      const target = event.target;
      if (target === document || target.contains?.(list)) notesSpySchedule();
    }, { capture: true, passive: true });
    //: A card chosen by hand pins it (its menu is acting on it, not choosing).
    list.addEventListener("focusin", (event) => {
      const li = event.target.closest?.("li[data-id]");
      if (!li || li.parentElement !== list || event.target.closest?.(".menu-wrap, .action-menu")) return;
      notesSpyPin = { id: li.dataset.id };
    });
    //: Show more and Show less change whether the list says it whole; the panel appears and goes at 1600px.
    const again = () => notesRailText((allEntries || []).find((note) => note.id === notesRailId));
    list.addEventListener("click", (event) => event.target.closest?.(".entry-more") && setTimeout(again));
    pageAside.wide.addEventListener("change", again);
    observeAll();
    notesSpyPick();
  })();

  // The column's width and its grip are the side panel's (page-aside.js `resize`; INBOX 1443): the list keeps its reading width.
  const notesRail = pageAside.resize($("notes-rail"), { key: "notesRailWidth", page: () => $("entry-list"), reading: NOTES_RAIL_MIN_READING, name: "the connections column" });
  notesRailMark.text = notesRailText.draw;
  Object.assign(window, { notesRailMark });
  renderNotesRail.handle = notesRail.handle; // a cramped rail hides its grip too (notes-list-load.js)
})();
