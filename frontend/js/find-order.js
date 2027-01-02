// find-order.js: the one order of the Find box's rows (L-general-8506), for everything typed. A pure function, so
// tests/test_one_find_1226.py runs it in node. The `search` bundle loads it before search.js, which draws the rows.
//
// The order: a place named in full, a command picked before for these words, and an act the words describe; then
// "Your notebook"; then "Do": the commands, ending with a new note and a question for Atlas. A command that only
// mentions a word is never offered beside notes that hold it.

const findOrder = (() => {
  //: Notebook rows before "Show all", and commands under "Do".
  const FIND_LIMITS = { book: 6, do: 5, name: 60 };

  //: A short name has a page of its own ("Everything about"); a question, a filter or a long line has none.
  function findIsName(query) {
    return query.length <= FIND_LIMITS.name && !/\?$|^[>#]|\b[a-z]+:\S|^(?:what|when|where|who|why|how|which|do|does|did|is|are|can)\s/i.test(query);
  }

  //: Every name a kept page answers to, small letters.
  const findCalled = (row) => [row.name, ...(row.aliases || [])].map((name) => name.toLowerCase());

  //: `made`: the words are an act ("remind me friday"), so they are nobody's name.
  function findBook(query, hits, { all, kind, total, made, names = [] }) {
    const shown = (all || kind ? hits : hits.slice(0, FIND_LIMITS.book)).map((hit) => ({ ...hit, section: "notebook" }));
    //: A kept page's own name, typed in full, is that page: first, so Enter opens it.
    const exact = names.some((row) => findCalled(row).includes(query.toLowerCase()));
    if (kind || (!shown.length && !exact)) return shown;
    //: Otherwise right under the first row, so Enter still opens the best match.
    if (exact || (!made && findIsName(query))) shown.splice(exact ? 0 : 1, 0, { kind: "action", special: "room", section: "notebook", query });
    const count = Math.max(total || 0, hits.length);
    if (!all && count > FIND_LIMITS.book) shown.push({ kind: "action", special: "all", section: "notebook", total: count });
    return shown;
  }

  //: `commands`: the command rows, best first (app-palette.js `paletteFind`: `score`, `place`, `picked`, `told`, `ask`).
  //: `hits`: the notebook's, best first. `opts`: `all` (Show all pressed), `kind` (a chip), `total` (the route's).
  function findOrder(query, commands, hits, opts = {}) {
    const q = String(query || "").trim();
    const rows = commands.map((command) => ({ ...command, kind: "action", section: command.group || "Commands" }));
    if (!q || q.startsWith(">") || opts.kind === "action") return rows;
    const book = findBook(q, hits, { ...opts, made: rows.some((row) => row.told) });
    if (opts.kind) return book;
    //: `named`: two words or more that begin a command's name are its name ("review due"), so Enter runs it.
    const first = (row) => row.picked || row.place || row.told || row.named;
    const top = rows.filter(first).sort((a, b) => (b.picked || 0) - (a.picked || 0) || Number(Boolean(b.place)) - Number(Boolean(a.place)));
    //: Beside notes that hold the words, only a command whose name or other words hold them too.
    let rest = rows.filter((row) => !first(row) && (!hits.length || row.held || row.ask));
    if (!opts.all) rest = rest.slice(0, FIND_LIMITS.do);
    const offers = [{ kind: "action", special: "new", query: q }];
    if (!rest.some((row) => row.ask)) offers.push({ kind: "action", special: "ask", query: q });
    return [...top.map((row) => ({ ...row, section: "top" })), ...book, ...[...rest, ...offers].map((row) => ({ ...row, section: "do" }))];
  }

  //: The route's reasons worth a line: found by meaning or a near word, inside a picture, file or recording, or in the
  //: bin. That the title or the text holds the words is what the row already shows.
  const FIND_PLAIN = /^matched (the (title|first line|text|name|words on it|code|conversation)|your (words|filters)|a (tag|topic)|an item)$/;
  findOrder.why = (explain = []) => {
    const worded = explain.some((said) => said.startsWith("matched "));
    return explain.filter((said) => !FIND_PLAIN.test(said) && !(worded && said === "similar meaning")).join(" · ");
  };

  //: The kept name "Everything about" offers for these words, or "": a page of exactly them, then one that starts
  //: with them as whole words, then any that starts with them (the list is most named first).
  findOrder.kept = (query, names = []) => {
    const q = query.toLowerCase();
    const found = [(name) => name === q, (name) => name.startsWith(`${q} `), (name) => name.startsWith(q)]
      .map((test) => names.find((row) => findCalled(row).some(test))).find(Boolean);
    return found ? found.name : "";
  };

  //: What a dated row's date is led by, as Reminders words it: a reminder or a goal carries `due` (hit_facts.py).
  findOrder.due = (hit, now = Date.now()) => {
    if (!hit.due) return null;
    if (hit.done) return { lead: "Done", late: false };
    //: A day with no time is late once the day is over.
    const late = new Date(hit.due.length === 10 ? `${hit.due}T23:59:59` : hit.due).getTime() < now;
    return { lead: late ? "Was due" : "Due", late };
  };

  //: A row's title as drawn: where the words that matched are far into it, it starts a few words before them, so they
  //: are not past the cut ("Seed library: p…" for "sign maker", m-12).
  findOrder.title = (title, words = [], far = 40, lead = 16) => {
    const low = title.toLowerCase();
    const found = words.map((word) => low.indexOf(String(word).toLowerCase())).filter((at) => at >= 0);
    const at = found.length ? Math.min(...found) : 0;
    if (at <= far) return title;
    const from = title.lastIndexOf(" ", at - lead) + 1;
    return from ? `…${title.slice(from)}` : title;
  };

  //: A pointer resting where the list was drawn has not chosen anything.
  findOrder.stirred = (last, event) => Boolean(last) && (last.clientX !== event.clientX || last.clientY !== event.clientY);

  return findOrder;
})();
