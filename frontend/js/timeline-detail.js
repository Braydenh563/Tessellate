// timeline-detail.js: what a Timeline row shows when it is opened (a note's
// body, its files and pictures, its actions; a document's line and Open),
// for the feed and the table alike. Loaded by `openTimelineRowDetail` in
// timeline.js the first time a row opens, so the boot carries none of it.

(() => {
  //: `beside`: in the panel beside the feed (timeline-aside.js), where a day read past is not a note opened.
  async function timelineRowDetail(detail, row, beside = false) {
    const actions = document.createElement("div");
    actions.className = "row timeline-row-actions";

    //: A document's body is not a note's: it is long, it is `file_type`-shaped,
    //: and loading it into a row would put a thousand lines inside a feed. The
    //: row says what it is and opens the editor, which is where a document is
    //: read (TIMELINE_PLAN Phase 4).
    if (row.kind === "document") {
      //: No snippet is not no words: a document that is only its title line says neither.
      if (row.snippet || row.words === 0) {
        const line = document.createElement("p");
        line.className = "timeline-row-body";
        line.textContent = row.snippet || "This document is empty.";
        detail.appendChild(line);
      }
      actions.appendChild(
        smallButton("ph:file-text Open this document", "Open it in the editor", () => {
          switchTab("documents");
          openDocument(row.id);
        })
      );
      detail.appendChild(actions);
      return;
    }

    if (row.kind === "reminder") {
      const line = document.createElement("p");
      line.className = "timeline-row-body";
      line.textContent = row.event ? timelineEvent.line(row) : row.done ? "Done." : `Not done yet, due ${TIMELINE_ROW_FULL_DATE.format(row.when)}.`;
      detail.appendChild(line);
      if (row.event && row.people.length) detail.appendChild(timelineEvent.people(row.people));
      //: A reminder attached to a note can reach it, which is the one link the
      //: Reminders tab has that a row here would otherwise lose.
      if (row.entryId) {
        actions.appendChild(
          smallButton("ph:note The note this is about", "Open the note this reminder is on", () => {
            flashEntry(row.entryId);
          })
        );
      }
      actions.appendChild(
        smallButton("ph:alarm Open in reminders", "Show this in the Reminders tab", () => {
          flashReminder(row.id);
        })
      );
      detail.appendChild(actions);
      timelineEvent.meet(row, actions);
      return;
    }

    if (row.kind === "photo") {
      const line = document.createElement("p");
      line.className = "timeline-row-body";
      line.textContent = row.snippet || "Taken on this day.";
      detail.appendChild(line);
      actions.appendChild(smallButton("ph:image Open the picture", "View this picture", () => openLightbox([{ filename: row.title, url: row.url, getUrl: () => row.url, takenAt: row.whenIso, addedAt: row.writtenAt || "" }], 0)));
      detail.appendChild(actions);
      return;
    }

    if (row.kind === "goal") {
      const line = document.createElement("p");
      line.className = "timeline-row-body";
      line.textContent = row.snippet || "Open.";
      detail.appendChild(line);
      actions.appendChild(
        smallButton("ph:target Open in goals", "Show this in the Goals list", () => {
          ensureModule("captureAskMore").then(() => flashReminder.one("goal", row.id));
        })
      );
      detail.appendChild(actions);
      return;
    }

    if (row.kind === "board") {
      // A map has no prose to render. Its own chip says what it is and how big
      // it is, which is what the Library and the dashboard show for one too.
      detail.append(mapChip(row.board, { interactive: false }));
      const map = row.board?.type === "map";
      actions.appendChild(
        smallButton(map ? "ph:tree-structure Open this map" : "ph:squares-four Open this board", `Open this ${map ? "map" : "board"} on the whiteboard`, () =>
          openWhiteboardBoard(row.board.id)
        )
      );
      detail.appendChild(actions);
      return;
    }

    await noteDetail(detail, row, beside, actions);
  }

  async function noteDetail(detail, row, beside, actions) {
    const body = document.createElement("div");
    body.className = "timeline-row-body";
    body.appendChild(loadingLine("Loading the note…"));
    const media = document.createElement("div");
    media.className = "timeline-row-media hidden";
    detail.append(body, media, actions);

    //: The note in the row: the row's own, or another of its run the strip turned to (note-again.js), read where it stands.
    let shown = row.id;
    let strip = null;
    actions.appendChild(
      smallButton("ph:pencil-simple Open in editor", "Open this note in the Notes tab", () => {
        switchTab("notes");
        showNotesSection("browse");
        flashEntry(shown);
      })
    );

    const read = async (id) => {
      const entry = await apiJson(`/entries/${id}${beside ? "" : "?open=1"}`).catch(() => null);
      // The row may have been closed, or the feed repainted, while this was in
      // flight; writing into a detached node would be invisible and confusing.
      if (!detail.isConnected) return false;
      if (!entry) {
        if (id === row.id) body.textContent = "Couldn't load this note.";
        else toast(voiceLine("failed", "open that note"), true, { action: ["Try again", async () => (await read(id)) && strip?.again.show(id)] });
        return false;
      }
      shown = id;
      body.scrollTop = 0;
      //: Its boxes tick here, as in a document's Read (read-tasks.js).
      const draw = (content) => {
        const back = renderMarkdown.tasks?.keep(body, id);
        renderMarkdown(body, content);
        wikiLinks.layer(body);
        if (id === row.id) dropSaidTitle(detail, body, row);
        ensureModule("readTasks").then((ok) => {
          if (!ok || !body.isConnected || shown !== id) return;
          renderMarkdown.tasks.note(body, { id, content }, redraw);
          renderMarkdown.tasks.told(body, { id, jobs: entry.done_jobs, after: () => shown === id && read(id) });
          back?.();
        });
      };
      const redraw = async (content) => {
        draw(content);
        await lazyScript("/js/image-layout.js");
        imageWireAll(body);
      };
      draw(entry.content || "");
      renderTimelineRowMedia(entry, media);
      detail.querySelector(".moved-lines")?.remove();
      if (entry.moved && (await ensureModule("movedLines"))) body.after(movedLines(entry, { redraw: () => read(id) }));
      //: A picture here takes the same grip and align menu as in the note form
      //: (image-layout.js), and the view draws itself again with the saved text.
      body.dataset.imageEdit = String(id);
      //: The save repaints the feed, which closes an open row: it is opened
      //: again (it reads the saved note), or drawn again when it stayed open.
      body.imageEditAfter = (content) => {
        const el = document.querySelector(`.timeline-row[data-key="${CSS.escape(row.key)}"]`);
        if (!beside && el && !timelineRowIsOpen(el)) toggleTimelineRow(el, row);
        else redraw(content);
      };
      await lazyScript("/js/image-layout.js");
      if (detail.isConnected && shown === id) imageWireAll(body);
      return true;
    };

    //: Asked with the note, so the strip is there as the words are and nothing moves under the reader.
    const again = lazyScript("/js/note-again.js").then((ok) => ok && noteAgain(row.id, (item) => read(item.id)));
    [, strip] = await Promise.all([read(row.id), again]);
    if (strip && detail.isConnected) body.before(strip);
  }

  //: **Everything attached, not only the pictures.** Reported twice against the
  //: popup this moved out of: "a photo i attached to a note ... doesn't render"
  //: and "files and attachments dont render in the timeline and popups". The
  //: non-image half is `fileCard`, the same control the note cards, the chat
  //: transcript and the widgets use, so a file looks the same wherever the app
  //: shows it. Kept through the redesign on purpose: the popup went, the two
  //: fixes it carried did not.
  //: The note's first line is its row's title, read a moment ago and 40px above. It is left out when the
  //: row shows it whole and the note has more to say; a title cut short by the row is still said here.
  function dropSaidTitle(detail, body, row) {
    const holder = detail.closest(".timeline-row, .page-aside-item") || detail.closest("tr")?.previousElementSibling;
    const title = holder?.querySelector(".timeline-row-title, .timeline-col-title, summary > .ph-text");
    const first = body.firstElementChild;
    const cut = title && title.scrollWidth > title.clientWidth + 1;
    const said = first && body.childElementCount > 1 && first.textContent.trim() === row.title.trim();
    if (said && title && !cut) first.classList.add("hidden");
  }

  function renderTimelineRowMedia(entry, box) {
    box.replaceChildren();
    const all = entry.attachments || [];
    box.classList.toggle("hidden", all.length === 0);
    if (!all.length) return;
    const images = all.filter((a) => a.is_image);
    for (const attachment of all.filter((a) => !a.is_image)) {
      //: `url` is what every other file surface is given; attachments carry
      //: theirs as `/files/{id}` when the row does not spell one out.
      box.appendChild(
        fileCard(attachment.filename || attachment.name || "", attachment.url || `/files/${attachment.id}`)
      );
    }
    for (const attachment of images) {
      const img = document.createElement("img");
      img.className = "timeline-row-thumb";
      sayPictureName({ ...attachment, original_name: attachment.filename }, (called) => {
        img.alt = called;
        img.title = `${called}: click to view full size`;
      });
      attachmentObjectUrl(attachment)
        .then((url) => {
          img.src = url;
        })
        .catch(() => img.remove());
      img.addEventListener("click", () => {
        openLightbox(
          images.map((a) => ({ filename: a.filename, getUrl: () => attachmentObjectUrl(a) })),
          images.indexOf(attachment)
        );
      });
      box.appendChild(img);
    }
  }

  //: The keys are the app's (TIMELINE_PLAN §6): arrows walk the rows in document
  //: order, Enter and Space open one in place, Escape closes it. Delegated to the
  //: feed rather than bound per row, because a repaint builds every row again and
  //: a listener per row is a listener per row per repaint.
  //:
  //: Guarded on the row itself being the target: a chip inside a row is its own
  //: `role="button"` with its own Enter, and an arrow pressed inside one should
  //: not steal the key from it.

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { timelineRowDetail });
})();
