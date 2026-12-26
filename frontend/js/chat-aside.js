// chat-aside.js: what an answer drew on, beside the chat on a wide window (L-general-5701): the sources of the answer in
// view, drawn by the answer's own `chatSourcesPanel`, and the notes linked to them (`renderRelatedElsewhere`). While it is
// open the Sources chip under an answer picks that answer here instead of unfolding the same cards in the bubble.

(() => {
  const CHAT_ASIDE_KEY = "chat-aside";
  const PARTS = ".chat-sources, .answer-related";
  let pane;
  let aside;
  const state = { scope: null, drawn: null, pinned: false, timer: 0, related: new WeakMap() };
  const answers = () => [...pane.querySelectorAll(".msg.assistant")].filter((el) => el.querySelector(PARTS));
  const chipOf = (scope) => scope?.querySelector('.answer-foot-chip[data-foot="sources"]');

  //: Whether there is anything to show is asked of the page, not of the answer in view, so scrolling never moves the column.
  function sync() {
    syncToggle();
    const web = pane.closest(".tab-main")?.classList.contains("web-open");
    const on = aside.wanted() && !web && Boolean(pane.querySelector(PARTS));
    if (aside.show(on)) {
      //: The parts in the bubbles fold away with the panel and come back without it (answer-foot.js).
      if (!on) Object.assign(state, { scope: null, drawn: null, pinned: false });
      for (const scope of pane.querySelectorAll(".msg.assistant")) ensureModule.answerFoot?.(scope);
      //: A chat opens at its end: the last answer, with no box read while the page is being drawn.
      if (on) draw(answers().at(-1));
    } else if (on) pickSoon();
  }

  function pickSoon() {
    clearTimeout(state.timer);
    state.timer = setTimeout(pick, 200);
  }
  //: The answer with most of itself in view; one chosen by its chip stays until it has left the view.
  function pick() {
    if (!aside.on || !pane.offsetParent) return;
    const view = pane.getBoundingClientRect();
    const seen = (el) => {
      const box = el.getBoundingClientRect();
      return Math.min(box.bottom, view.bottom) - Math.max(box.top, view.top);
    };
    if (state.pinned && state.scope?.isConnected && seen(state.scope) > 0) return draw(state.scope);
    state.pinned = false;
    const all = answers().map((el) => [seen(el), el]);
    const best = all.reduce((most, one) => (one[0] >= Math.max(1, most[0]) ? one : most), [0, null])[1];
    draw(best || (state.scope?.isConnected ? state.scope : all.at(-1)?.[1]));
  }

  function draw(scope) {
    if (!scope) return;
    const from = scope.querySelector(".chat-sources");
    const items = scope.querySelector(".answer-related")?.items;
    const was = state.scope;
    state.scope = scope;
    if (was !== scope) for (const el of [was, scope]) if (el?.isConnected) ensureModule.answerFoot?.(el);
    if (state.drawn?.from === from && state.drawn.items === items) return;
    state.drawn = { from, items };
    let asked = scope.previousElementSibling;
    while (asked && !asked.matches(".msg.user")) asked = asked.previousElementSibling;
    const said = asked?.querySelector(".bubble")?.textContent.trim() || "";
    aside.subject.textContent = aside.subject.title = said;
    aside.subject.hidden = !said;
    aside.body.replaceChildren();
    const sources = from?.again?.();
    if (sources) {
      sources.open = true;
      aside.body.append(sources);
    }
    aside.el.scrollTop = 0;
    relatedOf(from, items).then((rows) => {
      if (state.drawn?.from !== from || state.drawn.items !== items || !rows.length) return;
      ensureModule("replyKit").then(() => state.drawn?.from === from && !aside.body.querySelector(".answer-related") && renderRelatedElsewhere(aside.body, rows));
    });
  }

  //: The notes the answer brought itself, else (a chat opened again, an answer a model wrote) the ones linked to its sources.
  function relatedOf(from, items) {
    if (items || !from) return Promise.resolve(items || []);
    if (!state.related.has(from)) {
      const ids = [...from.querySelectorAll(".chat-source-card[data-note-id], .answer-source[data-note-id]")].map((card) => `ids=${card.dataset.noteId}`);
      state.related.set(from, ids.length ? apiJson(`/chat/related?${ids.slice(0, 20).join("&")}`, { silent: true }).then((got) => got.items, () => []) : Promise.resolve([]));
    }
    return state.related.get(from);
  }

  //: The way back, a row of the chat's ⋯ menu, made here because the menu is built at boot and this is not.
  function syncToggle() {
    let row = document.getElementById("chat-aside-toggle");
    const rule = row ? null : document.querySelector("#chat-actions-menu .menu-sep");
    if (rule) {
      const holder = document.createElement("div");
      kebabMenu.rows(holder, [{ label: "ph:square Sources beside the chat", run: () => aside.turn() }]);
      row = Object.assign(holder.firstElementChild, { id: "chat-aside-toggle" });
      rule.before(row);
    }
    pageAside.toggle(row, CHAT_ASIDE_KEY, "Sources beside the chat");
  }

  const chat = {
    sync,
    holds: (scope) => aside.on && pane.contains(scope),
    shows: (scope) => aside.on && state.scope === scope,
    //: A press on an answer's Sources chip: that answer here, and a second press goes to its cards.
    take(scope) {
      if (!chat.holds(scope) || !scope.querySelector(".chat-sources")) return false;
      if (state.scope === scope) aside.body.querySelector("button, a, [tabindex='0']")?.focus();
      state.pinned = true;
      draw(scope);
      return true;
    },
  };

  //: Waits for its page: the bundle it comes with can load before the page is built.
  onSurface("chat", () => {
    pane = document.getElementById("chat-messages");
    aside = pageAside({
      host: document.querySelector("#tab-chat > .layout"),
      id: "chat-aside",
      title: "Sources and related notes",
      card: true,
      key: CHAT_ASIDE_KEY,
      page: () => document.getElementById("chat-main"),
      reading: 600,
      most: 720,
      back: () => (chipOf(state.scope) || document.getElementById("chat-input"))?.focus(),
      said: "Sources are back under each answer. The chat's more menu shows the panel again.",
      sync: () => sync(),
    });
    pane.addEventListener("scroll", () => aside.on && pickSoon(), { passive: true });
    ensureModule.chatAside = chat;
    sync();
  });
})();
