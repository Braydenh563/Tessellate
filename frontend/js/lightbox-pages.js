// lightbox-view.js, part 4: the page field and chips of a document, and the page it is on. A function of the open lightbox's state object; shares LightboxParts with lightbox-view.js.
(() => {
  const LightboxParts = window.openLightbox.parts;

  function lightboxDocPages(lb) {
  lb.setDocPage = setDocPage;
  lb.renderDocPages = renderDocPages;
  lb.resetDocPages = resetDocPages;
  lb.loadDocPageReads = loadDocPageReads;
  lb.noteDocPage = noteDocPage;


    //: **The page stepper**: Phase 7.1's "a way to say which page you are on".
    //:
    //: The pages column already scrolls, and scrolling is the right way to read
    //: a document; what it could not do is *name* the page under your eye, which
    //: is the one fact everything else here hangs off, the read/unread chip that
    //: is current, and which page "open the reader here" opens. So this is a
    //: readout with two buttons, not a pager that replaces scrolling: both
    //: directions still work and they stay in sync (the scroll listener wired in
    //: `wireDocPageTracking` below writes the label back).
    //:
    //: Built here rather than further down because `actionBtn` appends in
    //: creation order and "where you are" belongs beside the zoom controls,
    //: which are the other thing that answers "what am I looking at".
    lb.docPageCount = 0;
    lb.docPage = 0;
    lb.docPagesRead = new Set();
    //: page index -> `{text, model, caption, caption_model}`, from the same
    //: `page-reads` response the chips are built from. **Per page** is the whole
    //: point (Phase 7.3): one caption under a whole PDF describes none of its
    //: pages, and the joined reading of every page is not what you are looking
    //: at when page 4 is on screen.
    lb.docPageRows = new Map();
    const pagePrevBtn = lb.actionBtn("ph:caret-up", "Previous page", () => setDocPage(lb.docPage - 1), lb.dockPageZone);
    const pageLabel = document.createElement("span");
    pageLabel.className = "lightbox-page-label";
    lb.dockPageZone.appendChild(pageLabel);
    //: A typeable page number with a dropdown (INBOX 1694 b). An input's change is not read out, so a status line says the page too.
    const pageStatus = document.createElement("span");
    pageStatus.className = "visually-hidden";
    pageStatus.setAttribute("role", "status");
    lb.dockPageZone.appendChild(pageStatus);
    let pageField = null;
    let pageFieldCount = -1;
    //: Up to twelve rows: every page, else evenly spaced with the first and last kept.
    const pagePresets = (n) => {
      const at = n <= 12 ? Array.from({ length: n }, (_, i) => i + 1) : Array.from({ length: 12 }, (_, i) => 1 + Math.round((i * (n - 1)) / 11));
      return at.map((v) => ({ value: v, label: `Page ${v}` }));
    };
    const drawPageField = () => {
      pageFieldCount = lb.docPageCount;
      pageField = valueField(pageLabel, {
        value: lb.docPage + 1,
        min: 1,
        max: () => lb.docPageCount,
        label: "Page number",
        format: (v) => `Page ${v} of ${lb.docPageCount}`,
        presets: pagePresets(lb.docPageCount),
        onCommit: (n) => setDocPage(n - 1),
      });
    };
    const pageNextBtn = lb.actionBtn("ph:caret-down", "Next page", () => setDocPage(lb.docPage + 1), lb.dockPageZone);
    const pageControls = [pagePrevBtn, pageLabel, pageNextBtn];
    lb.showPageControls = (on) =>
      pageControls.forEach((el) => el.classList.toggle("hidden", !on));
    lb.showPageControls(false);

    //: Whichever box actually scrolls the pages. In the plain document view that
    //: is `.lightbox-doc`; once the reading is showing beside the pages
    //: (`lightbox-doc-split`) the pages column becomes its own scroller. Asking
    //: the DOM rather than tracking the mode: the split is toggled in three
    //: places and a fourth would silently scroll the wrong box.
    const pageScroller = () =>
      lb.pdfPages.scrollHeight > lb.pdfPages.clientHeight + 1 ? lb.pdfPages : lb.doc;

    function syncPageChips() {
      for (const chip of lb.infoPages.querySelectorAll(".lightbox-page-chip")) {
        chip.classList.toggle("is-current", Number(chip.dataset.page) === lb.docPage);
        chip.setAttribute("aria-current", Number(chip.dataset.page) === lb.docPage ? "true" : "false");
      }
      if (lb.docPageCount && pageFieldCount !== lb.docPageCount) drawPageField();
      pageField?.set(lb.docPage + 1);
      pageStatus.textContent = lb.docPageCount ? `Page ${lb.docPage + 1} of ${lb.docPageCount}` : "";
      pagePrevBtn.disabled = lb.docPage <= 0;
      pageNextBtn.disabled = lb.docPage >= lb.docPageCount - 1;
      //: The panel below is about *this* page, its reading, its figures, so
      //: it is redrawn with the number, not only when the file changes.
      if (lb.lightboxInfoItem) lb.renderInfo(lb.lightboxInfoItem, true);
      //: The workspace button opens at the page named here, so it has to say so
      //:, a button whose behaviour depends on invisible state is the affordance
      //: problem this app keeps fixing elsewhere.
      lb.readWithAiBtn.title = lb.docPageCount
        ? `Open the page reader at page ${lb.docPage + 1}: the page beside what it says`
        : "Open the page reader: see each page beside what it says";
    }

    //: Set the current page *and* scroll to it. `setDocPage` is the user asking
    //: for a page; `noteDocPage` (below) is the scroll position telling us which
    //: one arrived: they must not call each other, or a scroll would fight the
    //: scroll it triggered.
    function setDocPage(next) {
      if (!lb.docPageCount) return;
      lb.docPage = Math.max(0, Math.min(lb.docPageCount - 1, next));
      const target = lb.pdfPages.children[lb.docPage];
      if (target) {
        const scroller = pageScroller();
        //: Rects rather than `offsetTop`: `offsetTop` is measured against the
        //: nearest *positioned* ancestor, which is not the scroller in either
        //: of the two layouts this has to work in.
        scroller.scrollTop += target.getBoundingClientRect().top
          - scroller.getBoundingClientRect().top;
      }
      syncPageChips();
    }

    //: One chip per page, marked with whether that page has a stored reading.
    //: This is Phase 7.1's "which pages have been read", and it is deliberately
    //: the same `.chip` recipe the rest of the app uses rather than a bespoke
    //: badge: a page is a thing you can pick, which is what a chip is for.
    function renderDocPages() {
      lb.infoPages.replaceChildren();
      lb.infoPages.classList.toggle("hidden", lb.docPageCount < 1);
      if (lb.docPageCount < 1) return;
      const lead = document.createElement("span");
      lead.className = "muted text-sm lightbox-pages-lead";
      lead.textContent = lb.docPagesRead.size
        ? `${lb.docPagesRead.size} of ${lb.docPageCount} pages read`
        : `${nounCount(lb.docPageCount, "page")} · none read yet`;
      lb.infoPages.appendChild(lead);
      for (let i = 0; i < lb.docPageCount; i++) {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "chip chip-interactive lightbox-page-chip";
        chip.classList.toggle("is-read", lb.docPagesRead.has(i));
        chip.dataset.page = String(i);
        chipWords(chip, String(i + 1));
        //: The number alone is not a label, "3" tells a screen reader nothing
        //: about what it is or what pressing it does.
        chip.setAttribute(
          "aria-label",
          lb.docPagesRead.has(i) ? `Page ${i + 1}, already read` : `Page ${i + 1}, not read yet`
        );
        chip.title = chip.getAttribute("aria-label");
        chip.addEventListener("click", (e) => {
          e.stopPropagation();
          setDocPage(i);
        });
        lb.infoPages.appendChild(chip);
      }
      syncPageChips();
    }

    //: Back to "this is not a document", called wherever the lightbox changes
    //: what it is showing, so a photograph never inherits the previous file's
    //: page count and a stale stepper never offers page 7 of an image.
    function resetDocPages() {
      lb.docPageCount = 0;
      lb.docPage = 0;
      lb.docPagesRead.clear();
      lb.docPageRows.clear();
      lb.showPageControls(false);
      lb.infoPages.replaceChildren();
      lb.infoPages.classList.add("hidden");
    }

    //: Which pages already have a stored reading (`PageRead`, see the model's
    //: own docstring). Best-effort and never throws: the pages themselves render
    //: with no AI in the loop at all, and this panel must not be the thing that
    //: makes a document unviewable when the store cannot answer.
    async function loadDocPageReads(attachmentId, name, item) {
      let base = attachmentId ? `/files/${attachmentId}` : "";
      if (!base) {
        //: A `/media/` upload is addressed by *id* here and by *stored name*
        //: everywhere else in this function. The Library gallery is the one
        //: caller that already holds the id; every other one has a url, so the
        //: id is looked up the same way `hydrate` looks up the rest of the
        //: metadata rather than leaving the panel empty for eight of nine
        //: callers.
        let id = item.id;
        if (!id && name) {
          const row = await apiJson(`/media/meta/${encodeURIComponent(name)}`).catch(() => null);
          id = row?.id;
        }
        if (!id) return;
        //: Now that the id is known the workspace can be addressed too, the
        //: same button previously fell back to the flat inline reading for
        //: exactly this case.
        if (!lb.lightboxOcrTarget) {
          lb.lightboxOcrTarget = {
            id,
            _isAttachment: false,
            original_name: item.filename || name,
            //: See the note beside the other place this target is built: the
            //: page images are addressed by stored name, so leaving `url` off
            //: opens the workspace on a stage that 404s.
            url: `/media/${name}`,
          };
        }
        base = `/media/${id}`;
      }
      const body = await apiJson(`${base}/page-reads`).catch(() => null);
      for (const page of body?.pages || []) {
        const index = Number(page.page) || 0;
        if ((page.text || "").trim()) lb.docPagesRead.add(index);
        lb.docPageRows.set(index, {
          text: (page.text || "").trim(),
          model: page.model || "",
          caption: (page.caption || "").trim(),
          caption_model: page.caption_model || "",
        });
      }
      renderDocPages();
      //: The facts line carries the same count, so it has to be redrawn with the
      //: chips or the panel says "none read yet" above a row of read pages.
      lb.renderInfo(item, true);
    }

    function noteDocPage() {
      if (!lb.docPageCount) return;
      const scroller = pageScroller();
      const top = scroller.getBoundingClientRect().top;
      let nearest = 0;
      let best = Infinity;
      for (let i = 0; i < lb.pdfPages.children.length; i++) {
        //: The page whose top edge is closest to the top of the viewport, from
        //: either side: a page scrolled half off the top is still the page you
        //: are reading, so `Math.abs` rather than "the first one still below".
        const distance = Math.abs(lb.pdfPages.children[i].getBoundingClientRect().top - top);
        if (distance < best) {
          best = distance;
          nearest = i;
        }
      }
      if (nearest === lb.docPage) return;
      lb.docPage = nearest;
      syncPageChips();
    }
  }
  LightboxParts.pages = lightboxDocPages;
})();
