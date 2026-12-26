// note-again.js: a note written again and again ("Kiln log 5" of nine), read as the run it is. One strip over the
// opened note: its place, its day, the rhythm, the ones before and after a press away, a line with every one on its
// day, and the next one started from the last. `GET /entries/{id}/again` (entry/again.py) finds them by name; a note
// of its own draws nothing. On the Timeline, the graph's note card and the Connections column, each with its own `turn`.

(() => {
  const DAY = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric" });
  const MONTH = new Intl.DateTimeFormat(undefined, { month: "short", year: "numeric" });
  const dayOf = (item) => DAY.format(parseServerTime(item.created_at));

  //: Quick note, holding the latest one's name and headings. Words already waiting in it are never written over; an
  //: untouched start is cleared as it closes, so it is not found there as a draft.
  async function writeNext(next) {
    if (!(await ensureModule("quickNote"))) return;
    openQuickNote();
    const box = $("quick-note-text");
    if (box.value.trim()) {
      toast("Quick note has unsaved words. Save or clear them, then write the next one.", "info");
      return;
    }
    const start = `# ${next.title}\n\n${next.body ? `${next.body}\n` : ""}`;
    box.value = start;
    const end = next.body ? start.indexOf("\n", start.indexOf(next.body)) : start.length;
    box.setSelectionRange(end < 0 ? start.length : end, end < 0 ? start.length : end);
    autoGrow(box);
    $("quick-note").addEventListener("close", () => box.value === start && (box.value = ""), { once: true });
  }

  //: The line's marks, each on its day; notes all of one day are spread evenly.
  function marksOf(items) {
    const times = items.map((item) => parseServerTime(item.created_at).getTime());
    const first = times[0];
    const span = times[times.length - 1] - first;
    return times.map((t, i) => (span > 36e5 ? (t - first) / span : i / Math.max(1, times.length - 1)));
  }

  const part = (tag, className) => Object.assign(document.createElement(tag), { className });

  function build(id, data, turn) {
    const strip = part("div", "note-again");
    strip.setAttribute("role", "group");
    const head = part("div", "note-again-head");
    const words = part("span", "note-again-words");
    const name = part("strong", "note-again-name");
    const facts = part("span", "note-again-facts");
    words.append(name, facts);
    const step = (glyph, label, by) => smallButton(glyph, label, () => go(at + by));
    const earlier = step("ph:caret-left", "Earlier", -1);
    const later = step("ph:caret-right", "Later", 1);
    const menu = kebabMenu([
      { label: "ph:pencil-line Write the next one", title: "With its name and headings", run: () => writeNext(data.next) },
      { label: "ph:graph Show them on the graph", title: "Light them on the map", run: () => showQueryOnGraph(data.items.map((item) => item.id)) },
      { label: "ph:list-magnifying-glass List them in Notes", title: "Find them by name in your notes", run: () => showNotesFilter(`title:"${data.label}"`) },
    ], `More for ${data.label}`);
    head.append(words, earlier, later, menu);

    const line = part("div", "note-again-line");
    line.setAttribute("aria-hidden", "true"); // the arrows are its keyboard and its words
    const ends = part("div", "note-again-ends");
    ends.setAttribute("aria-hidden", "true");
    strip.append(head, line, ends);

    let at = 0;
    let marks = [];

    const say = (i) => {
      const item = data.items[i];
      facts.textContent = [`${data.first + i} of ${data.count}`, dayOf(item), i === at ? data.rhythm : clipText(item.title, 60)].filter(Boolean).map((part) => part.replace(/ /g, "\u00a0")).join(" · "); // a fact never breaks in two
    };

    function draw() {
      at = Math.max(0, data.items.findIndex((item) => item.id === id));
      strip.setAttribute("aria-label", `Notes called ${data.label}`);
      name.textContent = data.label;
      name.title = data.label;
      say(at);
      earlier.disabled = at === 0;
      later.disabled = at === data.items.length - 1;
      const title = (i) => (data.items[i] ? `: ${dayOf(data.items[i])}` : "");
      earlier.title = `Earlier${title(at - 1)}`;
      later.title = `Later${title(at + 1)}`;
      line.replaceChildren(
        ...marks.map((x, i) => {
          const mark = part("i", "note-again-mark");
          mark.classList.toggle("is-here", i === at);
          mark.style.insetInlineStart = `${x * 100}%`;
          return mark;
        })
      );
    }

    function fill(answer) {
      data = answer;
      marks = marksOf(data.items);
      const months = [data.items[0], data.items[data.items.length - 1]].map((item) => MONTH.format(parseServerTime(item.created_at)));
      ends.replaceChildren(...(months[0] === months[1] ? months.slice(1) : months).map((text) => Object.assign(document.createElement("span"), { textContent: text })));
      draw();
    }

    //: Another one of the run, opened where this one stands. The pressed arrow keeps the focus unless it was the last way that way.
    async function go(i) {
      const item = data.items[i];
      if (!item || i === at) return;
      const pressed = document.activeElement;
      if ((await turn(item)) === false) return;
      show(item.id);
      const kept = pressed === earlier || pressed === later ? (pressed.disabled ? (pressed === earlier ? later : earlier) : pressed) : null;
      if (strip.isConnected) kept?.focus({ preventScroll: true });
      announce(facts.textContent);
    }

    function show(next) {
      id = next;
      draw();
      //: The far ends of a very long run are read as they are neared.
      const edge = (at === 0 && data.first > 1) || (at === data.items.length - 1 && data.first + at < data.count);
      if (edge) read(id).then((answer) => answer && id === next && fill(answer));
    }

    const near = (event) => {
      const box = line.getBoundingClientRect();
      let x = (event.clientX - box.left) / box.width;
      if (getComputedStyle(line).direction === "rtl") x = 1 - x;
      return marks.reduce((best, m, i) => (Math.abs(m - x) < Math.abs(marks[best] - x) ? i : best), 0);
    };
    const point = (i) => [...line.children].forEach((mark, n) => mark.classList.toggle("is-near", n === i));
    line.addEventListener("pointermove", (event) => {
      const i = near(event);
      say(i);
      point(i);
    });
    for (const gone of ["pointerleave", "pointercancel"]) line.addEventListener(gone, () => (say(at), point(-1)));
    line.addEventListener("click", (event) => {
      event.stopPropagation();
      go(near(event));
    });

    fill(data);
    if (data.since) strip.append(sinceLine(data.since));
    return Object.assign(strip, { again: { show, has: (other) => data.items.some((item) => item.id === other) } });
  }

  //: What this one changed from the one before, the earlier note a press away, beside (L-world-class-6700).
  function sinceLine(since) {
    const button = Object.assign(part("button", "small ghost note-again-since"), { type: "button", title: "Read it beside this one" });
    button.textContent = `Since ${since.title}: ${since.changes.join(", ")}`;
    button.addEventListener("click", () => openBeside("note", since.id));
    return button;
  }

  async function read(id) {
    const data = await apiJson(`/entries/${id}/again`, { silent: true }).catch(() => null);
    return data?.count || data?.since ? data : null;
  }

  //: The strip for a note, or null for a note of its own. `turn(item)` opens another of the run where this one stands;
  //: false from it keeps the strip as it is.
  async function noteAgain(id, turn) {
    const [data] = await Promise.all([read(id), lazyScript("/css/note-again-lazy.css")]);
    if (!data) return null;
    if (data.count) return build(id, data, turn);
    //: A pair is no run yet: the change alone.
    const strip = part("div", "note-again");
    strip.append(sinceLine(data.since));
    return Object.assign(strip, { again: { show: () => {}, has: () => false } });
  }

  Object.assign(window, { noteAgain });
})();
