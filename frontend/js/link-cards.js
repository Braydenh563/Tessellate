// link-cards.js: what a link on a line of its own shows beyond its words (the owner, 2026-12-23: "can you render some links as like
// cards or smth cooler??"). Loaded when the first card is drawn (`linkCard`, markdown.js).
//
// **Nothing is asked of the web to draw one.** The picture, the site's own icon, the title and the words come from the notebook's
// own bookmark of that address, where the last save kept them; a link nobody saved says what kind of page it is, from its address
// alone, and offers Save, which is a person asking.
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
          for (const card of list) dress(card, url);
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
    //: The offer to save stands beside the card, so it waits for the frame that puts the card on the page.
    if (known.has(url)) return known.get(url) ? dress(card, url) : afterFrames(() => dress(card, url), 1);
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

  async function save(card, url, button) {
    button.disabled = true;
    try {
      const title = card.dataset.named ? card.querySelector(".link-card-title").textContent : "";
      const mark = await apiJson("/bookmarks", { method: "POST", body: JSON.stringify({ url, title }) });
      const now = (saved) => {
        known.set(url, saved);
        card.querySelector(".link-card-saved")?.remove();
        delete card.dataset.dressed;
        button.disabled = false;
        button.classList.toggle("hidden", Boolean(saved));
        if (saved) dress(card, url);
      };
      now(mark);
      offerUndo("Saved a link", "Saved to Bookmarks.",
        () => apiJson(`/bookmarks/${mark.id}`, { method: "DELETE" }).then(() => now(null)),
        () => apiJson(`/bookmarks/${mark.id}/restore`, { method: "POST" }).then(() => now(mark)));
    } catch (error) {
      button.disabled = false;
      toast(error.message, true);
    }
  }

  //: What the notebook's bookmark of this address adds, or the offer to make one. A label keeps its words only
  //: (whiteboard-label-rich.js takes the class away), so a card that lost it is left alone.
  //: Whoever drew the card hears that it may stand taller now (the document editor measures its lines again).
  const drawn = (card) => card.dispatchEvent(new Event("linkcard", { bubbles: true }));

  function dress(card, url) {
    if (!card.classList.contains("link-card") || card.dataset.dressed) return;
    const mark = known.get(url);
    const words = card.querySelector(".link-card-words");
    if (!mark) {
      if (!card.parentElement || card.closest(".link-card-row")) return;
      const row = el("div", "link-card-row");
      const button = smallButton("ph:bookmark-simple", "Save this link to Bookmarks", () => save(card, url, button));
      button.classList.add("quiet", "icon-only");
      card.replaceWith(row);
      row.append(card, button);
      return drawn(card);
    }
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
