// statistics-ask.js: the Statistics page's ask box (owner, 2026-12-22: "improve and expand on ... the composer in it").
//
// Loaded by `openStatistics` with the page. A question goes to
// `POST /statistics/ask`, which counts with no model through the reader Chat
// uses, so both give one number. The visit's questions stay in view, newest
// first; each is asked with the one before it (`before`), so "and in June?"
// goes on from it. Every number opens what it counted, in the page's own list.
//
// Who words the answer is the person's (owner, 2026-12-24: "switchable between
// the comoposer and ai"): the composer, or the model from the same counts
// (ai/stats_model.py). The choice is kept with the page's own (`stats-view`),
// and with no model running the composer answers.

(() => {
  const { el, bars, number } = statsCard;
  const STATS_ASK_MAX = 300;

  const chips = (questions, ask) => {
    const row = el("div", "stats-ask-chips");
    row.append(...questions.map((question) => {
      const chip = smallButton(question, "Ask this", () => ask(question));
      chip.classList.add("stats-ask-chip");
      return chip;
    }));
    return row;
  };

  //: Several numbers: bars by name, the app's chart by day, week or month.
  function picture(chart, open) {
    if (!chart?.rows?.length) return null;
    const total = chart.rows.length;
    if (chart.kind === "bars" || !["day", "week", "month"].includes(chart.by)) return bars(chart.rows, open, (row) => row.value.toLocaleString());
    const host = el("div", "ask-chart stats-chart");
    drawAskChart(host, { ...chart, kind: total > 2 ? chart.kind : "bar", plain: true, onPick: (row) => open(row.opens) });
    return host;
  }

  const quietIcon = (icon, title, run) => {
    const button = smallButton(icon, title, run);
    button.classList.add("icon-only", "quiet");
    button.setAttribute("aria-label", title);
    return button;
  };

  //: The answer's words: its lines, and a list of things as the page's own rows, each opening its thing.
  function words(done, open) {
    const nodes = [];
    let list = null;
    for (const line of done.text.split("\n").filter(Boolean)) {
      if (!line.startsWith("- ")) {
        list = null;
        nodes.push(el("p", "stats-turn-text", line));
        continue;
      }
      //: Bars say the same figures below, and open what they count.
      if (done.chart) continue;
      if (!list) {
        list = done.things?.length ? statsCard.rows(done.things, open) : el("ul", "stats-turn-list");
        nodes.push(list);
      }
      if (!done.things?.length) list.appendChild(el("li", "", line.slice(2)));
    }
    return nodes;
  }

  //: The question over its answer, with what can be done with both beside it.
  function answered(question, done, open, ask) {
    const turn = el("article", "stats-turn");
    const head = el("div", "stats-turn-head");
    const does = el("span", "stats-turn-does");
    does.append(
      quietIcon("ph:copy", "Copy this answer", () => copyToClipboard(done.text).then((ok) => ok && toast(voiceLine("done", "Copied")))),
      //: The question in full words, or "and in June?" means nothing there.
      quietIcon("ph:chat-circle", "Continue in Chat", async () => {
        statsCard.close?.({ stay: true });
        await switchTab("chat");
        sendChatMessage(done.asked || question);
      }),
    );
    head.append(el("p", "stats-turn-asked", question), does);
    turn.append(head, ...words(done, open));
    //: Only the model's words need saying whose they are, and only a composer's answer to an AI question, why.
    if (done.by === "model" || done.note) turn.appendChild(el("p", "muted stats-note", done.note || "Worded by your model, from your counts."));
    const more = el("div", "stats-turn-more");
    const drawn = picture(done.chart, open);
    if (drawn) more.appendChild(drawn);
    const facts = drawn ? [] : (done.facts || []).filter((fact) => fact.opens);
    const row = el("div", "stats-turn-acts");
    if (facts.length > 1) {
      row.append(...facts.slice(0, 6).map((fact) => smallButton(`${number(fact.count)} ${fact.label}`, "Show what this counts", () => open(fact.opens))));
    } else if (done.opens) {
      row.appendChild(smallButton("ph:list-bullets Show them", "Show what this counts", () => open(done.opens)));
    }
    if (row.children.length) more.appendChild(row);
    if (done.next?.length) more.appendChild(chips(done.next, ask));
    if (more.children.length) turn.appendChild(more);
    return turn;
  }

  const answersFrom = () => (statsCard.view().by === "ai" && !aiIsOff() ? "ai" : "composer");

  //: Composer or AI, one press. With no model the AI side says what it needs, and the composer goes on answering.
  function whoAnswers() {
    const seg = el("div", "seg seg-compact stats-ask-by");
    seg.setAttribute("role", "group");
    seg.setAttribute("aria-label", "Who answers");
    const draw = () => {
      for (const button of seg.children) {
        const on = button.dataset.by === answersFrom();
        button.classList.toggle("active", on);
        button.setAttribute("aria-pressed", String(on));
      }
    };
    for (const [by, label, title] of [["composer", "ph:calculator Composer", "Counted answers, with no model"], ["ai", "ph:sparkle AI", "Your model words the same counts"]]) {
      const button = el("button");
      Object.assign(button, { type: "button", title });
      button.dataset.by = by;
      setLabel(button, label);
      button.addEventListener("click", () => {
        if (by === "ai" && aiIsOff()) return toast(`AI answers need a model. ${AI_OFFLINE_HINT}.`, "info");
        statsCard.keepView({ by });
        draw();
      });
      seg.appendChild(button);
    }
    draw();
    return seg;
  }

  //: The box and the visit's thread. `starters` is this notebook's own first questions, redrawn with the period.
  function statsAskBox(open) {
    const node = el("section", "stats-ask");
    node.setAttribute("aria-label", "Ask about your statistics");
    const head = el("div", "stats-ask-head");
    const form = el("form", "search-field stats-ask-form");
    const input = el("input", "search-field-input");
    Object.assign(input, { id: "stats-ask-input", type: "text", maxLength: STATS_ASK_MAX, autocomplete: "off", placeholder: "How many notes did I write in June?" });
    input.setAttribute("aria-label", "Ask about your statistics");
    const send = smallButton("ph:paper-plane-right", "Ask (Enter)", () => {});
    send.type = "submit";
    send.classList.remove("ghost");
    send.classList.add("accent", "icon-only");
    send.setAttribute("aria-label", "Ask");
    form.append(input, send);
    const starters = el("div");
    const thread = el("div", "stats-thread");
    const said = el("p", "visually-hidden");
    said.setAttribute("role", "status");
    const asked = [];
    let before = "";
    let latest = null;
    let at = -1;

    const clear = quietIcon("ph:eraser", "Clear these questions and answers", () => {
      thread.replaceChildren();
      asked.length = 0;
      before = "";
      latest = null;
      said.textContent = "";
      starters.hidden = false;
      clear.hidden = true;
      input.focus();
    });
    clear.classList.add("stats-ask-clear");
    clear.hidden = true;

    const ask = async (question, after = before) => {
      const text = question.trim();
      if (!text || send.disabled) return;
      setBusy(send, true, "");
      const by = answersFrom();
      //: A model takes seconds, so its question stands in the thread with the wait under it.
      const waiting = by === "ai" ? el("article", "stats-turn") : null;
      if (waiting) {
        const line = el("p", "muted stats-turn-text");
        setLabel(line, "ph:spin Reading your counts…");
        waiting.append(el("p", "stats-turn-asked", text), line);
        thread.prepend(waiting);
      }
      try {
        const done = await apiJson("/statistics/ask", { method: "POST", body: JSON.stringify({ question: text, before: after, by, ...statsCard.days(statsCard.view()) }), readOnly: true, silent: true });
        if (asked[0] !== text) asked.unshift(text);
        at = -1;
        latest = [text, after];
        before = done.asked || before;
        input.value = "";
        //: The last answer keeps its chart and its next questions; an older one keeps its words.
        waiting?.remove();
        thread.querySelector(".stats-turn-more")?.remove();
        thread.prepend(answered(text, done, open, ask));
        form.scrollIntoView({ block: "nearest" });
        said.textContent = done.text;
        starters.hidden = true;
        clear.hidden = false;
      } catch {
        toast(voiceLine("failed", "answer that"), true, { action: ["Try again", () => ask(text)] });
      } finally {
        waiting?.remove();
        setBusy(send, false);
        //: A pressed chip is gone with the answer it was under.
        if (!node.contains(document.activeElement)) input.focus({ preventScroll: true });
      }
    };

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      ask(input.value);
    });
    input.addEventListener("keydown", (event) => {
      const step = { ArrowUp: 1, ArrowDown: -1 }[event.key];
      if (!step || !asked.length || (input.value && at < 0)) return;
      event.preventDefault();
      at = Math.max(-1, Math.min(asked.length - 1, at + step));
      input.value = at < 0 ? "" : asked[at];
    });
    input.addEventListener("input", () => {
      at = -1;
    });
    head.append(el("h3", "", "Ask about your statistics"), clear, whoAnswers());
    node.append(head, form, starters, said, thread);
    return { node, ask, last: () => latest, starters: (questions) => starters.replaceChildren(chips(questions, ask)) };
  }

  statsCard.askBox = statsAskBox;
})();
