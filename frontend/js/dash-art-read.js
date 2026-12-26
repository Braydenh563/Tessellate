// dash-art-read.js: what the larger constellation is read with: the panel a pressed star's note opens in, over the
// sky, the field that finds a star by name, the names said while nothing is pointed at, and the key. Classic script,
// wrapped; dash-art.js fetches it with dash-art-view.js, which puts the parts in place, as `window.dashArtStill.read`.

(() => {
  const still = window.dashArtStill;
  const day = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "long", year: "numeric" });
  const el = (tag, className, text = "") => Object.assign(document.createElement(tag), { className, textContent: text });
  //: From this width the panel stands beside the sky, and under it on anything narrower.
  const BESIDE_PX = 640;
  const LINKED_MOST = 6;

  //: The note's words under its title, which the panel has said already. A `[[link]]` is its name: the panel lists them.
  function artWords(content, title) {
    const lines = stripFrontmatter(content).trimStart().split("\n");
    if (plainText(lines[0]) === title) lines.shift();
    return wikiLinks.words(lines.join("\n").trim());
  }

  //: **A pressed star is read where it is.** It used to close the sky and leave for Notes, so a person could look at one
  //: note and had then to find their way back. The panel lies over the sky, which slides the star out from under it;
  //: the arrow keys and Previous and Next go on from star to star, and a second press opens the note in Notes.
  //: `sky` is the larger view's: `walk()` the stars that can be read, `show(star)` to bring one into view, `leave(id)` to
  //: open that note, `away(id)` to only close, `there(star)` whether it was written by the day shown, `home()` to focus the sky.
  function artReader(sky) {
    const texts = new Map();
    //: The linked notes that are up, by id.
    let listed = null;
    const panel = el("section", "art-read");
    panel.setAttribute("aria-label", "Note");
    panel.hidden = true;
    const about = el("p", "muted art-read-about");
    const title = el("h3", "art-read-title");
    title.setAttribute("aria-live", "polite");
    const words = el("div", "art-read-words");
    words.tabIndex = 0;
    words.setAttribute("role", "group");
    words.setAttribute("aria-label", "The note's text");
    //: A link in the text goes where it always does, which is under this window.
    words.addEventListener("click", (event) => event.target.closest("a[href^='#']") && sky.away(reader.star.note.id));
    const linked = el("div", "art-read-links");
    linked.setAttribute("role", "group");
    linked.setAttribute("aria-label", "Linked notes");
    const button = (label, name, run, plain) => Object.assign(smallButton(label, name, run, plain), { type: "button" });
    const shut = button("ph:x", "Close note", () => reader.away());
    const head = el("div", "art-read-head");
    head.append(about, button("ph:arrow-left", "Previous note", () => reader.step(-1)), button("ph:arrow-right", "Next note", () => reader.step(1)), shut);
    const foot = el("div", "art-read-foot");
    foot.append(button("Open note", "Open this note in Notes", () => sky.leave(reader.star.note.id), false));
    panel.append(head, title, words, linked, foot);

    async function fill({ note }) {
      const known = texts.has(note.id);
      if (!known) {
        words.replaceChildren();
        const { content } = (await apiJson(`/entries/${note.id}?open=1`).catch(() => null)) || {};
        if (typeof content === "string") texts.set(note.id, content);
      }
      if (reader.star?.note.id !== note.id) return;
      words.scrollTop = 0;
      const text = texts.has(note.id) ? artWords(texts.get(note.id), note.title) : null;
      if (text) renderMarkdown(words, text);
      else if (text === "") words.replaceChildren(el("p", "muted", "Only a title so far."));
      else words.replaceChildren(el("p", "muted", "This note's text didn't load."), button("ph:arrow-clockwise Try again", "Ask for the note again", () => (words.focus(), fill({ note }))));
    }

    const reader = {
      panel,
      star: null,
      //: A star pressed, or Enter on it: read, or opened when it is the one being read.
      press: (star) => (star === reader.star ? sky.leave(star.note.id) : reader.read(star)),
      read(star) {
        const { note } = star;
        reader.star = star;
        about.replaceChildren(categoryMark(star.cat), `${star.cat}, ${day.format(new Date(note.created_at))}`);
        title.textContent = note.title;
        panel.hidden = false;
        listed = null;
        reader.link();
        fill(star);
        sky.show();
      },
      //: The notes it is linked to, of those there were on the day shown.
      link() {
        const near = (reader.star?.near || []).filter(sky.there).slice(0, LINKED_MOST);
        const ids = near.map((other) => other.note.id).join();
        if (ids === listed) return;
        listed = ids;
        const had = linked.contains(document.activeElement);
        linked.replaceChildren(...near.map((other) => {
          const to = button("", "Read this note", () => reader.read(other));
          return Object.assign(to, { className: "ghost small art-read-link", textContent: other.note.title });
        }));
        linked.hidden = !near.length;
        if (had) sky.home();
      },
      step(by) {
        const stars = sky.walk();
        const at = stars.indexOf(reader.star);
        if (stars.length) reader.read(stars[at < 0 ? (by > 0 ? 0 : stars.length - 1) : (at + by + stars.length) % stars.length]);
      },
      //: Closed, if it was open: true when there was something to close.
      away() {
        if (!reader.star) return false;
        if (panel.contains(document.activeElement)) sky.home();
        reader.star = null;
        panel.hidden = true;
        sky.show();
        return true;
      },
      //: The sky was laid out again: the same note is another star.
      settle(stars) {
        if (reader.star) reader.star = stars.find((star) => star.note?.id === reader.star.note.id) ?? null;
        panel.hidden = !reader.star;
      },
      //: The part of the sky under the panel, for the camera to keep the star out of.
      cover() {
        if (!reader.star) return null;
        const beside = (panel.parentElement?.clientWidth ?? 0) >= BESIDE_PX;
        return { star: reader.star, right: beside ? panel.offsetWidth || 0 : 0, foot: beside ? 0 : panel.offsetHeight || 0 };
      },
    };
    return reader;
  }

  //: **A star found by name.** While there are words in the field the stars that have them are named and the others go
  //: faint; Enter reads the next of them. `sky.found()` is told of every change, `sky.stars()` are those that can be read.
  function artFinder(sky) {
    const box = el("div", "search-field art-find");
    const field = Object.assign(el("input", "search-field-input"), { type: "search", placeholder: "Find a note" });
    field.setAttribute("aria-label", "Find a note in this sky by its title");
    field.setAttribute("enterkeyhint", "search");
    const said = el("span", "muted art-found");
    said.setAttribute("role", "status");
    box.append(el("i", "ph ph-magnifying-glass search-field-icon"), field, said);
    //: Over the sky, which does not move for it: the sky holds titles, and only a big category's newest.
    const none = el("div", "art-none");
    none.hidden = true;
    none.append(
      el("p", "", "No star here has that name."),
      smallButton("ph:magnifying-glass Search all notes", "Look for these words in every note", () => sky.search(field.value.trim()))
    );
    let wanted = [];
    const finder = {
      box,
      none,
      get on() {
        return wanted.length > 0;
      },
      hit: (star) => {
        const name = star.note?.title.toLowerCase() ?? "";
        return wanted.every((word) => name.includes(word));
      },
      //: How bright a star is while a name is looked for.
      lit: (star) => (!wanted.length || finder.hit(star) ? 1 : 0.12),
      count() {
        const hits = finder.on ? sky.stars().filter(finder.hit).length : 0;
        said.textContent = finder.on ? (hits ? String(hits) : "None") : "";
        said.title = finder.on ? nounCount(hits, "note") : "";
        none.hidden = !finder.on || hits > 0;
      },
      clear() {
        if (!field.value) return false;
        field.value = "";
        look();
        return true;
      },
    };
    const look = () => {
      wanted = field.value.toLowerCase().split(/\s+/).filter(Boolean);
      sky.found();
      finder.count();
    };
    field.addEventListener("input", look);
    field.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || !finder.on) return;
      event.preventDefault();
      sky.next(event.shiftKey ? -1 : 1);
    });
    return finder;
  }

  //: The names said while nobody points at anything, so a phone's sky and a first look have some: this week's notes,
  //: the most linked of each category (its longest, where none is linked), then the most linked of all while there is
  //: room. The rest are named near the pointer.
  const REST_FRESH = 8;
  const REST_MOST = 32;
  function artResting(stars) {
    const fresh = stars.filter((star) => star.fresh).sort((a, b) => b.note.created_at.localeCompare(a.note.created_at)).slice(0, REST_FRESH);
    const linked = [...stars].sort((a, b) => b.near.length - a.near.length || b.size - a.size);
    const lead = new Map();
    for (const star of linked) if (!lead.has(star.cat)) lead.set(star.cat, star);
    const first = new Set([...fresh, ...lead.values()]);
    return [...new Set([...first, ...linked])].slice(0, REST_MOST).map((star) => ({ star, part: 0.8, over: first.has(star) }));
  }

  //: The key: what a star's size, light and lines say, and only of what is in the sky that is up.
  function artKey() {
    const list = el("ul", "muted art-key");
    list.setAttribute("aria-label", "Key");
    const row = (mark, words) => {
      const item = el("li", "");
      item.append(el("i", `art-key-mark is-${mark}`), words);
      return item;
    };
    return {
      list,
      read(stars, dusty) {
        list.replaceChildren(
          row("long", "Bigger is longer"),
          row("new", "Brighter is newer"),
          ...(stars.some((star) => star.fresh) ? [row("week", "This week")] : []),
          ...(stars.some((star) => star.links.length || star.far.length) ? [row("link", "Linked notes")] : []),
          ...(dusty ? [row("dust", "Older notes")] : [])
        );
      },
    };
  }

  still.read = { el, day, reader: artReader, finder: artFinder, resting: artResting, key: artKey };
})();
