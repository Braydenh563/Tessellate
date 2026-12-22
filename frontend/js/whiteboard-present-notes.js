(() => {
  // whiteboard-present-notes.js: a frame's speaker notes and the presenter view's panel, out of whiteboard-present.js (file size cap, L624).
  // Loads right after it; whiteboard-present.js calls `wbStartPresenting.notes` at run time only.
  //: **Speaker notes and the presenter view** (L-general-727; Keynote's and Slides' presenter view). A frame's
  //: notes are `data.notes` on the frame, so they ride in the board's own save, history, copy and export with
  //: nothing new stored. N or the bar's note button opens one panel in the corner while presenting: the notes for
  //: this page (a text box, saved when it loses focus, one Undo step), the title of the next page and a timer
  //: counting up from the start. The frame is fitted to the width the panel leaves. A map has no pages, so it has
  //: no notes. Open or shut is kept in this browser; the page menu's Speaker notes row opens it on that page.
  const KEY = "wb-present-notes";
  const MAX = 4000;
  const panel = () => document.getElementById("wb-present-notes");
  const isOpen = () => !!wbPresent && !panel()?.classList.contains("hidden");

  //: Width taken from the right of the board; none on a phone, where the panel lies over the slide's top instead.
  function room(width) {
    if (!isOpen() || width < 600) return 0;
    return panel().offsetWidth + 32;
  }

  function frameAt(index) {
    const id = wbPresent?.steps[index]?.frameId;
    return id == null ? null : (wbState.objects || []).find((o) => o.id === id) || null;
  }

  //: The timer is a chain of timeouts, not an interval: it stops when the presentation does and wakes nothing at rest.
  function notesStart() {
    document.getElementById("wb-present-notes-btn")?.classList.toggle("hidden", wbIsMap());
    wbPresent.startedAt = Date.now();
    apply(!wbIsMap() && prefs.get(KEY, "0") === "1");
    const tick = () => {
      if (!wbPresent) return;
      const secs = Math.max(0, Math.floor((Date.now() - wbPresent.startedAt) / 1000));
      const label = `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}`;
      const el = document.getElementById("wb-present-timer");
      if (el && el.textContent !== label) {
        el.textContent = label;
        el.setAttribute("aria-label", `Presentation timer, ${label}`); // the visible words stay inside the name (WCAG 2.5.3)
      }
      wbPresent.timer = setTimeout(tick, 1000);
    };
    tick();
  }

  //: The notes text box keeps every key; Escape leaves it (keeping what was typed) rather than ending the show.
  function key(event) {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopImmediatePropagation();
    event.target.blur();
    wbInstances.container()?.focus?.({ preventScroll: true });
  }

  function notesEnd() {
    notesSave();
    clearTimeout(wbPresent?.timer);
    panel()?.classList.add("hidden");
    document.getElementById("wb-present-notes-btn")?.setAttribute("aria-pressed", "false");
  }

  function apply(open) {
    panel()?.classList.toggle("hidden", !open);
    document.getElementById("wb-present-notes-btn")?.setAttribute("aria-pressed", String(open));
  }

  function toggle(open = !isOpen(), focus = false) {
    if (!wbPresent || wbIsMap()) return;
    if (!open) notesSave();
    prefs.set(KEY, open ? "1" : "0");
    apply(open);
    //: The frame gives up or takes back the strip.
    wbPresentShow(wbPresent.at);
    if (open && focus) document.getElementById("wb-present-notes-text")?.focus({ preventScroll: true });
  }

  //: Fills the panel for a step: the page's notes and the next page's title.
  function notesSync(at, steps) {
    const text = document.getElementById("wb-present-notes-text");
    const next = document.getElementById("wb-present-next-title");
    if (!text || !next) return;
    notesSave();
    const frame = frameAt(at);
    text.value = frame?.data?.notes || "";
    wbPresent.notesFor = frame?.id ?? null;
    next.textContent = at + 1 < steps.length ? `Next: ${steps[at + 1].title()}` : "Last page";
  }

  //: Writes the box back to the frame it was filled from (not the one now shown), as one Undo step.
  function notesSave() {
    const text = document.getElementById("wb-present-notes-text");
    if (!wbPresent || !text || wbPresent.notesFor == null) return;
    const frame = (wbState.objects || []).find((o) => o.id === wbPresent.notesFor);
    const value = text.value.slice(0, MAX);
    if (!frame || value === (frame.data?.notes || "")) return;
    wbPushUndo({ action: "move", kind: "object", id: frame.id, before: WB_KIND_INFO.object.payload(frame) });
    frame.data = { ...frame.data, notes: value || undefined };
    if (!value) delete frame.data.notes;
    wbSaveObject(frame);
  }

  document.addEventListener("focusout", (event) => {
    if (event.target?.id === "wb-present-notes-text") notesSave();
  });
  document.addEventListener("click", (event) => {
    if (!wbPresent || !event.target.closest?.("#wb-present-timer")) return;
    wbPresent.startedAt = Date.now();
    const timer = document.getElementById("wb-present-timer");
    timer.textContent = "0:00";
    timer.setAttribute("aria-label", "Presentation timer, 0:00");
  });

  //: A frame's slide: the frame and its title, grown to hold whole any card that sits in it but sticks out
  //: over an edge (its centre is inside), which the stage would otherwise cut through its words. A line that
  //: runs on to the next frame, or anything bigger than the frame, does not stretch it.
  function notesSlide(frame) {
    let [x0, y0, x1, y1] = [frame.x, frame.y - 28, frame.x + frame.width, frame.y + frame.height];
    for (const kind of ["node", "object"]) {
      for (const item of wbState[WB_LIST_BY_KIND[kind]] || []) {
        const b = item.kind === "frame" || wbHiddenOnBoard(kind, item) ? null : wbItemBBox(kind, item);
        if (!b || b.maxX - b.minX > frame.width || b.maxY - b.minY > frame.height) continue;
        const [cx, cy] = [(b.minX + b.maxX) / 2, (b.minY + b.maxY) / 2];
        if (cx < frame.x || cx > frame.x + frame.width || cy < frame.y || cy > frame.y + frame.height) continue;
        [x0, y0, x1, y1] = [Math.min(x0, b.minX), Math.min(y0, b.minY), Math.max(x1, b.maxX), Math.max(y1, b.maxY)];
      }
    }
    return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
  }

  //: **Only the slide.** The frames beside it were on screen as well, whole and as bright, so a wide window
  //: showed a slide and a half. One box on the frame, in the card layer so it moves with the camera, whose
  //: shadow is the canvas over everything outside it (`.wb-present-stage`). A map's branch has no edge: none.
  function notesStage(box) {
    const layer = wbInstances.layer("wb-html-layer");
    layer?.querySelector(":scope > .wb-present-stage")?.remove();
    if (!layer || !box) return;
    const stage = Object.assign(document.createElement("div"), { className: "wb-present-stage" });
    const top = Math.max(0, ...[...layer.children].map((el) => Number(el.style.zIndex) || 0));
    Object.assign(stage.style, { left: `${box.x}px`, top: `${box.y}px`, width: `${box.w}px`, height: `${box.h}px`, zIndex: top + 1 });
    stage.style.setProperty("--wb-stage", getComputedStyle(wbInstances.container()).backgroundColor);
    layer.append(stage);
  }

  //: The page menu's Speaker notes row (whiteboard-library.js) calls `toggle` on a started presentation.
  //: The inner names carry `notes` so the load-order lint (test_lazy_order_1530), which reads names across files, never takes a bare `save` or `end` for another file's.
  Object.assign(wbStartPresenting, { stage: notesStage, slide: notesSlide });
  wbStartPresenting.notes = { start: notesStart, end: notesEnd, room, sync: notesSync, save: notesSave, toggle, key };
})();
