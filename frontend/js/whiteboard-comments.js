(() => {
  // whiteboard-comments.js: comments threads, item links and their marks on the board (decision 17).
  // Moved out of whiteboard.js whole (L286) and wrapped: only what other files call goes on `window`; nothing here runs at load.
  //: --- Comments (WHITEBOARD_PLAN decision 17) --------------------------------
  //:
  //: A thread per item, in the item's own data (a card's `comments` column), so
  //: it moves, copies, undoes and goes with its item. A count mark at the top
  //: right of every commented item, in one layer for all three kinds; the mark,
  //: the item menu and a topic's menu open the thread in the help popover's
  //: shell. A connector takes none (`wbSketchParsedData` is null for a link).

  const WB_COMMENTS_MAX = 100;

  function wbTakesComments(kind, item) {
    if (!item) return false;
    return kind === "sketch" ? Boolean(wbSketchParsedData(item)) : kind === "node" || kind === "object";
  }

  function wbItemComments(kind, item) {
    if (!item) return [];
    const list = kind === "node" ? item.comments : kind === "object" ? item.data?.comments : wbSketchParsedData(item)?.comments;
    return Array.isArray(list) ? list : [];
  }

  function wbFindItem(kind, id) {
    return (wbState[WB_LIST_BY_KIND[kind]] || []).find((i) => i.id === id) || null;
  }

  //: One undo step: the item's whole state before, the lock's "move" entry.
  async function wbSetComments(kind, item, list) {
    const next = list.length ? list : null;
    wbPushUndo({ action: "move", kind, id: item.id, before: WB_KIND_INFO[kind].payload(item) });
    if (kind === "node") {
      item.comments = next;
      await wbSaveNode(item);
    } else if (kind === "object") {
      const data = { ...item.data };
      if (next) data.comments = next;
      else delete data.comments;
      item.data = data;
      await wbSaveObject(item);
    } else {
      await wbSaveSketchProps(item, { comments: next || undefined });
    }
    wbPaintCommentMarks();
  }

  //: **A shape's own link** (draw.io Edit link): a web page (http or https) or
  //: a view of this app (a note's `#/notes/12`, or any pasted app link),
  //: stored as `link` in a shape's or a text box's data and opened from the
  //: mark on its top-left corner. A note card is a note already, so it has none.
  function wbTakesLink(kind, item) {
    if (!item || kind === "node") return false;
    if (kind === "sketch") return Boolean(wbSketchParsedData(item));
    return !WB_MAP_KINDS.has(item.kind);
  }

  function wbItemLink(kind, item) {
    if (!wbTakesLink(kind, item)) return "";
    const link = kind === "sketch" ? wbSketchParsedData(item)?.link : item.data?.link;
    return typeof link === "string" && (/^https?:\/\//i.test(link) || routeEntry(link) || wbFmtState.drawMore?.frameOf(link)) ? link : "";
  }

  async function wbSetItemLink(kind, item, link) {
    wbPushUndo({ action: "move", kind, id: item.id, before: WB_KIND_INFO[kind].payload(item) });
    if (kind === "sketch") {
      await wbSaveSketchProps(item, { link: link || undefined });
    } else {
      const data = { ...item.data };
      if (link) data.link = link;
      else delete data.link;
      item.data = data;
      await wbSaveObject(item);
    }
    wbPaintCommentMarks();
  }

  function wbOpenItemLink(link) {
    const page = wbFmtState.drawMore?.frameOf(link);
    if (page) wbPageGo(page.id);
    else if (wbFmtState.pdf?.openLink(link)) return;
    else if (link.startsWith("#/")) location.hash = link;
    else window.open(link, "_blank", "noopener,noreferrer");
  }

  wbItemLink.open = wbOpenItemLink;

  //: **A link to one thing on a board** (L-ui-modernisation-3161): the board's address, then the kind and id. Pasted in a
  //: note or on a board it reads as the thing's own name, kept with the titles the app link's label is read from.
  wbItemLink.copy = () => {
    const picked = wbSelectedItem || null;
    const item = picked && wbFindItem(picked.kind, picked.id);
    const board = window.currentBoardId ?? null;
    if (!item) return toast("Select one item first.", "info");
    if (board === null) return toast("The default board has no address. Make a board first.");
    const at = `/${picked.kind}/${picked.id}`;
    const called = item.kind === "frame" ? wbFrameTitle(item) : wbPaintCommentMarks.called(picked.kind, item);
    historyTitles.set(`board:${board}${at}`, called.slice(0, 80));
    return copyObjectAddress(wbIsMap() ? "map" : "board", board, at);
  };

  //: What such a link opens: the board is on screen, and this brings the thing to the middle and picks it.
  wbItemLink.show = (at) => {
    const [kind, id] = String(at).split("/");
    const item = wbFindItem(kind, Number(id));
    if (!item) return toast("What this links to is no longer on the board.", "info");
    wbFit.on = false; // or the board, just opened and fitted, is fitted again as its panels land
    if (item.kind === "frame") return wbPageGo(item.id);
    if (!wbFmtState.look?.looking()) {
      clearWbSelection();
      selectWbItem(kind, item.id);
    }
    wbCenterOn(wbItemBBox(kind, item), { animate: !reducedMotionWanted() });
  };

  //: Link…: anything the app keeps, from its one picker, or an address typed or
  //: pasted there; with a link already set, open it or take it off. A map's topic (`wbMapEditLink`) gets the same choices.
  function wbEditItemLink(topic = null) {
    const kind = topic ? "object" : wbSelectedItem?.kind, item = topic || (kind ? wbFindItem(kind, wbSelectedItem.id) : null);
    if (!topic && !wbTakesLink(kind, item)) return;
    const now = topic ? topic.data?.link || "" : wbItemLink(kind, item);
    const set = (link) => (topic ? wbMapSetNodeStyle(topic, { link: link || null }) : wbSetItemLink(kind, item, link));
    const items = [
      makeMenuItem("ph:link One of your things, or a web page…", "Link this to a note, a document, a goal or anything else here, or to an address you type or paste", async () => {
        await ensureModule("libraryPick");
        const chosen = await pickLibraryItemDialog.link("Link to…", { query: /^https?:/i.test(now) ? now : "" });
        if (!chosen) return;
        const link = pickLibraryItemDialog.address(chosen);
        if (/^mailto:/i.test(link) && !topic) return toast("A shape links to a web page or to something in the app. A topic on a map can hold a mail address.", "info");
        await set(link);
      }),
      makeMenuItem("ph:image A picture…", "Link this to a picture in your library", async () => {
        const chosen = await pickMediaDialog();
        if (chosen) await set(routeHashFor("image", chosen.id));
      }),
    ];
    const at = (topic ? wbInstances.query(`.wb-object[data-id="${topic.id}"]`) : wbContextMoreWrap())?.getBoundingClientRect();
    const pages = !topic && wbFmtState.drawMore?.pageLinkItem(set, at ? at.left : 80, at ? at.bottom + 4 : 80);
    if (pages) items.push(pages);
    if (now) {
      items.push(makeMenuItem("ph:arrow-square-out Open the link", wbFmtState.drawMore?.linkWords(now) || (now.startsWith("#/") ? appAddressLabel(now) : now), () => (topic ? wbMapOpenLink(topic) : wbOpenItemLink(now))));
      items.push(makeMenuItem("ph:link-break Remove the link", "Take the link off; the shape stays", () => set("")));
    }
    openMenuAtPoint(items, "Link", at ? (topic ? at.right : at.left) : 80, at ? at.bottom + 4 : 80);
  }

  //: A layer of marks, in the board it belongs to (an embed has its own).
  function wbMarkHost(layer, name, wanted) {
    let host = layer.querySelector(`:scope > [data-wb-marks="${name}"]`);
    if (!wanted) {
      host?.replaceChildren();
      return null;
    }
    if (!host) {
      host = document.createElement("div");
      host.dataset.wbMarks = name;
      if (!wbInstances.active.container) host.id = `wb-${name}-marks`;
      host.className = "wb-comment-marks";
      layer.appendChild(host);
    }
    //: Over every item: the card layer paints by stack rank (`wbStackRanks`).
    host.style.zIndex = String(wbStackOrder().length + 2);
    return host;
  }

  //: One button in a zero-size pin, which takes no drag and no double click.
  function wbMarkPin(className, press) {
    const pin = document.createElement("div");
    pin.className = "wb-comment-pin";
    const mark = document.createElement("button");
    mark.type = "button";
    mark.className = className;
    mark.addEventListener("pointerdown", (event) => event.stopPropagation());
    mark.addEventListener("dblclick", (event) => event.stopPropagation());
    mark.addEventListener("click", (event) => {
      event.stopPropagation();
      press(mark);
    });
    pin.appendChild(mark);
    return pin;
  }

  //: The link marks, in their own host beside the comment marks and painted
  //: with them, inside the item's bottom-left corner (words start at the top left).
  function wbPaintLinkMarks(pass) {
    const layer = wbInstances.layer("wb-html-layer");
    if (!layer) return;
    const wanted = [];
    for (const kind of ["object", "sketch"]) {
      for (const item of wbState[WB_LIST_BY_KIND[kind]] || []) {
        const link = wbItemLink(kind, item);
        if (link) wanted.push([kind, item, link]);
      }
    }
    const host = wbMarkHost(layer, "link", wanted.length);
    if (!host) return;
    const old = new Map([...host.children].map((pin) => [pin.dataset.linkKey, pin]));
    for (const [kind, item, link] of wanted) {
      const key = wbMultiKey(kind, item.id);
      let pin = old.get(key);
      old.delete(key);
      if (!pin) {
        pin = wbMarkPin("wb-link-mark", (mark) => wbOpenItemLink(mark.dataset.link));
        pin.dataset.linkKey = key;
        const icon = document.createElement("i");
        icon.setAttribute("aria-hidden", "true");
        pin.firstElementChild.appendChild(icon);
        host.appendChild(pin);
      }
      const mark = pin.firstElementChild;
      const inApp = link.startsWith("#/");
      const pageWords = wbFmtState.drawMore?.linkWords(link);
      const toFile = /^#\/library\/(file|image)\/\d+$/.test(link);
      const words = pageWords || (toFile ? "Your file" : inApp ? appAddressLabel(link) : link);
      mark.dataset.link = link;
      mark.firstElementChild.className = `ph ${pageWords ? "ph-presentation" : toFile ? "ph-paperclip" : link.startsWith("#/docs/") ? "ph-file-text" : inApp ? "ph-note" : "ph-arrow-square-out"}`;
      mark.setAttribute("aria-label", `Open the link on ${wbPaintCommentMarks.called(kind, item)}: ${words}`);
      mark.title = words;
      pass.mark(pin, mark, kind, item, [22, 22], { sx: -1, sy: -1 });
    }
    for (const pin of old.values()) pin.remove();
  }

  //: What the item is called, for a badge's name. A private note's title is never part
  //: of it, not even through a name the item was given.
  wbPaintCommentMarks.called = (kind, item) => {
    const spoken = wbItemSpokenName(kind, item);
    if (/(^|: )Private note$/.test(spoken)) return "Private note";
    const own = kind === "sketch" ? wbSketchParsedData(item)?.name : kind === "object" ? item.data?.name : null;
    if (own) return own;
    const bare = spoken.replace(/^(Note card|Sticky note|Text box|Picture|Frame|Topic|Linked note|Document|File|Link|Mermaid [\w ]*diagram): /, "");
    //: A kind with no words of its own reads as one inside a sentence.
    return bare === spoken ? spoken.toLowerCase() : bare;
  };

  //: The object the badge is on, outlined while the badge is pointed at, focused or open.
  wbPaintCommentMarks.ring = (key) => {
    const layer = wbInstances.layer("wb-html-layer");
    const shown = key || wbCommentState?.key;
    layer?.querySelector(":scope > [data-wb-marks] > .wb-comment-ring")?.remove();
    if (!shown) return;
    const [kind, id] = shown.split(":");
    const item = wbFindItem(kind, Number(id));
    const shape = item && wbPaintCommentMarks.shape(kind, item);
    if (!shape || !layer) return;
    //: Made here for a first comment: nothing is counted yet, and the outline is.
    const host = wbMarkHost(layer, "comment", true);
    const ring = document.createElement("div");
    ring.className = "wb-comment-ring";
    ring.dataset.ringKey = shown;
    const { box } = shape;
    ring.style.left = `${box.minX}px`;
    ring.style.top = `${box.minY}px`;
    ring.style.width = `${box.maxX - box.minX}px`;
    ring.style.height = `${box.maxY - box.minY}px`;
    if (kind !== "sketch" && item.rotation) ring.style.transform = `rotate(${item.rotation}deg)`;
    host.prepend(ring);
  };

  //: A selected object's badge is marked too.
  wbPaintCommentMarks.selected = () => {
    const lone = wbSelectedItem ? wbMultiKey(wbSelectedItem.kind, wbSelectedItem.id) : "";
    for (const pin of wbInstances.queryAll("#wb-html-layer .wb-comment-pin[data-comment-key]")) {
      const key = pin.dataset.commentKey;
      pin.firstElementChild.classList.toggle("is-selected", key === lone || wbMultiSelection.has(key));
    }
  };

  //: A zoom came to rest: a mark's size is in screen px, so its place is worked out again.
  wbPaintCommentMarks.zoomed = () => {
    wbPaintLocks();
    wbPaintCommentMarks();
  };

  function wbNewCommentPin(kind, id) {
    const key = wbMultiKey(kind, id);
    const pin = wbMarkPin("wb-comment-mark", (mark) => wbOpenComments(kind, id, mark));
    pin.dataset.commentKey = key;
    const mark = pin.firstElementChild;
    mark.setAttribute("aria-haspopup", "dialog");
    mark.setAttribute("aria-expanded", "false");
    const icon = document.createElement("i");
    icon.className = "ph ph-chat-circle";
    icon.setAttribute("aria-hidden", "true");
    mark.append(icon, document.createElement("span"));
    mark.addEventListener("pointerenter", () => wbPaintCommentMarks.ring(key));
    mark.addEventListener("focus", () => wbPaintCommentMarks.ring(key));
    mark.addEventListener("pointerleave", () => wbPaintCommentMarks.ring(document.activeElement === mark ? key : null));
    mark.addEventListener("blur", () => wbPaintCommentMarks.ring(null));
    return pin;
  }

  function wbWriteCommentMark(mark, kind, item, count) {
    mark.lastElementChild.textContent = count ? String(count) : "";
    mark.classList.toggle("is-resolved", !count);
    mark.firstElementChild.className = `ph ${count ? "ph-chat-circle" : "ph-check"}`;
    const name = wbPaintCommentMarks.called(kind, item);
    const words = count ? `${count} comment${count === 1 ? "" : "s"} on ${name}` : `Every comment on ${name} is resolved`;
    mark.setAttribute("aria-label", `${words}. Open the thread`);
    mark.title = words;
  }

  //: The pill's size in screen px, read once per thing it says (a layout read).
  function wbCommentMarkSize(mark) {
    const says = mark.lastElementChild.textContent;
    if (mark.dataset.says !== says) {
      mark.classList.remove("is-dot");
      mark.style.width = mark.style.height = mark.style.fontSize = "";
      if (mark.offsetWidth) Object.assign(mark.dataset, { says, w: mark.offsetWidth, h: mark.offsetHeight });
    }
    return [Number(mark.dataset.w) || 36, Number(mark.dataset.h) || 22];
  }

  //: The marks, from state, after every render, every drag frame (the selection
  //: bar's frame, `wbQueueSelectionBar`) and every zoom. A zero-size pin, scaled
  //: back to screen size like a grip, holds the button inside the item's corner.
  function wbPaintCommentMarks() {
    const layer = wbInstances.layer("wb-html-layer");
    if (!layer) return;
    const pass = wbPaintCommentMarks.pass();
    wbPaintLinkMarks(pass);
    //: A thread open on an item that is gone (deleted, another board) goes too.
    if (wbCommentState && !wbFindItem(wbCommentState.kind, wbCommentState.id)) wbCloseComments();
    const wanted = [];
    for (const kind of ["node", "object", "sketch"]) {
      for (const item of wbState[WB_LIST_BY_KIND[kind]] || []) {
        //: The mark counts unresolved threads; a thread that is all resolved
        //: keeps a quiet tick, so it can still be opened and read.
        //: A reply is as open as the comment it answers.
        const thread = wbItemComments(kind, item);
        const shut = new Set(thread.filter((c) => c.resolved).map((c) => c.id));
        if (thread.length) wanted.push([kind, item, thread.filter((c) => !shut.has(c.id) && !shut.has(c.reply_to)).length]);
      }
    }
    for (const open of layer.querySelectorAll(":scope > .node-card > .wb-card-open")) open.style.marginTop = "";
    const host = wbMarkHost(layer, "comment", wanted.length || wbCommentState);
    if (!host) return;
    const old = new Map([...host.querySelectorAll(":scope > .wb-comment-pin")].map((pin) => [pin.dataset.commentKey, pin]));
    const written = wanted.map(([kind, item, count]) => {
      const key = wbMultiKey(kind, item.id);
      let pin = old.get(key);
      old.delete(key);
      if (!pin) pin = host.appendChild(wbNewCommentPin(kind, item.id));
      wbWriteCommentMark(pin.firstElementChild, kind, item, count);
      return { kind, item, pin, size: wbCommentMarkSize(pin.firstElementChild) };
    });
    //: A locked item's corner holds the lock; the count stands beside it.
    for (const lock of layer.querySelectorAll(':scope > [data-wb-marks="lock"] > .wb-lock-pin')) pass.take(lock.wbBox);
    //: Placed from the top of the stack down, so of two at one place the one seen keeps
    //: the corner; the pins stay in the order they are tabbed through.
    written.sort((a, b) => pass.rank(b.kind, b.item) - pass.rank(a.kind, a.item));
    for (const { kind, item, pin, size } of written) {
      const at = pass.mark(pin, pin.firstElementChild, kind, item, size, { dots: true });
      //: A card's own open button is at that corner: it sits under the count.
      const open = at && !at.dot && at.home && kind === "node" ? wbItemElement(kind, item.id)?.querySelector(":scope > .wb-card-open") : null;
      if (open) open.style.marginTop = `${(size[1] + pass.grip + 2) / pass.k}px`;
    }
    for (const pin of old.values()) pin.remove();
    wbPaintCommentMarks.selected();
    wbPaintCommentMarks.ring(host.querySelector(":scope > .wb-comment-ring")?.dataset.ringKey);
  }



  function wbOpenComments(kind, id, anchor = null) {
    const item = wbFindItem(kind, id);
    if (!wbTakesComments(kind, item)) return;
    const key = wbMultiKey(kind, id);
    //: The mark is a toggle, as the help popover's own '?' is.
    if (wbCommentState?.key === key) {
      wbCloseComments();
      return;
    }
    wbCloseComments();
    const target = anchor?.isConnected
      ? anchor
      : wbInstances.query(`.wb-comment-pin[data-comment-key="${key}"] .wb-comment-mark`) ||
        wbInstances.query(WB_SELECTOR_BY_KIND[kind](id));
    if (!target) return;
    const panel = document.createElement("div");
    panel.className = "help-popover wb-comments";
    panel.id = "wb-comments";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", `Comments on ${wbPaintCommentMarks.called(kind, item)}`);
    const list = document.createElement("div");
    list.className = "wb-comments-list";
    list.setAttribute("role", "list");
    //: **The composer waits behind "New comment"** (INBOX 570, the owner: "the
    //: new comment form is permanently showing below, there should be a new
    //: comment option below for it to show"). A thread is for reading first:
    //: the comments, then one quiet button; the button reveals the box,
    //: focused, with Post and Cancel; Escape cancels, a post folds it away
    //: again. An empty thread has nothing to read, so it opens on the box.
    const newButton = document.createElement("button");
    newButton.type = "button";
    newButton.className = "ghost small wb-comments-new";
    newButton.setAttribute("aria-expanded", "false");
    setLabel(newButton, "ph:plus New comment");
    const composer = document.createElement("div");
    composer.className = "wb-comments-composer";
    composer.hidden = true;
    composer.id = "wb-comments-composer";
    newButton.setAttribute("aria-controls", composer.id);
    const box = document.createElement("textarea");
    box.className = "wb-comments-box";
    //: An editing surface (`EDITOR_SURFACES`, context "comment"): "/" offers
    //: links, bookmarks, a board, an emoji and the date, "[[" a note.
    box.id = "wb-comments-box";
    wbRegisterCommentSurfaces();
    box.rows = 2;
    box.maxLength = 2000;
    box.placeholder = "Write a comment, / for links";
    box.setAttribute("aria-label", "New comment");
    //: Shown while the box answers one comment; its X goes back to a new one.
    const replying = document.createElement("div");
    replying.className = "wb-comments-replying muted";
    replying.hidden = true;
    const replyingText = document.createElement("span");
    const replyingClear = smallButton("ph:x", "Not a reply", () => setReplyTo(null));
    replying.append(replyingText, replyingClear);
    let replyTo = null;
    const setReplyTo = (comment) => {
      replyTo = comment ? comment.id : null;
      replying.hidden = !comment;
      replyingText.textContent = comment ? `Replying to “${clipText(String(comment.text).replace(/\s+/g, " "), 48)}”` : "";
      box.setAttribute("aria-label", comment ? "Reply" : "New comment");
    };
    //: **Attach** (the owner, 2026-10-10: "attach bookmarks, web links and
    //: more in comments"): the app's one-thing picker, and what it hands back
    //: written into the box as the markdown the thread draws. A saved link
    //: goes on a line of its own, which `renderMarkdown` draws as the app's
    //: link card; a note, document or board is a `[[link]]` chip.
    const attach = smallButton("ph:paperclip Attach", "Attach something you keep, or a web link", async () => {
      await ensureModule("libraryPick");
      const chosen = await pickLibraryItemDialog.link("Attach to this comment");
      const piece = pickLibraryItemDialog.markdown(chosen);
      if (!piece) return;
      const at = box.selectionStart ?? box.value.length;
      const before = box.value.slice(0, at);
      const after = box.value.slice(box.selectionEnd ?? at);
      const card = ["link", "address"].includes(chosen.kind);
      const lead = card && before && !before.endsWith("\n") ? "\n" : before && !/\s$/.test(before) ? " " : "";
      const tail = card ? "\n" : " ";
      box.value = `${before}${lead}${piece}${tail}${after}`.slice(0, box.maxLength);
      const caret = Math.min(box.value.length, (before + lead + piece + tail).length);
      box.focus({ preventScroll: true });
      box.setSelectionRange(caret, caret);
    });
    attach.classList.add("wb-comments-attach");
    const post = document.createElement("button");
    post.type = "button";
    post.className = "small wb-comments-post";
    post.textContent = "Post";
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "ghost small wb-comments-cancel";
    cancel.textContent = "Cancel";
    const foot = document.createElement("div");
    foot.className = "wb-comments-foot";
    const hint = document.createElement("span");
    hint.className = "muted";
    hint.textContent = "Enter posts, Shift+Enter breaks the line.";
    const actions = document.createElement("span");
    actions.className = "wb-comments-actions";
    actions.append(cancel, post);
    foot.append(attach, actions);
    composer.append(replying, box, hint, foot);
    panel.append(list, newButton, composer);
    const hasThread = () => wbItemComments(kind, wbFindItem(kind, id)).length > 0;
    const openComposer = (answering = null) => {
      setReplyTo(answering);
      composer.hidden = false;
      newButton.hidden = true;
      newButton.setAttribute("aria-expanded", "true");
      box.focus({ preventScroll: true });
    };
    //: Back to the button; with nothing in the thread there is nothing to go
    //: back to, so the popover closes instead.
    const closeComposer = () => {
      box.value = "";
      setReplyTo(null);
      if (!hasThread()) {
        wbCloseComments({ restoreFocus: true });
        return;
      }
      composer.hidden = true;
      newButton.hidden = false;
      newButton.setAttribute("aria-expanded", "false");
      newButton.focus({ preventScroll: true });
    };
    newButton.addEventListener("click", () => openComposer());
    cancel.addEventListener("click", closeComposer);
    const send = async () => {
      const text = box.value.trim();
      const now = wbFindItem(kind, id);
      if (!text || !now) {
        box.focus({ preventScroll: true });
        return;
      }
      const thread = wbItemComments(kind, now);
      if (thread.length >= WB_COMMENTS_MAX) {
        toast(`A thread holds ${WB_COMMENTS_MAX} comments. Delete one first.`, "info");
        return;
      }
      box.value = "";
      const made = { id: crypto.randomUUID ? crypto.randomUUID() : `c${Date.now()}${Math.random().toString(36).slice(2, 12)}`, text, at: new Date().toISOString() };
      //: A reply answers the thread's top comment (one level, as Miro and
      //: Figma draw it), and the parent must still be there.
      const parent = replyTo ? thread.find((c) => c.id === replyTo) : null;
      if (parent) made.reply_to = parent.reply_to && thread.some((c) => c.id === parent.reply_to) ? parent.reply_to : parent.id;
      await wbSetComments(kind, now, [...thread, made]);
      wbFillComments();
      list.querySelector(`[data-comment-id="${CSS.escape(made.id)}"]`)?.scrollIntoView({ block: "nearest" });
      closeComposer();
      wbAnnounce(parent ? "Reply added." : "Comment added.");
    };
    post.addEventListener("click", send);
    //: Every key typed here is the thread's: the board's keys stay out.
    panel.addEventListener("keydown", (event) => {
      event.stopPropagation();
      if (event.key === "Escape") {
        event.preventDefault();
        if (!composer.hidden) closeComposer();
        else wbCloseComments({ restoreFocus: true });
      } else if (event.key === "Enter" && !event.shiftKey && event.target === box) {
        //: The editor's own menu, open on the box, has taken an Enter already
        //: (`editorMenuState`, capture phase): this one is the post.
        event.preventDefault();
        send();
      }
    });
    const outside = (event) => {
      if (panel.contains(event.target) || target.contains(event.target)) return;
      wbCloseComments();
    };
    document.addEventListener("pointerdown", outside, true);
    document.body.appendChild(panel);
    wbCommentState = { key, kind, id, panel, anchor: target, outside, openComposer };
    if (target.classList.contains("wb-comment-mark")) target.setAttribute("aria-expanded", "true");
    wbFillComments();
    if (hasThread()) {
      placeHelpPopover(panel, target);
      newButton.focus({ preventScroll: true });
    } else {
      composer.hidden = false;
      newButton.hidden = true;
      placeHelpPopover(panel, target);
      box.focus({ preventScroll: true });
    }
  }

  //: The thread, oldest first, each reply under the comment it answers; each
  //: comment with its time, Reply, Edit, Resolve and Delete. Resolved threads
  //: fold into one "N resolved" disclosure at the foot (the owner, 2026-10-10:
  //: comments "need a lot of improvement"; decision 17 had no resolve, and
  //: deleting was the only way to close a point).
  function wbFillComments() {
    const state = wbCommentState;
    if (!state) return;
    wbPaintCommentMarks.ring(state.key);
    const item = wbFindItem(state.kind, state.id);
    const list = state.panel.querySelector(".wb-comments-list");
    list.replaceChildren();
    const thread = wbItemComments(state.kind, item);
    if (!thread.length) {
      const empty = document.createElement("p");
      empty.className = "muted wb-comments-empty empty-line";
      empty.textContent = "No comments yet.";
      list.appendChild(empty);
      return;
    }
    const ids = new Set(thread.map((c) => c.id));
    const tops = thread.filter((c) => !c.reply_to || !ids.has(c.reply_to));
    const repliesOf = (c) => thread.filter((r) => r.reply_to === c.id);
    const open = tops.filter((c) => !c.resolved);
    const done = tops.filter((c) => c.resolved);
    for (const top of open) {
      list.appendChild(wbCommentRow(state, top, false));
      for (const reply of repliesOf(top)) list.appendChild(wbCommentRow(state, reply, true));
    }
    if (done.length) {
      const fold = document.createElement("details");
      fold.className = "wb-comments-resolved";
      if (state.showResolved || !open.length) fold.open = true;
      fold.addEventListener("toggle", () => { state.showResolved = fold.open; });
      const summary = document.createElement("summary");
      summary.textContent = `${done.length} resolved`;
      fold.appendChild(summary);
      for (const top of done) {
        fold.appendChild(wbCommentRow(state, top, false));
        for (const reply of repliesOf(top)) fold.appendChild(wbCommentRow(state, reply, true));
      }
      list.appendChild(fold);
    }
  }

  //: One comment: its words drawn by the app's own markdown (a link alone on
  //: a line is a link card, `[[a note]]` a chip), then its time and actions.
  function wbCommentRow(state, comment, isReply) {
    const row = document.createElement("div");
    row.className = "wb-comment";
    row.classList.toggle("wb-comment-reply", isReply);
    row.classList.toggle("is-resolved", Boolean(comment.resolved));
    row.dataset.commentId = comment.id;
    row.setAttribute("role", "listitem");
    const text = document.createElement("div");
    text.className = "wb-comment-text";
    //: A link on a line of its own is set apart as its own paragraph first:
    //: a comment is typed as lines ("See the spec", then the address), and
    //: the markdown reads two lines as one paragraph, which keeps a link inline.
    renderMarkdown(text, String(comment.text).split("\n").map((line) => (LONE_LINK.test(line) ? `\n${line}\n` : line)).join("\n"));
    wbCommentWikiChips(text);
    const meta = document.createElement("div");
    meta.className = "wb-comment-meta";
    const when = document.createElement("time");
    when.className = "muted";
    when.dateTime = comment.at || "";
    when.textContent = [comment.at ? relativeTime(comment.at) : "", comment.edited ? "edited" : ""].filter(Boolean).join(", ");
    if (comment.edited) when.title = `Edited ${relativeTime(comment.edited)}`;
    const tools = document.createElement("span");
    tools.className = "wb-comment-tools";
    //: Every change is the whole thread written back, one undo step, read
    //: fresh from state so a second panel action never writes a stale copy.
    const change = async (mutate, said) => {
      const now = wbFindItem(state.kind, state.id);
      if (!now) return;
      await wbSetComments(state.kind, now, mutate(wbItemComments(state.kind, now)));
      wbFillComments();
      if (said) wbAnnounce(said);
    };
    const reply = smallButton("ph:arrow-bend-up-left", "Reply", () => state.openComposer?.(comment));
    const edit = smallButton("ph:pencil-simple", "Edit this comment", () => wbEditCommentRow(state, row, comment, change));
    tools.append(reply, edit);
    if (!isReply) {
      const resolve = smallButton(
        comment.resolved ? "ph:arrow-counter-clockwise" : "ph:check-circle",
        comment.resolved ? "Reopen this comment" : "Resolve this comment",
        () => change(
          (list) => list.map((c) => (c.id === comment.id ? { ...c, resolved: comment.resolved ? undefined : true } : c)),
          comment.resolved ? "Comment reopened." : `Comment resolved. ${keysOr("undo", "Undo")} reopens it.`
        )
      );
      tools.appendChild(resolve);
    }
    const del = smallButton("ph:trash", "Delete this comment", async () => {
      //: Its replies go with it: an answer to nothing reads as a stray.
      await change((list) => list.filter((c) => c.id !== comment.id && c.reply_to !== comment.id), `Comment deleted. ${keysOr("undo", "Undo")} brings it back.`);
      //: The focus goes where the reader is: the button, or the box when
      //: the last comment went and the thread is empty again.
      const button = state.panel.querySelector(".wb-comments-new");
      const composer = state.panel.querySelector(".wb-comments-composer");
      if (!wbItemComments(state.kind, wbFindItem(state.kind, state.id)).length) {
        composer.hidden = false;
        button.hidden = true;
        state.panel.querySelector(".wb-comments-box")?.focus({ preventScroll: true });
      } else if (!button.hidden) {
        button.focus({ preventScroll: true });
      }
    });
    tools.appendChild(del);
    for (const button of tools.children) button.classList.add("icon-only");
    meta.append(when, tools);
    row.append(text, meta);
    return row;
  }

  //: Edit in place: the words become a box with the comment's own text, Enter
  //: (or Save) keeps it and stamps it edited, Escape (or Cancel) puts the words
  //: back. The box is an editing surface too, so "/" and "[[" work in it.
  function wbEditCommentRow(state, row, comment, change) {
    const text = row.querySelector(".wb-comment-text");
    const meta = row.querySelector(".wb-comment-meta");
    if (!text || row.querySelector(".wb-comments-edit")) return;
    const box = document.createElement("textarea");
    box.className = "wb-comments-box wb-comments-edit";
    box.id = "wb-comments-edit";
    wbRegisterCommentSurfaces();
    box.rows = Math.min(6, Math.max(2, String(comment.text).split("\n").length));
    box.maxLength = 2000;
    box.value = comment.text;
    box.setAttribute("aria-label", "Edit comment");
    const save = smallButton("Save", "Keep this edit", () => keep(), false);
    const cancel = smallButton("Cancel", "Put the comment back as it was", () => back());
    const actions = document.createElement("span");
    actions.className = "wb-comments-actions";
    actions.append(cancel, save);
    const back = () => {
      box.remove();
      actions.remove();
      text.hidden = false;
      meta.hidden = false;
      row.querySelector(".wb-comment-tools [aria-label='Edit this comment']")?.focus({ preventScroll: true });
    };
    const keep = async () => {
      const next = box.value.trim();
      if (!next) {
        box.focus({ preventScroll: true });
        return;
      }
      if (next === comment.text) return back();
      await change((list) => list.map((c) => (c.id === comment.id ? { ...c, text: next, edited: new Date().toISOString() } : c)), "Comment edited.");
    };
    box.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        event.stopPropagation();
        keep();
      } else if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        back();
      }
    });
    text.hidden = true;
    meta.hidden = true;
    row.append(box, actions);
    box.focus({ preventScroll: true });
    box.setSelectionRange(box.value.length, box.value.length);
  }

  //: `renderMarkdown` is the answer renderer and leaves `[[a note]]` as text;
  //: the note card's own inline renderer draws it as the chip that opens the
  //: note, document or board. Applied to the text runs only, never inside a
  //: link or code.
  function wbCommentWikiChips(root) {
    if (typeof renderNoteInline !== "function") return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: (node) => (node.data.includes("[[") && !node.parentElement?.closest("a, code, pre") ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT),
    });
    const runs = [];
    while (walker.nextNode()) runs.push(walker.currentNode);
    for (const run of runs) {
      const span = document.createElement("span");
      renderNoteInline(span, run.data, []);
      run.replaceWith(span);
    }
  }

  //: **A topic, and a text box with its markdown off, show a [[link]] and an "@Name" as the words that open them**, not
  //: as brackets. As with a topic's web link the first press picks the item (the stylesheet lets it through) and the
  //: next opens; the second half of a double-click is the edit's.
  function wbTextLinks(el) {
    if (!/\[\[|@/.test(el.textContent)) return;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const runs = [];
    while (walker.nextNode()) if (walker.currentNode.data.includes("[[") && !walker.currentNode.parentElement.closest("a, code, .katex")) runs.push(walker.currentNode);
    for (const run of runs) {
      run.replaceWith(...run.data.split(/((?<!!)\[\[[^[\]\n]{1,120}\]\])/).filter(Boolean).map((piece) => {
        if (!piece.startsWith("[[") || !piece.endsWith("]]")) return piece;
        const drawn = document.createElement("span");
        renderNoteInline(drawn, piece, []);
        return drawn.querySelector(".wiki-link") || piece;
      }));
    }
    drawMentions(el);
    if (el._wbLinked) return;
    el._wbLinked = true;
    el.addEventListener("click", (event) => event.detail > 1 && event.target.closest(".wiki-link") && event.stopImmediatePropagation(), true);
  }

  //: The two comment boxes are editing surfaces of their own context.
  function wbRegisterCommentSurfaces() {
    if (typeof EDITOR_SURFACES !== "object") return;
    wbRegisterEditorContexts();
    EDITOR_SURFACES["wb-comments-box"] = "comment";
    EDITOR_SURFACES["wb-comments-edit"] = "comment";
  }

  function wbCloseComments({ restoreFocus = false } = {}) {
    const state = wbCommentState;
    if (!state) return;
    wbCommentState = null;
    document.removeEventListener("pointerdown", state.outside, true);
    state.panel.remove();
    if (state.anchor.classList.contains("wb-comment-mark")) state.anchor.setAttribute("aria-expanded", "false");
    wbPaintCommentMarks.ring(null);
    if (restoreFocus) {
      const mark = wbInstances.query(`.wb-comment-pin[data-comment-key="${state.key}"] .wb-comment-mark`);
      (mark || wbInstances.container())?.focus({ preventScroll: true });
    }
  }

  //: The file's surface: what other files call (L286).
  Object.assign(window, { wbTakesComments, wbItemComments, wbFindItem, wbTakesLink, wbItemLink, wbEditItemLink, wbPaintCommentMarks, wbOpenComments, wbCloseComments, wbTextLinks });
})();
