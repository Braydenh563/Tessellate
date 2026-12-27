// capture-close.js: earlier notes like the one being written, under Save on the New note form. The words alone find them
// (`POST /entries/close`, search/kindred.py), so it works with no model on the computer. A press previews the note over
// the form, Link writes its [[name]] at the end of the note, and nothing above the list moves when it comes or goes.

(() => {
  const form = $("capture");
  const box = $("entry-content");
  const WAIT_MS = 900;
  const FEWEST_CHARS = 25; //: a few words match anything
  let timer = 0;
  let seq = 0;
  let asked = "";

  const list = document.createElement("div");
  list.className = "connection-group capture-close hidden";
  list.setAttribute("role", "group");
  const head = document.createElement("p");
  head.className = "connection-heading";
  head.id = "capture-close-heading";
  setLabel(head, "ph:clock-counter-clockwise Earlier notes like this one");
  list.setAttribute("aria-labelledby", head.id);
  const rows = document.createElement("div");
  rows.className = "connection-rows";
  list.append(head, rows);
  form.append(list);

  //: **A list below the fold says so beside Save** (a phone, a touch laptop). It takes no room of its own, so nothing
  //: moves while someone types, and it goes once the list is in view.
  const commit = form.querySelector(".capture-commit-row");
  const jump = document.createElement("button");
  jump.type = "button";
  jump.className = "ghost small capture-close-jump hidden";
  commit?.insertBefore(jump, $("entry-private"));
  jump.addEventListener("click", (event) => {
    list.scrollIntoView({ block: "center", behavior: reducedMotionWanted() ? "auto" : "smooth" });
    if (event.detail === 0) rows.querySelector("button")?.focus({ preventScroll: true });
  });
  const count = () => {
    const at = head.getBoundingClientRect();
    //: The commit row is stuck to the foot and covers what is behind it, so that much of the window does not count.
    const below = at.height > 0 && at.top > window.innerHeight - 96;
    const many = rows.children.length;
    jump.classList.toggle("hidden", !below || !many);
    if (!many) return;
    setLabel(jump, `ph:arrow-down ${many} earlier`);
    jump.title = jump.ariaLabel = "Go to the earlier notes";
  };
  new IntersectionObserver(count, { rootMargin: "0px 0px -96px 0px" }).observe(head); // as it is scrolled to and away

  //: A back-to-top arrow already up has not been scrolled past these rows, so it is asked to stand clear of them.
  function changed() {
    list.classList.toggle("hidden", !rows.children.length);
    count();
    if (document.querySelector(".scroll-top.visible")) ensureModule("navLate").then(() => liftScrollTop());
  }

  function day(iso) {
    const date = new Date(iso);
    const year = date.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" };
    return date.toLocaleDateString(undefined, { day: "numeric", month: "short", ...year });
  }

  async function preview(note, door, byKey) {
    const entry = await fullEntry(note.id).catch((error) => void toast(error.message, true));
    if (!entry || !door.isConnected) return;
    const start = entry.content.indexOf(note.snippet.replace(/…$/, ""));
    const said = { noteId: note.id, number: "", entry, title: note.title, terms: note.words, what: "note", cited: false, open: () => flashEntry(note.id) };
    openCitationPeek(door, start < 0 ? said : { ...said, start, end: start + note.snippet.length }, { pinned: true });
    citationPeekState.panel?.setAttribute("aria-label", `Preview of ${note.title}`);
    if (byKey) citationPeekState.panel?.querySelector(".citation-peek-preview")?.focus({ preventScroll: true }); // as from a citation's mark
  }

  function write(words, from, to) {
    (noteSurfaceIfAny(box) || box).setRangeText(words, from, to, "preserve");
    box.dispatchEvent(new Event("input", { bubbles: true })); // kept with the draft
  }

  function link(note, item) {
    const text = box.value;
    const words = `${!text || /\s$/.test(text) ? "" : " "}[[${note.link}]]`;
    write(words, text.length, text.length);
    asked = ""; //: asked again after an Undo, which puts the words back to the ones last asked about
    item.remove();
    changed();
    (noteSurfaceIfAny(box) || box).focus();
    //: Undo takes out those words wherever they are by then: more may have been written after them.
    const unlink = () => {
      const at = box.value.lastIndexOf(words);
      if (at >= 0) write("", at, at + words.length);
    };
    offerUndo("Linked a note", voiceLine("done", "Linked at the end of your note"), unlink, () => write(words, box.value.length, box.value.length));
  }

  function row(note) {
    const item = document.createElement("div");
    item.className = "capture-close-row";
    //: The sentence the two share, or what they share when that sentence is the title already.
    const said = note.title.startsWith(note.snippet.replace(/…$/, "")) ? note.reason : note.snippet;
    const cue = [day(note.written), said].filter(Boolean).join(" · ");
    const door = connectionRowEl("note", note.title, note.reason, cue, (event) => preview(note, door, event.detail === 0));
    item.append(door);
    const join = smallButton("ph:link Link", `Link “${note.title}” at the end of this note`, () => link(note, item));
    if (!note.link) {
      join.disabled = true;
      join.title = "Another note opens with the same words";
    }
    item.append(join);
    return item;
  }

  function draw(notes) {
    const key = notes.map((n) => n.id).join();
    if (list.dataset.shown === key && rows.children.length === notes.length) return;
    //: A list being read (its preview open, or a row in focus) stays as it is until that is done.
    if (list.contains(document.activeElement) || list.contains(citationPeekState.link)) return;
    list.dataset.shown = key;
    rows.replaceChildren(...notes.map(row));
    changed();
  }

  async function ask() {
    const title = $("entry-title").value.trim();
    const text = `${title ? `# ${title}\n\n` : ""}${box.value.trim()}`;
    if (text === asked) return;
    asked = text;
    const mine = ++seq;
    if (text.length < FEWEST_CHARS) return draw([]);
    const notes = await noteOffersAttach.ask("/entries/close", { content: text.slice(0, 200000) }, { silent: true }).catch(() => []);
    if (mine === seq) draw(notes);
  }

  function soon() {
    clearTimeout(timer);
    timer = setTimeout(ask, WAIT_MS);
  }

  box.addEventListener("input", soon); // the live editor sends it to the box alone: it does not bubble
  $("entry-title").addEventListener("input", soon);
  form.addEventListener("reset", () => {
    clearTimeout(timer);
    seq += 1;
    asked = "";
    draw([]);
  });
  soon();
})();
