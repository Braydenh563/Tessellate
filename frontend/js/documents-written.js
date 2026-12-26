// documents-written.js: when each part of a document was written, said beside the words in Read. From the versions the
// document keeps (`GET /documents/{id}/written`, entry/written_when.py): a run of blocks of one day has that day in the
// margin (over them where there is no margin), and pressing it opens the history at what changed then.
// Loaded by the history dialog's "Dates in the text" button (documents-history.js).

(() => {
  const DAY = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric" });
  const day = (iso) => DAY.format(parseServerTime(iso));
  const HOW = { ai: "AI edit", restore: "Restored" };

  let on = null; // { id, text, answer }

  //: One day for a block of many lines (a list grown over months): its first line's, and the newest change in it.
  function blockDay(parts, from, to) {
    const mine = parts.filter((p) => p.to >= from && p.line <= to);
    if (!mine.length) return null;
    const first = mine.reduce((a, b) => (b.first < a.first ? b : a));
    const last = mine.reduce((a, b) => (b.last > a.last ? b : a));
    const began = `${first.before ? "By " : ""}${day(first.first)}`;
    const same = day(first.first) === day(last.last);
    const how = HOW[last.by] || "";
    const changed = same ? how : `${how || "Changed"} ${day(last.last)}`;
    return { began, changed, last: last.last, key: `${began}|${changed}` };
  }

  function mark(said, newest) {
    //: A day with no version behind it (the document's first) is said, not pressed.
    const kept = said.last !== on.answer.made;
    const el = document.createElement(kept ? "button" : "span");
    el.className = "doc-written-mark";
    el.classList.toggle("is-newest", newest);
    if (kept) {
      el.type = "button";
      el.title = "What changed then";
      el.addEventListener("click", () => {
        openDocHistory({ at: said.last });
        //: The history gives the focus to the dock's menu when it closes (documents-file-kind.js); this press came from here.
        $("doc-history-dialog").addEventListener("close", () => el.isConnected && el.focus({ preventScroll: true }), { once: true });
      });
    }
    for (const text of [said.began, said.changed].filter(Boolean)) {
      el.append(Object.assign(document.createElement("span"), { textContent: text }), " ");
    }
    return el;
  }

  //: Where each mark stands against its block, and how far its run goes, for the margin's rule. Measured, then written.
  function place(preview) {
    const marks = [...preview.querySelectorAll(":scope > .doc-written-mark")].filter((el) => el.offsetParent);
    for (const el of marks) el.style.setProperty("--written-at", "0px");
    const boxes = marks.map((el) => {
      const own = el.getBoundingClientRect();
      const first = el.nextElementSibling.getBoundingClientRect();
      let bottom = first.bottom;
      //: A folded block has no box, so the run ends at the last one in view.
      for (let block = el.nextElementSibling; block && !block.classList.contains("doc-written-mark"); block = block.nextElementSibling) {
        bottom = Math.max(bottom, block.getBoundingClientRect().bottom);
      }
      return { at: first.top - own.top, top: first.top, bottom, height: own.height };
    });
    let free = -Infinity;
    marks.forEach((el, i) => {
      //: A short run's date can be taller than its words: the next one stands under it, never over it.
      const { at, top, bottom, height } = boxes[i];
      const down = Math.max(0, free - top);
      free = top + down + height + 2;
      el.style.setProperty("--written-at", `${Math.round(at + down)}px`);
      el.style.setProperty("--written-run", `${Math.round(Math.max(bottom - top - down, height))}px`);
    });
  }

  function draw(preview) {
    for (const el of preview.querySelectorAll(":scope > .doc-written-mark, :scope > .doc-written-head")) el.remove();
    const { parts } = on.answer;
    const blocks = [...preview.children].filter((el) => el.dataset.srcLine !== undefined && !el.classList.contains("hidden"));
    const newest = parts.reduce((a, p) => (p.last > a ? p.last : a), "");
    let key = "";
    const days = blocks.map((block, i) => {
      const from = Number(block.dataset.srcLine);
      const next = blocks[i + 1] ? Number(blocks[i + 1].dataset.srcLine) - 1 : Infinity;
      return blockDay(parts, from, Math.max(from, next));
    });
    blocks.forEach((block, i) => {
      //: A heading begun with the words under it speaks with them, so a section says its days once.
      const under = /^H\d$/.test(block.tagName) && days[i + 1]?.began === days[i]?.began ? days[i + 1] : null;
      const said = under || days[i];
      if (!said || said.key === key) return;
      key = said.key;
      block.before(mark(said, said.last === newest && newest !== on.answer.made));
    });
    const head = document.createElement("p");
    head.className = "doc-written-head";
    head.append(
      Object.assign(document.createElement("span"), {
        textContent: on.answer.versions ? "When each part was written" : "All of it was written in one sitting",
      }),
      smallButton("Hide", "Hide the dates", hide)
    );
    preview.prepend(head);
    preview.classList.add("has-written");
    place(preview);
    //: A fold, a picture that arrives, a new width: the runs are measured again.
    preview.docResized = () => place(preview);
    for (const el of [preview, ...blocks]) watchDocGutter(el);
  }

  async function read() {
    if (docDirty) await saveDocument({ silent: true });
    const id = currentDoc.id;
    const answer = await apiJson(`/documents/${id}/written`);
    if (currentDoc?.id !== id) return null;
    return { id, text: docText(), answer };
  }

  function clear() {
    const preview = $("doc-preview");
    on = null;
    for (const el of [preview, ...preview.children]) watchDocGutter.stop(el);
    preview.docResized = null;
    preview.classList.remove("has-written");
    for (const el of preview.querySelectorAll(":scope > .doc-written-mark, :scope > .doc-written-head")) el.remove();
  }

  function hide() {
    clear();
    $("doc-preview").focus({ preventScroll: true });
  }

  //: Read is drawn again by a tick, a comment or another document (renderDocPreview calls this first, so it waits for the
  //: page to be in): the dates come back with the same document, read anew when its text moved on, and go with another one.
  let asked = 0;
  async function redrawn(preview) {
    const turn = ++asked;
    await null;
    if (!on) return;
    if (currentDoc?.id !== on.id) return clear();
    const next = docText() === on.text ? on : await read().catch(() => null);
    if (!next || !on || turn !== asked) return;
    on = next;
    draw(preview);
  }

  //: On in Read, with the first day at the top of the page; the same button hides them.
  async function docWrittenDates() {
    if (on && on.id === currentDoc?.id) return hide();
    try {
      const [next] = await Promise.all([read(), lazyScript("/css/doc-written-lazy.css")]);
      if (!next) return;
      on = next;
    } catch (error) {
      return toast(error.message || voiceLine("failed", "read when it was written"), true);
    }
    if (docView !== "rendered") setDocView("rendered", { persist: false });
    const preview = $("doc-preview");
    draw(preview);
    announce("Dates shown beside each part.");
    preview.focus({ preventScroll: true });
  }
  docWrittenDates.redrawn = redrawn;
  docWrittenDates.on = () => Boolean(on && on.id === currentDoc?.id);

  Object.assign(window, { docWrittenDates });
})();
