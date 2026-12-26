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

// --- The frame -----------------------------------------------------------------------------------------------------------
//: **One rail and one line in place of three bars.** The page's own main button is moved to the one spot it always has, so
//: its menu, its state and its words stay its own; what the bars held as pictures is in More by name, pressed through the
//: button it always was.
blend.shell = () => {
  if (blend.shell.on || !blend.wide.matches) return;
  blend.shell.on = true;
  const line = blend.el("div", "blend-line");
  const find = blend.el("button", "blend-find", blend.el("i", "ph ph-magnifying-glass"), blend.el("span", "", "Find or do anything"), blend.el("kbd", "", $("dash-find")?.querySelector("kbd")?.textContent || ""));
  find.type = "button";
  find.id = "blend-find";
  find.addEventListener("click", () => $("dash-find").click());
  const main = blend.el("div", "blend-main");
  line.append(find, main);
  const parts = blend.el("div", "blend-parts", $("notes-subtabs"));
  document.body.append(parts, line);
  //: Dashboard's box already takes a note, so its button holds the rest: your own Quick access, by name.
  const own = blend.el("button", "blend-new", blend.el("i", "ph ph-plus ph-lead"), "New");
  own.type = "button";
  own.setAttribute("aria-haspopup", "menu");
  own.addEventListener("click", () => blend.menu(own, (row) => {
    for (const link of document.querySelectorAll("#dash-quicklinks .quick-link")) row(link.querySelector("i")?.className || "", (link.querySelector(".quick-link-label") || link).textContent.trim(), link);
  }));
  main.append(own);
  blend.shell.place = () => {
    const tab = document.body.dataset.tab;
    const at = document.querySelector(BLEND_MAIN[tab] || "none");
    const node = at?.closest(".menu-wrap, .split-button, .doc-dock-menu") || at;
    if (node && node.parentElement !== main) main.append(node), (node.dataset.main = tab);
    for (const kid of main.children) kid.classList.toggle("is-here", kid.dataset.main === tab || (kid === own && ![...main.children].some((k) => k.dataset.main === tab)));
    document.documentElement.style.setProperty("--line-end", `${line.offsetWidth}px`);
  };
  const busy = blend.el("div", "blend-busy", ...["status-task", "status-timer", "status-activity"].map($).filter(Boolean));
  const foot = blend.el("div", "blend-foot");
  const place = (icon, word, act) => {
    const b = blend.el("button", "", blend.el("i", `ph ph-${icon}`), blend.el("span", "", word));
    b.type = "button";
    b.addEventListener("click", act);
    foot.append(b);
    return b;
  };
  $("top-bar").append(busy, foot);
  blend.side();
  foot.append($("notif-btn").closest(".notif-wrap"));
  place("gear-six", "Settings", () => $("settings-btn").click());
  const more = place("dots-three", "More", () => blend.more(more));
  more.setAttribute("aria-haspopup", "menu");
};
const BLEND_MAIN = { notes: "#notes-new-note", library: "#library-new-doc", reminders: "#reminders-new", timeline: "#timeline-add", graph: "#graph-add-node", chat: "#chat-new" };
//: Library's two rows of choices are one column: what kind of thing, with how many. A kind that only filters All is a press
//: on All and the filter, so every row in it does the same thing.
blend.side = () => {
  const side = blend.el("div", "blend-side", $("library-subtabs"), $("library-filters"));
  side.dataset.for = "library";
  document.body.append(side);
  const all = $("library-subtab-all");
  side.addEventListener("click", (e) => {
    const chip = e.target.closest(".library-chip");
    if (chip && !all.classList.contains("active")) all.click();
    if (e.target.closest("#library-subtab-all") && libraryKind !== "all") $("library-filters").querySelector('[data-kind="all"]')?.click();
    side.classList.toggle("has-kind", libraryKind !== "all" && all.classList.contains("active"));
  });
  for (const field of document.querySelectorAll("#tab-library .dock-search input, #tab-reminders .dock-search input")) field.placeholder = "Filter";
};

