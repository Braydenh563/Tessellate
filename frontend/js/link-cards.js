// link-cards.js: what a link on a line of its own shows beyond its words (the owner, 2026-12-23: "can you render some links as like
// cards or smth cooler??"). Loaded when the first card is drawn (`linkCard`, markdown.js).
//
// **Nothing is asked of the web to draw one.** The picture, the site's own icon, the title and the words come from the notebook's
// own bookmark of that address, where the last save kept them; a link nobody saved says what kind of page it is, from its address
// alone, and offers Save and Get preview, which are a person asking. Only the second goes online: the server reads the page once
// (`preview_link`, routes_bookmarks.py) and keeps its title and picture on the bookmark.
(() => {
  //: What an address says about itself: the last part's extension first, then the site. `[pattern, icon, word]`.
  const BY_FILE = [
    [/\.pdf$/i, "ph:file-pdf", "PDF"],
    [{ test: (path) => isPictureName(path) }, "ph:image", "Picture"],
    [/\.(?:mp4|webm|mov|mkv)$/i, "ph:video-camera", "Video"],
    [/\.(?:mp3|m4a|wav|ogg|flac)$/i, "ph:music-notes", "Audio"],
    [/\.(?:zip|7z|tar|gz|rar)$/i, "ph:file-zip", "Archive"],
    [/\.(?:docx?|odt|rtf|txt|md)$/i, "ph:file-text", "Document"],
    [/\.(?:xlsx?|csv|ods)$/i, "ph:table", "Table"],
    [/\.(?:pptx?|odp|key)$/i, "ph:presentation-chart", "Slides"],
  ];
  const BY_SITE = [
    [/(?:^|\.)(?:youtube\.com|youtu\.be|vimeo\.com|twitch\.tv)$/i, "ph:play-circle", "Video"],
    [/(?:^|\.)(?:github\.com|gitlab\.com|codeberg\.org|bitbucket\.org)$/i, "ph:code", "Code"],
    [/(?:^|\.)(?:spotify\.com|soundcloud\.com|bandcamp\.com|music\.apple\.com)$/i, "ph:music-notes", "Music"],
    [/(?:^|\.)(?:arxiv\.org|doi\.org|pubmed\.ncbi\.nlm\.nih\.gov|scholar\.google\.[a-z.]+)$/i, "ph:graduation-cap", "Paper"],
    [/(?:^|\.)wikipedia\.org$/i, "ph:book-open", "Article"],
    [/(?:^|\.)(?:openstreetmap\.org|maps\.apple\.com|maps\.google\.[a-z.]+|maps\.app\.goo\.gl)$/i, "ph:map-pin", "Map"],
    [/(?:^|\.)(?:reddit\.com|stackoverflow\.com|stackexchange\.com|news\.ycombinator\.com)$/i, "ph:chats-circle", "Discussion"],
  ];

  function kindOf(url) {
    let at;
    try {
      at = new URL(url);
    } catch {
      return ["ph:globe", ""];
    }
    if (/^(?:www\.)?google\.[a-z.]+$/i.test(at.hostname) && at.pathname.startsWith("/maps")) return ["ph:map-pin", "Map"];
    const row = BY_FILE.find(([pattern]) => pattern.test(at.pathname)) || BY_SITE.find(([pattern]) => pattern.test(at.hostname));
    return row ? row.slice(1) : ["ph:globe", ""];
  }

  //: A last part that names every page of its site ("watch", "index.html") names none of them.
  const ANY_PAGE = /^(?:watch|view|item|index|details?|page|p|s|v)(?:\.\w+)?$/i;

  const el = (tag, className, ...kids) => {
    const node = document.createElement(tag);
    node.className = className;
    node.append(...kids);
    return node;
  };

  //: address -> its bookmark, or null when it is known to be unsaved. Kept for half a minute, so an answer drawn again as it
  //: arrives asks once and a bookmark changed in the Library shows the next time a note is opened.
  const KEEP_MS = 30_000;
  const known = new Map();
  let keptUntil = 0;
  let waiting = new Map();

  function lookUp() {
    const cards = waiting;
    waiting = new Map();
    apiJson("/bookmarks/known", { method: "POST", silent: true, readOnly: true, body: JSON.stringify({ urls: [...cards.keys()] }) })
      .then(({ saved }) => {
        for (const [url, list] of cards) {
          known.set(url, saved[url] || null);
          for (const card of list) show(card, url);
        }
      })
      //: The card is whole without it: the words and the site were drawn from the address.
      .catch(() => {});
  }

  function askFor(card, url) {
    if (performance.now() > keptUntil) {
      known.clear();
      keptUntil = performance.now() + KEEP_MS;
    }
    if (known.has(url)) return show(card, url);
    if (!waiting.size) afterFrames(lookUp, 1);
    waiting.set(url, [...(waiting.get(url) || []), card]);
  }

  //: A picture that will not load leaves the card as it was without one.
  function picture(src, className, instead) {
    const img = el("img", className);
    img.alt = "";
    img.decoding = "async";
    img.addEventListener("error", () => (instead ? img.replaceWith(instead) : img.remove()));
    img.src = src;
    return img;
  }

  //: The notebook now holds `saved` of this address (null: nothing), and every card of it on the page says so.
  function now(url, saved, card = null) {
    known.set(url, saved);
    for (const one of document.querySelectorAll(".link-card")) {
      if (one.dataset.url !== url) continue;
      undress(one, url);
      show(one, url);
    }
    //: The button just pressed is gone: the card it stood beside takes the focus it left.
    if (card && document.activeElement === document.body) card.focus({ preventScroll: true });
  }

  const named = (card) => (card.dataset.named ? card.querySelector(".link-card-title").textContent : "");
  const bin = (mark) => apiJson(`/bookmarks/${mark.id}`, { method: "DELETE" });
  const strip = (mark) => apiJson(`/bookmarks/${mark.id}/preview`, { method: "DELETE" });
  const putBack = (mark, kept) => apiJson(`/bookmarks/${mark.id}/preview`, { method: "PUT", body: JSON.stringify(kept) });
  const rename = (mark, title) => apiJson(`/bookmarks/${mark.id}`, { method: "PUT", body: JSON.stringify({ title }) });
  const unbin = (mark) => apiJson(`/bin/bookmark/${mark.id}/restore`, { method: "POST" });

  async function save(card, url, button) {
    button.disabled = true;
    try {
      const mark = await apiJson("/bookmarks", { method: "POST", body: JSON.stringify({ url, title: named(card) }) });
      now(url, mark, card);
      offerUndo("Saved a link", "Saved to Bookmarks.", () => bin(mark).then(() => now(url, null)), () => unbin(mark).then(() => now(url, mark)));
    } catch (error) {
      button.disabled = false;
      toast(error.message, true);
    }
  }

  //: Whether the words round this card are private: its note, the open document, the box it is written in, the chat or the space.
  async function isPrivate(card) {
    if (chatConv.private && card.closest("#tab-chat")) return true;
    if (spacesCache.find((space) => space.id === activeSpaceId())?.is_private) return true;
    if (!(await ensureModule("selectionPopup"))) return true;
    const box = card.closest("#tab-documents") ? "doc-content" : editorSurfaceFor(card)?.id;
    return mayAskAbout.words([noteIdOf(card), mayAskAbout.box(box)]);
  }

  //: **The one press here that goes online** (the owner, 2026-12-23). A private note's link is asked about first, by name.
  async function preview(card, url, button = null) {
    const site = sourceHost(url);
    if ((await isPrivate(card)) && !(await confirmDialog(
      `Get a preview from ${site}?\n\nThis link is in private words. ${site} will be contacted, so it learns that someone here opened this address. What it sends back is kept in Bookmarks, which is not private.`,
      { confirmLabel: "Get preview", danger: false },
    ))) return;
    const before = known.get(url);
    setBusy(button, true);
    try {
      const { bookmark: mark, made } = await apiJson("/bookmarks/preview", { method: "POST", body: JSON.stringify({ url, title: named(card) }) });
      now(url, mark, card);
      let went = null;
      offerUndo("Got a link's preview", "Preview kept in Bookmarks. It shows without the web from now on.",
        async () => {
          if (made) return void (await bin(mark), now(url, null));
          went = await strip(mark);
          //: The page's name goes too, when the link had none of its own.
          now(url, before && before.title !== mark.title ? await rename(mark, before.title) : went.bookmark);
        },
        async () => {
          if (made) await unbin(mark);
          else await putBack(mark, went.kept), await rename(mark, mark.title);
          now(url, mark);
        });
    } catch (error) {
      if (error.status === 403) toastAction(error.message, "Open Settings", () => openSettingsModal("websearch"));
      else toast(error.message, true);
    } finally {
      setBusy(button, false);
    }
  }

  async function removePreview(url, mark) {
    try {
      const { bookmark, kept } = await strip(mark);
      now(url, bookmark);
      offerUndo("Removed a link's preview", "Preview removed. The link is still in Bookmarks.",
        () => putBack(mark, kept).then(() => now(url, mark)), () => strip(mark).then(() => now(url, bookmark)));
    } catch (error) {
      toast(error.message, true);
    }
  }

  const previewed = (mark) => Boolean(mark && (mark.picture || mark.favicon || mark.excerpt || mark.has_text));
  //: A file is not a page with a title and a picture to offer.
  const isPage = (url) => /^https?:/i.test(url) && !BY_FILE.some(([pattern]) => pattern.test(new URL(url).pathname));

  //: The same acts in the link's own menu (a right-click, a hold, Shift and F10), where a preview is also taken away.
  linkCard.menu = (card) => {
    const url = card.dataset.url;
    const mark = known.get(url);
    if (!url || !isPage(url)) return [];
    if (!previewed(mark)) return [{ label: "ph:image Get preview", title: `Contacts ${sourceHost(url)} once`, run: () => preview(card, url) }];
    return [{
      label: "ph:image-broken Remove preview", title: "The link and its name stay",
      run: () => removePreview(url, mark),
    }];
  };

  //: What the notebook's bookmark of this address adds, or the offer to make one. A label keeps its words only
  //: (whiteboard-label-rich.js takes the class away), so a card that lost it is left alone.
  //: Whoever drew the card hears that it may stand taller now (the document editor measures its lines again).
  const drawn = (card) => card.dispatchEvent(new Event("linkcard", { bubbles: true }));

  function show(card, url) {
    dress(card, url);
    //: The offers stand beside the card, so they wait for the frame that puts the card on the page.
    if (card.parentElement) offer(card, url);
    else afterFrames(() => offer(card, url), 1);
  }

  function offer(card, url) {
    if (!card.classList.contains("link-card") || !card.parentElement) return;
    const mark = known.get(url);
    const offers = [];
    const add = (icon, title, run) => {
      const button = smallButton(icon, title, () => run(card, url, button));
      button.classList.add("quiet", "icon-only");
      offers.push(button);
    };
    if (isPage(url) && !previewed(mark)) add("ph:image", `Get preview: contacts ${sourceHost(url)} once`, preview);
    if (!mark) add("ph:bookmark-simple", "Save this link to Bookmarks", save);
    let row = card.closest(".link-card-row");
    if (!row && !offers.length) return;
    if (!row) {
      row = el("div", "link-card-row");
      card.replaceWith(row);
    }
    row.replaceChildren(card, ...offers);
    drawn(card);
  }

  function undress(card, url) {
    for (const part of card.querySelectorAll(".link-card-saved, .link-card-about, .link-card-picture")) part.remove();
    card.querySelector(".link-card-title").textContent = card.dataset.bare;
    setLabel(card.querySelector(".link-card-mark"), kindOf(url)[0]);
    delete card.dataset.dressed;
  }

  function dress(card, url) {
    const mark = known.get(url);
    if (!mark || !card.classList.contains("link-card") || card.dataset.dressed) return;
    const words = card.querySelector(".link-card-words");
    card.dataset.dressed = "1";
    const title = card.querySelector(".link-card-title");
    if (!card.dataset.named && mark.title) title.textContent = mark.title;
    const about = mark.note || mark.excerpt;
    if (about) title.after(el("span", "link-card-about", about));
    const tile = card.querySelector(".link-card-mark");
    if (mark.favicon) tile.replaceChildren(picture(mark.favicon, "", tile.firstElementChild));
    if (mark.picture) card.append(picture(mark.picture, "link-card-picture"));
    words.lastElementChild.append(el("span", "link-card-saved", "Saved"));
    drawn(card);
  }

  //: The card `linkCard` made, given its mark and its kind at once (from the address), then what the notebook knows of it.
  linkCard.fill = (card, url, text) => {
    if (!card.classList.contains("link-card") || card.querySelector(".link-card-mark")) return card;
    const [icon, word] = kindOf(url);
    if (text) card.dataset.named = "1";
    else if (ANY_PAGE.test(linkCardPath(url))) card.querySelector(".link-card-title").textContent = `${word || "Page"} on ${sourceHost(url)}`;
    card.dataset.url = url;
    card.dataset.bare = card.querySelector(".link-card-title").textContent;
    const words = el("span", "link-card-words", ...card.childNodes);
    const host = words.querySelector(".link-card-host");
    host.replaceChildren(el("span", "", sourceHost(url) || url), ...(word ? [el("span", "", word)] : []));
    const mark = el("span", "link-card-mark");
    setLabel(mark, icon);
    card.append(mark, words);
    drawn(card);
    askFor(card, url);
    return card;
  };
})();
