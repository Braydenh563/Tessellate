// The blended design's own drawing (design/blend/system.md), loaded only with `data-design="blend"` on the root. It adds
// three things the app did not have: the sentence that opens the day, the picture of every subject as a line through
// time, and a note read as a page with what is already known beside it. Everything else is the app's own code, restyled.
const blend = {
  wide: window.matchMedia("(min-width: 800px)"),
  data: null,
  //: One read of the notes and the reminders for the sentence, the picture and the timeline; a write empties it.
  read() {
    blend.data ||= Promise.all([
      apiJson("/entries?limit=500", { silent: true }).catch(() => []),
      openReminders().catch(() => []),
    ]).then(([entries, reminders]) => {
      const notes = entries.filter((e) => !e.is_draft && !e.is_private && !e.is_board && e.created_at)
        .map((e) => ({ id: e.id, name: blend.name(e), subject: e.category || "Unfiled", at: parseServerTime(e.created_at), pinned: e.pinned, to: (e.links || []).map((l) => l.entry_id), text: e.content }))
        .sort((a, b) => a.at - b.at);
      const byId = new Map(notes.map((n) => [n.id, n]));
      const due = reminders.filter((r) => !r.done && r.due_at)
        .map((r) => ({ id: r.id, name: r.text, note: r.entry_id, subject: byId.get(r.entry_id)?.subject || null, at: parseServerTime(r.due_at) }))
        .sort((a, b) => a.at - b.at);
      return { notes, due, byId };
    });
    return blend.data;
  },
  name: (e) => e.title || noteNamePlain(e.content, 60) || "Untitled note",
  el(tag, cls, ...kids) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    node.append(...kids);
    return node;
  },
  svg(tag, attrs, parent) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    parent?.appendChild(node);
    return node;
  },
  dayStart: (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()),
  dayGap: (a, b) => Math.round((blend.dayStart(b) - blend.dayStart(a)) / 86400000),
  clock: (d) => d.toLocaleTimeString([], { hour: "numeric", ...(d.getMinutes() ? { minute: "2-digit" } : {}), ...clockOptions() }),
  //: "this morning", "yesterday", "on Thursday", "on 3 January": said as a person says it.
  when(at, now = new Date()) {
    const days = blend.dayGap(now, at);
    if (days === 0 && at < now) return at.getHours() < 12 ? "this morning" : at.getHours() < 18 ? "this afternoon" : "this evening";
    if (days === 0) return `today at ${blend.clock(at)}`;
    if (days === -1) return "yesterday";
    if (days === 1) return `tomorrow at ${blend.clock(at)}`;
    if (Math.abs(days) < 7) return `on ${at.toLocaleDateString(undefined, { weekday: "long" })}`;
    return `on ${at.toLocaleDateString(undefined, { day: "numeric", month: "long" })}`;
  },
  open(item) {
    const id = item.note === undefined ? item.id : item.note;
    if (!id) return switchTab("reminders");
    flashEntry(id);
    if (blend.wide.matches) surfaceBuild("notes"), blend.note(id);
  },
  link(item) {
    const a = blend.el("a", "blend-said", item.name.replace(/\s*\([^)]*\)$/, ""));
    const note = item.note === undefined ? item.id : item.note;
    a.href = note ? `#/notes/${note}` : "#/reminders";
    a.addEventListener("click", (e) => (e.preventDefault(), blend.open(item)));
    return a;
  },
};

//: **The opening sentence**, in place of a greeting, a count of reminders and a streak: what you last wrote and what is
//: next, each a link. By rule, from your own titles; no model, and nothing said that a press does not open.
blend.sentence = ({ notes, due }, now = new Date()) => {
  const out = [];
  const today = notes.filter((n) => blend.dayGap(n.at, now) === 0);
  const last = notes.at(-1);
  if (today.length > 2) out.push("You wrote ", blend.link(last), ` and ${today.length - 1} more today. `);
  else if (today.length === 2) out.push("You wrote ", blend.link(today[0]), " and ", blend.link(today[1]), " today. ");
  else if (last) out.push("You wrote ", blend.link(last), ` ${blend.when(last.at, now)}. `);
  else return ["Nothing written yet. Write the first line and it starts from there."];
  const late = due.filter((r) => r.at < now);
  const next = due.find((r) => r.at >= now);
  if (late.length) out.push(blend.link(late[0]), late.length > 1 ? ` and ${late.length - 1} more are overdue. ` : " is overdue. ");
  if (next) {
    out.push("Next is ", blend.link(next), `, ${blend.when(next.at, now)}`);
    const same = due.filter((r) => r !== next && blend.dayGap(r.at, next.at) === 0 && r.at >= now).length;
    out.push(same ? `, with ${same} more that day.` : ".");
  } else if (!late.length) out.push("Nothing is waiting.");
  return out;
};

