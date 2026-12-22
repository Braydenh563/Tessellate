// lightbox-view.js, part 8: the details panel (the facts, where the file is used, its caption, the text read from it), and asking the server for what the caller did not know. A function of the open lightbox's state object; shares LightboxParts with lightbox-view.js.
(() => {
  const LightboxParts = window.openLightbox.parts;

  //: One titled block. It is hidden while it has nothing to say, so the panel never shows a heading or a rule over nothing.
  function infoPart(name) {
    const part = document.createElement("section");
    part.className = "lightbox-part hidden";
    const head = document.createElement("div");
    head.className = "lightbox-part-head";
    const title = document.createElement("h3");
    title.className = "eyebrow";
    title.textContent = name;
    head.append(title);
    part.append(head);
    return { part, head, title };
  }

  function infoLine(className, tag = "p") {
    const el = document.createElement(tag);
    el.className = className;
    return el;
  }

  //: Text into a line that goes when it has none.
  function say(el, words) {
    el.textContent = words || "";
    el.classList.toggle("hidden", !words);
  }

  //: The reader's own confidence, as the page reader says it (library-ocr-text.js), and under `OCR_SURE` there, what to
  //: do about it (L-general-3346: text it was 40% sure of was shown with no word).
  const UNSURE = 60;
  const sureWords = (sure) => (sure == null ? "" : ` · ${Math.round(sure)}% sure`);

  const infoDate = (iso) => {
    const when = new Date(iso || "");
    return Number.isNaN(when.valueOf()) ? "" : when.toLocaleDateString(undefined, { dateStyle: "medium" });
  };

  //: The places a file is used, each one press away (the Library card's own chips). The viewer closes first: it covers them.
  const USED_ICONS = { note: "ph:note", document: "ph:file-text", board: "ph:squares-four" };
  function usedChips(lb, uses) {
    const row = infoLine("lightbox-uses", "div");
    for (const use of uses) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "chip chip-interactive";
      setLabel(chip, `${USED_ICONS[use.kind] || "ph:link"} ${use.label}`);
      chip.title = `Open the ${use.kind} this file is used in`;
      chip.addEventListener("click", () => {
        lb.close();
        if (use.kind === "note") (switchTab("notes"), flashEntry(use.id));
        else if (use.kind === "document") (switchTab("documents"), openDocument(use.id));
        else if (use.kind === "board") openWhiteboardBoard(use.id ?? null);
      });
      row.append(chip);
    }
    return row;
  }

  //: The facts as label and value, in the order they are asked for: what it is, how big, when, where it is used.
  function factRows(lb, item, ok) {
    const rows = [];
    const add = (label, value) => value && rows.push([label, value]);
    //: The bar has the name. It is repeated here only when the bar cannot show it whole.
    if (lb.nameCut()) add("Name", lb.nameOf(item));
    const stored = item.ownName || item.filename;
    if (!item.kind && stored && stored !== lb.nameOf(item)) add("File name", stored);
    if (lb.docPageCount) add("Pages", String(lb.docPageCount));
    else if (ok && !lb.img.classList.contains("hidden") && lb.img.naturalWidth) add("Dimensions", `${lb.img.naturalWidth} × ${lb.img.naturalHeight}`);
    add("Size", item.sizeBytes ? formatFileSize(item.sizeBytes) : "");
    for (const [label, value] of window.openLightbox.photoFacts(item)) add(label, value);
    add("Added", infoDate(item.addedAt));
    if (item.usedBy?.length) add("Used in", usedChips(lb, item.usedBy));
    else if (item.usedBy) add("Used in", item.usageIncomplete ? "Unknown: a locked private note could not be checked" : "Nothing yet");
    add("Mark", [item.rating ? `${item.rating} of 5 stars` : "", item.flagged ? "Flagged" : ""].filter(Boolean).join(", "));
    return rows;
  }

  //: The panel's sections and their controls; what goes in them is `lightboxInfo`'s.
  function infoPanel(lb) {
    //: The media row behind a file, for what is done to it (a reading deleted, a caption asked for): the Library's own
    //: items carry it as `id`; a picture opened from a note or a chat learns it from `/media/meta`; a document has none.
    lb.mediaId = (item) => (!item || item.kind ? null : item.id || item.metaId || null);

    lb.info = document.createElement("aside");
    lb.info.className = "lightbox-info hidden";
    lb.info.setAttribute("aria-label", "Details");
    //: A line of text is selected here to be copied, which must not dismiss the viewer.
    lb.info.addEventListener("click", (e) => e.stopPropagation());

    lb.infoFacts = infoLine("note-props lightbox-facts", "dl");
    //: **What only a document has** (UI_MODERNISATION_PLAN Phase 7.1): one chip a page, marked when the page has been
    //: read; a press scrolls to it.
    const pages = infoPart("Pages");
    lb.infoPages = infoLine("row lightbox-pages hidden", "div");
    pages.part.append(lb.infoPages);

    const caption = infoPart("Caption");
    const infoCaption = infoLine("lightbox-caption");
    //: Who wrote it, as the Library's tile says: which model, and whether a person has changed it since.
    const infoCaptionByline = infoLine("lightbox-byline");
    const describeBtn = lb.actionBtn("ph:sparkle Describe with AI", "Write a caption for this image", () => lb.jobs(lb.items[lb.index]).describe(), caption.part);
    describeBtn.before(infoCaption, infoCaptionByline);

    const reading = infoPart("Text");
    lb.infoText = infoLine("lightbox-text");
    const infoByline = infoLine("lightbox-byline");
    const unsure = infoLine("notice notice-warn lightbox-unsure hidden");
    unsure.setAttribute("role", "note");
    //: The second reader's answer to the same question, under the first one's: see `lightboxReadingsFor`.
    const infoAltText = infoLine("lightbox-text lightbox-alt-text");
    const infoAltByline = infoLine("lightbox-byline");
    //: **Each reading can be deleted where it is shown** (INBOX 421 e), at the end of its byline: a wrong one could only
    //: be removed from the workspace. Only for a picture with a media row; a url alone has nothing to delete.
    const readingDelete = (which) =>
      window.openLightbox.readingDelete(which, {
        current: () => lb.lightboxInfoItem || lb.items[lb.index],
        mediaId: lb.mediaId,
        redraw: (item) => {
          if (lb.overlay.isConnected) lb.renderInfo(item, true);
        },
      });
    const infoTextDelete = readingDelete("text");
    const infoAltDelete = readingDelete("alt");
    const bylineRow = (byline, remove) => {
      const row = infoLine("lightbox-byline-row", "div");
      row.append(byline, remove);
      return row;
    };
    //: What Copy hands over is what is on screen: the panel's text (one page's, for a PDF), or a document's own.
    lb.lightboxShownText = "";
    lb.shownText = () => (lb.lightboxShownText || lb.lightboxExtractedText?.text || "").trim();
    lb.copyText = async (button) => {
      const value = lb.shownText();
      if (value && (await copyToClipboard(value, button)) && !button) toast(voiceLine("done", "Copied the text"));
    };
    //: Correcting it is done beside the picture; the ⋯ row alone was found by nobody who was looking at the text.
    const besideBtn = lb.actionBtn("ph:selection-all", "Correct the text beside the picture", () => lb.openBeside(), reading.head);
    const copyTextBtn = lb.actionBtn("ph:copy", "Copy this text", lb.copyText, reading.head);
    const unread = infoLine("muted lightbox-byline");
    //: The install offer belongs to the text it would read, so it lives in this block (extra-notice.js mounts in it).
    const offer = infoLine("lightbox-offer", "div");
    lb.readWithAiBtn = lb.actionBtn("ph:sparkle Read text with AI", "Read this text with a vision model", () => (lb.docPageCount ? lb.readWithAi() : lb.jobs(lb.items[lb.index]).vision()), reading.part);
    lb.readWithAiBtn.before(unsure, lb.infoText, bylineRow(infoByline, infoTextDelete), infoAltText, bylineRow(infoAltByline, infoAltDelete), unread, offer);
    //: What it is filed under, and the menu that changes it (filed.js), for a file with a row of its own.
    const filed = infoPart("Filed under");
    lb.infoFiled = filed.part.appendChild(infoLine("lightbox-filed", "div"));
    lb.info.append(lb.infoFacts, filed.part, pages.part, caption.part, reading.part);
    return { pages, caption, reading, infoCaption, infoCaptionByline, describeBtn, infoByline, infoAltText, infoAltByline, infoTextDelete, infoAltDelete, besideBtn, copyTextBtn, unread, unsure, offer };
  }

  //: **For a document, the panel is about the page on screen** (Phase 7.3): the file's values are one caption and one
  //: joined reading for the whole PDF. A page with neither falls back to the file's own.
  function shownReading(lb, item) {
    const row = lb.docPageCount ? lb.docPageRows.get(lb.docPage) : null;
    const page = `Page ${lb.docPage + 1}`;
    if (row && (row.text || row.caption)) {
      return {
        perPage: true,
        caption: row.caption,
        captionByline: row.caption_model ? `Figures on ${page.toLowerCase()}, described by ${shortModelName(row.caption_model)}` : "",
        text: row.text,
        sure: row.sure,
        byline: row.model ? `${page}, read by ${shortModelName(row.model)}` : row.text ? page : "",
        alt: "",
      };
    }
    //: A document that is its own text (a Word file, a note's Markdown) is read in the stage, not a second time here.
    const own = !lb.docPageCount && !lb.doc.classList.contains("hidden");
    return {
      perPage: false,
      caption: (item.caption || "").trim(),
      captionByline: item.captionByline || "",
      text: own ? "" : (item.text || "").trim(),
      byline: item.byline || "",
      sure: item.textSource === "tesseract" ? item.sure : null,
      alt: own ? "" : (item.altText || "").trim(),
    };
  }

  //: The text is stored as a picture arrives, how sure the reader was only once its regions are read (the page
  //: reader's own ask, kept from then on). So a picture looked at for a moment with the panel open asks for them.
  async function askSure(lb, item, source, id) {
    const here = () => lb.overlay.isConnected && lb.lightboxInfoItem === item;
    const reads = [item.textSource, item.altSource].includes("tesseract") && item.sure == null;
    if (!reads || !lb.infoWanted || lb.docPageCount || modelStatus?.tesseract_available === false) return;
    await new Promise((done) => setTimeout(done, 1200));
    if (!here()) return;
    item.sure = (await apiJson(`/${source === "upload" ? "media" : "files"}/${id}/ocr-regions`, { silent: true }).catch(() => null))?.sure ?? null;
    if (here() && item.sure != null) lb.renderInfo(item, true);
  }

  function lightboxInfo(lb) {
    const { pages, caption, reading, infoCaption, infoCaptionByline, describeBtn, infoByline, infoAltText, infoAltByline, infoTextDelete, infoAltDelete, besideBtn, copyTextBtn, unread, unsure, offer } = infoPanel(lb);

    //: Which item the panel was last drawn for, so a page change can redraw it.
    lb.lightboxInfoItem = null;

    function renderCaption(item, shown, canAsk) {
      say(infoCaption, shown.caption);
      say(infoCaptionByline, shown.caption && shown.captionByline);
      const offered = !shown.caption && canAsk && Boolean(modelStatus?.vision_model_resolved);
      describeBtn.classList.toggle("hidden", !offered);
      caption.part.classList.toggle("hidden", !shown.caption && !offered);
    }

    //: Both bylines, with how sure the reader was, and the warning when it was not.
    function renderSure(item, shown) {
      say(infoByline, shown.text && shown.byline && shown.byline + sureWords(shown.sure));
      say(infoAltByline, shown.alt && item.altByline && item.altByline + sureWords(item.altSource === "tesseract" ? item.sure : null));
      const low = Boolean(shown.text) && shown.sure != null && shown.sure < UNSURE;
      if (low) setLabel(unsure, `ph:warning The reader was only ${Math.round(shown.sure)}% sure of this text. Check it against the picture.`);
      unsure.classList.toggle("hidden", !low);
    }

    function renderText(item, shown, canAsk) {
      lb.lightboxShownText = shown.text;
      say(lb.infoText, shown.text);
      renderSure(item, shown);
      say(infoAltText, shown.alt);
      copyTextBtn.classList.toggle("hidden", !shown.text);
      besideBtn.classList.toggle("hidden", !shown.text || !(lb.docPageCount ? lb.lightboxOcrTarget : lb.canOpenBeside(item)));
      //: Not on a document's page: that text is the page's own `PageRead`, deleted from the workspace.
      const id = lb.mediaId(item);
      infoTextDelete.classList.toggle("hidden", shown.perPage || !id || !shown.text || !item.textSource);
      infoAltDelete.classList.toggle("hidden", shown.perPage || !id || !shown.alt || !item.altSource);
      //: No reader at all (no Tesseract, no RapidOCR, no vision model): the one install line, since "Read text" is left
      //: out of the menu then.
      const noReader = canAsk && !lb.docPageCount && modelStatus && modelStatus.tesseract_available === false && !modelStatus.vision_model_resolved;
      if (noReader && !shown.text) extraNoticeMount(offer, "rapidocr");
      offer.classList.toggle("hidden", !noReader || Boolean(shown.text));
      const readable = lb.docPageCount > 0 || (canAsk && Boolean(modelStatus?.vision_model_resolved));
      renderUnread(shown.text, readable, readable || noReader);
    }

    //: Text nobody has read yet: said, with the way to read it, where one exists.
    function renderUnread(text, readable, known) {
      lb.readWithAiBtn.classList.toggle("hidden", !readable || (Boolean(text) && !lb.docPageCount));
      const why = lb.docPageCount ? `Page ${lb.docPage + 1} has not been read yet.` : "No text has been read from this picture.";
      say(unread, text || !known ? "" : why);
      reading.part.classList.toggle("hidden", !text && !known);
    }

    lb.renderInfo = (item, ok) => {
      lb.lightboxInfoItem = item;
      lb.syncTitle(item);
      const rows = factRows(lb, item, ok);
      lb.infoFacts.replaceChildren(
        ...rows.flatMap(([label, value]) => {
          const dt = document.createElement("dt");
          dt.textContent = label;
          const dd = document.createElement("dd");
          dd.append(value);
          return [dt, dd];
        })
      );
      lb.infoFacts.classList.toggle("hidden", !rows.length);
      const [kind, id] = item.attachmentId ? ["attachment", item.attachmentId] : ["media", lb.mediaId(item)];
      lb.infoFiled.parentElement.classList.toggle("hidden", !id || Boolean(item.private));
      if (id && !item.private && lb.infoWanted && lb.infoFiled.dataset.filed !== `${kind}:${id}`) filedLine(lb.infoFiled, kind, id, { after: item.onFiled });
      pages.part.classList.toggle("hidden", !lb.docPageCount);
      const shown = shownReading(lb, item);
      //: The AI jobs need a media row (`lightboxMoreMenu`), and a picture that is on screen.
      const canAsk = Boolean(ok && lb.mediaId(item) && !item.private && !lb.img.classList.contains("hidden"));
      renderCaption(item, shown, canAsk);
      renderText(item, shown, canAsk);
      lb.info.classList.toggle("hidden", [...lb.info.children].every((el) => el.classList.contains("hidden")));
      lb.syncInfoWanted();
      lb.syncMoreMenu(item);
    };

    //: **What the server knows of the file behind a url**: a `/media/` upload by its stored name, a note's attachment by
    //: its id. Once per file per viewer, and where it is used (a scan of every note) only while the panel is open.
    const metaCache = new Map();
    async function rowOf(item) {
      //: `about` is the file's address where what is drawn is a copy of it (a note's attachment is a blob, and its panel
      //: held nothing but the picture's size).
      const url = item.about || (await Promise.resolve(item.getUrl()).catch(() => ""));
      const media = /\/media\/([^/?#]+)/.exec(url || "")?.[1];
      const file = /\/files\/(\d+)(?:[/?#]|$)/.exec(url || "")?.[1];
      if (!media && !file) return null;
      const path = media ? `/media/meta/${encodeURIComponent(media)}${lb.infoWanted ? "?usage=true" : ""}` : `/files/${file}/meta`;
      if (!metaCache.has(path)) metaCache.set(path, apiJson(path).catch(() => null));
      const row = await metaCache.get(path);
      return row && { row, name: media || "", source: media ? "upload" : "attachment", knowsUse: Boolean(file || lb.infoWanted) };
    }

    //: **Fill in whatever the caller did not know.** Only the gallery holds a full row to pass; every other caller has a
    //: url and a name. Only ever *fills*: a caller that passed a caption keeps the one it passed.
    lb.hydrate = async (item, ok) => {
      const { showing } = lb;
      const found = await rowOf(item);
      //: No row is ordinary (a sketch drawn to a data url, a file whose row is gone), and the picture may have been paged
      //: away from while this was in flight.
      if (!found || showing !== lb.showing) return;
      const { row, name, source, knowsUse } = found;
      //: The two stored readings come from `GET /files/readings` (F10), so the panel and the search index agree; the row
      //: is the fallback if it fails.
      const stored = await apiJson(`/files/readings?source=${source}&id=${row.id}`).catch(() => null);
      if (showing !== lb.showing) return;
      const of = (kind) => (Array.isArray(stored) ? stored : []).find((r) => r.kind === kind && !r.page);
      const readings = lightboxReadingsFor(stored ? { vision_ocr_text: of("vision")?.text, vision_ocr_model: of("vision")?.model, ocr_text: of("ocr")?.text } : row);
      item.sure = of("ocr")?.sure ?? null;
      const fill = (key, value) => {
        if (!item[key] && value) item[key] = value;
      };
      fill("caption", row.caption);
      fill("captionByline", lb.captionBylineFor(row));
      //: The workspace takes either, by the file's own name (a note's picture is called what the note says of it).
      fill(source === "upload" ? "metaId" : "attachmentId", row.id);
      fill("ownName", row.original_name);
      if (!item.text) Object.assign(item, { text: readings.text, textSource: readings.textSource });
      fill("byline", readings.byline);
      if (!item.altText) Object.assign(item, { altText: readings.altText, altByline: readings.altByline, altSource: readings.altSource });
      fill("addedAt", row.created_at);
      fill("sizeBytes", row.size || row.size_bytes);
      if (knowsUse) Object.assign(item, { usedBy: row.used_by || [], usageIncomplete: Boolean(row.usage_incomplete) });
      Object.assign(item, { rating: row.rating, flagged: row.flagged });
      window.openLightbox.photoFacts.take(item, row);
      //: The gallery passes `original_name`; a bare url caller passes the stored name or nothing.
      if (row.original_name && (!item.filename || item.filename === name)) item.filename = row.original_name;
      lb.renderInfo(item, ok);
      askSure(lb, item, source, row.id);
    };
  }
  LightboxParts.info = lightboxInfo;

  //: The camera's own date and position (EXIF, read on upload; L-general-727), as label and value. The date is wall time
  //: with no zone, so it is shown as written, not converted.
  window.openLightbox.photoFacts = (item) => {
    const out = [];
    const day = /^(\d{4})-(\d{2})-(\d{2})/.exec(item.takenAt || "");
    if (day) out.push(["Taken", new Date(+day[1], +day[2] - 1, +day[3]).toLocaleDateString(undefined, { dateStyle: "medium" })]);
    if (Number.isFinite(item.lat) && Number.isFinite(item.lon)) out.push(["Place", `${item.lat.toFixed(4)}, ${item.lon.toFixed(4)}`]);
    return out;
  };
  window.openLightbox.photoFacts.take = (item, row) => {
    if (!item.takenAt && row.date_taken) Object.assign(item, { takenAt: row.date_taken, lat: row.gps_lat, lon: row.gps_lon });
  };
})();