//: One menu, for whatever a button holds: each row an icon, a word and the button it presses.
blend.menu = (opener, fill) => {
  const was = $("blend-more-menu");
  if (was) return was.hidePopover();
  const menu = blend.el("div", "blend-more-menu");
  menu.id = "blend-more-menu";
  menu.popover = "auto";
  menu.setAttribute("role", "menu");
  fill((icon, word, real) => {
    if (!real) return;
    const b = blend.el("button", "", blend.el("i", icon), word);
    b.type = "button";
    b.disabled = Boolean(real.disabled);
    b.setAttribute("role", "menuitem");
    b.addEventListener("click", () => (menu.hidePopover(), real.click()));
    menu.append(b);
  }, () => menu.append(document.createElement("hr")));
  menu.addEventListener("keydown", (e) => {
    if (!["ArrowDown", "ArrowUp"].includes(e.key)) return;
    e.preventDefault();
    const all = [...menu.querySelectorAll("button:enabled")];
    all.at((all.indexOf(document.activeElement) + (e.key === "ArrowDown" ? 1 : -1)) % all.length)?.focus();
  });
  menu.addEventListener("toggle", (e) => e.newState === "closed" && (menu.remove(), opener.setAttribute("aria-expanded", "false"), opener.focus()));
  document.body.append(menu);
  menu.showPopover();
  opener.setAttribute("aria-expanded", "true");
  const r = opener.getBoundingClientRect();
  if (r.left < 200) Object.assign(menu.style, { left: `${r.right + 8}px`, bottom: `${Math.max(12, innerHeight - r.bottom)}px`, top: "auto", right: "auto" });
  else Object.assign(menu.style, { right: `${innerWidth - r.right}px`, top: `${r.bottom + 6}px`, left: "auto", bottom: "auto" });
  menu.querySelector("button:enabled")?.focus();
};
//: Everything the two bars held as a picture, by its name.
blend.more = (opener) => blend.menu(opener, (put, rule) => {
  const row = (icon, word, id) => $(id) && (id === "ai-status" || !$(id).classList.contains("hidden")) && put(`ph ph-${icon}`, word, $(id));
  row("arrow-left", "Back", "status-back");
  row("arrow-right", "Forward", "status-forward");
  row("clock-counter-clockwise", "Where you have been", "status-nav-history");
  row("arrow-u-up-left", "Undo", "status-undo");
  row("arrow-u-up-right", "Redo", "status-redo");
  rule();
  row("sun", "Theme", "theme-btn");
  row("arrows-out-simple", "Full screen", "fullscreen-btn");
  row("tray", "Tray", "status-tray");
  row("robot", "Ask an agent", "status-agent");
  row("lifebuoy", "Ask how something works", "status-guide");
  row("sparkle", "What Atlas is doing", "ai-status");
  row("shield-check", "What leaves this computer", "privacy-chip");
  row("wifi-high", "Open on your phone", "status-lan");
  rule();
  row("lock-simple", "Lock", "lock-btn");
  row("power", "Quit Tessellate", "quit-btn");
});

// --- Hold Alt ------------------------------------------------------------------------------------------------------------
//: **The keyboard, learned in place.** Hold Alt and every control in view wears its letter; Alt and the letter presses it.
//: The rail's letters never move. A quick Alt, and any combination that is not a letter on show, stay the browser's.
blend.keys = () => {
  const rail = { dashboard: "D", notes: "N", library: "L", reminders: "R", timeline: "T", graph: "G", chat: "C" };
  let shown = null;
  let timer = 0;
  const hide = () => {
    clearTimeout(timer);
    timer = 0;
    for (const { badge } of shown?.values() || []) badge.remove();
    shown = null;
  };
  const seen = (node) => {
    const r = node.getBoundingClientRect();
    if (r.width < 8 || r.height < 8 || r.top < 0 || r.bottom > innerHeight || r.right > innerWidth || !node.checkVisibility({ visibilityProperty: true, opacityProperty: true })) return null;
    return node.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)) || node.matches(".blend-parts *, #tab-bar *") ? r : null;
  };
  const show = () => {
    hide();
    shown = new Map();
    const put = (node, letter) => {
      const r = seen(node);
      if (!r || !letter || shown.has(letter)) return;
      const badge = blend.el("span", "blend-key", letter);
      badge.setAttribute("aria-hidden", "true");
      badge.style.left = `${Math.max(14, r.width > 60 && r.height > 44 ? r.right - 14 : r.left + 6)}px`;
      badge.style.top = `${Math.max(12, r.top + 6)}px`;
      shown.set(letter, { node, badge });
    };
    for (const [tab, letter] of Object.entries(rail)) put($(`tab-btn-${tab}`), letter);
    put($("blend-find"), "F");
    const open = document.querySelector(".modal:not(.hidden), dialog[open]");
    const room = open || document;
    const rest = room.querySelectorAll(open ? "button, input, select, textarea" : ".blend-main button, .blend-foot button, .blend-parts button, .tab-page:not(.hidden) :is(.dock, .blend-page-bar, .blend-box, .chat-dock, .library-filters) :is(button, input, select, textarea, summary)");
    for (const node of rest) {
      const name = `${node.getAttribute("aria-label") || node.innerText || node.placeholder || ""}`.toUpperCase().replace(/[^A-Z]/g, "");
      put(node, [...name, ..."QWZXJKVYBPUHMIOASE"].find((l) => !shown.has(l) && !Object.values(rail).includes(l)));
    }
    document.body.append(...[...shown.values()].map((s) => s.badge));
  };
  document.addEventListener("keydown", (e) => {
    if (e.key === "Alt" && !e.ctrlKey && !e.shiftKey && !e.metaKey) {
      if (!e.repeat && !shown && !timer) timer = setTimeout(show, 350);
      if (shown) e.preventDefault();
      return;
    }
    clearTimeout(timer);
    timer = 0;
    const hit = shown?.get(e.code.replace("Key", ""));
    if (!shown) return;
    hide();
    if (!hit) return;
    e.preventDefault();
    e.stopPropagation();
    hit.node.matches("input, textarea, select") ? hit.node.focus() : hit.node.click();
  }, true);
  document.addEventListener("keyup", (e) => {
    if (e.key !== "Alt") return;
    if (shown) e.preventDefault();
    hide();
  }, true);
  window.addEventListener("blur", hide);
};