//: **Lines**: one line a subject, thicker where you wrote more, a stop for every note, now, and what is coming as rings on
//: the dotted part. Near days get more room than far ones. The pointer takes the nearest stop, so a 3px stop is a 32px
//: target; from the keyboard the picture is one stop of the Tab walk and the arrows ride it.
blend.lines = (host, data, { tall = false } = {}) => {
  const now = new Date();
  const past = Math.max(14, Math.min(120, data.notes.length ? blend.dayGap(data.notes[0].at, now) + 1 : 14));
  const ahead = Math.max(7, Math.min(30, data.due.length ? blend.dayGap(now, data.due.at(-1).at) + 1 : 7));
  const tally = new Map();
  for (const n of data.notes) if (blend.dayGap(n.at, now) <= past) tally.set(n.subject, (tally.get(n.subject) || 0) + 1);
  const subjects = [...tally].sort((a, b) => b[1] - a[1]).slice(0, tall ? 14 : 8).map(([name, count]) => ({ name, count }));
  const box = blend.el("div", "blend-lines-draw");
  const say = blend.el("p", "visually-hidden");
  say.setAttribute("aria-live", "polite");
  box.tabIndex = 0;
  box.setAttribute("role", "application");
  box.setAttribute("aria-label", `Your subjects as lines through time: ${subjects.map((s) => `${s.name}, ${nounCount(s.count, "note")}`).join("; ")}. Arrow keys move, Enter opens.`);
  host.replaceChildren(box, say);
  let stops = [];
  let picked = null;

  const draw = () => {
    const long = box.clientWidth;
    if (!long) return;
    const lane = tall ? 58 : 47;
    const head = 26;
    const start = 118;
    const end = long - 10;
    const nowX = start + (end - start) * 0.66;
    const ease = (part) => Math.pow(Math.min(1, Math.max(0, part)), 0.62);
    const place = (at) => {
      const days = (at - now) / 86400000;
      return days < 0 ? nowX - ease(-days / past) * (nowX - start) : nowX + ease(days / ahead) * (end - nowX);
    };
    const deep = head + lane * subjects.length + 6;
    const svg = blend.svg("svg", { width: long, height: deep, "aria-hidden": "true" });
    const xy = (x, y) => `${x.toFixed(1)} ${y.toFixed(1)}`;
    const text = (x, y, words, cls, anchor = "middle") => {
      const node = blend.svg("text", { x, y, class: cls, "text-anchor": anchor }, svg);
      node.textContent = words;
      return node;
    };
    //: The days.
    {
      const day = (n) => new Date(blend.dayStart(now).getTime() + n * 86400000);
      const ticks = [[-90, "three months ago"], [-60, "two months ago"], [-30, "a month ago"], [-14, "two weeks"], [-7, "a week ago"], [-3, "three days"], [-1, "yesterday"],
        [1, "tomorrow"], [3, day(3).toLocaleDateString(undefined, { weekday: "long" })], [7, "in a week"], [14, "in two weeks"], [30, "in a month"]];
      let edge = -99;
      for (const [n, words] of ticks) {
        if (n < -past || n > ahead) continue;
        const x = place(day(n));
        if (x - edge < 92 || Math.abs(x - nowX) < 58 || x > end - 30) continue;
        edge = x;
        blend.svg("path", { d: `M${x} ${head - 4}V${deep}`, class: "blend-day" }, svg);
        text(x, 14, words, "blend-tick");
      }
      text(nowX, 14, "now", "blend-tick blend-now-word");
      blend.svg("path", { d: `M${nowX} ${head - 4}V${deep}`, class: "blend-now" }, svg);
    }
    stops = [];
    const arcs = blend.svg("g", { class: "blend-arcs" }, svg);
    subjects.forEach((subject, i) => {
      const c = head + lane * (i + 0.66);
      const g = blend.svg("g", { class: "blend-line" }, svg);
      g.style.setProperty("--subject", categoryDotColour(subject.name));
      const mine = data.notes.filter((n) => n.subject === subject.name && blend.dayGap(n.at, now) <= past).map((n) => ({ ...n, t: place(n.at) }));
      //: Thickness: how much was written near here, a bell round each note.
      const [from, to] = [start, nowX];
      const up = [];
      const under = [];
      for (let t = from; t <= to + 0.1; t += Math.max(2, (to - from) / 220)) {
        const near = mine.reduce((sum, n) => sum + Math.exp(-((t - n.t) ** 2) / 260), 0);
        const half = 1.5 + 5.5 * (1 - Math.exp(-near / 1.6));
        up.push(xy(t, c - half));
        under.unshift(xy(t, c + half));
      }
      blend.svg("path", { d: `M${up.join("L")}L${under.join("L")}Z`, class: "blend-rope" }, g);
      blend.svg("path", { d: `M${xy(nowX, c)}L${xy(end, c)}`, class: "blend-ahead" }, g);
      for (const n of mine) {
        stops.push({ ...n, x: n.t, y: c, lane: i, node: blend.svg("circle", { cx: n.t, cy: c, r: 2.6, class: "blend-stop" }, g) });
      }
      for (const r of data.due.filter((d) => d.subject === subject.name && d.at >= now && blend.dayGap(now, d.at) <= ahead)) {
        const t = place(r.at);
        stops.push({ ...r, x: t, y: c, lane: i, due: true, node: blend.svg("circle", { cx: t, cy: c, r: 5, class: "blend-ring" }, g) });
      }
      const name = text(0, c + 5, subject.name, "blend-subject", "start");
      name.addEventListener("click", () => blend.subject(subject.name));
      //: Names above the line where there is room: what is coming first, then the newest.
      const taken = [];
      const mineStops = stops.filter((s) => s.lane === i).sort((a, b) => (b.due ? 1 : 0) - (a.due ? 1 : 0) || (a.due ? a.at - b.at : b.at - a.at));
      for (const s of mineStops) {
        const words = s.name.length > 26 ? `${s.name.slice(0, 25).trimEnd()}…` : s.name;
        const half = words.length * 3.55 + 7;
        //: A name stays on its own side of now, and within reach of its stop.
        const [low, high] = s.due ? [nowX + 4, end + 8] : [start - 12, nowX - 2];
        const x = Math.min(Math.max(s.x, low + half), high - half);
        if (Math.abs(x - s.x) > half || taken.some(([a, b]) => x - half < b && x + half > a)) continue;
        taken.push([x - half, x + half]);
        text(x, c - 12, words, "blend-name");
      }
    });
    draw.arcs = arcs;
    draw.tip = blend.el("div", "blend-tip");
    draw.tip.hidden = true;
    box.replaceChildren(svg, draw.tip);
  };

  const pick = (stop, quiet) => {
    if (picked === stop) return;
    picked?.node.classList.remove("is-picked");
    box.classList.toggle("is-picking", Boolean(stop));
    draw.arcs?.replaceChildren();
    picked = stop;
    draw.tip.hidden = !stop;
    box.style.cursor = stop ? "pointer" : "";
    if (!stop) return;
    stop.node.classList.add("is-picked");
    const linked = stops.filter((s) => !s.due && s.id !== stop.id && (stop.to || []).includes(s.id));
    for (const s of linked) {
      const bend = Math.max(24, Math.abs(s.y - stop.y) * 0.5);
      blend.svg("path", { d: `M${stop.x} ${stop.y}C${stop.x} ${stop.y + (s.y >= stop.y ? bend : -bend)} ${s.x} ${s.y + (s.y > stop.y ? -bend : bend)} ${s.x} ${s.y}` }, draw.arcs);
    }
    const when = blend.when(stop.at);
    draw.tip.replaceChildren(blend.el("b", "", stop.name), blend.el("span", "", `${when.replace(/^on /, "")}${linked.length ? `, linked to ${linked.length === 1 ? linked[0].name : `${linked.length} others here`}` : ""}`));
    const width = draw.tip.offsetWidth;
    draw.tip.style.left = `${Math.min(Math.max(0, stop.x - width / 2), box.clientWidth - width)}px`;
    draw.tip.style.top = `${stop.y + 14}px`;
    if (!quiet) say.textContent = `${stop.name}, ${when}`;
  };
  const near = (e) => {
    const r = box.getBoundingClientRect();
    const [x, y] = [e.clientX - r.left, e.clientY - r.top];
    let best = null;
    let far = 26 * 26;
    for (const s of stops) {
      const d = (s.x - x) ** 2 + (s.y - y) ** 2;
      if (d < far) (best = s), (far = d);
    }
    return best;
  };
  box.addEventListener("pointermove", (e) => e.pointerType === "mouse" && pick(near(e), true));
  box.addEventListener("pointerleave", () => pick(null));
  box.addEventListener("blur", () => pick(null));
  box.addEventListener("click", (e) => {
    const stop = near(e);
    //: On touch the first press names the stop and the second opens it: a finger cannot hover.
    if (!stop) return pick(null);
    if (e.pointerType === "touch" && picked !== stop) return pick(stop);
    blend.open(stop);
  });
  box.addEventListener("keydown", (e) => {
    const along = { ArrowRight: 1, ArrowLeft: -1 };
    const over = { ArrowDown: 1, ArrowUp: -1 };
    if (e.key === "Enter" && picked) return blend.open(picked);
    if (e.key === "Escape" && picked) return e.stopPropagation(), pick(null);
    if (!(e.key in along) && !(e.key in over)) return;
    e.preventDefault();
    const from = picked || stops.filter((s) => !s.due).sort((a, b) => b.at - a.at)[0];
    if (!picked) return pick(from);
    const same = e.key in along;
    const dir = same ? along[e.key] : over[e.key];
    const pool = stops.filter((s) => (same ? s.lane === from.lane && (s.x - from.x) * dir > 0 : (s.lane - from.lane) * dir > 0));
    if (!pool.length) return;
    const lanes = Math.min(...pool.map((s) => Math.abs(s.lane - from.lane)));
    pick(pool.filter((s) => Math.abs(s.lane - from.lane) === lanes).sort((a, b) => Math.abs(a.x - from.x) - Math.abs(b.x - from.x))[0]);
  });
  let seen = 0;
  new ResizeObserver(() => {
    if (box.clientWidth && box.clientWidth !== seen) (seen = box.clientWidth), pick(null), draw();
  }).observe(box);
};
//: **Lanes**: the same picture where there is no width for it, on a phone. Time runs down the page, a row a note, its
//: stop on its subject's lane at the left: what is coming above now, the soonest nearest to it, and what you wrote below.
blend.lanes = (host, data, { most = 8 } = {}) => {
  const now = new Date();
  const tally = new Map();
  for (const n of data.notes) tally.set(n.subject, (tally.get(n.subject) || 0) + 1);
  const subjects = [...tally].sort((a, b) => b[1] - a[1]).slice(0, 8).map(([name]) => name);
  const list = blend.el("ol", "blend-lanes");
  list.style.setProperty("--lanes", subjects.length);
  const short = (at) => {
    const days = blend.dayGap(now, at);
    if (days === 0) return blend.clock(at);
    if (days === 1) return "tomorrow";
    if (days === -1) return "yesterday";
    return at.toLocaleDateString(undefined, Math.abs(days) < 7 ? { weekday: "long" } : { day: "numeric", month: "short" });
  };
  const row = (item, due) => {
    const lane = subjects.indexOf(item.subject);
    const li = blend.el("li", due ? "is-due" : "");
    for (const [i, name] of subjects.entries()) {
      const mark = blend.el("i", i === lane ? "is-here" : "");
      mark.style.setProperty("--subject", categoryDotColour(name));
      li.append(mark);
    }
    const a = blend.el("a", "", blend.el("b", "", item.name), blend.el("span", "", short(item.at)));
    a.href = `#/notes/${due ? item.note || "" : item.id}`;
    a.title = item.subject || "";
    a.addEventListener("click", (e) => (e.preventDefault(), blend.open(item)));
    li.append(a);
    return li;
  };
  const coming = data.due.filter((r) => r.at >= now);
  list.append(...coming.slice(0, 3).reverse().map((r) => row(r, true)));
  list.append(blend.el("li", "blend-lanes-now", coming.length > 3 ? `now, with ${coming.length - 3} more later` : "now"));
  list.append(...data.notes.slice(-most).reverse().map((n) => row(n, false)));
  host.replaceChildren(list);
};
blend.subject = async (name) => {
  switchTab("notes");
  showNotesSection("browse");
  activeCategory = name;
  renderSidebar();
  renderEntries();
};

