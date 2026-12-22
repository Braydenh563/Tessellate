// reply-kit.js: what the app draws into a reply beside its words (INBOX 1300
// C06, the owner: "I want the composer and ai's responses to be more visually
// impressive and interactive helped by the app").
//
// Lazy (`LAZY_MODULES.replyKit` in lazy-entries.js, with reply-kit-lazy.css). One renderer for
// every answer surface (Chat, Ask, the popup agent), whoever wrote the words:
// the stream's `panel` event names what to draw (routes_chat `reply_panel`),
// and a model's answer gets the same panel a composed one does (CHAT_PLAN
// decision 75: the panel assists the model, it never replaces it).

//: "statistics": the notebook in cards with small charts (`GET /statistics`,
//: the Statistics page's own call), and the way into that page.
//: "calculator": a sum's or a conversion's way into the calculator, question in it.
//: "timeline" (INBOX 1333): notes over /today, /recent or an empty day, a spark line.
(() => {
  window.ReplyKit = window.ReplyKit || {};
  const Kit = window.ReplyKit;

  const REPLY_PANELS = {
    statistics: () => replyStatsPanel(),
    timeline: (event) => replyTimelinePanel(event),
    calculator: (event) => replyCalcPanel(event),
    open_items: (event, holder) => replyOpenPanel(event, holder),
  };

  function renderReplyPanel(holder, event) {
    const build = REPLY_PANELS[event?.panel] || Kit.panels?.[event?.panel];
    if (!holder || !build) return null;
    const panel = build(event, holder);
    if (panel) holder.appendChild(panel);
    return panel;
  }

  //: Every panel an answer carries, drawn in order: a `web` list (the pages a
  //: search found, or the one page read: ask-compose.js's cards and reader) or
  //: a `panel` event. `before` keeps a page read above the popup's answer.
  function replyDrawAll(holder, panels, before = null) {
    return ensureModule("askCompose").then(() => {
      for (const event of panels) {
        if (event.web && !event.web.length) continue;
        const drawn = event.web ? renderWebSources(holder, event.web, { read: Boolean(event.read) }) : renderReplyPanel(holder, event);
        if (drawn && before) holder.insertBefore(drawn, before);
      }
    });
  }

  function replyPanelShell(cls, label, icon) {
    const panel = document.createElement("section");
    panel.className = `reply-panel ${cls}`;
    panel.setAttribute("aria-label", label);
    const head = document.createElement("div");
    head.className = "reply-panel-head";
    const title = document.createElement("span");
    title.className = "reply-panel-title";
    setLabel(title, `${icon} ${label}`);
    head.appendChild(title);
    panel.appendChild(head);
    return { panel, head };
  }

  // --- elsewhere in your notebook ----------------------------------------------

  // The related row: notes linked to the cited ones (`_linked_notes`), or on the
  // empty path documents, chats and reminders holding the question's words
  // (`_related_elsewhere`), instead of a dead-end "I couldn't find any notes".
  // Chips, as every "here is something to open" row, landing on the thing itself.
  function mutedSpan(cls, text) {
    const span = document.createElement("span");
    span.className = `muted ${cls}`;
    span.textContent = text;
    return span;
  }

  function renderRelatedElsewhere(target, items) {
    if (!target || !items || !items.length) return;
    const row = Object.assign(document.createElement("div"), { className: "answer-related" });
    row.appendChild(mutedSpan("answer-grounding-label", "Elsewhere in your notebook:"));
    const icons = { document: "ph:file-text", chat: "ph:chat-circle", reminder: "ph:bell", note: "ph:note" };
    const groups = new Map(); //: L-chat-1656: notes sharing a reason sit under it, said once.
    for (const item of items) groups.set(item.reason || "", [...(groups.get(item.reason || "") || []), item]);
    for (const [reason, group] of groups) {
      const block = Object.assign(document.createElement("div"), { className: "answer-related-group" });
      block.setAttribute("role", "group");
      if (reason) block.appendChild(mutedSpan("answer-related-why", reason));
      const chips = Object.assign(document.createElement("div"), { className: "answer-related-chips" });
      for (const item of group) {
        const button = Object.assign(document.createElement("button"), { type: "button", className: "chip chip-interactive answer-related-chip" });
        setNoteLabel(button, icons[item.kind] || "ph:link", item.label || item.kind, 120);
        button.title = `Open this ${item.kind}${item.reason ? `: ${item.reason}` : ""}`;
        button.addEventListener("click", () => {
          const go = { document: () => (switchTab("documents"), openDocument(item.id)), chat: () => (switchTab("chat"), openConversation?.(item.id)), reminder: () => flashReminder(item.id), note: () => flashEntry(item.id) };
          go[item.kind]?.();
        });
        chips.appendChild(button);
      }
      row.appendChild(block).appendChild(chips);
    }
    target.appendChild(row);
  }

  // --- the notebook in cards ---------------------------------------------------

  //: One count a card: its icon, the figure, what it counts, one muted line and
  //: a small chart. A card is a fact, never a control (DESIGN.md, "A chip"):
  //: the one way on is the head's Open Statistics.
  function replyStatCard({ icon, value, label, line, chart }) {
    const card = document.createElement("div");
    card.className = "reply-stat";
    card.setAttribute("role", "group");
    const figure = document.createElement("div");
    figure.className = "reply-stat-top";
    const glyph = document.createElement("i");
    glyph.className = `ph ph-${icon} reply-stat-icon`;
    glyph.setAttribute("aria-hidden", "true");
    const number = document.createElement("strong");
    number.className = "reply-stat-value";
    number.textContent = Number(value || 0).toLocaleString();
    figure.append(glyph, number);
    const name = document.createElement("span");
    name.className = "reply-stat-label";
    name.textContent = label;
    card.append(figure, name);
    if (line) {
      const said = document.createElement("span");
      said.className = "muted reply-stat-line";
      said.textContent = line;
      card.appendChild(said);
    }
    if (chart) card.appendChild(chart);
    card.setAttribute("aria-label", `${Number(value || 0).toLocaleString()} ${label}${line ? `, ${line}` : ""}`);
    return card;
  }

  const REPLY_SVG_NS = "http://www.w3.org/2000/svg";

  //: A line of counts over time, no axes: the trend is the point and the
  //: numbers are in its label (and on the Statistics page).
  function replySpark(values, label) {
    const svg = document.createElementNS(REPLY_SVG_NS, "svg");
    svg.setAttribute("class", "reply-spark");
    svg.setAttribute("viewBox", "0 0 100 28");
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", label);
    const top = Math.max(1, ...values);
    const step = values.length > 1 ? 100 / (values.length - 1) : 100;
    const points = values.map((v, i) => [i * step, 26 - (v / top) * 23]);
    const line = points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
    const area = document.createElementNS(REPLY_SVG_NS, "polygon");
    area.setAttribute("class", "reply-spark-area");
    area.setAttribute("points", `0,28 ${line} 100,28`);
    const stroke = document.createElementNS(REPLY_SVG_NS, "polyline");
    stroke.setAttribute("class", "reply-spark-line");
    stroke.setAttribute("points", line);
    stroke.setAttribute("vector-effect", "non-scaling-stroke");
    svg.append(area, stroke);
    return svg;
  }

  //: A share as a filled track: a full-width bar scaled from the left, never a
  //: width that grows (DESIGN.md, "An animation of anything").
  function replyMeter(share, label) {
    const track = document.createElement("div");
    track.className = "reply-meter";
    track.setAttribute("role", "img");
    track.setAttribute("aria-label", label);
    const fill = document.createElement("span");
    fill.className = "reply-meter-fill";
    fill.dataset.share = String(Math.max(0, Math.min(1, share || 0)));
    track.appendChild(fill);
    return track;
  }

  //: This week against last, as two short bars on one scale.
  function replyCompare(now, before, label) {
    const box = document.createElement("div");
    box.className = "reply-compare";
    box.setAttribute("role", "img");
    box.setAttribute("aria-label", label);
    const top = Math.max(1, now, before);
    for (const [value, cls] of [[now, "is-now"], [before, "is-before"]]) {
      const track = document.createElement("span");
      track.className = `reply-compare-bar ${cls}`;
      const fill = document.createElement("span");
      fill.className = "reply-meter-fill";
      fill.dataset.share = String(value / top);
      track.appendChild(fill);
      box.appendChild(track);
    }
    return box;
  }

  //: The meters fill once they are on the page: a transform through the CSSOM
  //: (the CSP refuses a style attribute), so nothing lays out.
  function replyFillMeters(panel) {
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        for (const fill of panel.querySelectorAll(".reply-meter-fill")) fill.style.transform = `scaleX(${fill.dataset.share || 0})`;
      })
    );
  }

  function replyMonthName(key) {
    const [year, month] = String(key).split("-").map(Number);
    return new Date(year, (month || 1) - 1, 1).toLocaleDateString(undefined, { month: "short" });
  }

  //: The Statistics page's own payload, all time and this week: a figure or a chart by its key, 0 where it has none.
  function replyStatCards(all, weekPage) {
    const figure = (page, key) => [...page.headline, ...page.sections.flatMap((section) => section.figures)].find((one) => one.key === key) || { value: 0, before: 0 };
    const count = (key) => figure(all, key).value;
    const book = { notes: count("notes"), words: count("words"), tags: count("tags"), categories: count("categories"), links: count("links") };
    const rem = { open: count("reminders_open"), made: count("reminders"), done: count("reminders_done"), late: count("reminders_late") };
    const months = (all.sections.flatMap((section) => section.charts).find((chart) => chart.key === "notes-month")?.rows || []).slice(-12);
    const growth = months.map((row) => row.value);
    const busiest = months.reduce((best, row) => (row.value > (best?.value || 0) ? row : best), null);
    const [thisWeek, lastWeek] = ["value", "before"].map((side) => ({ notes: figure(weekPage, "notes")[side] || 0, words: figure(weekPage, "words")[side] || 0 }));
    const linked = count("linked");
    const plural = (n, one, many = `${one}s`) => (n === 1 ? one : many);
    return [
      {
        icon: "notebook",
        value: book.notes,
        label: plural(book.notes, "note"),
        line: busiest ? `Most in ${replyMonthName(busiest.label)}` : "None in the last year",
        chart: growth.length > 2 && replySpark(growth, `Notes made per month, the last ${growth.length} months: ${growth.join(", ")}`),
      },
      {
        icon: "text-aa",
        value: book.words,
        label: plural(book.words, "word"),
        line: `${thisWeek.words.toLocaleString()} this week, ${lastWeek.words.toLocaleString()} by now last week`,
        chart: replyCompare(thisWeek.words, lastWeek.words, `Words this week ${thisWeek.words}, by now last week ${lastWeek.words}`),
      },
      {
        icon: "hash",
        value: book.tags,
        label: plural(book.tags, "tag"),
        line: `In ${book.categories.toLocaleString()} ${plural(book.categories, "category", "categories")}`,
      },
      {
        icon: "graph",
        value: book.links,
        label: plural(book.links, "link"),
        line: `${linked.toLocaleString()} of ${book.notes.toLocaleString()} notes joined`,
        chart: replyMeter(book.notes ? linked / book.notes : 0, `${linked} of ${book.notes} notes have a link`),
      },
      {
        icon: "bell",
        value: rem.open,
        label: `${plural(rem.open, "reminder")} open`,
        line: `${rem.done.toLocaleString()} done${rem.late ? `, ${rem.late} late` : ""}`,
        chart: replyMeter(rem.made ? rem.done / rem.made : 0, `${rem.done} of ${rem.made} reminders done`),
      },
      {
        icon: "calendar-check",
        value: thisWeek.notes,
        label: `${plural(thisWeek.notes, "note")} this week`,
        line: `${lastWeek.notes.toLocaleString()} by now last week`,
        chart: replyCompare(thisWeek.notes, lastWeek.notes, `Notes this week ${thisWeek.notes}, by now last week ${lastWeek.notes}`),
      },
    ];
  }

  //: One button per thing the name matched (owner, 2026-12-05), opened by the Library's own path (`openLibraryItem`); an upload
  //: on its Library card, a recording in Recordings (as search.js FINDER_OPEN does), a saved graph view on the Graph tab.
  const OPEN_KIND = { note: "Note", document: "Document", board: "Board", map: "Mind map", file: "File", image: "Image", recording: "Recording", graph_view: "Graph view" };
  function replyOpenPanel(event, holder = null) {
    //: An item the answer already shows as a card is opened from that card (L-chat-677), so it gets no chip of its own.
    const carded = (item) => holder?.querySelector(`[data-item-anchor$=":${item.kind}-${item.id}"]`);
    const todo = (event.items || []).filter((item) => !carded(item));
    if (!todo.length) return null;
    const panel = document.createElement("div");
    panel.className = "reply-panel reply-open";
    panel.setAttribute("role", "group");
    panel.setAttribute("aria-label", "Open");
    for (const item of todo) {
      const open = document.createElement("button");
      open.type = "button";
      open.className = "ghost small reply-open-button";
      open.dataset.openKind = item.kind;
      open.dataset.openId = item.id;
      open.title = `Open the ${(OPEN_KIND[item.kind] || "item").toLowerCase()}`;
      setLabel(open, `ph:arrow-square-out ${item.title}`);
      open.addEventListener("click", async () => {
        if (item.kind === "recording") return ensureModule("meetings").then(() => openRecordings(item.id));
        if (item.kind === "graph_view") return ensureModule("graph").then(() => graphSearch.openView(item.title));
        await ensureModule("libraryList").catch(() => {});
        return item.kind === "file" || item.kind === "image" ? flashLibraryItem("file", item.id) : openLibraryItem({ kind: item.kind, id: item.id });
      });
      panel.appendChild(open);
    }
    return panel;
  }

  function replyStatsPanel() {
    const { panel, head } = replyPanelShell("reply-stats", "Your notebook", "ph:chart-bar");
    const open = document.createElement("button");
    open.type = "button";
    open.className = "ghost quiet small reply-panel-open";
    setLabel(open, "ph:arrow-square-out Open Statistics");
    open.title = "Open the Statistics page"; open.setAttribute("aria-description", "The Statistics page: notebook, reminders and usage, counted");
    open.addEventListener("click", () => openStatistics());
    head.appendChild(open);
    const grid = document.createElement("div");
    grid.className = "reply-stat-grid";
    grid.setAttribute("aria-busy", "true");
    panel.appendChild(grid);
    Promise.all(["all&sections=true", "week"].map((period) => apiJson(`/statistics?period=${period}`)))
      .then((pages) => {
        grid.replaceChildren(...replyStatCards(...pages).map(replyStatCard));
        grid.removeAttribute("aria-busy");
        replyFillMeters(panel);
      })
      .catch(() => {
        const line = document.createElement("p");
        line.className = "muted reply-panel-empty";
        line.textContent = "The figures could not be read. Open Statistics to try again.";
        grid.replaceChildren(line);
        grid.removeAttribute("aria-busy");
      });
    return panel;
  }

  //: The strip's points arrive counted (`slash_more.timeline_panel`); the spark
  //: line is the Statistics card's, its two ends named under it.
  //: The strip as the chart recipe's line (`drawAskChart`, ask-chart.js): a
  //: value under the pointer and the keyboard, and the numbers in a fold (the
  //: owner, 2026-11-12: "I cant interact with or see the values").
  function replyTimelinePanel(event) {
    const host = document.createElement("div");
    host.className = "ask-chart reply-timeline";
    const labels = event.labels || [];
    const rows = (event.points || []).map((n, i) => ({ label: labels[i] ?? String(i), value: Number(n) || 0 }));
    ensureModule("askHistory").then(() => drawAskChart(host, { kind: "line", by: event.by, title: event.title || "Notes over time", statsDoor: true, rows, total: rows.reduce((sum, row) => sum + row.value, 0) }));
    return host;
  }

  // --- the calculator ------------------------------------------------------------

  //: **The calculator** (INBOX 1300 C06: "an interactive calculator popup that
  //: is accessible and also link it to the /calc command as well as other unit
  //: conversions"). A sheet (`openSheet`, the app's one), with two modes in a
  //: `.seg`: Work out (a sum, a percentage or a conversion typed or keyed, the
  //: same reader as /calc and the chat's `calculate` tool: `GET
  //: /utilities/work`) and Convert (a number and two units of one kind, from
  //: `GET /utilities/units`). The keypad is one Tab stop and the arrows walk
  //: it; the result is a live region; the last results come back with a press.
  //: Reached from a sum or a conversion's answer (its panel), /calc with
  //: nothing after it, and the palette's Calculator row.
  //: `tabs`: the dialog's, in order: sums, conversions, and the equation editor, all named for what they hold (INBOX 1530 g L4: a verb, a verb and a noun read as three tools). `opened` numbers the dialogs, for ids that never collide with one still leaving.
  const replyCalc = { units: null, opened: 0, tabs: [["work", "Sum"], ["convert", "Units"], ["equation", "Equation"]],
    //: **The history, one list per tab** (INBOX 1541), kept in this browser's prefs store as `{work, convert, equation}`; `calcTex.log` holds its rules.
    load: (tab) => Kit.calcTex.log.clean(prefs.json("calc-history", {})[tab]),
    save: (tab, list) => prefs.setJSON("calc-history", { ...prefs.json("calc-history", {}), [tab]: list }),
    //: **The scientific keys** (INBOX 1579): four columns like the keypad, each inserting what it shows ("sin(" waits for its number), the last row the memory.
    sciKeys: [
      ["sin", "sin("], ["cos", "cos("], ["tan", "tan("], ["π", "pi"],
      ["sin⁻¹", "asin("], ["cos⁻¹", "acos("], ["tan⁻¹", "atan("], ["e", "e"],
      ["ln", "ln("], ["log", "log("], ["√", "sqrt("], ["x²", "^2"],
      ["xʸ", "^"], ["n!", "!"], ["|x|", "abs("], ["eˣ", "exp("],
      ["MC", "mc"], ["MR", "mr"], ["M+", "m+"], ["M−", "m-"],
    ],
    sciNames: {
      "sin(": "Sine", "cos(": "Cosine", "tan(": "Tangent", pi: "Pi", "asin(": "Inverse sine", "acos(": "Inverse cosine", "atan(": "Inverse tangent", e: "e",
      "ln(": "Natural logarithm", "log(": "Logarithm, base 10", "sqrt(": "Square root", "^2": "Squared", "^": "To the power of", "!": "Factorial",
      "abs(": "Absolute value", "exp(": "e to the power of", mc: "Memory clear", mr: "Memory recall", "m+": "Memory add", "m-": "Memory subtract",
    },
    //: **A `.tabs-line` of exclusive choices** (DESIGN.md, "A popup that chooses a kind": no pills in popups, INBOX 715 and 1622): words with a 2px line under the chosen one, `role="tab"` and `aria-selected`, one Tab stop with the arrows and Home and End walking it. The ring is `:focus-visible` only (the strip's own rule), so a press with the pointer draws none. `sync(value)` moves the choice.
    seg(label, choices, value, onChange) {
      const seg = document.createElement("div");
      seg.className = "tabs-line popup-kinds calc-seg";
      seg.setAttribute("role", "tablist");
      seg.setAttribute("aria-label", label);
      //: A choice's third element is the short form it shows (Deg, Rad: the head fits one row at 390 with no width query); the full words stay its name and its title.
      const buttons = choices.map(([key, words, short]) => {
        const b = document.createElement("button");
        b.type = "button";
        b.setAttribute("role", "tab");
        b.dataset.value = key;
        b.textContent = short || words;
        if (short) {
          b.setAttribute("aria-label", words);
          b.title = words;
        }
        b.addEventListener("click", () => onChange(key));
        return b;
      });
      seg.addEventListener("keydown", (event) => {
        const at = buttons.indexOf(document.activeElement);
        const to = { ArrowRight: (at + 1) % buttons.length, ArrowLeft: (at + buttons.length - 1) % buttons.length, Home: 0, End: buttons.length - 1 }[event.key];
        if (at < 0 || to === undefined) return;
        event.preventDefault();
        onChange(buttons[to].dataset.value);
        buttons[to].focus();
      });
      const sync = (now) => {
        for (const b of buttons) {
          const chosen = b.dataset.value === now;
          b.setAttribute("aria-selected", String(chosen));
          b.classList.toggle("active", chosen);
          b.tabIndex = chosen ? 0 : -1;
        }
      };
      seg.append(...buttons);
      sync(value);
      return { seg, sync };
    },
  };

  //: The head '?' (INBOX 1530 g M6): the dialog is worked out by the app with no model; one line per tab, then where Insert writes.
  const REPLY_CALC_HELP = [
    "Worked out by the app, with no model.",
    "Sum: type or key a sum, a percentage or a conversion (12 * (3 + 4), 15% of 80, 5 km to miles). It is drawn as maths under the box as you type, and a preview shows once it is a whole sum; Enter keeps it, and = also leaves the figure in the box to carry on from. ( ) opens or closes a bracket and the Backspace key deletes the last character. Scientific adds sine, cosine, tangent and their inverses, logs, powers, roots, a factorial, pi and e, with Degrees or Radians and a memory (MC, MR, M+, M-).",
    "Units: pick a kind, an amount and two units. Currency rates are set by hand and dated, not today's rate. Time zone takes a time of day and two places (09:00, London, Tokyo) and reads each place's clock from this computer, so it works offline.",
    "Equation: click a dotted box to fill it; a box you empty again comes back. / makes a fraction, ^ and _ a power or a subscript, and LaTeX such as \\frac or \\alpha turns into the symbol as you type it. Pick a structure or a symbol from the palette; a selection goes into the first box. The row of groups jumps to one; Pin makes a tile a favourite, and Recent shows the last ones used. Inline sits in a sentence, Display on its own line. Click a drawn equation in a note, or open this with the cursor inside one, to edit it.",
    "History: each tab keeps its last twenty answers on this device. Open History under the keypad, press a row to put it back in the fields, or use Copy, Edit (the next keep replaces that row) and Remove; Clear empties it, and Undo brings it back. Every answer has a Copy button beside it.",
    "Insert writes into the text box you opened this from (Alt+= in a box, or the command palette over one). With none open, Copy is the way out. Ctrl+Enter inserts an equation.",
  ];

  //: One bracket key, as a phone's calculator has it, leaves room for Backspace in the four columns (L-general-436).
  const REPLY_CALC_KEYS = [
    ["C", "clear"], ["( )", "paren"], ["ph:backspace", "back"], ["ph:divide", "/"],
    ["7", "7"], ["8", "8"], ["9", "9"], ["ph:x", "*"],
    ["4", "4"], ["5", "5"], ["6", "6"], ["ph:minus", "-"],
    ["1", "1"], ["2", "2"], ["3", "3"], ["ph:plus", "+"],
    ["0", "0"], [".", "."], ["ph:percent", "%"], ["ph:equals", "equals"],
  ];

  //: The pair a kind opens on: the conversion people most often want, not the
  //: first two names of an alphabetical list (nanometres to micrometres).
  const REPLY_CALC_PAIRS = {
    length: ["kilometres", "miles"], mass: ["kilograms", "pounds"], volume: ["litres", "US gallons"],
    temperature: ["°C", "°F"], speed: ["kilometres an hour", "miles an hour"], area: ["square metres", "square feet"],
    time: ["hours", "minutes"], data: ["gigabytes", "megabytes"], currency: ["USD", "EUR"], timezone: ["London", "Tokyo"],
  };

  const REPLY_CALC_NAMES = { clear: "Clear", back: "Delete the last character", paren: "Bracket", "/": "Divide", "*": "Times", "-": "Minus", "+": "Plus", "%": "Percent", equals: "Work it out", ".": "Point" };

  function replyCalcPanel(event) {
    const { panel, head } = replyPanelShell("reply-calc", "Calculator", "ph:calculator");
    const open = document.createElement("button");
    open.type = "button";
    open.className = "ghost quiet small reply-panel-open";
    setLabel(open, "ph:arrow-square-out Open the calculator");
    open.title = "Rework or convert units"; open.setAttribute("aria-description", "Work it out again, change it, or convert units");
    open.addEventListener("click", () => openCalculator(event.input || ""));
    head.appendChild(open);
    // "/calc" with nothing after it asks for the calculator itself.
    if (!event.input) requestAnimationFrame(() => openCalculator());
    return panel;
  }

  async function replyCalcWork(text) {
    //: A typeset minus (U+2212), pasted from a note, is the sign the reader knows.
    const asked = String(text || "").replace(/\u2212/g, "-").trim();
    if (!asked) return null;
    return apiJson(`/utilities/work?q=${encodeURIComponent(asked)}`);
  }

  //: **One maths tool** (INBOX 1527): `mode` is the tab it opens on, and `target`
  //: the box it was opened from (Alt+= and the palette over a text box), which a
  //: result and an equation are written into; with none, the Insert buttons are
  //: not drawn and the editor's Insert is Copy.
  function openCalculator(input = "", mode = "work", { target = null } = {}) {
    const existing = document.querySelector('[data-sheet="calculator"]');
    //: A new box to write into needs a new dialog: the open one makes way.
    if (existing && target) existing.querySelector(".sheet-close")?.click();
    else if (existing) {
      const box = existing.querySelector(".calc-input");
      if (box && input) {
        box.value = input;
        box.dispatchEvent(new Event("input"));
      }
      const tab = existing.querySelectorAll('.calc-modes [role="tab"]')[replyCalc.tabs.findIndex(([key]) => key === mode)];
      if (tab && mode !== "work") tab.click();
      else box?.focus();
      return;
    }
    openSheet({
      label: "Calculator and equations",
      name: "calculator",
      //: A half-written equation survives a stray press outside (the popover it replaced ignored one, maths1527).
      hasWork: () => [...document.querySelectorAll('[data-sheet="calculator"] math-field')].some((f) => f.value?.trim()),
      build: (card, close) => replyCalcBuild(card, input, mode, { target, close }),
    });
  }

  //: A dashboard widget's body (INBOX 1558): the Sum and Units tabs drawn into it through the dialog's own build, with no Insert and no focus taken.
  //: `only` draws that one tab with no strip (the Convert widget, INBOX 1617).
  openCalculator.inline = (host, mode = "work", { only = false } = {}) => replyCalcBuild(host, "", mode, { inline: true, only });

  function replyCalcBuild(card, input, mode = "work", { target = null, close = () => {}, inline = false, only = false } = {}) {
    //: One height for all three tabs, the strip and the action row pinned and the panes between them scrolling (INBOX 1530 g M2: on a bottom-anchored sheet the strip moved 188 px between tabs and 4 to 40 px on a result).
    card.classList.add("calc-card");
    if (inline) card.classList.add("calc-inline");
    //: An inline calculator has no Equation tab (the field needs its own bundle and a box to write into).
    let kinds = inline ? replyCalc.tabs.filter(([key]) => key !== "equation") : replyCalc.tabs;
    if (!kinds.some(([key]) => key === mode)) mode = "work";
    if (only) kinds = kinds.filter(([key]) => key === mode);
    //: A tab strip, not a pill (DESIGN.md, "A popup that chooses a kind").
    const modes = document.createElement("div");
    modes.className = "tabs-line popup-kinds calc-modes";
    modes.setAttribute("role", "tablist");
    modes.setAttribute("aria-label", "Calculator mode");
    const actions = replyCalcActions(target, close, inline);
    const equation = inline ? null : Kit.replyCalcEquation(target, close, actions);
    const made = { work: () => Kit.replyCalcWorkPane(input, actions), convert: () => Kit.replyCalcConvertPane(actions), equation: () => equation.pane };
    const panes = Object.fromEntries(kinds.map(([key]) => [key, made[key]()]));
    //: Where focus goes when a tab is chosen with a press; an arrow keeps it on the strip (INBOX 1530 g M4: the first arrow onto Equation put the caret in the math field, so the next arrow moved inside the equation instead of on to the tab after it).
    const focusIn = {
      work: () => panes.work.querySelector(".calc-input")?.focus(),
      convert: () => panes.convert.querySelector(".calc-amount")?.focus(),
      equation: () => equation?.mount(),
    };
    const wrap = document.createElement("div");
    wrap.className = "calc-panes";
    //: Each tab names its panel and each panel its tab (INBOX 1530 g M3), by ids that carry the dialog's number.
    const n = replyCalc.opened;
    for (const [key, pane] of Object.entries(panes)) {
      pane.setAttribute("role", "tabpanel");
      pane.id = `calc-panel-${n}-${key}`;
      pane.setAttribute("aria-labelledby", `calc-tab-${n}-${key}`);
      pane.classList.toggle("is-off", key !== mode);
    }
    const select = (key, { focus = true } = {}) => {
      for (const other of tabs) {
        const on = other.dataset.tab === key;
        other.setAttribute("aria-selected", String(on));
        other.classList.toggle("active", on);
        other.tabIndex = on ? 0 : -1;
      }
      for (const [name, pane] of Object.entries(panes)) pane.classList.toggle("is-off", name !== key);
      wrap.scrollTop = 0;
      actions.show(key);
      if (focus) focusIn[key]();
      else if (key === "equation") equation?.mount({ focus: false });
    };
    const tabs = kinds.map(([key, words]) => {
      const button = document.createElement("button");
      button.type = "button";
      button.setAttribute("role", "tab");
      button.id = `calc-tab-${n}-${key}`;
      button.setAttribute("aria-controls", `calc-panel-${n}-${key}`);
      button.textContent = words;
      button.dataset.tab = key;
      button.addEventListener("click", () => select(key));
      return button;
    });
    //: Arrows, Home and End walk the strip, which is one Tab stop; the panel opens under the focus without taking it.
    modes.addEventListener("keydown", (event) => {
      const at = tabs.indexOf(document.activeElement);
      const to = { ArrowRight: (at + 1) % tabs.length, ArrowLeft: (at + tabs.length - 1) % tabs.length, Home: 0, End: tabs.length - 1 }[event.key];
      if (at < 0 || to === undefined) return;
      event.preventDefault();
      select(tabs[to].dataset.tab, { focus: false });
      tabs[to].focus();
    });
    modes.append(...tabs);
    wrap.append(...Object.values(panes));
    card.append(...(only ? [] : [modes]), wrap, actions.el);
    //: **The head's '?'** (DESIGN.md, a dialog's head; INBOX 1530 g M6): what each tab does and where Insert writes, behind the title as every dialog's is. It replaces the sub line (a sentence the dialog carried at all times, 32 px of the card) and the Equation tab's own '?'.
    const head = card.querySelector(".sheet-head");
    if (head) {
      const helpId = `calc-help-${n}`;
      const help = document.createElement("button");
      help.type = "button";
      help.className = "icon-only ghost small dialog-head-btn";
      help.setAttribute("data-help-for", helpId);
      help.setAttribute("aria-controls", helpId);
      help.setAttribute("aria-expanded", "false");
      help.title = "About Calculator and equations";
      help.setAttribute("aria-label", "About Calculator and equations");
      const icon = document.createElement("i");
      icon.className = "ph ph-question";
      icon.setAttribute("aria-hidden", "true");
      help.appendChild(icon);
      const group = document.createElement("span");
      group.className = "dialog-head-actions";
      const closeButton = head.querySelector(".sheet-close");
      if (closeButton) group.appendChild(closeButton);
      head.querySelector(".sheet-title")?.after(help);
      head.appendChild(group);
      const body = document.createElement("div");
      body.className = "help-body hidden";
      body.id = helpId;
      body.setAttribute("role", "dialog");
      body.setAttribute("aria-label", "About Calculator and equations");
      for (const line of REPLY_CALC_HELP) {
        const p = document.createElement("p");
        p.textContent = line;
        body.appendChild(p);
      }
      head.after(body);
    }
    const first = Math.max(0, kinds.findIndex(([key]) => key === mode));
    for (const [i, tab] of tabs.entries()) {
      tab.setAttribute("aria-selected", String(i === first));
      tab.classList.toggle("active", i === first);
      tab.tabIndex = i === first ? 0 : -1;
    }
    actions.show(kinds[first][0]);
    if (inline) return;
    if (first) focusIn[kinds[first][0]]();
    else requestAnimationFrame(() => focusIn.work());
  }

  //: **One action row for all three tabs** (INBOX 1530 g, H2, M1, L2, L6). The
  //: tabs read as three tools because Work out had a left ghost Insert row,
  //: Equation a right filled Insert beside a Cancel and Convert nothing; nothing
  //: said where Insert writes, and a dialog opened with no box had no Insert and
  //: no reason. Now every tab ends in the same row: a line saying where Insert
  //: writes (or that no box is open), then Copy, Insert as equation (Sum and
  //: Units) and the one filled Insert. A button with nothing to act on stays in
  //: the Tab order as `aria-disabled`, is described by that line, and says why
  //: when pressed (Copy on an empty result used to do nothing at all). A pane
  //: hands in what it can do with `provide(key, {ready, text, equation, ...})`.
  function replyCalcActions(target, close, inline = false) {
    const id = `calc-where-${++replyCalc.opened}`;
    const el = document.createElement("div");
    el.className = "calc-actions";
    const where = document.createElement("p");
    where.className = "muted calc-where";
    where.id = id;
    const row = document.createElement("div");
    row.className = "row right calc-actions-buttons";
    const providers = {};
    let shown = "work";
    const current = () => providers[shown];
    //: Where Insert writes, in the words a person would use for the box they were in (by id, as the opener does: `editorSurfaceKind` answers null until the Library bundle has loaded).
    const kind = target ? EDITOR_SURFACES[target.id] || editorSurfaceKind(target) : null;
    const name = target?.id === "question" ? "the Ask box" : { note: "the note", document: "the document", chat: "the Chat box", agent: "the Agent box", skill: "the skill steps" }[kind] || "the text box you came from";
    const blocked = (kind) => {
      const p = current();
      if (kind !== "copy" && !target) return "No text box is open, so there is nowhere to insert. Use Copy.";
      return p?.ready() ? "" : p?.first || "There is nothing here yet.";
    };
    const write = async (equation) => {
      const p = current();
      const text = equation ? p.equation() : p.text();
      await ensureModule("mathEditor");
      if (mathEditorWrite(target, text, { plain: !equation })) close();
      else toast(voiceLine("failed", "write into that box"), "info");
    };
    const act = (kind) => {
      const why = blocked(kind);
      if (why) return toast(why, "info");
      const p = current();
      if (kind === "copy") {
        if (p.copy) return p.copy();
        return navigator.clipboard?.writeText(p.text()).then(() => toast("Result copied."), () => toast(voiceLine("failed", "copy the result"), "info"));
      }
      if (p.insert) return p.insert();
      return write(kind === "equation");
    };
    const copy = smallButton("Copy", "Copy the result", () => act("copy"));
    const asEquation = smallButton("ph:function Insert as equation", "Write the sum and its result as an equation", () => act("equation"));
    const insert = smallButton("Insert", "Write the result into the text", () => act("insert"), false);
    insert.classList.add("primary");
    for (const button of [copy, asEquation, insert]) button.setAttribute("aria-describedby", id);
    //: The dialog foot: the one filled Insert last, Copy the lone bordered secondary beside it, and the third (a different kind of write) a quiet one at the start of the row.
    asEquation.classList.add("quiet", "calc-as-equation");
    row.append(asEquation, copy, insert);
    //: A widget has no Insert, so Copy is alone in its row and takes no edge.
    if (inline) copy.classList.add("quiet");
    //: A widget has no box to write into: Copy is its one action, and the line about Insert is not drawn.
    if (inline) where.classList.add("hidden");
    el.append(where, row);
    const sync = () => {
      const p = current();
      if (!p) return;
      const ready = Boolean(p.ready());
      const label = p.label?.() || "Insert";
      setLabel(insert, label);
      copy.title = p.copyTitle;
      insert.title = p.insertTitle;
      asEquation.classList.toggle("hidden", inline || !p.equation);
      insert.classList.toggle("hidden", inline);
      copy.setAttribute("aria-disabled", String(!ready));
      insert.setAttribute("aria-disabled", String(!ready || !target));
      asEquation.setAttribute("aria-disabled", String(!ready || !target));
      where.textContent = !target
        ? `No text box is open. Copy ${p.what}, then paste it where you want it.`
        : ready
          ? `${label} writes into ${name}.`
          : `${label} writes into ${name} once there is ${p.needs}.`;
    };
    return {
      el,
      sync,
      provide: (key, provider) => { providers[key] = provider; },
      show: (key) => { shown = key; sync(); },
      //: What the row does with a worked-out result (Sum and Units): the figure to copy or insert, and the sum with its figure as an equation.
      result: (read, words) => ({
        ...words,
        copyTitle: "Copy the result",
        insertTitle: "Write the result into the text",
        ready: () => Boolean(read()),
        text: () => calcFigure(read().answer, true),
        equation: () => Kit.calcTex.toTex(read().input, calcFigure(read().answer, true)),
      }),
    };
  }

  //: **The result** (INBOX 1530 g L1). The figure is worded as a preview while it
  //: is one ("Preview. Enter keeps it."), not only greyed, and it is not itself
  //: the live region (an `<output>` is one by role, and it spoke on every key):
  //: a visually hidden status is set once the figure settles, at once for Enter
  //: and =, after a pause for typing (`replyCalcShow`).
  function replyCalcResult() {
    const out = document.createElement("div");
    out.className = "calc-result";
    const line = document.createElement("div");
    line.className = "calc-figure-row";
    const figure = document.createElement("strong");
    figure.className = "calc-figure";
    const tag = document.createElement("span");
    tag.className = "muted calc-tag";
    tag.textContent = "Preview. Enter keeps it.";
    tag.hidden = true;
    //: An answer is copied from where it is (INBOX 1541); an equation's value line reads "= 3.5" and copies "3.5".
    const copy = smallButton("ph:copy", "Copy the result", () => {
      const text = figure.textContent.replace(/^=\s*/, "");
      if (text) navigator.clipboard?.writeText(text).then(() => toast("Result copied."), () => toast(voiceLine("failed", "copy the result"), "info"));
    });
    copy.classList.add("calc-copy");
    copy.hidden = true;
    line.append(figure, tag, copy);
    const read = document.createElement("span");
    read.className = "muted calc-read";
    const say = document.createElement("span");
    say.className = "visually-hidden";
    say.setAttribute("role", "status");
    say.setAttribute("aria-live", "polite");
    out.append(line, read, say);
    return out;
  }

  //: The tail a currency answer ends with (currency_rates.py `source_said`; "the rates" is one kept from before 2026-12-22), and it as its own line.
  const CALC_SOURCE = / at (?:your|the built-in|the rates) /;
  const calcSource = (answer) => (CALC_SOURCE.test(answer) ? `At${answer.slice(answer.search(CALC_SOURCE) + 3).replace(/\.$/, "")}` : "");

  //: "12*(3+4) is about 84." to "84". String steps: CodeQL read `^.*? is ` on an answer as polynomial backtracking.
  function calcFigure(answer, dropRates) {
    const whole = String(answer || "");
    const a = whole.slice(whole.includes(" is ") ? whole.indexOf(" is ") + 4 : 0).replace(/^about /, "");
    const j = dropRates ? a.search(CALC_SOURCE) : -1;
    return j < 0 ? a.replace(/\.$/, "") : a.slice(0, j);
  }

  function replyCalcShow(out, got, { final = false, now = false } = {}) {
    const figure = out.querySelector(".calc-figure");
    const read = out.querySelector(".calc-read");
    const say = out.querySelector(".visually-hidden");
    out.classList.toggle("is-error", Boolean(got?.error));
    out.classList.toggle("is-preview", !final);
    //: Said after a pause, so a key held or a sum typed is one announcement, not one per character.
    clearTimeout(out._said);
    const announce = (words) => (now ? (say.textContent = words) : (out._said = setTimeout(() => (say.textContent = words), 800)));
    if (!got) {
      figure.textContent = "";
      read.textContent = "";
      out.querySelector(".calc-tag").hidden = true;
      out.querySelector(".calc-copy").hidden = true;
      return announce("");
    }
    //: The figure on its own ("84", not "12*(3+4) is 84."): the sum is in the
    //: box, and how the app read it is the line under.
    figure.textContent = got.error ? "" : calcFigure(got.answer, true);
    //: A note ("A length is never below zero ...", L-general-436) follows how it was read, on the same line.
    read.textContent = got.error ? got.error : [got.read_as ? `Read as ${got.read_as}.` : "", calcSource(got.answer) && `${calcSource(got.answer)}.`, got.note || ""].filter(Boolean).join(" ").replace(/\.$/, "");
    out.querySelector(".calc-tag").hidden = final || Boolean(got.error);
    out.querySelector(".calc-copy").hidden = !figure.textContent;
    announce([figure.textContent, read.textContent].filter(Boolean).join(". ") + (final || got.error ? "" : ". Preview"));
  }

  // --- finishing a reply -------------------------------------------------------------

  //: What every answer surface (Chat, Ask, the popup agent, the Guide) does to
  //: a reply once its words are final, whoever wrote them: `finishReply`
  //: (capture-ask.js) hands it the answer's element, or a turn's several.
  function replyFinish(answers, opts = {}) {
    //: **One line under a reply the window cut short** (audit 1028 E57): when a
    //: long chat no longer fits the model's context, the oldest exchanges are left
    //: out of the prompt, and a model that "forgot" the start of a chat looked like
    //: a model that was wrong. The turn's first stats event carries the count
    //: (`composition.history_dropped`); Compress in the header is the fix, named in
    //: the line rather than pressed for the person.
    function renderHistoryTrimmedNotice(container, dropped, clipped) { // L-chat-513: `clipped`, a message that lost its middle
      if (!container || !(dropped > 0 || clipped > 0)) return;
      const line = Object.assign(document.createElement("p"), { className: "notice notice-warn history-trimmed-notice" });
      line.setAttribute("role", "note");
      const many = dropped !== 1;
      const lost = dropped > 0 ? `The oldest ${many ? `${dropped} exchanges` : "exchange"} no longer fit the model's window, so this answer was written without ${many ? "them" : "it"}. Compress in the header keeps the gist.` : "";
      setLabel(line, `ph:warning ${lost}${clipped > 0 ? `${lost ? " " : ""}Your message was too long for the model's window, so its middle was left out.` : ""}`);
      container.insertBefore(line, container.querySelector(":scope > .msg-meta"));
    }
    //: Nested, not a global: the shared scope is capped (test_global_scope_ratchet).

    //: A reopened chat passes only its bubble (INBOX 1693): the answers and the head are found in it.
    if (!answers && opts.bubble) answers = opts.bubble.querySelectorAll(".bubble-answer");
    if (!opts.head && opts.bubble) opts = { engine: true, ...opts, head: opts.bubble.querySelector(".msg-role") };
    const list = (answers instanceof Element ? [answers] : [...(answers || [])]).filter((el) => el?.isConnected);
    if (!list.length) return;
    //: A composed reply only (B1): a model's own answer is never folded.
    if (opts.composed) for (const answer of list) replyFoldLong(answer);
    replyNotePreviews(list);
    if (opts.head && list.some((answer) => answer.textContent.trim())) replyByline(opts.head, opts);
    if (opts.why) ensureModule("askCompose").then(() => drawWhyTrail(opts.records, opts.why)).catch(() => {});
    if (opts.composed) replyReveal(list);
    if (opts.unsupported) renderToolsUnsupportedNotice(opts.bubble, opts.unsupported);
    if (opts.trimmed || opts.clipped) renderHistoryTrimmedNotice(opts.bubble, opts.trimmed, opts.clipped);
    if (opts.match_info) replyRecordCards($("raw-results"), null, opts.match_info);
  }

  //: **A Matching records card is a title, two lines, one quiet facts line and a
  //: reason** (INBOX 1735, the owner: "messy and unprofessional"). The note card
  //: it is built from carries a chip lane for the Notes list (a fixed grid with
  //: empty slots, bare icons, two scores, one link chip a row); here it is
  //: replaced by one line of words, `category · date · score`, each present only
  //: when it has something to say. The links fold into one "N links" row that
  //: opens the chips, and the excerpt is three lines with a Show more. Styled in
  //: reply-kit-lazy.css (`.record-card`), so boot pays nothing.
  //:
  //: **And why each card is there, in words** (INBOX 1310, the owner: "it has no
  //: frame of reference for how related each shown matching record is or why it
  //: was shown"): the server's `match_info[id].why`, one plain secondary line
  //: under the facts. It arrives when the answer is final (`replyFinish`, with
  //: no `entries`), the cards when the records do. One function, its helpers
  //: nested: the shared scope is capped (test_global_scope_ratchet).
  function replyRecordCards(list, entries, info, scored) {
    const byId = new Map((entries || []).map((entry) => [String(entry.id), entry]));
    const excerpt = (li) => {
      const body = li.querySelector(":scope > .entry-content");
      if (!body) return;
      //: Three lines, then Show more. The picture goes under the words before the clamp is read (its copy is CSS-hidden).
      if (body.querySelector(".thumb-wrap, img.entry-inline-image")) body.after(...li.querySelectorAll(":scope > .entry-title > img.entry-row-thumb"));
      body.after(...body.querySelectorAll(":scope > img.entry-row-thumb"));
      if (li.querySelector(":scope > .entry-more") || !body.textContent.trim()) return; // long already, or a picture only
      body.classList.add("entry-clamped");
      const more = Object.assign(document.createElement("button"), { type: "button", className: "entry-more", textContent: "Show more" });
      more.addEventListener("click", (event) => {
        event.stopPropagation();
        const clamped = body.classList.toggle("entry-clamped");
        more.textContent = clamped ? "Show more" : "Show less";
      });
      body.after(more);
      //: The note card's own observer measures: a hidden tab reads 0 and waits, a text that fits loses its button.
      body.unclip = () => {
        noteClampFit.unobserve(body);
        body.classList.remove("entry-clamped");
        more.remove();
      };
      noteClampFit.observe(body);
    };
    //: Every link behind one "N links" row that opens the chips.
    const folded = (li) => {
      const links = li.querySelector(":scope > .entry-links");
      if (!links) return;
      links.querySelector(".entry-links-more")?.remove();
      links.classList.add("show-all", "hidden");
      const count = links.querySelectorAll(".link-connection").length;
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "ghost small disclosure-row record-links-toggle";
      toggle.textContent = `${count} link${count === 1 ? "" : "s"}`;
      toggle.setAttribute("aria-expanded", "false");
      toggle.title = "Show the notes this one is linked to";
      toggle.addEventListener("click", (event) => {
        event.stopPropagation();
        toggle.setAttribute("aria-expanded", String(!links.classList.toggle("hidden")));
      });
      links.before(toggle);
    };
    //: Ask's cards only (L-chat-58): the notes linked to and like this one, in place under the card.
    const around = (li) => {
      if (list.id !== "raw-results" || li.querySelector(":scope > .record-around")) return;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "ghost small disclosure-row record-links-toggle record-around";
      button.textContent = "Around this note";
      button.setAttribute("aria-expanded", "false");
      button.title = "Show linked and similar notes"; button.setAttribute("aria-description", "Show the notes linked to this one and the notes like it, here");
      button.addEventListener("click", (event) => {
        event.stopPropagation();
        ensureModule("askCompose").then(() => digestMore.around(li, button)).catch(() => {});
      });
      li.append(button);
    };
    for (const li of list.querySelectorAll(":scope > li[data-id]")) {
      const old = li.querySelector(":scope > .entry-meta");
      //: A document, a recording or another item (answer-cite.js `itemResult`): its kind and date are its
      //: facts; no score, links or "Around this note", which are a note's (and `info` is keyed by note id).
      if (li.dataset.kind && !["board", "map"].includes(li.dataset.kind)) {
        if (!li.classList.contains("record-card") && old) {
          li.classList.add("record-card");
          const line = Object.assign(document.createElement("div"), { className: "record-meta" });
          line.append(...old.children);
          old.replaceWith(line);
          excerpt(li);
        }
        continue;
      }
      if (!li.classList.contains("record-card") && old && byId.has(li.dataset.id)) {
        li.classList.add("record-card");
        const line = document.createElement("div");
        line.className = "record-meta";
        const fact = (className, text, title) => {
          const span = document.createElement("span");
          span.className = className;
          span.textContent = text;
          span.title = title;
          line.appendChild(span);
        };
        const category = old.querySelector(".chip.category")?.textContent.trim();
        if (category) fact("record-cat", category, `Filed under ${category}`);
        const date = old.querySelector(".entry-date");
        if (date) fact("record-date", date.textContent.trim(), date.title);
        //: Dates the note mentions ("Mentions 15 Nov"), a fact the old row had.
        const mention = old.querySelector(".chip.when");
        if (mention) fact("record-mention", mention.textContent.trim(), mention.title);
        //: The one stat slot: a percentage, or in words how a link-only note got here.
        const got = info?.[li.dataset.id];
        const score = got?.score;
        const pct = Math.round(score * 100);
        const said =
          scored && typeof score === "number"
            ? [`${pct}% match`, `Matched by meaning: ${pct}% similar to your question.`]
            : got?.type === "connected"
              ? ["Linked", "Here because it is linked to a note that matched."]
              : got?.type === "connected_2hop"
                ? ["Two steps away", "Here because it is linked to a note that is linked to a match."]
                : null;
        if (said) fact("record-score", said[0], said[1]);
        old.replaceWith(line);
        li.querySelector(":scope > .entry-why")?.remove();
        excerpt(li);
        folded(li);
        around(li);
      }
      const why = info?.[li.dataset.id]?.why;
      if (why && !li.querySelector(":scope > .record-why")) {
        const reason = document.createElement("p");
        reason.className = "record-why";
        reason.textContent = why;
        const meta = li.querySelector(":scope > .record-meta");
        if (meta) meta.after(reason);
        else li.appendChild(reason);
      }
    }
  }

  //: INBOX 272 part 1, "every failure names its way out": the same
  //: `.notice.notice-warn` recipe as `renderAnswerSupport` above, plus the one
  //: control that fixes it, right under the turn that hit it rather than a
  //: sentence pointing at a different screen. Only the Chat tab's Agent mode
  //: can produce this event (the Ask box always sends `useTools: false`), so
  //: this has one caller (Chat, through `replyFinish`; moved here from
  //: capture-ask.js for the boot budget).
  function renderToolsUnsupportedNotice(container, event) {
    if (!container || !event) return;
    const line = document.createElement("p");
    line.className = "notice notice-warn tools-unsupported-notice";
    line.setAttribute("role", "note");
    setLabel(line, `ph:warning ${event.message || "This model can't call tools."}`);
    const row = document.createElement("div");
    row.className = "row tools-unsupported-fix-row";
    const change = smallButton("ph:gear Change the model", "Open Settings, Models", () => {
      openSettingsModal("models", "chat-model-select");
    });
    change.classList.add("quiet");
    row.append(change, ...(event.offer === "tools_off" ? [toolsOffButton()] : []));
    //: Above the turn's facts line, where it was drawn before it moved here.
    container.insertBefore(row, container.querySelector(":scope > .msg-meta"));
    row.before(line);
  }

  // --- who wrote it ----------------------------------------------------------------------

  //: **Who wrote a reply, as a badge** (INBOX 1300 C14, the owner: "Should
  //: 'composer' and the model should be a badge or smnth similar"). The head
  //: keeps the assistant's name; beside it one `chip item-label` (DESIGN.md,
  //: "A word saying where an item came from") says what wrote the words: From
  //: your notes (composed, no model), the model's name, or Composer (the app
  //: answered itself: a greeting, a count, a time). Its title says it in full.
  //: The same chip on Chat, the popup agent and the Guide; Ask's
  //: `#answered-by` is the same chip in its own head (`.answer-model`, the
  //: shrinking one: a long model id ends in an ellipsis).
  function replyBylineFacts({ composed, model, engine, help }) {
    if (composed) {
      return help
        ? ["From the help", "No model answered: this is the app's own help for what you asked", "help"]
        : ["Composer, from your notes", "The composer answered from your notes with no model: every sentence comes from a note", "notes"];
    }
    if (model) return [`Atlas, ${model}`, `Atlas answered with ${model}`];
    if (engine) return ["Composer", "The app answered this itself, with no model", "engine"];
    return null;
  }

  //: **The badge explains itself** (INBOX 1344, the owner: "a hover/click
  //: tooltip popup with a disclaimer and description for the composer message
  //: badge to inform the user how it isnt an ai"). A badge no model wrote is a
  //: button on the `data-help-for` recipe; its `.help-body` is built per badge
  //: because `wireHelpPopover` takes one trigger per panel.
  const REPLY_BY_WHAT = {
    notes: "This answer was written without an AI model. The app picked sentences from your own notes and joined them.",
    help: "This answer was written without an AI model. It is the app's own help text for what you asked.",
    engine: "This answer was worked out by the app itself, without an AI model: a greeting, a count, a time, a sum.",
  };

  function replyByHelpPanel(kind) {
    const panel = document.createElement("div");
    panel.className = "help-body hidden";
    panel.id = `reply-by-help-${(replyByHelpPanel.seq = (replyByHelpPanel.seq || 0) + 1)}`;
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "About this badge");
    for (const line of [
      REPLY_BY_WHAT[kind] || REPLY_BY_WHAT.notes,
      "Every sentence in a notes answer is quoted from a note and cited. The only words the app adds are the joining ones and the counts and dates it measured. It does not guess, so it can miss what a model would work out.",
      "A model's answer shows the model's name here instead, and its sentences are new wording.",
      "To use a model, turn on the switch labelled AI in Ask when a model is running, or connect one in Settings, Models.",
    ]) {
      const p = document.createElement("p");
      p.textContent = line;
      panel.appendChild(p);
    }
    return panel;
  }

  //: Hover opens it where the device has hover and the pointer rests (a
  //: crossing mouse is not a request); a click right after is not a close.
  function replyByHover(badge, panel) {
    if (!window.matchMedia("(hover: hover)").matches) return;
    let timer = 0;
    let openedAt = 0;
    const open = () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (badge.getAttribute("aria-expanded") === "true") return;
        openedAt = Date.now();
        badge.click();
      }, 350);
    };
    const leave = () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (badge.getAttribute("aria-expanded") === "true" && openedAt) badge.click();
        openedAt = 0;
      }, 250);
    };
    badge.addEventListener("click", (event) => {
      if (openedAt && event.isTrusted && Date.now() - openedAt < 600) {
        event.stopImmediatePropagation();
        event.preventDefault();
      }
      if (event.isTrusted) openedAt = 0;
    }, true);
    badge.addEventListener("mouseenter", open);
    badge.addEventListener("mouseleave", leave);
    panel.addEventListener("mouseenter", () => clearTimeout(timer));
    panel.addEventListener("mouseleave", leave);
  }

  function replyByline(head, facts) {
    const said = head && replyBylineFacts(facts);
    if (!said) return;
    head.querySelector(":scope > .reply-by")?.remove();
    const kind = said[2];
    const chip = document.createElement(kind ? "button" : "span");
    chip.className = "chip item-label answer-model reply-by";
    chipWords(chip, said[0]);
    chip.title = said[1];
    head.appendChild(chip);
    const name = head.querySelector(":scope > .msg-role-name"); //: not "Atlas  Atlas, qwen" (chatpass)
    if (name) name.hidden = said[0].startsWith(`${name.textContent},`);
    if (kind) replyByBadge(chip, kind, said[0]);
  }

  //: **The badge that explains itself, built once** (the owner, 2026-12-13:
  //: "the ask tab composer badge isnt clickable for the tooltip like the
  //: composer badges on the chat"). `chip` is a `<button>` already in its
  //: head: Chat's from `replyByline`, Ask's `#answered-by` from
  //: `setAnsweredBy` (answer-ground.js). Its panel goes right after it, inside
  //: the head, not after it: a hidden panel between the head and the steps
  //: broke `.msg-role:has(+ .agent-steps)`, so the bubble grew 2.4px each time
  //: the open panel moved out to <body> (the owner, 2026-10-27).
  function replyByBadge(chip, kind, words) {
    const panel = replyByHelpPanel(kind);
    chip.type = "button";
    chip.classList.add("chip-interactive", "reply-by");
    chip.setAttribute("data-help-for", panel.id);
    chip.setAttribute("aria-controls", panel.id);
    chip.setAttribute("aria-expanded", "false");
    chip.setAttribute("aria-label", `${words}, written without an AI model. About this badge`);
    chip.after(panel);
    wireHelpPopover(chip, panel);
    replyByHover(chip, panel);
    return panel;
  }

  // --- a composed reply arrives ----------------------------------------------------

  //: **One reveal for a reply no model wrote** (INBOX 1300 C28; the owner,
  //: 2026-10-10: "Composer responses just appear, I think there should be an
  //: animation"). A composed reply lands in one piece, so its blocks rise in
  //: turn, `REPLY_REVEAL_STEP` apart, as a streamed one grows: the same on
  //: Chat, Ask, the popup agent and the Guide. Opacity and a short lift only
  //: (DESIGN.md, "An animation of anything"). Reduced motion makes it a quick
  //: fade with no lift and no stagger; Interface animations off, or Settings,
  //: Appearance, Reveal replies off, and it simply appears.
  const REPLY_REVEAL_STEP = 60;

  function replyRevealWanted() {
    const root = document.documentElement;
    return root.dataset.uiMotion !== "off" && prefs.get("reply-motion", "on") !== "off";
  }

  function replyReveal(answers) {
    if (!replyRevealWanted()) return;
    const still = reducedMotionWanted();
    let step = 0;
    for (const answer of answers) {
      for (const block of answer.children) {
        block.animate(still ? [{ opacity: 0 }, {}] : [{ opacity: 0, translate: "0 4px" }, {}], {
          id: "reply-reveal",
          duration: uiTiming(still ? "fast" : "base").duration,
          delay: still ? 0 : Math.min(step++, 8) * REPLY_REVEAL_STEP,
          easing: uiTiming().easing,
          fill: "backwards",
        });
      }
    }
  }

  // --- a long block, folded ------------------------------------------------------------

  //: **A wall of text folds** (INBOX 1300 C08, the owner: "if it outputs a mass
  //: block of text like from the ocr of one of my note's images, maybe it could
  //: be in a collapsible subtle panel or smth or abrieviated/summarised"). A
  //: paragraph, quote or code block of a reply longer than `REPLY_FOLD_CHARS`
  //: becomes the Thinking fold's disclosure (`details.agent-step.long-fold`),
  //: shut, whose summary is its gist: the first sentence cut to a line, and how
  //: long the whole is. Open, it reads in an inset panel capped and scrolling,
  //: as the web reader does. The words are all still there, for copy and for
  //: find; nothing is rewritten. **Text the composer wrote, never a model's
  //: answer** (CHAT_PLAN B1, the owner: "the whole response from my ai model
  //: just got placed in a dropdown collapsed box": one 145-word paragraph).
  const REPLY_FOLD_CHARS = 600;

  function replyGist(text) {
    const first = text.split(/(?<=[.!?])\s+/)[0] || text;
    return clipText(first.replace(/\s+/g, " "), 90);
  }

  function replyFoldLong(answer) {
    for (const block of [...answer.children]) {
      if (!block.matches("p, pre, blockquote")) continue;
      const text = block.textContent.trim();
      if (text.length < REPLY_FOLD_CHARS) continue;
      const words = wordCount(text);
      const fold = document.createElement("details");
      fold.className = "agent-step long-fold";
      const summary = document.createElement("summary");
      summary.className = "fold-summary";
      const gist = document.createElement("span");
      gist.className = "long-fold-gist";
      gist.textContent = replyGist(text);
      const size = document.createElement("span");
      size.className = "muted long-fold-size";
      size.textContent = `${words.toLocaleString()} words`;
      setLabel(summary, "ph:text-align-left");
      summary.append(gist, size);
      summary.title = "Show the whole text";
      block.replaceWith(fold);
      fold.append(summary, block);
      block.classList.add("long-fold-body");
    }
  }

  // --- the notes a reply gives -----------------------------------------------------

  //: **A note a reply names is previewed where it is named** (INBOX 1300 C07,
  //: the owner: "if it is going to give me a note, can it at least preview it
  //: for me as well??"). Every link to a note (`#/notes/N`, how tool_say and the
  //: slash commands write one) shows the citation peek on hover or focus, the
  //: one a source number shows; a reply that gives one to three notes also
  //: carries them as cards under its words, the document embed's card
  //: (`.embed-card`), so a phone, with no hover, sees them too. More than three
  //: is a list (/recent, /tags), and the peek is enough there.
  const REPLY_NOTE_CARDS = 3;

  function replyNoteId(link) {
    const id = Number(/^#\/notes\/(\d+)$/.exec(link.getAttribute("href") || "")?.[1]);
    return Number.isInteger(id) && id > 0 ? id : 0;
  }

  function replyNoteEntry(id) {
    return allEntries.find((entry) => entry.id === id) || null;
  }

  function replyNotePreviews(answers) {
    const ids = [];
    const docs = [];
    const names = new Map();
    for (const answer of answers) {
      for (const link of answer.querySelectorAll('a[href^="#/"]:not(.reply-panel a)')) {
        const id = replyNoteId(link);
        if (!id) {
          const doc = Kit.replyDocId(link);
          if (doc && !docs.includes(doc)) docs.push(doc), names.set(`d${doc}`, link.textContent.trim());
          openCitationPeek.forLink(link);
          continue;
        }
        if (!ids.includes(id)) ids.push(id);
        if (!names.has(id)) names.set(id, link.textContent.trim());
        replyPeekLink(link, id);
      }
    }
    const last = answers[answers.length - 1];
    const count = ids.length + docs.length;
    if (!count || count > REPLY_NOTE_CARDS || last.querySelector(":scope > .reply-notes")) return;
    const { panel } = replyPanelShell("reply-notes", Kit.replyCardsHead(ids.length, docs.length), docs.length && !ids.length ? "ph:file-text" : "ph:note");
    for (const id of ids) panel.appendChild(replyNoteCard(id, names.get(id)));
    for (const id of docs) panel.appendChild(Kit.replyDocCard(id, names.get(`d${id}`)));
    last.appendChild(panel);
  }

  //: The peek's wiring is citation-peek.js's `openCitationPeek.forLink`, one for a note and every other kind (lane P).
  function replyPeekLink(link, id) {
    openCitationPeek.forLink(link, () => {
      openCitationPeek(link, { noteId: id, number: "", entry: replyNoteEntry(id), label: link.textContent }, { pinned: false });
      if (citationPeekState.link === link) citationPeekState.panel?.setAttribute("aria-label", `Preview of ${link.textContent.trim() || "the note"}`);
    });
  }

  //: One card, the document embed's (`.embed-card`): a tile, its title, one
  //: facts line (what it is, where it is filed, when, how long) and its first
  //: words; the whole card is the one button that opens it.
  function replyCard({ glyph, tip, title: name, facts: said, opening, open }) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "embed-card reply-note-card";
    card.title = tip;
    const tile = document.createElement("span");
    tile.className = "embed-card-tile";
    tile.setAttribute("aria-hidden", "true");
    tile.appendChild(Object.assign(document.createElement("i"), { className: `ph ${glyph}` }));
    const text = document.createElement("span");
    text.className = "embed-card-text";
    const title = Object.assign(document.createElement("span"), { className: "embed-card-title", textContent: name });
    const facts = Object.assign(document.createElement("span"), { className: "embed-card-meta", textContent: said.filter(Boolean).join(" · ") });
    text.append(title, facts);
    if (opening) text.appendChild(Object.assign(document.createElement("span"), { className: "embed-card-preview", textContent: clipText(opening, 180) }));
    const go = document.createElement("i");
    go.className = "ph ph-arrow-square-out embed-card-go";
    go.setAttribute("aria-hidden", "true");
    card.append(tile, text, go);
    card.addEventListener("click", open);
    return card;
  }

  //: The note's card: its title is its first line, the preview what follows it.
  function replyNoteCard(id, name) {
    const entry = replyNoteEntry(id);
    const content = entry?.content || "";
    const [head, ...rest] = content.trim().split("\n");
    const title = content ? noteLabel({ content: head }, 60) : name || "A note";
    //: The server's count is over the whole note; a clipped list row holds its first 300 characters.
    const words = entry?.word_count ?? (content ? wordCount(plainText(content)) : 0);
    //: A one-line note cut short in the title is read in full under it.
    const opening = (rest.length ? plainText(rest.join("\n")) : title.endsWith("…") ? plainText(content) : "").trim();
    return replyCard({
      glyph: "ph-note", tip: "Open this note", title, opening, open: () => openNoteAtPassage(id, ""),
      facts: ["Note", entry?.category, entry?.created_at ? relativeTime(entry.created_at) : "", words ? `${words.toLocaleString()} ${words === 1 ? "word" : "words"}` : ""],
    });
  }

  //: **One queue for every composer** (`composerQueue`, palette.js; INBOX 1321 for
  //: Chat; CHAT_PLAN B3, the owner: "I cant type in the text box while the popup
  //: agent is respondning (check the guide as well) and I cant draft, queue or
  //: edit/delete queued messages like in chat"). Chat, the popup agent and the
  //: Guide keep the box open while a reply runs; a send then waits, oldest
  //: first, listed by the box with Edit (back into the box, out of the queue) and
  //: Remove, and goes as each reply ends. Stop holds it until the next send; a
  //: queued send leaves the box to what is being typed. A surface gives
  //: `{ input(), busy(), send(text), before() }`, the list going just before `before()`; `composerQueue(name)` reads
  //: its queue back. A list moved out of the page with its sheet is drawn again
  //: in the same place.
  composerQueue.paint = (q) => {
    const input = q.input();
    if (!q.items.length) {
      q.list?.remove();
      q.list = null;
      return;
    }
    if (!q.list?.isConnected) {
      q.list = document.createElement("ul");
      q.list.className = "chat-queue";
      q.list.setAttribute("aria-label", "Queued messages");
      q.before().before(q.list);
    }
    const join = input.tagName === "TEXTAREA" ? "\n" : " ";
    q.list.replaceChildren(
      ...q.items.map((text, i) => {
        const li = document.createElement("li");
        li.className = "chat-queue-item";
        const words = document.createElement("span");
        words.className = "chat-queue-text";
        words.textContent = text;
        words.title = text;
        const edit = smallButton("ph:pencil-simple", "Edit: back into the box", () => {
          q.items.splice(i, 1);
          input.value = input.value.trim() ? `${text}${join}${input.value}` : text;
          input.dispatchEvent(new Event("input"));
          input.focus();
          composerQueue.paint(q);
        });
        const remove = smallButton("ph:x", "Remove from the queue", () => {
          q.items.splice(i, 1);
          composerQueue.paint(q);
          input.focus();
        });
        for (const b of [edit, remove]) b.classList.add("icon-only");
        li.append(words, edit, remove);
        return li;
      })
    );
  };
  Object.assign(Kit, { replyByBadge, replyCard, REPLY_CALC_KEYS, REPLY_CALC_NAMES, REPLY_CALC_PAIRS, calcFigure, replyCalc, replyCalcResult, replyCalcShow, replyCalcWork, replyPanelShell, replyMeter, replyFillMeters });
  Object.assign(window, { openCalculator, renderRelatedElsewhere, replyDrawAll, replyFinish, replyRecordCards });
})();
