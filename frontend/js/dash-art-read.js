// dash-art-read.js: what the larger constellation is read with: the panel a pressed star's note opens in, over the
// sky, the field that finds a star by name, the names said while nothing is pointed at, and the key. Classic script,
// wrapped; dash-art.js fetches it with dash-art-view.js, which puts the parts in place, as `window.dashArtStill.read`.

(() => {
  const still = window.dashArtStill;
  const day = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "long", year: "numeric" });
  const el = (tag, className, text = "") => Object.assign(document.createElement(tag), { className, textContent: text });
  //: From this width the panel stands beside the sky, and under it on anything narrower.
  const BESIDE_PX = 640;

  //: The panel's own parts, empty: the note over what it is linked to, and at the foot where in the sky it is.
  function artPanel(button, ways) {
    const panel = el("section", "art-read");
    panel.setAttribute("aria-label", "Note");
    panel.hidden = true;
    const about = el("p", "muted art-read-about");
    const title = el("h3", "art-read-title");
    title.setAttribute("aria-live", "polite");
    const text = el("div", "art-read-words");
    text.tabIndex = 0;
    text.setAttribute("role", "group");
    text.setAttribute("aria-label", "The note's text");
    const said = el("h4", "art-read-more");
    const list = el("ul", "art-read-list");
    list.setAttribute("aria-label", "Linked notes");
    //: The note and what it is linked to, scrolled as one. How many it is linked to stands at the foot of what is seen
    //: until its list is reached, and is the way down to all of it: on a phone the list was under the fold and nothing said so.
    const page = el("div", "art-read-page");
    const down = Object.assign(button("ph:caret-down", "Show the linked notes", () => list.scrollIntoView({ block: "nearest", behavior: "auto" })), { className: "ghost small art-read-down" });
    const many = el("span", "art-read-linked");
    //: Its words are its name.
    down.removeAttribute("aria-label");
    down.replaceChildren(many, el("i", "ph ph-caret-down"));
    said.append(down);
    page.append(title, text, said, list);
    //: By its foot, not its share: a list longer than the panel is never all in view.
    const below = ({ isIntersecting, intersectionRect, boundingClientRect }) => !isIntersecting || intersectionRect.bottom < boundingClientRect.bottom - 8;
    new IntersectionObserver((told) => page.classList.toggle("is-more", below(told.at(-1))), { root: page, threshold: Array.from({ length: 41 }, (_, i) => i / 40) }).observe(list);
    const back = button("ph:arrow-u-up-left Back", "", ways.back);
    back.classList.add("art-read-back");
    const head = el("div", "art-read-head");
    head.append(back, about, button("ph:x", "Close note (Esc)", ways.close));
    const which = el("span", "muted art-read-which");
    const steps = el("div", "art-read-steps");
    steps.setAttribute("role", "group");
    steps.setAttribute("aria-label", "Step through the notes");
    steps.append(button("ph:arrow-left", "Previous note (Left arrow)", () => ways.step(-1)), which, button("ph:arrow-right", "Next note (Right arrow)", () => ways.step(1)));
    const foot = el("div", "art-read-foot");
    foot.append(steps, button("Open note", "Open this note in Notes", ways.open, false));
    panel.append(head, page, foot);
    return { panel, page, about, title, text, said, many, list, back, which };
  }

  //: **A pressed star is read where it is.** It used to close the sky and leave for Notes, so a person could look at one
  //: note and had then to find their way back. The panel stands beside the sky, which frames the star with all it is
  //: linked to in what is left; a second press opens the note in Notes. Its foot says what the arrows go through, and
  //: a linked note followed has a way back (L-ui-modernisation-8505: neither was said, and there was none).
  //: `sky` is the larger view's: `walk()` the stars that can be read, `show(star)` to bring one into view, `leave(id)` to
  //: open that note, `away(id)` to only close, `there(star)` whether it was written by the day shown, `home()` to focus
  //: the sky, `point(star)` to ring one in it, `among(star)` which of how many it is, `star(id)` a note's, if it has one.
  function artReader(sky) {
    const whole = new Map();
    //: The linked notes that are up, by id; and the notes left by following one, last first out.
    let listed = null;
    let trail = [];
    const button = (label, name, run, plain) => Object.assign(smallButton(label, name, run, plain), { type: "button" });
    const { panel, page, about, title, text, said, many, list, back, which } = artPanel(button, {
      back: () => reader.back(),
      close: () => reader.away(),
      step: (by) => reader.step(by),
      open: () => sky.leave(reader.star.note.id),
    });
    //: A link to a note that has a star is read here; any other goes where it always does, which is under this window.
    text.addEventListener("click", (event) => {
      const link = event.target.closest("a[href^='#'], .wiki-link");
      if (!link) return;
      const named = link.dataset.wiki && resolveWikiTarget(link.dataset.wiki);
      const star = named?.kind === "note" ? sky.star(named.entry.id) : null;
      if (!star) return sky.away(reader.star.note.id);
      event.preventDefault();
      event.stopPropagation();
      reader.follow(star);
    }, true);

    //: **What the note's own card draws**, by the card's own renderer (L-ui-modernisation-8504): a sketch, pictures,
    //: files, recordings, tables and embeds, not its words alone.
    async function fill({ note }) {
      if (!whole.has(note.id)) {
        text.replaceChildren();
        const [entry] = await Promise.all([apiJson(`/entries/${note.id}?open=1`).catch(() => null), ensureModule("entryCard")]);
        if (typeof entry?.content === "string") whole.set(note.id, entry);
      }
      if (reader.star?.note.id !== note.id) return;
      page.scrollTop = 0;
      const entry = whole.get(note.id);
      if (!entry) return text.replaceChildren(el("p", "muted", "This note didn't load."), button("ph:arrow-clockwise Try again", "Ask for the note again", () => (text.focus(), fill({ note }))));
      if (!noteCardBody(text, entry, note.title)) text.replaceChildren(el("p", "muted", "Only a title so far."));
    }

    function read(star) {
      const { note } = star;
      reader.star = star;
      about.replaceChildren(categoryMark(star.cat), el("span", "", `${star.cat}, ${day.format(new Date(note.created_at))}`));
      title.textContent = note.title;
      panel.hidden = false;
      const from = trail.at(-1);
      back.hidden = !from;
      if (from) back.title = `Back to ${from.title}`;
      listed = null;
      reader.link();
      fill(star);
      sky.show();
    }

    const reader = {
      panel,
      star: null,
      //: A star pressed, or Enter on it: read, or opened when it is the one being read.
      press(star) {
        if (star === reader.star) sky.leave(star.note.id);
        else if (reader.star?.near.includes(star)) reader.follow(star);
        else reader.read(star);
      },
      read(star) {
        trail = [];
        read(star);
      },
      follow(star) {
        if (reader.star) trail.push(reader.star.note);
        read(star);
      },
      //: To the note this one was followed from: true when there was one to go to.
      back() {
        const had = back === document.activeElement;
        const star = trail.length ? sky.star(trail.pop().id) : null;
        if (!star) return false;
        read(star);
        if (had && back.hidden) sky.home();
        return true;
      },
      //: Where a linked note that is out of view is named: at the edge its line leaves by, and pressed there too.
      leaves: (star) => (star !== reader.star && reader.reads(star) ? sky.leaves(reader.star, star) : null),
      //: The note that is read or one it is linked to.
      reads: (star) => star === reader.star || Boolean(reader.star?.near.includes(star)),
      //: The notes it is linked to, of those there were on the day shown.
      near: () => (reader.star?.near || []).filter(sky.there),
      link() {
        which.textContent = reader.star ? sky.among(reader.star) : "";
        const near = reader.near();
        const ids = near.map((other) => other.note.id).join();
        if (ids === listed) return;
        listed = ids;
        const had = list.contains(document.activeElement);
        many.textContent = nounCount(near.length, "linked note");
        list.replaceChildren(...near.map((other) => {
          const to = button("", "", () => reader.follow(other));
          to.className = "ghost small art-read-link";
          to.star = other;
          to.replaceChildren(categoryMark(other.cat), el("span", "", other.note.title));
          //: Pointed at here, it is ringed there.
          for (const type of ["pointerenter", "focus"]) to.addEventListener(type, () => sky.point(other));
          for (const type of ["pointerleave", "blur"]) to.addEventListener(type, () => sky.point(null));
          const item = document.createElement("li");
          item.append(to);
          return item;
        }));
        said.hidden = list.hidden = !near.length;
        if (had) sky.home();
      },
      //: And pointed at there, it is lit here.
      lit(star) {
        for (const { children: [to] } of list.children) to.classList.toggle("is-lit", to.star === star);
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
        sky.point(null);
        trail = [];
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
      //: The part of the sky under the panel, and what is to be seen beside it.
      cover() {
        if (!reader.star) return null;
        const beside = (panel.parentElement?.clientWidth ?? 0) >= BESIDE_PX;
        return { star: reader.star, near: reader.near(), right: beside ? panel.offsetWidth || 0 : 0, foot: beside ? 0 : panel.offsetHeight || 0 };
      },
    };
    return reader;
  }

  //: **A star found by name.** While there are words in the field the stars that have them are named and the others go
  //: faint; Enter reads the next of them. `sky.found()` is told of every change, `sky.stars()` are those that can be read,
  //: `sky.past()` whether the sky is shown as it was.
  function artFinder(sky) {
    const box = el("div", "search-field art-find");
    const field = Object.assign(el("input", "search-field-input"), { type: "search", placeholder: "Find a note" });
    field.setAttribute("aria-label", "Find a note in this sky by its title");
    field.setAttribute("enterkeyhint", "search");
    const said = el("span", "muted art-found");
    said.setAttribute("role", "status");
    //: Its own, there as long as the words are: the browser's goes with the focus, and a search nothing showed kept the
    //: sky faint.
    const wipe = Object.assign(smallButton("ph:x", "Clear the search (Esc)", () => (finder.clear(), field.focus())), { type: "button", hidden: true });
    wipe.classList.add("art-find-clear");
    box.append(el("i", "ph ph-magnifying-glass search-field-icon"), field, said, wipe);
    //: Over the sky, which does not move for it: the sky holds titles, and only a big category's newest.
    const none = el("div", "art-none");
    none.hidden = true;
    const nobody = el("p", "");
    none.append(
      nobody,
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
      lit: (star) => (!wanted.length || finder.hit(star) ? 1 : 0.3),
      count() {
        const hits = finder.on ? sky.stars().filter(finder.hit).length : 0;
        said.textContent = finder.on ? (hits ? String(hits) : "None") : "";
        said.title = finder.on ? nounCount(hits, "note") : "";
        none.hidden = !finder.on || hits > 0;
        nobody.textContent = sky.past() ? "No star had that name on this day." : "No star here has that name.";
      },
      focus() {
        field.focus();
        field.select();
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
      wipe.hidden = !field.value;
      box.classList.toggle("is-on", finder.on);
      sky.found();
      finder.count();
    };
    field.addEventListener("input", look);
    field.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || !finder.on) return;
      event.preventDefault();
      //: A finger's keyboard lies over the note it has just found.
      if (window.matchMedia("(pointer: coarse)").matches) field.blur();
      sky.next(event.shiftKey ? -1 : 1);
    });
    return finder;
  }

  //: The names said while nobody points at anything, so a phone's sky and a first look have some: this week's notes,
  //: the most linked of each category (its longest, where none is linked), then the most linked of all while there is
  //: room. The rest are named near the pointer, and as the view comes closer to them.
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

  //: The key: what a star's size, light and lines say, and only of what is in the sky that is up. Behind a button at the
  //: foot, over the sky while it is open: in the row it stood between a person and the days, saying what they had read.
  function artKey() {
    const list = el("ul", "art-key");
    list.id = "art-key";
    list.hidden = true;
    list.setAttribute("aria-label", "Key");
    const open = Object.assign(smallButton("ph:list-magnifying-glass Key", "What the stars and lines say", () => key.show(list.hidden)), { type: "button" });
    open.setAttribute("aria-expanded", "false");
    open.setAttribute("aria-controls", list.id);
    const row = (mark, words) => {
      const item = el("li", "");
      item.append(el("i", `art-key-mark is-${mark}`), words);
      return item;
    };
    //: The one of them a person asks first, said without a press.
    const line = el("span", "muted art-line-said", "A line is a link");
    line.hidden = true;
    const key = {
      list,
      open,
      line,
      //: True when it changed, so Escape knows it closed something.
      show(up) {
        if (list.hidden === !up) return false;
        list.hidden = !up;
        open.setAttribute("aria-expanded", String(up));
        return true;
      },
      read(stars, dusty) {
        const linked = stars.some((star) => star.links.length || star.far.length);
        line.hidden = !linked;
        list.replaceChildren(
          row("long", "Bigger is a longer note"),
          row("new", "Brighter is a newer note"),
          ...(stars.some((star) => star.fresh) ? [row("week", "A ring is this week's")] : []),
          ...(linked ? [row("link", "A line is a link")] : []),
          ...(dusty ? [row("dust", "Dust is older notes")] : [])
        );
      },
    };
    return key;
  }

  still.read = { el, day, reader: artReader, finder: artFinder, resting: artResting, key: artKey };
})();
