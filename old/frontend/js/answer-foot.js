// answer-foot.js: the one row of chips under an answer, out of answer-kit.js (function size seed).
// Classic script, wrapped, self-contained: it reads only shared globals ($, setLabel, lazyScript,
// onSurface, SEARCH_MODE_LABELS) and watches the Ask, Chat and palette answers itself; answer-kit.js
// fetches it with `lazyScript`, so no bundle list names it.

//: **One answer foot** (CHAT_PLAN B2; DESIGN.md "An answer's foot"). The
//: owner, 2026-11-05: "individually they are fine but when they stack up
//: below it gets a little unprofessional". Every surface's own renderer
//: still draws its part where it always has (so a re-render, a lazy fold or
//: a late event needs no new path); this gathers what is there into one row
//: of chips above them, each chip opening its part below on demand, one at a
//: time, with the stats line at the row's end. An observer rather than a
//: call per renderer: half the parts arrive in an `ensureModule().then`, and
//: a call site missed is a row back in the pile. A closure: chat-aside.js alone
//: asks for a gather again, when its panel comes or goes.
(() => {
  const ANSWER_FOOT_PARTS = [
    //: The count, not how it searched: that is the chip's title.
    {
      key: "sources",
      find: ".chat-sources",
      label: (parts) => {
        const words = answerFootChipLabel({}, parts).split(" · ");
        if (words.length > 1 && Object.values(SEARCH_MODE_LABELS).includes(words.at(-1))) words.pop();
        return words.join(" · ");
      },
    },
    {
      key: "grounding",
      find: ".grounding-fold",
      label: (parts) => {
        const n = parts[0].querySelectorAll(".answer-grounding-chip").length;
        return `ph:quotes Cites ${n} ${n === 1 ? "note" : "notes"}`;
      },
    },
    //: A button that opens its own view (`evidenceToggle`): the chip presses it.
    { key: "evidence", find: ".answer-evidence-toggle", press: true },
    //: Beside "4 of 5 from your notes", the fold's own "From your notes"
    //: read as the same claim twice.
    { key: "notes", find: ".from-notes-fold", label: () => "ph:note Notes-only answer" },
    //: A line answered (Confirm or Not right) loses its pair and is checked:
    //: the count to check is the lines that still carry one.
    {
      key: "patterns",
      find: ".insight-line",
      label: (parts) => {
        const all = `${parts.length} ${parts.length === 1 ? "pattern" : "patterns"}`;
        const open = parts.filter((line) => line.querySelector(".insight-verdicts")).length;
        return `ph:lightbulb ${!open ? all : open === parts.length ? `${all} to check` : `${all}, ${open} to check`}`;
      },
    },
    { key: "related", find: ".answer-related", label: () => "ph:compass Elsewhere in your notebook" },
    //: By its holders: `renderAskWhy` stays the one file naming the fold (B30).
    { key: "why", find: ".why-trail > details, #ask-why > details" },
  ];
  //: **Two chips: the sources, then one Evidence** (UI_MODERNISATION
  //: decision 22, L-ui-modernisation-298): seven chips read as seven things
  //: to check. The parts stay where their renderers draw them; a chip opens
  //: its group, and a group of several keeps each fold's own head.
  const FOOT_SOURCES = new Set(["sources", "grounding"]);
  const footGroup = (spec) => (FOOT_SOURCES.has(spec.key) ? "sources" : "evidence");
  function footGroupLabel(key, items, none) {
    //: What was read and backs none of the answer is not its sources.
    if (key === "sources") return answerFootChipLabel(items[0].spec, items[0].parts).replace("Sources:", none ? "It read:" : "Sources:");
    const press = items.find((item) => item.spec.press);
    if (press && none) return "ph:list-checks None of this is from your notes";
    const count = press?.parts[0].textContent.trim().match(/^\d+ of \d+/)?.[0];
    return `ph:list-checks Evidence${count ? `: ${count} from your notes` : ""}`;
  }
  //: A phone's one line has no room for the words: a count in place of them, never "E…" (audit b1).
  function footShortLabel(label) {
    const [, kind, words] = label.match(/(Sources|Evidence): (.*)/) || [];
    const count = kind === "Sources" ? words.match(/\d+/g)?.reduce((sum, n) => sum + +n, 0) : words?.match(/^\d+ of \d+/)?.[0];
    return count ? `${kind} ${count}` : "";
  }
  let answerFootCount = 0;

  //: A fold's chip says what its summary says, icon included.
  function answerFootChipLabel(spec, parts) {
    if (spec.label) return spec.label(parts);
    const from = spec.press ? parts[0] : parts[0].querySelector(":scope > summary");
    const icon = from?.querySelector("i.ph")?.className.match(/\bph-([a-z0-9-]+)/)?.[1];
    return `${icon && icon !== "spin" ? `ph:${icon} ` : ""}${(from?.textContent || "").trim()}`;
  }

  //: **One list of sources** (L-ui-modernisation-3106): "Grounded in" is put away where every note it names has a card
  //: among the sources. It stays where it says more: a note with no card, or a picture's thumb.
  function answerFootOneList(found) {
    const panel = found.find(({ spec }) => spec.key === "sources");
    const at = found.findIndex(({ spec }) => spec.key === "grounding");
    if (!panel || at < 0) return;
    const carded = new Set(panel.parts.flatMap((part) => [...part.querySelectorAll("[data-cite]")].map((card) => card.dataset.cite)));
    const repeats = found[at].parts.every(
      (part) => !part.querySelector(".answer-grounding-thumbs") && [...part.querySelectorAll(".answer-grounding-chip")].every((chip) => carded.has(chip.dataset.cite))
    );
    if (!repeats) return;
    //: Written only when different: this runs from the observer that would hear it.
    for (const part of found.splice(at, 1)[0].parts) {
      if (!part.classList.contains("answer-foot-part")) part.classList.add("answer-foot-part");
      if (!part.hidden) part.hidden = true;
    }
  }

  /** The parts of the answer in `scope` that get a chip, and whether the page's side panel holds its sources. */
  function answerFootFound(scope) {
    //: A part whose holder is switched off (the evidence row with checks
    //: off, a cleared Ask) has no chip; a hidden tab around the scope is
    //: not a switched-off holder.
    const off = (el) => {
      const shut = el.parentElement.closest(".hidden");
      return shut !== scope && scope.contains(shut);
    };
    //: On a wide window the chat's side panel shows the sources and the notes linked to them (chat-aside.js): not twice.
    const held = ensureModule.chatAside?.holds(scope);
    const found = [];
    for (const spec of ANSWER_FOOT_PARTS) {
      const parts = [...scope.querySelectorAll(spec.find)].filter((el) => !el.closest(".answer-foot-bar") && !off(el));
      if (held && spec.key === "related") parts.forEach((part) => (part.hidden = true));
      else if (parts.length) found.push({ spec, parts });
    }
    answerFootOneList(found);
    return { held, found };
  }

  function answerFootGather(scope) {
    const { held, found } = answerFootFound(scope);
    let bar = scope.querySelector(":scope > .answer-foot-bar");
    const stats = [...scope.querySelectorAll(".msg-meta")].find((el) => !el.closest(".answer-foot-bar"));
    if (!found.length) {
      if (bar && !bar.querySelector(".msg-meta")) bar.remove();
      return;
    }
    if (!bar) {
      bar = document.createElement("div");
      bar.className = "answer-foot-bar";
      bar.setAttribute("role", "group");
      bar.setAttribute("aria-label", "About this answer");
    }
    //: Above the first part, as a child of the scope: inside a part's holder
    //: the holder's own `replaceChildren()` would take the row with it.
    let top = scope.querySelector(found.map((item) => item.spec.find).join());
    while (top.parentElement !== scope) top = top.parentElement;
    if (top !== bar && bar.nextElementSibling !== top) scope.insertBefore(bar, top);
    const open = scope.dataset.footOpen || "";
    //: **Each chip is made once and kept.** Rebuilt on every change while an
    //: answer streams, a press whose mousedown landed on one button and
    //: mouseup on its replacement was no click at all (the review of B2);
    //: now a chip's words and state change in place, only when they differ.
    const had = new Map([...bar.querySelectorAll(":scope > .answer-foot-chip")].map((chip) => [chip.dataset.foot, chip]));
    const groups = [];
    const none = found.some(({ spec, parts }) => spec.press && parts[0].matches(".answer-evidence-zero"));
    for (const item of found) {
      const key = footGroup(item.spec);
      const group = groups.find((g) => g.key === key) || groups[groups.push({ key, items: [] }) - 1];
      group.items.push(item);
    }
    const chips = groups.map(({ key, items }) => {
      let button = had.get(key);
      if (!button) {
        button = document.createElement("button");
        button.type = "button";
        button.className = "ghost quiet answer-foot-chip";
        button.dataset.foot = key;
        button.addEventListener("click", () => answerFootToggle(scope, key));
      }
      const label = footGroupLabel(key, items, none);
      if (button.dataset.label !== label) {
        button.dataset.label = label;
        setLabel(button, label);
        const short = footShortLabel(label);
        button.toggleAttribute("data-short", Boolean(short));
        if (short) button.append(Object.assign(document.createElement("span"), { className: "answer-foot-short", textContent: short }));
      }
      //: The parts' own heads, hidden while the chip stands for one part,
      //: are the title: their words and the search mode the chip leaves out.
      button.title = items.map(({ parts }) => (parts[0].querySelector(":scope > summary") || parts[0]).textContent.trim()).join(" · ");
      const there = held && key === "sources" && Boolean(scope.querySelector(".chat-sources"));
      const on = !there && open === key;
      button.setAttribute("aria-expanded", String(on));
      const ids = [];
      for (const { spec, parts } of items) {
        //: The Sources chip already says the sources' own head: drawn again under it, it was one line twice.
        const many = items.length > 1 && spec.key !== "sources";
        parts.forEach((part, index) => {
          if (!part.id) part.id = `answer-foot-${spec.key}-${++answerFootCount}-${index}`;
          ids.push(part.id);
          //: Only when missing: a class written again is a mutation, and this
          //: runs from the observer that would hear it.
          if (!part.classList.contains("answer-foot-part")) part.classList.add("answer-foot-part");
          if (part.classList.contains("answer-foot-many") !== many) part.classList.toggle("answer-foot-many", many);
          if (spec.press) return;
          part.hidden = !on;
          //: Alone, the part is the chip's whole content; among several it
          //: keeps its own head and its own open or shut.
          if (on && !many && part.tagName === "DETAILS") part.open = true;
        });
      }
      button.setAttribute("aria-controls", ids.join(" "));
      if (there) for (const [name, value] of [["expanded", ensureModule.chatAside.shows(scope)], ["controls", "chat-aside"]]) button.setAttribute(`aria-${name}`, String(value));
      return button;
    });
    const kept = stats || bar.querySelector(":scope > .msg-meta");
    //: The stats line may be cut to fit the one row: its words are its title.
    if (kept) kept.title = [...kept.children].map((item) => item.textContent.trim()).filter(Boolean).join(" · ");
    const want = [...chips, ...(kept ? [kept] : [])];
    if (want.length === bar.children.length && want.every((el, index) => bar.children[index] === el)) return;
    const focused = bar.contains(document.activeElement) ? document.activeElement.dataset.foot : null;
    bar.replaceChildren(...want);
    if (focused) bar.querySelector(`[data-foot="${focused}"]`)?.focus();
  }

  //: One part open at a time; the chip that is open shuts it.
  function answerFootToggle(scope, key) {
    if (key === "sources" && ensureModule.chatAside?.take(scope)) return;
    const was = scope.dataset.footOpen || "";
    if (was === key) delete scope.dataset.footOpen;
    else scope.dataset.footOpen = key;
    //: The evidence view is drawn by its own button (`evidenceToggle`), so
    //: the Evidence chip presses it in step; a switched-off one is skipped.
    const evidence = [...scope.querySelectorAll(".answer-evidence-toggle")].find((el) => !el.parentElement.closest(".hidden"));
    const want = scope.dataset.footOpen === "evidence";
    if (evidence && (evidence.getAttribute("aria-expanded") === "true") !== want) evidence.click();
    answerFootGather(scope);
    if (scope.dataset.footOpen) answerFootReveal(scope);
  }

  //: The last answer's row sits at the foot of the pane, so what a chip opened was wholly below it and the press looked
  //: dead. As much of the part as fits, the row still in view above it.
  function answerFootReveal(scope) {
    [...scope.querySelectorAll(".answer-foot-part")].find((part) => part.getClientRects().length)?.scrollIntoView({ block: "nearest" });
    scope.querySelector(":scope > .answer-foot-bar")?.scrollIntoView({ block: "nearest" });
  }

  //: `root` is one scope (Ask), or holds one per `scopes` match (Chat's
  //: thread, the popup agent's list). Changes inside the row are its own.
  function answerFootWatch(root, scopes = null) {
    if (!root || root.answerFootWatched) return;
    root.answerFootWatched = true;
    if (scopes) root.querySelectorAll(scopes).forEach(answerFootGather);
    else answerFootGather(root);
    new MutationObserver((records) => {
      const dirty = new Set();
      for (const record of records) {
        const node = record.target.nodeType === 1 ? record.target : record.target.parentElement;
        if (!node || node.closest(".answer-foot-bar")) continue;
        if (!scopes) dirty.add(root);
        else if (node === root) for (const added of record.addedNodes) added.nodeType === 1 && added.matches(scopes) && dirty.add(added);
        else if (node.closest(scopes)) dirty.add(node.closest(scopes));
      }
      dirty.forEach(answerFootGather);
      if (root.id === "chat-messages") ensureModule.chatAside?.sync();
    }).observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ["class", "aria-expanded"] });
  }

  ensureModule.answerFoot = answerFootGather; // a property, not a shared name of its own
  //: Its own sheet, so every bundle that brings an answer brings the row's
  //: look, and the boot scripts' gzip budget carries no path for it.
  lazyScript("/css/answer-foot-lazy.css");
  onSurface("notes", () => answerFootWatch($("ai-answer")?.parentElement));
  onSurface("chat", () => answerFootWatch($("chat-messages"), ".msg.assistant"));
  onSurface("palette", () => answerFootWatch($("command-palette-results"), ".msg.assistant"));
})();