// --- Dashboard ---------------------------------------------------------------------------------------------------------
//: **The one box.** Enter does what the lit word says; a question lights Ask, "remind me" lights Remind, a press overrides.
blend.box = () => {
  const box = blend.el("form", "blend-box");
  const field = blend.el("textarea");
  field.id = "blend-box-text";
  field.rows = 1;
  field.placeholder = "Write something down, or ask your notes";
  field.setAttribute("aria-label", field.placeholder);
  const foot = blend.el("div", "blend-box-foot");
  foot.setAttribute("role", "radiogroup");
  foot.setAttribute("aria-label", "What Enter does");
  const go = blend.el("button", "blend-box-go");
  let kind = "note";
  let chosen = false;
  const kinds = { note: ["Note", "Keep note"], ask: ["Ask", "Ask your notes"], remind: ["Remind me", "Set reminder"] };
  const set = (name) => {
    kind = name;
    for (const b of foot.querySelectorAll("[role=radio]")) b.setAttribute("aria-checked", String(b.dataset.kind === name));
    go.textContent = kinds[name][1];
    go.hidden = !field.value.trim();
  };
  for (const [name, [word]] of Object.entries(kinds)) {
    const b = blend.el("button", "", word);
    b.type = "button";
    b.dataset.kind = name;
    b.setAttribute("role", "radio");
    b.addEventListener("click", () => ((chosen = true), set(name), field.focus()));
    foot.append(b);
  }
  foot.append(go);
  const read = () => {
    const text = field.value.trim();
    if (!text) chosen = false;
    if (!chosen) set(/\?$/.test(text) ? "ask" : /^remind me\b/i.test(text) ? "remind" : "note");
    else set(kind);
  };
  field.addEventListener("input", read);
  field.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) e.preventDefault(), box.requestSubmit();
  });
  box.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = field.value.trim();
    if (!text) return;
    go.disabled = true;
    try {
      if (kind === "ask") {
        switchTab("chat");
        $("chat-new").click();
        await sendChatMessage(text);
      } else if (kind === "remind") {
        toast(reminderMadeUndo.says(await reminderMadeUndo.make(text)));
      } else {
        const made = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: text, defer_filing: true }) });
        blend.floor.fresh = made.id;
      }
      field.value = "";
      if (kind !== "ask") blend.data = null, blend.dashboard(), loadEntries();
    } finally {
      read();
    }
  });
  box.append(field, foot);
  read();
  return box;
};

