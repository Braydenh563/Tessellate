// library-offers.js: what a short list could hold next, from the notebook itself (owner, 2026-12-22: "a little barren"):
// addresses in notes that are not bookmarks yet, people named often who are not contacts yet. Each says where it was
// read, with Add and Not now; Not now is remembered (`library_not_now`), and Undo takes it back. Nothing is made up and
// nothing is fetched: with nothing to offer there is no heading either. Lazy, with the Bookmarks and Contacts pages.

(() => {
  //: Past this many rows the list fills its page and the offers would only push it about.
  const FEW = 12;

  function row(base, offer, kind, redraw) {
    const said = kind.say(offer);
    const li = document.createElement("li");
    li.className = "library-offer";
    const words = document.createElement("div");
    words.className = "library-offer-words";
    const name = document.createElement("span");
    name.className = "library-offer-name";
    name.textContent = said.name;
    name.title = said.title || said.name;
    words.append(name);
    if (said.open) {
      const where = document.createElement("button");
      where.type = "button";
      where.className = "linklike library-offer-where";
      where.textContent = said.where;
      where.title = said.openTitle;
      where.addEventListener("click", said.open);
      words.append(where);
    } else words.append(Object.assign(document.createElement("span"), { className: "muted library-offer-where", textContent: said.where }));
    const add = smallButton("ph:plus Add", said.addTitle, async () => {
      add.disabled = true;
      await kind.add(offer).catch((error) => toast(error.message, true));
      add.disabled = false;
    });
    add.setAttribute("aria-label", said.addTitle);
    const send = (undo) => apiJson(`${base}/offers/not-now`, { method: "POST", body: JSON.stringify({ key: offer.key, undo }) }).then(redraw);
    const later = smallButton("Not now", "Do not suggest this again", async () => {
      try {
        await send(false);
      } catch (error) {
        return toast(error.message, true);
      }
      offerUndo("Set a suggestion aside", `${said.name} will not be suggested again.`, () => send(true), () => send(false));
    });
    later.classList.add("quiet");
    later.setAttribute("aria-label", `Not now: ${said.name}`);
    li.append(words, add, later);
    return li;
  }

  /** The offers under a list of `count` rows, or under its empty state. `kind`: `{ base, heading, say, add }`. */
  async function draw(section, count, kind) {
    const turn = (section.offerTurn = (section.offerTurn || 0) + 1);
    const body = count > FEW ? null : await apiJson(`${kind.base}/offers`, { silent: true }).catch(() => null);
    if (turn !== section.offerTurn) return;
    section.querySelector(".library-offers")?.remove();
    if (!body?.offers.length) return;
    const box = document.createElement("section");
    box.className = "library-offers";
    box.setAttribute("data-holds-notebook", "");
    const head = document.createElement("h3");
    head.textContent = kind.heading;
    const list = document.createElement("ul");
    list.append(...body.offers.map((offer) => row(kind.base, offer, kind, () => draw(section, count, kind))));
    box.append(head, list);
    (count ? section.querySelector(".beside-list") : section).append(box);
  }

  window.sidePane.offers = { draw };
})();