// --- Dashboard ---------------------------------------------------------------------------------------------------------
blend.dashboard = async () => {
  const page = $("tab-dashboard");
  let open = $("blend-open");
  if (!open) {
    open = blend.el("p", "blend-open");
    open.id = "blend-open";
    const picture = blend.el("section", "blend-lines");
    picture.id = "blend-lines";
    picture.setAttribute("aria-label", "Your subjects through time");
    page.querySelector(".dash-head").after(open);
    $("dash-first-steps").after(picture);
  }
  const data = await blend.read();
  if (blend.dashboard.drawn === data) return;
  blend.dashboard.drawn = data;
  open.replaceChildren(...blend.sentence(data));
  const picture = $("blend-lines");
  picture.hidden = data.notes.length < 3;
  if (!picture.hidden) blend.wide.matches ? blend.lines(picture, data) : blend.lanes(picture, data);
};

// --- Notes -------------------------------------------------------------------------------------------------------------
//: **A note is a page**, drawn by the app's own card (`entryItem`, as the phone's note page is), so a tick, a tag and the
//: menu work here as they do in the list. Beside it, what is already known: each linked note in its own words with the
//: reason it is linked, the notes that point here, and what is due.
blend.note = async (id, { focus = false } = {}) => {
  const page = blend.note.page();
  if (!page) return;
  blend.note.id = id;
  for (const li of $("entry-list").querySelectorAll("li.is-open-note")) li.classList.remove("is-open-note");
  noteRowFor(id)?.classList.add("is-open-note");
  await ensureModule("entryCard");
  const entry = await fullEntry(id).catch(() => null);
  if (blend.note.id !== id) return;
  if (!entry) return page.replaceChildren(), (blend.note.id = null);
  const title = blend.name(entry);
  const article = blend.el("article", "blend-page");
  const list = blend.el("ul", "entry-list blend-page-list");
  const item = entryItem(entry, { actions: true, host: article });
  item.querySelector(".entry-content")?.classList.remove("entry-clamped");
  item.querySelector(":scope > .entry-more")?.remove();
  entryItem.dropRepeatedTitle(item, title);
  let head = item.querySelector(".entry-title");
  if (!head) item.prepend((head = blend.el("p", "entry-title", title)));
  head.setAttribute("role", "heading");
  head.setAttribute("aria-level", "2");
  list.append(item);
  const bar = blend.el("div", "blend-page-bar");
  const edit = blend.el("button", "blend-edit", "Edit");
  edit.type = "button";
  edit.addEventListener("click", () => openNoteEditor(id));
  const made = parseServerTime(entry.created_at);
  const where = blend.el("button", "blend-where", entry.category || "Unfiled");
  where.type = "button";
  where.title = `Show ${entry.category || "unfiled"} notes`;
  where.style.setProperty("--subject", categoryDotColour(entry.category || ""));
  where.addEventListener("click", () => blend.subject(entry.category));
  const actions = item.querySelector(".entry-actions");
  //: The star is said once, by its button; the pencil is the word beside it.
  for (const twin of item.querySelectorAll(".chip.favourite, .entry-actions > button:has(.ph-pencil-simple)")) twin.remove();
  bar.append(where, blend.el("span", "blend-made", made.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })), ...(actions ? [...actions.childNodes] : []), edit);
  article.append(bar, list);
  const beside = blend.el("aside", "blend-beside");
  beside.setAttribute("aria-label", "What you already know");
  page.replaceChildren(article, beside);
  page.scrollTop = 0;
  if (focus) article.tabIndex = -1, article.focus({ preventScroll: true });
  const [data, back] = await Promise.all([blend.read(), apiJson(`/entries/${id}/backlinks`, { silent: true }).catch(() => null)]);
  if (blend.note.id !== id) return;
  beside.replaceChildren(...blend.beside(entry, data, back));
};
//: The first lines of a note as they were written, its title line and its marks taken out.
blend.excerpt = (note, most = 96) => {
  const lines = String(note?.text || "").split("\n").map((l) => l.replace(/^\s*([#>\-*]+|\d+[.)])\s+(\[[ xX]\]\s*)?/, "").replace(/\[\[|\]\]|[*_`]/g, "").trim()).filter(Boolean);
  if (lines[0] === note?.name) lines.shift();
  const words = lines.join(" ");
  return words.length > most ? `${words.slice(0, most).replace(/\s+\S*$/, "")}…` : words;
};
blend.beside = (entry, data, back) => {
  const out = [];
  const gloss = (note, reason) => {
    const a = blend.el("a", "blend-gloss");
    a.href = `#/notes/${note.id}`;
    a.style.setProperty("--subject", categoryDotColour(note.subject || ""));
    a.append(blend.el("b", "", note.name), blend.el("q", "", blend.excerpt(note)));
    if (reason) a.append(blend.el("span", "", reason));
    a.addEventListener("click", (e) => (e.preventDefault(), blend.open({ id: note.id })));
    return a;
  };
  const due = data.due.filter((r) => r.note === entry.id);
  if (due.length) {
    out.push(blend.el("h3", "", "Coming up"), ...due.slice(0, 3).map((r) => {
      const p = blend.el("p", "blend-due", blend.el("b", "", r.name), blend.el("span", "", blend.when(r.at).replace(/^on /, "")));
      return p;
    }));
  }
  const seen = new Set([entry.id]);
  const links = (entry.links || []).filter((l) => !seen.has(l.entry_id) && seen.add(l.entry_id));
  const known = (l) => data.byId.get(l.entry_id) || { id: l.entry_id, name: l.preview, text: "" };
  //: A link with a reason says more than one without, so it comes first.
  links.sort((a, b) => Boolean(b.reason) - Boolean(a.reason));
  if (links.length) {
    out.push(blend.el("h3", "", "What you already know"));
    const rows = links.map((l) => gloss(known(l), l.reason));
    out.push(...rows.slice(0, 5));
    if (rows.length > 5) {
      const more = blend.el("button", "blend-more", `${rows.length - 5} more`);
      more.type = "button";
      more.addEventListener("click", () => more.replaceWith(...rows.slice(5)));
      out.push(more);
    }
  }
  const mentions = (back?.mentions || []).filter((m) => !seen.has(m.id ?? m.entry_id));
  if (mentions.length) out.push(blend.el("h3", "", "Mentioned, not linked"), ...mentions.slice(0, 3).map((m) => gloss(known({ entry_id: m.id ?? m.entry_id, preview: m.preview || m.name || m.title }))));
  if (!out.length) out.push(blend.el("p", "blend-none", "Nothing is linked to this note yet."));
  return out;
};
blend.note.page = () => {
  let page = $("blend-note");
  const layout = document.querySelector("#tab-notes > .layout");
  if (page || !layout || !$("entry-list")) return page;
  page = blend.el("div", "blend-note");
  page.id = "blend-note";
  layout.querySelector(".tab-main").after(page);
  //: "All notes" opens the subjects over the list, where a column of them stood all day.
  const head = $("entries-heading");
  const opener = blend.el("button", "blend-subjects");
  opener.type = "button";
  opener.setAttribute("aria-expanded", "false");
  opener.setAttribute("aria-controls", "sidebar");
  head.replaceWith(opener);
  opener.append(head);
  const shut = (open) => (layout.classList.toggle("shows-subjects", open), opener.setAttribute("aria-expanded", String(open)));
  opener.addEventListener("click", () => shut(!layout.classList.contains("shows-subjects")));
  $("sidebar").addEventListener("click", (e) => e.target.closest("#category-list li") && setTimeout(() => shut(false), 120));
  document.addEventListener("pointerdown", (e) => layout.classList.contains("shows-subjects") && !e.target.closest("#sidebar, .blend-subjects, .action-menu, .modal") && shut(false));
  layout.addEventListener("keydown", (e) => e.key === "Escape" && layout.classList.contains("shows-subjects") && (shut(false), opener.focus()));
  const list = $("entry-list");
  list.addEventListener("click", (e) => {
    const li = e.target.closest("li[data-id]");
    if (!li || !blend.wide.matches || (typeof selectMode !== "undefined" && selectMode) || li.querySelector("textarea")) return;
    if (e.target.closest("button, a, input, select")) return;
    e.stopPropagation();
    blend.note(Number(li.dataset.id));
  }, true);
  //: Single keys on the list, as a list of mail has them: j and k move, Enter reads, e edits.
  document.addEventListener("keydown", (e) => {
    if (document.body.dataset.tab !== "notes" || e.ctrlKey || e.metaKey || e.altKey || !/^[jke]$/.test(e.key)) return;
    if (e.target.closest("input, textarea, select, [contenteditable], .modal") || $("browse").classList.contains("hidden")) return;
    if (e.key === "e") return blend.note.id && (e.preventDefault(), openNoteEditor(blend.note.id));
    const rows = [...list.querySelectorAll("li[data-id]")];
    const at = rows.findIndex((li) => Number(li.dataset.id) === blend.note.id);
    const li = rows[Math.min(rows.length - 1, Math.max(0, at + (e.key === "j" ? 1 : -1)))];
    if (!li) return;
    e.preventDefault();
    li.scrollIntoView({ block: "nearest" });
    blend.note(Number(li.dataset.id));
  });
  let jumped = typeof lastOpenedEntryId === "number" ? lastOpenedEntryId : null;
  new MutationObserver(() => {
    //: A note reached from elsewhere (a search, a link, the graph) is the page too: `flashEntry` says which.
    if (typeof lastOpenedEntryId === "number" && lastOpenedEntryId !== jumped) return blend.note((jumped = lastOpenedEntryId));
    const li = blend.note.id && noteRowFor(blend.note.id);
    if (li) li.classList.add("is-open-note");
    if (!blend.note.id) blend.notes();
  }).observe(list, { childList: true });
  return page;
};
blend.notes = () => {
  if (!blend.wide.matches || !blend.note.page() || blend.note.id) return;
  const first = $("entry-list").querySelector("li[data-id]");
  if (first) blend.note(Number(first.dataset.id));
};
// --- Chat --------------------------------------------------------------------------------------------------------------
//: **An answer beside what it rests on.** The app's own source cards, drawn as the notes they are: number, name, the words
//: used. A press is the card's own press; pointing at a citation points at its source, and the other way about.
blend.answer = (msg) => {
  const cards = [...msg.querySelectorAll(".chat-source-card")];
  const key = cards.map((c) => c.dataset.cite || c.textContent).join("|");
  if (msg.dataset.blendSources === key) return;
  msg.dataset.blendSources = key;
  msg.querySelector(":scope > .blend-sources")?.remove();
  if (!cards.length) return;
  const aside = blend.el("aside", "blend-sources");
  aside.setAttribute("aria-label", "From your notes");
  //: A source wears the number its citation wears in the answer; one the answer never cites wears none.
  const numbers = new Map([...msg.querySelectorAll(".answer-citation")].map((c) => [String(c.dataset.noteId), c.textContent.trim()]));
  const row = (card) => {
    const words = card.querySelector(".chat-source-snippet")?.textContent.trim();
    const kind = card.querySelector(".chat-source-meta");
    const number = numbers.get((card.dataset.obj || card.dataset.cite || "").split(":").pop()) || "";
    const b = blend.el("button", "blend-gloss blend-source", blend.el("b", "", number && `${number} `, blend.el("span", "", card.querySelector(".chat-source-title")?.textContent.trim() || "Note")));
    b.type = "button";
    b.dataset.number = number;
    const subject = card.querySelector("[data-category-dot]")?.dataset.categoryDot;
    if (subject) b.style.setProperty("--subject", categoryDotColour(subject));
    if (words) b.append(blend.el("q", "", words));
    if (kind?.textContent.trim()) b.append(blend.el("small", "", kind.textContent.trim()));
    b.addEventListener("click", () => card.click());
    return b;
  };
  aside.append(...cards.slice(0, 5).map(row));
  if (cards.length > 5) {
    const more = blend.el("button", "blend-more", `${cards.length - 5} more`);
    more.type = "button";
    more.addEventListener("click", () => more.replaceWith(...cards.slice(5).map(row)));
    aside.append(more);
  }
  msg.append(aside);
};
blend.cited = (e) => {
  const on = e.type === "pointerover" || e.type === "focusin";
  const cite = e.target.closest?.(".answer-citation-link");
  const source = e.target.closest?.(".blend-source");
  const msg = (cite || source)?.closest(".msg");
  if (!msg) return;
  const number = cite ? cite.textContent.trim() : source.dataset.number;
  for (const b of msg.querySelectorAll(".blend-source")) b.classList.toggle("is-cited", on && b.dataset.number === number);
  for (const c of msg.querySelectorAll(".answer-citation-link")) c.classList.toggle("is-cited", on && c.textContent.trim() === number);
};
blend.chat = () => {
  const list = $("chat-messages");
  if (!list || blend.chat.on) return;
  blend.chat.on = true;
  let soon = 0;
  const all = () => {
    soon = 0;
    for (const msg of list.querySelectorAll(".msg.assistant")) blend.answer(msg);
  };
  new MutationObserver(() => (soon ||= setTimeout(all, 150))).observe(list, { childList: true, subtree: true });
  for (const type of ["pointerover", "pointerout", "focusin", "focusout"]) list.addEventListener(type, blend.cited);
  all();
};

// --- Timeline ----------------------------------------------------------------------------------------------------------
//: **The feed on its subjects' lines**: every row's stop is on the lane of its subject, dotted above now and solid below,
//: the picture Dashboard has, at the size of a page. The feed draws and windows its own rows; this only marks them.
blend.timeline = async () => {
  const feed = $("timeline-feed");
  if (!feed) return;
  const data = await blend.read();
  const tally = new Map();
  for (const n of data.notes) if (n.subject !== "Unfiled") tally.set(n.subject, (tally.get(n.subject) || 0) + 1);
  const subjects = [...tally].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([name]) => name);
  feed.style.setProperty("--lanes", subjects.length);
  subjects.forEach((name, i) => feed.style.setProperty(`--lane-${i}`, categoryDotColour(name)));
  const colour = (i) => `var(--lane-${i})`;
  const image = subjects.map((_, i) => `linear-gradient(${blend.dark() ? `oklch(from ${colour(i)} max(l, 0.74) c h)` : colour(i)} 0 0)`);
  feed.style.setProperty("--lanes-image", image.join(","));
  feed.style.setProperty("--lanes-place", subjects.map((_, i) => `${i * 14 + 4}px 0`).join(","));
  const mark = () => {
    const now = new Date();
    let last = null;
    for (const li of feed.querySelectorAll(".timeline-row")) {
      const row = timelineById.get(li.dataset.key);
      //: A reminder has no subject of its own: it stands on its note's.
      const due = row?.kind === "reminder" && data.due.find((r) => String(r.id) === String(row.id) || r.name === row.title);
      const lane = subjects.indexOf(due ? due.subject : row?.category);
      li.style.setProperty("--lane", lane);
      if (lane >= 0) li.style.setProperty("--subject", colour(lane));
      li.classList.toggle("has-stop", lane >= 0);
      const ahead = Boolean(row?.when && row.when > now);
      li.classList.toggle("is-ahead", ahead);
      li.classList.toggle("is-now", !ahead && last === true);
      last = ahead;
    }
    for (const head of feed.querySelectorAll(".timeline-bucket-head")) {
      const first = head.parentElement.querySelector(".timeline-row");
      head.classList.toggle("is-ahead", Boolean(first ? first.classList.contains("is-ahead") : head.parentElement.dataset.bucket > todayKeyOf(now)));
    }
  };
  const todayKeyOf = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  blend.timeline.mark = mark;
  mark();
  if (blend.timeline.on) return;
  blend.timeline.on = true;
  let soon = 0;
  new MutationObserver(() => (soon ||= requestAnimationFrame(() => ((soon = 0), blend.timeline.mark())))).observe(feed, { childList: true, subtree: true });
};
blend.dark = () => document.documentElement.dataset.mode === "dark";

//: The phone's note page gets the same company: what is already known, under the note, in place of its link chips.
new MutationObserver(async (changes) => {
  const sheet = changes.flatMap((c) => [...c.addedNodes]).find((n) => n.dataset?.sheet === "note");
  const id = Number(location.hash.match(/notes\/(\d+)/)?.[1] || blend.note.tapped);
  const list = sheet?.querySelector(".note-page-list");
  if (!list || !id) return;
  const beside = blend.el("li", "blend-beside");
  list.append(beside);
  const [entry, data] = await Promise.all([fullEntry(id), blend.read()]).catch(() => []);
  if (entry) beside.replaceChildren(...blend.beside(entry, data, null));
}).observe(document.body, { childList: true });
document.addEventListener("click", (e) => (blend.note.tapped = e.target.closest?.("#entry-list li[data-id]")?.dataset.id || blend.note.tapped), true);
document.addEventListener("notebook-written", () => {
  blend.data = null;
  clearTimeout(blend.again);
  blend.again = setTimeout(() => (document.body.dataset.tab === "notes" && blend.note.id ? blend.note(blend.note.id) : blend.arrive()), 400);
});
blend.arrive = () => {
  const name = document.body.dataset.tab;
  if (name === "dashboard") blend.dashboard();
  if (name === "notes") blend.notes();
  if (name === "chat") blend.chat();
  if (name === "timeline") blend.timeline();
};
new MutationObserver(blend.arrive).observe(document.body, { attributes: true, attributeFilter: ["data-tab"] });