//: **The floor**: one tile a note, one patch a subject. A patch grows outward from its middle, so its oldest notes are its
//: heart and what is new is at its edge, still bright. Point at a tile and the notes it is joined to light up with it: the
//: constellation, on a floor. From the keyboard it is one stop of the Tab walk and the arrows step to the nearest tile.
blend.floor = (host, { notes, due, byId }) => {
  const W = host.clientWidth;
  const H = host.clientHeight;
  if (!W || !H) return;
  const shown = notes.slice(-600);
  const groups = new Map();
  for (const n of shown) groups.set(n.subject, [...(groups.get(n.subject) || []), n]);
  const subjects = [...groups.keys()].sort((a, b) => groups.get(b).length - groups.get(a).length);
  const r = Math.max(9, Math.min(34, Math.sqrt((W * H * 0.62) / (Math.max(shown.length, 24) * 2.6))));
  const step = r * Math.sqrt(3);
  const cells = [];
  for (let row = -1; row * r * 1.5 < H + r; row++) for (let col = -1; col * step < W + step; col++) cells.push({ x: col * step + (row & 1 ? step / 2 : 0), y: row * r * 1.5 });
  //: Seeds on a sunflower spiral, the largest in the middle; each patch then takes its nearest free cell in its turn.
  const room = Math.min(W, H) * 0.44;
  const seeds = subjects.map((name, i) => {
    const far = subjects.length > 1 ? Math.sqrt((i + 0.35) / subjects.length) : 0;
    const turn = i * 2.39996 - 0.9;
    return { name, x: W / 2 + Math.cos(turn) * far * W * 0.38, y: H * 0.45 + Math.sin(turn) * far * Math.max(room, H * 0.36), left: [...groups.get(name)] };
  });
  const free = new Set(cells.filter((c) => c.y > r * 0.6 && c.y < H - 92 && c.x > step * 0.6 && c.x < W - step * 0.6));
  const tiles = [];
  //: The patch furthest behind its share takes the next cell, so all of them close together and none is walled in; a cell
  //: that touches its own patch is worth a longer reach than one that does not.
  for (const s of seeds) (s.all = s.left.length), (s.own = []);
  while (free.size) {
    const s = seeds.filter((x) => x.left.length).sort((x, y) => x.own.length / x.all - y.own.length / y.all)[0];
    if (!s) break;
    let best = null;
    let near = Infinity;
    for (const c of free) {
      const touches = !s.own.length || s.own.some((o) => Math.hypot(o.x - c.x, o.y - c.y) < step * 1.1);
      const d = Math.hypot(c.x - s.x, c.y - s.y) + (touches ? 0 : 1e4);
      if (d < near) (near = d), (best = c);
    }
    free.delete(best);
    const tile = { note: s.left.shift(), ...best };
    s.own.push(tile);
    tiles.push(tile);
  }
  const points = (x, y, size) => [0, 1, 2, 3, 4, 5].map((i) => `${(x + size * Math.sin((i * Math.PI) / 3)).toFixed(1)},${(y - size * Math.cos((i * Math.PI) / 3)).toFixed(1)}`).join(" ");
  const svg = blend.svg("svg", { viewBox: `0 0 ${W} ${H}`, tabindex: 0, role: "application", "aria-label": `${shown.length} notes as tiles. Arrow keys move, Enter opens.` });
  const ground = blend.svg("path", { class: "blend-cell", d: cells.map((c) => `M${points(c.x, c.y, r).replaceAll(" ", "L")}Z`).join("") }, svg);
  ground.setAttribute("aria-hidden", "true");
  const now = Date.now();
  const at = new Map();
  for (const t of tiles) {
    const days = (now - t.note.at) / 86400000;
    const lit = 0.74 - 0.31 * Math.min(1, Math.sqrt(Math.max(0, days) / 45));
    t.shape = blend.svg("polygon", { points: points(t.x, t.y, r - 1.25), class: `blend-tile${t.note.id === blend.floor.fresh ? " is-new" : ""}` }, svg);
    t.shape.style.fill = `oklch(from ${categoryDotColour(t.note.subject)} ${lit.toFixed(3)} ${(0.055 + (lit - 0.43) * 0.2).toFixed(3)} h)`;
    at.set(t.note.id, t);
  }
  for (const d of due) {
    const t = at.get(d.note);
    if (t && !t.due) t.due = d, blend.svg("circle", { cx: t.x, cy: t.y, r: Math.max(2.5, r * 0.16), class: "blend-due-dot" }, svg);
  }
  const joins = blend.svg("path", { class: "blend-joins" }, svg);
  for (const s of seeds) {
    //: The name stands on the patch's heart, its oldest and darkest tiles.
    const own = s.own.slice(0, 3);
    if (!own.length) continue;
    const word = blend.svg("text", { class: "blend-patch-name", x: own.reduce((a, t) => a + t.x, 0) / own.length, y: own.reduce((a, t) => a + t.y, 0) / own.length + 5 }, svg);
    word.textContent = s.name;
    word.addEventListener("click", () => blend.subject(s.name));
  }
  const says = blend.el("div", "blend-floor-says");
  const rest = () => says.replaceChildren(blend.el("b", "", `${notes.length} notes`), blend.el("span", "", due.length ? "Bright is new. A white dot has something due." : "Bright is new."));
  let picked = null;
  const pick = (t) => {
    if (t === picked) return;
    for (const x of tiles) x.shape.classList.remove("is-picked", "is-lit");
    picked = t;
    host.classList.toggle("is-picking", Boolean(t));
    if (!t) return joins.setAttribute("d", ""), rest();
    const near = [...new Set([...t.note.to, ...notes.filter((n) => n.to.includes(t.note.id)).map((n) => n.id)])].map((id) => at.get(id)).filter(Boolean);
    t.shape.classList.add("is-picked", "is-lit");
    for (const n of near) n.shape.classList.add("is-lit");
    joins.setAttribute("d", near.map((n) => `M${t.x},${t.y}L${n.x},${n.y}`).join(""));
    says.replaceChildren(blend.el("b", "", t.note.name), blend.el("span", "", [t.note.subject, blend.when(t.note.at), t.due && `due ${blend.when(t.due.at)}`, near.length && `joined to ${near.length}`].filter(Boolean).join(", ")));
  };
  const under = (e) => {
    const box = svg.getBoundingClientRect();
    const x = e.clientX - box.x;
    const y = e.clientY - box.y;
    const t = tiles.reduce((a, b) => ((b.x - x) ** 2 + (b.y - y) ** 2 < (a.x - x) ** 2 + (a.y - y) ** 2 ? b : a), tiles[0]);
    return t && Math.hypot(t.x - x, t.y - y) < Math.max(r, 16) ? t : null;
  };
  svg.addEventListener("pointermove", (e) => e.pointerType !== "touch" && pick(under(e)));
  svg.addEventListener("pointerleave", () => pick(null));
  svg.addEventListener("click", (e) => {
    if (e.target.closest(".blend-patch-name")) return;
    const t = under(e);
    if (t) blend.open(t.note);
  });
  svg.addEventListener("focus", () => svg.matches(":focus-visible") && !picked && pick(tiles.reduce((a, b) => (b.note.at > a.note.at ? b : a), tiles[0])));
  svg.addEventListener("blur", () => pick(null));
  svg.addEventListener("keydown", (e) => {
    const way = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[e.key];
    if (e.key === "Enter" && picked) return e.preventDefault(), blend.open(picked.note);
    if (!way || !picked) return;
    e.preventDefault();
    const ahead = tiles.map((t) => ({ t, along: (t.x - picked.x) * way[0] + (t.y - picked.y) * way[1], off: Math.abs((t.x - picked.x) * way[1]) + Math.abs((t.y - picked.y) * way[0]) })).filter((o) => o.along > 2);
    if (ahead.length) pick(ahead.reduce((a, b) => (b.along + b.off * 2 < a.along + a.off * 2 ? b : a)).t);
  });
  rest();
  host.replaceChildren(svg, says);
  blend.floor.fresh = null;
};
blend.dashboard = async () => {
  const page = $("tab-dashboard");
  let open = $("blend-open");
  if (!open) {
    open = blend.el("p", "blend-open");
    open.id = "blend-open";
    const floor = blend.el("section", "blend-floor");
    floor.id = "blend-floor";
    floor.setAttribute("aria-label", "Your notebook as a floor of tiles");
    page.querySelector(".dash-head").after(open, blend.box());
    //: Wide, it stands beside the page and does not scroll with it; on a phone it is the next thing down.
    blend.wide.matches ? document.body.append(floor) : page.querySelector(".blend-box").after(floor);
    new ResizeObserver(() => blend.dashboard.data && blend.floor(floor, blend.dashboard.data)).observe(floor);
  }
  const data = await blend.read();
  if (blend.dashboard.data === data) return;
  blend.dashboard.data = data;
  open.replaceChildren(...blend.sentence(data));
  blend.floor($("blend-floor"), data);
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
  blend.shell();
  blend.shell.place?.();
  if (name === "dashboard") blend.dashboard();
  if (name === "notes") blend.notes();
  if (name === "chat") blend.chat();
  if (name === "timeline") blend.timeline();
};
//: After the app has wired itself: the frame moves nodes its own files look up as they load.
const blendStart = () => {
  if (typeof whenScriptsLoaded !== "function") return setTimeout(blendStart, 30);
  return whenScriptsLoaded().then(() => {
    blend.arrive();
    new MutationObserver(blend.arrive).observe(document.body, { attributes: true, attributeFilter: ["data-tab"] });
    blend.keys();
  });
};
blendStart();
