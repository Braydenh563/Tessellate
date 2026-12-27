// promises-view.js: Notes, Promises, what you owe people and what they owe you,
// over `/promises`. The server reads them out of the notes' plain sentences
// (`ai/promises.py`), so a row here is a sentence there: nothing is stored but
// the person's own word on one (done, set aside, open again).
//
// Lazy (lazy-entries.js `LAZY_MODULES.promisesView`), like Goals and Tasks: nothing here
// runs until the Promises sub-tab is shown, which fires `promises:show`.

(() => {
  const view = { state: "open", person: "", ready: false, seq: 0, reply: null, shown: 0, later: false };
  const PAGE = 50; // of each column; "Show more" adds another
  const MOST = 500; // what one request may ask for

  //: The two columns: the heading, and the line one with nothing in it says.
  const SIDES = [
    ["mine", "ph-hand-heart", "You owe", { open: "You are square with everyone.", quiet: "Nothing of yours has gone quiet.", settled: "Nothing of yours has been settled yet.", dropped: "Nothing of yours is set aside." }],
    ["theirs", "ph-hourglass", "Owed to you", { open: "Nobody owes you anything.", quiet: "Nothing you are owed has gone quiet.", settled: "Nothing you were owed has been settled yet.", dropped: "Nothing you were owed is set aside." }],
  ];

  //: Glyph, heading, sentence per state, for a list with nothing in it at all.
  const EMPTY = {
    open: ["ph-handshake", "No open promises", "Write one the way you would say it: “I told Lena I'd send her the photos”, or “Waiting on Tom for the budget”."],
    quiet: ["ph-moon", "Nothing has gone quiet", "A promise nobody has mentioned for two months waits here."],
    settled: ["ph-check-circle", "Nothing settled yet", "When a later note says it happened, the promise moves here with that sentence."],
    dropped: ["ph-minus-circle", "Nothing set aside", "A row that is not a promise, or no longer one, is kept here."],
  };

  const SAID = { done: "Marked it done.", dropped: "Set it aside.", open: "Opened it again." };
  const LABEL = { done: "Marked a promise done", dropped: "Set a promise aside", open: "Opened a promise again" };

  const part = (tag, className, text = "") => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };
  const glyph = (name) => {
    const icon = part("i", `ph ${name} ph-lead`);
    icon.setAttribute("aria-hidden", "true");
    return icon;
  };

  function dayWords(iso) {
    const when = iso ? new Date(iso.length === 10 ? `${iso}T00:00:00` : iso) : null;
    if (!when || Number.isNaN(when.getTime())) return "";
    const year = when.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" };
    return when.toLocaleDateString(undefined, { day: "numeric", month: "short", ...year });
  }

  //: What puts a promise back the way it was before `next` was said about it. One that a tick had settled is ticked
  //: again; one that a note had settled only needs the word taken back.
  function backFrom(item, next) {
    if (next !== "open") return "open";
    if (item.state === "dropped") return "dropped";
    return item.settled?.by === "note" ? "clear" : "done";
  }

  async function say(item, next) {
    const send = (state) => apiJson(`/promises/${item.id}`, { method: "POST", body: JSON.stringify({ state }) });
    const at = rows().findIndex((row) => row.dataset.id === item.id);
    const back = backFrom(item, next);
    try {
      await send(next);
    } catch (error) {
      toast(error.message || voiceLine("failed", "change that promise"), true);
      return load();
    }
    const back_to = () => focusBack(rows(), item.id, "input, button");
    offerUndo(LABEL[next], SAID[next], () => send(back).then(() => load()).then(back_to), () => send(next).then(() => load()));
    await load();
    //: The row left the list: the one that took its place has the focus, else the filter that says what is shown.
    const left = rows();
    (left[Math.min(Math.max(at, 0), left.length - 1)]?.querySelector("input, button") || $("promises-state").closest(".select-shell")?.querySelector(".select-opener"))?.focus();
  }

  const rows = () => [...$("promises-sides").querySelectorAll(".promise-row")];

  //: Undo brings the row back, and the focus with it (the toast that was pressed is gone); not out of a field or a dialog.
  function focusBack(list, id, control) {
    const held = document.activeElement;
    if (!held || held === document.body || held.closest(".toast")) list.find((row) => row.dataset.id === id)?.querySelector(control)?.focus();
  }

  //: What a reminder about it says: the thing itself when it is mine, who to ask when it is theirs.
  function reminderWords(item) {
    const what = item.what.charAt(0).toLowerCase() + item.what.slice(1);
    return item.side === "mine" ? `${item.what} (${item.person.name})` : `Ask ${item.person.name}: ${what}`;
  }

  async function remind(item) {
    //: The usual time on its own day when it has one still ahead, else tomorrow's.
    const start = presetDate("tomorrow");
    const day = item.due && !item.overdue ? new Date(`${item.due}T00:00:00`) : start;
    presetDate.usual(day);
    const said = await promptDialog("When should this come back?", toLocalInputValue(day.getTime() > Date.now() ? day : start), { confirmLabel: "Set", type: "datetime-local", required: true });
    const due = said ? new Date(said) : null;
    if (!due || Number.isNaN(due.getTime())) return;
    try {
      const body = { text: reminderWords(item), due_at: due.toISOString(), entry_id: item.said[0].entry_id, priority: "normal", recurring: "none" };
      const made = await apiJson("/reminders", { method: "POST", body: JSON.stringify(body) });
      pushBinPairUndo("Set a reminder", `/reminders/${made.id}`, `/reminders/${made.id}/restore`, true, () => {});
      toast(`The reminder is set for ${reminderDueText(due)}.`);
    } catch (error) {
      toast(error.message || voiceLine("failed", "set that reminder"), true);
    }
  }

  function menuFor(item) {
    const items = [];
    if (item.state === "open" || item.state === "quiet") {
      items.push({ label: "ph:alarm Remind me", title: "Set a reminder about this", run: () => remind(item) });
    }
    if (item.state === "open" || item.state === "quiet") {
      items.push({ label: "ph:minus-circle Set aside", title: "Not a promise, or no longer one", run: () => say(item, "dropped") });
    }
    return items;
  }

  //: One sentence and the note it is in: a press opens the note.
  function quote(said, lead = "", day = dayWords(said.at)) {
    const button = part("button", "promise-quote");
    button.type = "button";
    button.title = `Open “${said.note_title}”`;
    button.append(part("span", "promise-said", `${lead}“${said.quote}”`), part("span", "promise-day", day));
    button.addEventListener("click", () => openNoteAtPassage(said.entry_id, said.quote));
    return button;
  }

  function chip(className, name, words, title = "") {
    const node = part("span", `task-chip ${className}`.trim());
    if (name) node.append(glyph(name));
    node.append(words);
    if (title) node.title = title;
    return node;
  }

  function chips(item) {
    const meta = part("span", "promise-chips");
    if (item.state === "settled" || item.state === "dropped") return meta;
    if (item.due) {
      //: A day read from the kind of thing ("a christmas present") says it is a guess.
      const by = item.guess ? "Likely by" : "By";
      const words = item.overdue ? `Was due ${dayWords(item.due)}` : `${by} ${dayWords(item.due)}`;
      meta.append(chip(item.overdue ? "is-late" : "", "ph-calendar-blank", words, item.guess ? "A guess from what it is, not a day you named" : ""));
    }
    if (item.times > 1) meta.append(chip("", "ph-arrows-clockwise", "Came up again", `In ${item.times} of your notes`));
    return meta;
  }

  //: The person's name is a menu: everything between you and them (or everyone's again), and their contact, or making one.
  function who(person) {
    const only = view.person === person.key;
    const button = part("button", "promise-who", person.name);
    button.type = "button";
    button.title = `${person.name}: what is between you, and their contact`;
    button.setAttribute("aria-haspopup", "menu");
    const shown = only
      ? { label: "ph:users Show everyone", title: "Every promise again", run: () => showPerson("") }
      : { label: `ph:funnel-simple Only ${person.name}`, title: `Everything between you and ${person.name}`, run: () => showPerson(person.key) };
    button.addEventListener("click", () => personMenu(person.name, button, { first: [shown] }));
    return button;
  }

  function row(item) {
    const li = part("li", `promise-row${item.state === "settled" ? " is-settled" : ""}`);
    li.dataset.id = item.id;
    const closed = item.state === "settled" || item.state === "dropped";
    const lead = item.state === "dropped"
      ? smallButton("ph:arrow-counter-clockwise", "Open it again", () => say(item, "open"))
      : listCheck(closed, `Done: ${item.what}, ${item.person.name}`, (box) => say(item, box.checked ? "done" : "open"));
    const body = part("div", "promise-body");
    const head = part("p", "promise-head");
    //: Each person has a press of their own: "Nell and Rowan" shows either one's side.
    item.people.forEach((person, i) => {
      if (i) head.append(part("span", "muted", i === item.people.length - 1 ? " and " : ", "));
      head.append(who(person));
    });
    head.append(part("span", "promise-what", item.what));
    body.append(head);
    const marks = chips(item);
    if (marks.children.length) body.append(marks);
    //: The newest sentence is the one that says where it stands; the first is how it began.
    const said = item.said;
    if (said.length > 1) body.append(quote(said[0]), quote(said[said.length - 1]));
    else body.append(quote(said[0]));
    for (const done of item.done_for || []) body.append(quote(done, `${done.name}’s is done: `));
    if (item.settled?.quote && item.settled.by === "note") body.append(quote(item.settled, "Then: "));
    else if (item.settled && item.settled.by === "you") body.append(part("p", "promise-word", `Marked done by you on ${dayWords(item.settled.at)}`));
    li.append(lead, body);
    const items = menuFor(item);
    if (items.length) li.append(kebabMenu(items, `Actions for ${item.what}, ${item.person.name}`));
    return li;
  }

  function side([name, icon, heading, nothing], items, total) {
    const section = part("section", "promises-side");
    const head = part("h3", "promises-side-head");
    head.id = `promises-${name}-head`;
    head.append(glyph(icon), heading);
    if (total) head.append(part("span", "promises-count muted", String(total)));
    section.setAttribute("aria-labelledby", head.id);
    section.append(head);
    if (items.length) {
      const list = part("ul", "promises-list");
      list.append(...items.map(row));
      section.append(list);
    } else {
      //: With one person picked, the empty side is about them, not about everyone.
      const them = view.person && view.reply.people.find((one) => one.key === view.person)?.name;
      section.append(part("p", "muted promises-nothing", them ? `Nothing here with ${them}.` : nothing[view.state]));
    }
    return section;
  }

  //: The four answers to a guess whose day has gone, and what each toast and undo entry says.
  const ANSWERS = [
    ["right", "ph:check Right", "Marked it right.", "Marked a guess right", "It turned out as you guessed"],
    ["wrong", "ph:x Wrong", "Marked it wrong.", "Marked a guess wrong", "It did not turn out that way"],
    ["partly", "ph:circle-half Partly", "Marked it partly right.", "Marked a guess partly right", "It was right in part"],
    ["dropped", "ph:minus-circle Drop it", "Dropped it. It will not be asked again.", "Dropped a guess", "Not a guess, or not worth marking"],
  ];

  //: What a guess still ahead of its day can be told: the reader took a sentence for one that is none.
  const NOT_ONE = ["dropped", "ph:minus-circle Not a guess", "Not a guess, then. It will not be asked.", "Took away a guess", "It will not be asked about"];

  //: `control` is what a row is worked with, in either list: its answers, or its menu.
  async function answer(item, [state, , said, label], guessRows = askedRows, control = ".guess-answers button") {
    const send = (word) => apiJson(`/promises/guesses/${item.id}`, { method: "POST", body: JSON.stringify({ state: word }) });
    const at = guessRows().findIndex((node) => node.dataset.id === item.id);
    try {
      await send(state);
    } catch (error) {
      toast(error.message || voiceLine("failed", "mark that guess"), true);
      return load();
    }
    const back_to = () => focusBack(guessRows(), item.id, control);
    offerUndo(label, said, () => send(item.state || "clear").then(() => load()).then(back_to), () => send(state).then(() => load()));
    await load();
    const left = guessRows();
    (left[Math.min(Math.max(at, 0), left.length - 1)]?.querySelector(control) || $("promises-state").closest(".select-shell")?.querySelector(".select-opener"))?.focus();
  }

  //: An answered guess can be given another answer, or taken back; one put aside is a guess again.
  const AGAIN = ["clear", "ph:arrow-counter-clockwise Take the answer back", "Took the answer back.", "Took back an answer about a guess", "As if it had not been answered"];
  const AFTER_ALL = ["clear", "ph:arrow-counter-clockwise A guess after all", "It is a guess again.", "Brought back a guess", "It is asked about after its day"];
  const TOLD = { right: ["ph-check", "Right"], wrong: ["ph-x", "Wrong"], partly: ["ph-circle-half", "Partly right"] };

  const askedRows = () => [...$("promises-sides").querySelectorAll(".guess-row")];
  const toldRows = () => [...$("promises-sides").querySelectorAll(".guess-told-row")];
  const laterRows = () => [...$("promises-sides").querySelectorAll(".guess-later-row")];

  //: A guess that stood in view for a second has been asked: the server puts it to the person today only. The list on
  //: screen is left as it is, and a mark that did not arrive only means it is asked another time.
  const SEEN_MS = 1000;
  let watching = null;
  function watchAsked() {
    watching?.disconnect();
    const inView = new Set();
    let timer = 0;
    watching = new IntersectionObserver((entries) => {
      for (const { target, isIntersecting } of entries) inView[isIntersecting ? "add" : "delete"](target);
      clearTimeout(timer);
      timer = inView.size ? setTimeout(told, SEEN_MS) : 0;
    }, { threshold: 0.9 });
    const own = watching;
    function told() {
      const seen = [...inView].filter((node) => node.isConnected);
      if (own !== watching || document.hidden || !seen.length) return;
      for (const node of seen) own.unobserve(node), inView.delete(node);
      tellQuietly("/promises/guesses/asked", { ids: seen.map((node) => node.dataset.id) }).catch(() => {});
    }
    askedRows().forEach((node) => own.observe(node));
  }

  function scoreWords({ right, wrong, partly }) {
    const said = [[right, "right"], [wrong, "wrong"], [partly, "partly right"]].filter(([n]) => n).map(([n, word]) => `${n} ${word}`);
    return `Of ${right + wrong + partly} guesses you have marked: ${said.join(", ")}.`;
  }

  //: The guesses still ahead of their day, shut until asked for: nothing here wants anything yet.
  function laterGuesses(items, total) {
    const list = part("ul", "promises-list guess-later");
    list.id = "promises-guesses-later";
    const more = part("button", "ghost disclosure-row");
    more.type = "button";
    more.setAttribute("aria-controls", list.id);
    setLabel(more, `ph:caret-right ${total === 1 ? "1 guess waits for its day" : `${total} guesses wait for their day`}`);
    const show = () => {
      more.setAttribute("aria-expanded", String(view.later));
      list.classList.toggle("hidden", !view.later);
    };
    more.addEventListener("click", () => {
      view.later = !view.later;
      show();
    });
    list.append(...items.map((item) => {
      const li = part("li", "promise-row guess-later-row");
      li.dataset.id = item.id;
      const body = part("div", "promise-body");
      body.append(quote(item, "", `Asked after ${dayWords(item.due)}`));
      const none = { label: NOT_ONE[1], title: NOT_ONE[4], run: () => answer(item, NOT_ONE, laterRows, "[aria-haspopup]") };
      li.append(body, kebabMenu([none], `Actions for the guess ${item.quote}`));
      return li;
    }));
    if (total > items.length) list.append(part("li", "muted guess-once", `The ${items.length} soonest are shown.`));
    show();
    return [more, list];
  }

  //: The guesses already answered, under Settled, and the ones that were none, under Set aside: an answer is there to be
  //: read and changed after its Undo has gone (blind trial, 2026-12-26: it was nowhere).
  const toldHere = () => (view.person ? [] : (view.reply.guesses?.told || []).filter((one) => view.state === (one.state === "dropped" ? "dropped" : "settled")));
  function toldGuesses(items) {
    const section = part("section", "promises-guesses");
    const head = part("h3", "promises-side-head");
    head.id = "promises-guesses-head";
    head.append(glyph("ph-target"), view.state === "dropped" ? "Not guesses, or not worth marking" : "How your guesses turned out");
    section.setAttribute("aria-labelledby", head.id);
    const list = part("ul", "promises-list");
    list.append(...items.map((item) => {
      const li = part("li", "promise-row guess-told-row");
      li.dataset.id = item.id;
      const body = part("div", "promise-body");
      if (TOLD[item.state]) {
        const marks = part("span", "promise-chips");
        marks.append(chip("", ...TOLD[item.state]));
        body.append(marks);
      }
      body.append(quote(item, "", `Written ${dayWords(item.at)}`));
      const others = [...(item.past ? ANSWERS : []).filter(([state]) => state !== item.state), item.state === "dropped" ? AFTER_ALL : AGAIN];
      li.append(body, kebabMenu(others.map((one) => ({ label: one[1], title: one[4], run: () => answer(item, one, toldRows, "[aria-haspopup]") })), `Actions for the guess ${item.quote}`));
      return li;
    }));
    section.append(head, list);
    return section;
  }

  //: Under the two columns, and only when something is asked, waits, or there is enough to say.
  function guesses({ due, later, later_total: waiting, score }) {
    const section = part("section", "promises-guesses");
    if (due.length) {
      const head = part("h3", "promises-side-head");
      head.id = "promises-guesses-head";
      head.append(glyph("ph-target"), "How did these turn out?");
      section.setAttribute("aria-labelledby", head.id);
      const list = part("ul", "promises-list");
      list.append(...due.map((item) => {
        const li = part("li", "promise-row guess-row");
        li.dataset.id = item.id;
        const body = part("div", "promise-body");
        const buttons = part("div", "guess-answers");
        buttons.setAttribute("role", "group");
        buttons.setAttribute("aria-label", `How it turned out: ${item.quote}`);
        buttons.append(...ANSWERS.map((one) => smallButton(one[1], one[4], () => answer(item, one))));
        body.append(quote(item, "", `Written ${dayWords(item.at)}`), buttons);
        li.append(body);
        return li;
      }));
      section.append(head, part("p", "muted guess-once", "Asked once: one you leave is not asked again."), list);
    }
    if (waiting) section.append(...laterGuesses(later, waiting));
    if (score) section.append(part("p", "muted guess-score", scoreWords(score)));
    return section;
  }

  function nothingAtAll() {
    const list = part("ul", "promises-none");
    const empty = listEmpty(...EMPTY[view.state]);
    if (view.state === "open") empty.append(smallButton("ph:pencil-simple Write a note", "Go to Capture", () => showNotesSection("capture", { focus: true })));
    list.append(empty);
    return list;
  }

  async function showPerson(key) {
    view.person = key;
    await load({ fresh: true });
    ($("promises-person").closest(".select-shell")?.querySelector(".select-opener") || $("promises-person")).focus();
  }

  //: The people in the list, each with how many are between you, so one press shows a person's whole side of it.
  function drawPeople(people) {
    const select = $("promises-person");
    select.replaceChildren(new Option("Everyone", ""), ...people.map(({ key, name, count }) => new Option(`${name} (${count})`, key)));
    select.value = view.person;
  }

  function draw() {
    const { totals, counts, people } = view.reply;
    drawPeople(people);
    for (const option of $("promises-state").options) {
      const count = counts[option.value] || 0;
      const text = count ? `${option.dataset.label} (${count})` : option.dataset.label;
      if (option.textContent !== text) option.textContent = text;
    }
    const root = $("promises-sides");
    const told = toldHere();
    const none = !totals.mine && !totals.theirs && !told.length;
    root.classList.toggle("is-empty", none);
    root.replaceChildren(...(none ? [nothingAtAll()] : SIDES.map((one) => side(one, view.reply[one[0]], totals[one[0]]))));
    if (Math.max(totals.mine, totals.theirs) > view.shown) root.append(showMore());
    const asked = view.reply.guesses;
    if (view.state === "open" && !view.person && asked && (asked.due.length || asked.later_total || asked.score)) root.append(guesses(asked));
    if (told.length) root.append(toldGuesses(told));
    watchAsked();
  }

  //: One press shows the next page of both columns; the first row it brought has the focus.
  function showMore() {
    const button = part("button", "ghost small promises-more", "Show more");
    button.type = "button";
    button.addEventListener("click", async () => {
      button.disabled = true;
      const had = new Set(rows().map((row) => row.dataset.id));
      await load({ more: true });
      rows().find((row) => !had.has(row.dataset.id))?.querySelector("input, button")?.focus();
    });
    return button;
  }

  const page = (offset, limit) => apiJson(`/promises?state=${view.state}&person=${encodeURIComponent(view.person)}&limit=${limit}&offset=${offset}`, { silent: true });

  //: `more` puts the next page after what is shown; `fresh` starts at the first page again; neither reads again as
  //: many as are shown, so a row marked done far down leaves the list where it was.
  async function load({ more = false, fresh = false } = {}) {
    const seq = (view.seq += 1);
    if (fresh) view.shown = 0;
    const had = more ? view.shown : 0;
    const wanted = more ? PAGE : Math.min(Math.max(view.shown, PAGE), MOST);
    let reply;
    try {
      const asked = page(had, wanted);
      showSkeletons($("promises-sides"), 2, "div", asked);
      reply = await asked;
      //: The last thing between you and one person went: everybody's list, not an empty one.
      if (view.person && !reply.people.some((one) => one.key === view.person)) {
        view.person = "";
        reply = await page(0, PAGE);
      }
    } catch {
      if (seq === view.seq) surfaceFailed($("promises-sides"), "your promises", () => load());
      return;
    }
    if (seq !== view.seq) return;
    if (more) reply = { ...reply, mine: [...view.reply.mine, ...reply.mine], theirs: [...view.reply.theirs, ...reply.theirs] };
    view.reply = reply;
    view.shown = had + wanted;
    draw();
  }

  function init() {
    if (view.ready || !$("promises")) return;
    view.ready = true;
    $("promises-state").addEventListener("change", (event) => {
      view.state = event.target.value;
      load({ fresh: true });
    });
    $("promises-person").addEventListener("change", (event) => {
      view.person = event.target.value;
      load({ fresh: true });
    });
  }

  //: A guess marked or taken back in a note, or its Undo pressed here.
  document.addEventListener("promises:changed", () => {
    if (view.ready && $("promises").checkVisibility()) load(); // not for a page waiting laid out (page-park.js)
  });
  //: No global at all: `showNotesSection` loads this module and then fires `promises:show`, each time it is shown.
  document.addEventListener("promises:show", (event) => {
    init();
    event.drawn = load();
  });
})();
