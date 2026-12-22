// att-chip.js: the one attachment chip and the facts it prints (a file's glyph, its kind
// label, its size, what a picture is called), shared by the app and the desktop companion's Quick note, which load
// nothing else of the app. Moved whole from notes-list.js, note-cards.js and chat-attach.js
// (names, bodies and callers unchanged); runtime calls only: `setLabel`, `lazyScript`.

(() => {
  //: A glyph per file kind, for our own /media/ and /files/ attachments.
  const ATTACHMENT_ICONS = {
    pdf: "ph-file-pdf", doc: "ph-file-doc", docx: "ph-file-doc", rtf: "ph-file-doc",
    xls: "ph-file-xls", xlsx: "ph-file-xls", csv: "ph-file-csv",
    ppt: "ph-file-ppt", pptx: "ph-file-ppt",
    zip: "ph-file-archive", rar: "ph-file-archive", "7z": "ph-file-archive",
    mp3: "ph-file-audio", wav: "ph-file-audio", ogg: "ph-file-audio", m4a: "ph-file-audio", webm: "ph-file-audio",
    mp4: "ph-file-video", mov: "ph-file-video",
    txt: "ph-file-text", md: "ph-file-md", json: "ph-file-code",
  };

  //: `name` matters for a `/files/{id}` url, which has no extension to read.
  function attachmentIconClass(url, name) {
    const source = name || (url.startsWith("/media/") ? url : "");
    if (!source) return null;
    const ext = attachmentExt(source);
    return isPictureName(`.${ext}`) ? "ph-file-image" : ATTACHMENT_ICONS[ext] || "ph-file";
  }

  //: The kinds the file card names ("PDF", "Word") rather than "File".
  const FILE_KIND_LABELS = {
    pdf: "PDF", doc: "Word", docx: "Word", odt: "Document", rtf: "Document",
    xls: "Sheet", xlsx: "Sheet", ods: "Sheet", csv: "CSV",
    ppt: "Slides", pptx: "Slides", odp: "Slides",
    txt: "Text", md: "Markdown", markdown: "Markdown",
    json: "JSON", xml: "XML", yaml: "YAML", yml: "YAML",
    html: "HTML", htm: "HTML", css: "CSS",
    js: "Code", ts: "Code", jsx: "Code", tsx: "Code", py: "Code", java: "Code",
    c: "Code", h: "Code", cpp: "Code", hpp: "Code", cs: "Code", go: "Code",
    rs: "Code", rb: "Code", php: "Code", sh: "Code", sql: "SQL",
    swift: "Code", kt: "Code", vb: "Code", vbs: "Code", diff: "Code", patch: "Code",
    zip: "Archive", mp3: "Audio", wav: "Audio", m4a: "Audio",
    mp4: "Video", mov: "Video", webm: "Video",
  };

  function fileKindLabel(url, name) {
    const source = name || url;
    const ext = source.split(".").pop().split(/[?#]/)[0].toLowerCase();
    return FILE_KIND_LABELS[ext] || "File";
  }

  function attachmentExt(...sources) {
    for (const source of sources) {
      const match = /\.([a-z0-9]{1,5})(?:[?#].*)?$/i.exec(source || "");
      if (match) return match[1].toLowerCase();
    }
    return "";
  }

  //: A size in words (2.4 MB), nothing when it is unknown.
  function formatFileSize(bytes) {
    const size = Number(bytes) || 0;
    if (size <= 0) return ""; // unknown, or the file is gone, say nothing
    if (size < 1024) return `${size} B`;
    const units = ["KB", "MB", "GB"];
    let value = size / 1024;
    let unit = 0;
    while (value >= 1024 && unit < units.length - 1) {
      value /= 1024;
      unit += 1;
    }
    // One decimal below 10 (2.4 MB reads better than 2 MB), none above it.
    return `${value < 10 ? value.toFixed(1) : Math.round(value)} ${units[unit]}`;
  }

  //: The words a chip shows and the ending kept after them: a picture named by a machine has a plain name and no ending.
  function chipName(name, icon) {
    const ext = icon || (isPictureName(name) && !ownName({ original_name: name })) ? "" : attachmentExt(name);
    return [ext ? name.slice(0, -(ext.length + 1)) : icon ? name : pictureName({ original_name: name }), ext];
  }

  //: **The one attachment chip** (DESIGN.md "An attachment chip"; Chat's images,
  //: documents and files and the popup agent's staged files all build it here).
  //: A tile (the picture, or the kind's glyph), the name with its extension kept
  //: when the stem is cut, one facts line, a bar while it uploads, a round x.
  //: `state` is "ready", "uploading" (with `progress` 0..1) or "error" (the
  //: facts line then says why). A notebook item (`notebookCard`, chat-agent.js)
  //: passes its own `icon` and `facts` (a note's name is words, not a file name,
  //: so no extension is split off) and `onOpen`, which makes the tile and the
  //: words one button; the remove x stays its sibling.
  function attachmentChip({ name, size, thumb, icon, facts: factsText, onOpen, state = "ready", progress = 0, error = "", title, removeTitle, onRemove }) {
    const chipEl = document.createElement("span");
    //: **Staged is a pill, sent is a card** (INBOX 1476, the owner: the grey slab
    //: is not "very clean and dynamic"). A staged chip (`onRemove` given, null while it uploads) is waiting in a
    //: composer: one quiet line, the glyph, the name cut at about 14 characters,
    //: the kind in brackets, the x. Sent, it keeps the two-line card.
    const pill = onRemove !== undefined;
    chipEl.className = `chip att-chip${pill ? " att-chip-pill" : ""}`;
    chipEl.dataset.state = state;
    chipEl.title = title || name;
    let tile;
    if (thumb) {
      tile = document.createElement("img");
      tile.src = thumb;
      tile.alt = "";
    } else {
      tile = document.createElement("i");
      tile.className = `ph ${icon || attachmentIconClass("", name) || "ph-file"}`;
      tile.setAttribute("aria-hidden", "true");
    }
    tile.classList.add("att-chip-tile");
    const [called, ext] = chipName(name, icon);
    const stem = document.createElement("span");
    stem.className = "att-chip-stem";
    stem.textContent = called;
    const nameEl = document.createElement("span");
    nameEl.className = "att-chip-name";
    nameEl.append(stem);
    if (ext) {
      const extEl = document.createElement("span");
      extEl.className = "att-chip-ext";
      extEl.textContent = `.${ext}`;
      nameEl.append(extEl);
    }
    const facts = document.createElement("span");
    facts.className = "att-chip-facts";
    const kind = fileKindLabel("", name);
    const factsLine =
      state === "uploading"
        ? `Uploading ${Math.round(progress * 100)}%`
        : state === "error"
          ? error || "Couldn't attach that file"
          : factsText || [kind, formatFileSize(size)].filter(Boolean).join(" · ");
    facts.textContent = pill && state === "ready" ? `[${(factsText || kind || "File").split(" · ")[0]}]` : factsLine;
    const body = document.createElement("span");
    body.className = "att-chip-body";
    body.append(nameEl, facts);
    if (onOpen) {
      const open = document.createElement("button");
      open.type = "button";
      open.className = "att-chip-open";
      open.setAttribute("aria-haspopup", "dialog");
      if (title) open.setAttribute("aria-label", `${title}, ${facts.textContent}`);
      open.append(tile, body);
      open.addEventListener("click", onOpen);
      chipEl.append(open);
    } else chipEl.append(tile, body);
    if (state === "uploading") {
      lazyScript("/css/chip-bar-lazy.css");
      const bar = document.createElement("progress");
      bar.className = "att-chip-bar";
      bar.max = 100;
      bar.value = Math.round(progress * 100);
      bar.setAttribute("aria-label", `Uploading ${name}`);
      chipEl.append(bar);
    }
    if (onRemove) {
      const remove = document.createElement("button");
      remove.className = "att-chip-x";
      remove.type = "button";
      setLabel(remove, "ph:x");
      remove.title = removeTitle || `Remove “${name}”`;
      remove.setAttribute("aria-label", remove.title);
      remove.addEventListener("click", onRemove);
      chipEl.append(remove);
    }
    return chipEl;
  }

  //: Every picture kind there is, by name: `PICTURES` in core/picture_kinds.py, kept equal by tests/test_one_source.py.
  const isPictureName = (name) => /\.(png|jpe?g|jfif|gif|webp|avif|bmp|ico|svg|tiff?|hei[cf]|apng)$/i.test(name || "");

  //: **What a picture is called, worked out here for every surface that names one** (the owner, 2026-12-22: "the name is
  //: the machine's file name cut in the middle of its stamp"). The first of: the person's own title, the one place that
  //: holds it and no other file, what its description says, a plain name from its stamp ("Sketch, 12 Oct, 11:04 am").
  //: Given a media row, or only `{ original_name }`. The stored name is unchanged: search, the details and a download use it.
  const STAMP = /(20\d\d)[-_.]?([01]\d)[-_.]?([0-3]\d)(?:(?:\s+at\s+|[-_T ]+)([0-2]?\d)[-_.: ]?([0-5]\d)(?:[-_.: ]?([0-5]\d)\d{0,3})?(?:\s*([ap])m)?)?(?!\d)/i;
  const EPOCH = /(?<!\d)(1[5-9]\d{11})(?!\d)/;
  //: The words cameras, screens, phones and this app name a file with. A name of nothing else is no one's title.
  const MADE = new Set("am at background blob board burst capture clip clipboard copy default download dsc dscf dscn fb file gif image images img mms mvimg new note of page pasted paste photo pic pics picture pm private pxl received scan screen screenshot selection shot signal sketch telegram unnamed untitled view visible wa whatsapp whiteboard".split(" "));
  const isMade = (text) => (/^[\da-f-]{12,}$/i.test(text) && /\d/.test(text)) || String(text).toLowerCase().split(/[^\p{L}]+/u).every((word) => !word || word.length === 1 || MADE.has(word));
  const isPictureRow = (row, name) => row._isImage ?? (isPictureName(name) || !attachmentExt(name));

  function ownName(row) {
    const name = String(row.original_name || "").trim();
    const stem = name.replace(/\.[a-z0-9]{1,5}$/i, "");
    if (!stem || isMade(stem)) return "";
    if (!isPictureRow(row, name)) return name;
    return (isPictureName(name) ? stem : name).replace(/_+/g, " ").replace(/\S-\S/.test(stem) && !/\s/.test(stem) ? /-+/g : /$^/, " ").trim();
  }

  const FILLER = [
    /^(?:here(?:'s| is)|(?:we|you) (?:can )?see|it looks like)\s+/i,
    /^(?:(?:this|the|an?)\s+)?(?:(?!an?\b|the\b|his\b|her\b|their\b)[\w-]+\s+){0,3}(?:image|photo|photograph|picture|screenshot|snapshot)\s+(?:is\s+)?(?:of|shows?|showing|depicts|depicting|displays|features|contains|captures|presents)\s+/i,
    /^(?:this|it|there)\s+(?:is|are|shows?)\s+/i,
    /^(?:an?|the|some)\s+/i,
  ];
  const LOOSE_END = /[\s,:]+(?:an?|the|of|with|and|or|to|in|on|at|for|from|by|between|its|their|is|are|that|which|while|as|over|under|into|near)$/i;
  //: Where a phrase may stop and still be one: before the word that starts the next part of it.
  const JOIN = /,? (?:and|while|which|that|with|on|in|at|for|by|from|over|under|near|beside|against)(?= )|, /g;

  //: Cut at the last whole part that fits ("Red bicycle leaning" was going to lean on something), else at a whole word.
  function cutPhrase(text, most) {
    const clause = [...text.matchAll(JOIN)].findLast((join) => join.index <= most)?.index || 0;
    if (clause >= most / 4) return text.slice(0, clause).replace(/^(\S+ \S.*) [a-z]+ing$/, "$1");
    let cut = text.slice(0, text.lastIndexOf(" ", most) > 0 ? text.lastIndexOf(" ", most) : most);
    while (LOOSE_END.test(cut)) cut = cut.replace(LOOSE_END, "");
    return cut;
  }

  //: A description's first real words, as a whole phrase of `most` characters at most: no "A photo of", no cut mid-phrase.
  function captionWords(caption, most = 60) {
    let text = String(caption || "").replace(/[*_`#>]+/g, "").replace(/\s+/g, " ").trim();
    for (let was = ""; was !== text; ) {
      was = text;
      for (const lead of FILLER) text = text.replace(lead, "");
    }
    //: "A mind map. It shows a process" is one thing said in two sentences.
    text = text.replace(/^([^.]{3,40})\.\s+(?:it|this|the \w+)\s+(?:shows|depicts|contains|illustrates|outlines|describes)\s+/i, "$1: ");
    text = text.split(/[.!?;](?:\s|$)/)[0].trim();
    if (text.length > most) text = cutPhrase(text, most);
    return text && text[0].toUpperCase() + text.slice(1);
  }

  const stampFormats = {};
  function stampText(moment, dayOnly) {
    const year = moment.getFullYear() !== new Date().getFullYear();
    const key = `${year}${dayOnly}`;
    stampFormats[key] ||= clockOptions.formatter({ day: "numeric", month: "short", ...(year && { year: "numeric" }), ...(!dayOnly && { hour: "numeric", minute: "2-digit" }) });
    return stampFormats[key].format(moment);
  }

  //: What a picture is, by how its name starts or ends; the first that fits.
  const SORTS = [
    ["Sketch", /^sketch\b/i], ["Whiteboard", /^whiteboard\b/i], ["GIF", /\.gif$/i], ["Screenshot", /screen ?shot|screen.?capture/i],
    ["Photo", /^(?:img|pxl|mvimg|dsc[fn]?|photo|fb_img)[-_ ]?\d|whatsapp image|\.hei[cf]$/i],
  ];
  const sortOf = (row, name) => isPictureRow(row, name)
    ? SORTS.find(([, starts]) => starts.test(name))?.[0] || (row.date_taken ? "Photo" : "Picture")
    : fileKindLabel("", name);

  //: The moment written in a name, `{ moment, dayOnly }`, or null. This app stamps in UTC (`toISOString`); a camera's and a
  //: screen's clocks are the wall's.
  function stampIn(name) {
    const at = STAMP.exec(name);
    if (!at) return EPOCH.test(name) ? { moment: new Date(Number(EPOCH.exec(name)[1])) } : null;
    const [year, month, day, hour, minute] = at.slice(1, 6).map((part) => Number(part || 0));
    const clock = at[7] ? (hour % 12) + (/p/i.test(at[7]) ? 12 : 0) : hour;
    if (month < 1 || month > 12 || day < 1 || day > 31 || clock > 23) return null;
    const parts = [year, month - 1, day, clock, minute];
    return { moment: /^(?:sketch|whiteboard)\b/i.test(name) ? new Date(Date.UTC(...parts)) : new Date(...parts), dayOnly: !at[4] };
  }

  //: `Sketch, 12 Oct, 11:04 am`: what it is, and when by its name, else when it was taken, else when it was added.
  function stampedName(row) {
    const name = String(row.original_name || "");
    const { moment, dayOnly } = stampIn(name) || { moment: row.date_taken ? new Date(row.date_taken) : parseServerTime(row.created_at || "") };
    return [sortOf(row, name), moment && !Number.isNaN(moment.getTime()) && stampText(moment, dayOnly)].filter(Boolean).join(", ");
  }

  //: One line of the narrowest card, so a name taken from a description is not cut there.
  const NAME_LENGTH = 32;

  //: `{ name, by, use }`: `by` is which of the four gave it, so a card does not say it again underneath.
  function namePicture(row) {
    const own = ownName(row);
    if (own) return { name: own, by: "own" };
    const uses = row.used_by || [];
    const use = uses.find((place) => place.kind !== "library" && !(place.pictures > 1) && !isMade(place.label || ""));
    if (use && uses.length === 1) return { name: use.label, by: "use", use };
    const words = captionWords(row.caption, NAME_LENGTH);
    if (words) return { name: words, by: "caption" };
    return use ? { name: use.label, by: "use", use } : { name: stampedName(row), by: "stamp" };
  }
  //: Kept by row until something it is made of changes: a card says its name a dozen times, and a gallery is a thousand cards.
  const named = new WeakMap();
  function nameOnce(row) {
    const made = [row.original_name, row.caption, row.used_by, row.date_taken, row.created_at, clockOptions.choice?.()];
    const was = named.get(row);
    if (was && was.made.every((part, i) => part === made[i])) return was.answer;
    const answer = namePicture(row);
    named.set(row, { made, answer });
    return answer;
  }
  const pictureName = (row) => nameOnce(row).name;
  //: What a rename stores: the words typed, with the ending the file came with put back when they left it off.
  function renamedTo(row, typed) {
    const next = String(typed || "").trim();
    const ending = attachmentExt(row.original_name);
    return next && ending && attachmentExt(next) !== ending ? `${next}.${ending}` : next;
  }
  Object.assign(pictureName, { of: nameOnce, renamed: renamedTo, words: captionWords });

  //: A picture by the type the browser reports, else by its extension.
  function isImageFile(file) {
    // The type the browser reports, falling back to the extension, a file
    // dragged from some archives arrives with an empty `type`.
    return (file.type || "").startsWith("image/") || isPictureName(file.name);
  }

  /** The one-line form of the attachment card, for a surface too small for a card. */
  function fileChip(name, url) {
    const label = name && name !== url ? name : url.split("/").pop();
    const chipEl = document.createElement("span");
    chipEl.className = "chip file-chip";
    setLabel(chipEl, `${(attachmentIconClass(url, name) || "ph-file").replace("ph-", "ph:")} ${label}`);
    chipEl.title = `${fileKindLabel(url, name)}: ${label}`;
    return chipEl;
  }

  //: A markdown link to our own `/media/` or `/files/`, the one rule (L544). An `https://` image is
  //: blocked by the CSP (`img-src 'self'`), so it would draw a broken frame.
  const OWN_FILE_LINK = /(!?)\[([^\]\n]{0,200})\]\((\/(?:media|files)\/[^)\s]{1,500})\)/g;
  //: Matches as `[all, bang, alt, url]`.
  //: The alt carries the picture's layout (`Fern|360|left`, image-layout.js): the name is what is read, so a width,
  //: `300x200` and left/center/right are dropped and a caption after them follows the name, as `imageOptions` reads it.
  const plainImageAlt = (alt) => String(alt).split("|").map((part) => part.trim()).filter((part, i) => i === 0 || (part && !/^(?:\d{1,4}(?:x\d{1,4})?|left|centre|center|right)$/i.test(part))).join(" ");
  const ownFileLinks = (text) => [...String(text || "").matchAll(OWN_FILE_LINK)].map((m) => ((m[2] = plainImageAlt(m[2])), m));

  Object.assign(window, { attachmentIconClass, attachmentExt, fileChip, formatFileSize, attachmentChip, isImageFile, isPictureName, ownFileLinks, pictureName });
})();
