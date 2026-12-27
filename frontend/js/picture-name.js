// picture-name.js: what a picture is called (`pictureName`), for every surface that names one. Loaded with the first of them
// (their bundles name it); the two places the page opens with go through `sayPictureName` (att-chip.js), which waits for it.
// Also what a link points at (`bookmarkKind`), for the Library list, the picker and a bookmark's page.

(() => {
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
    : fileChip.kindLabel("", name);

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

  //: What kind of thing a link points at, from its address alone (the app fetches nothing, so no favicon): the tile
  //: that tells a list of links apart. Hosts match at their tail. Here, not pick-row.js: the Library list reads only this.
  const BOOKMARK_KINDS = [
    { key: "email", icon: "ph:envelope-simple", label: "Email address", test: (u) => u.protocol === "mailto:" },
    { key: "phone", icon: "ph:phone", label: "Phone number", test: (u) => u.protocol === "tel:" },
    { key: "pdf", icon: "ph:file-pdf", label: "PDF", test: (u) => /\.pdf$/i.test(u.pathname) },
    {
      key: "video", icon: "ph:play-circle", label: "Video",
      test: (u) => /(^|\.)(youtube\.com|youtu\.be|vimeo\.com|twitch\.tv|dailymotion\.com)$/.test(u.hostname),
    },
    {
      key: "code", icon: "ph:code", label: "Code",
      test: (u) => /(^|\.)(github\.com|gitlab\.com|bitbucket\.org|codeberg\.org|stackoverflow\.com|developer\.mozilla\.org|docs\.python\.org)$/.test(u.hostname),
    },
    {
      key: "reference", icon: "ph:book-open", label: "Reference",
      test: (u) => /(^|\.)(wikipedia\.org|arxiv\.org|wikimedia\.org|britannica\.com)$/.test(u.hostname),
    },
  ];
  const BOOKMARK_KIND_DEFAULT = { key: "link", icon: "ph:globe", label: "Web page" };

  function bookmarkKind(url) {
    const raw = String(url || "").trim();
    try {
      const parsed = new URL(/^[a-z][a-z0-9+.-]*:/i.test(raw) ? raw : `https://${raw}`);
      return BOOKMARK_KINDS.find((kind) => kind.test(parsed)) || BOOKMARK_KIND_DEFAULT;
    } catch {
      return BOOKMARK_KIND_DEFAULT;
    }
  }

  //: "In Weekly review", or "In Weekly review and 2 more": where a file or a
  //: picture is used, which places it better than a generated filename does.
  function notePickerUsedIn(row) {
    const used = Array.isArray(row.used_by) ? row.used_by : [];
    const first = used[0]?.label;
    if (!first) return "";
    return used.length > 1 ? `In ${first} and ${used.length - 1} more` : `In ${first}`;
  }

  //: **Who wrote a caption, in words** (the owner, 2026-09-24). `caption_model` names the
  //: author of a caption: a vision or utility model, or `APP_CAPTION_AUTHOR`
  //: when the app wrote it itself (a board export's "Part of the mind map ...,
  //: exported from Tessellate", stored with `source: "app"` by routes_files.py).
  //: That one is "Written by", not "Described by": nothing looked at the
  //: picture. The lightbox byline and the Library card both read this, so the
  //: same picture says the same thing in both places. `short` is the Library
  //: card's own shortener for a long model name.
  //: The sentinel is stored, so it keeps the name it was stored under; the
  //: credit shows the product's current name (rebrand-1011).
  const APP_CAPTION_AUTHOR = "MemoryMap"; // brand: keep
  function captionCredit(model, short = (name) => name) {
    return model === APP_CAPTION_AUTHOR
      ? "Written by Tessellate"
      : `Described by ${short(model)}`;
  }

  Object.assign(window, { pictureName, bookmarkKind, notePickerUsedIn, captionCredit });
})();
