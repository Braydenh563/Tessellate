// statistics-ask.js: the Statistics page's ask box (owner, 2026-12-22: "improve and expand on ... the composer in it").
//
// Loaded by `openStatistics` with the page. A question goes to
// `POST /statistics/ask`, which counts with no model through the reader Chat
// uses, so both give one number. The visit's questions stay in view, newest
// first; each is asked with the one before it (`before`), so "and in June?"
// goes on from it. Every number opens what it counted, in the page's own list.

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

  function answered(question, done, open, ask) {
    const turn = el("article", "stats-turn");
    turn.append(el("p", "muted stats-turn-asked", question), el("p", "stats-turn-text", done.text));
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
    row.append(
      smallButton("ph:copy Copy", "Copy this answer", () => copyText(done.text).then(() => toast(voiceLine("done", "Copied")))),
      //: The question in full words, or "and in June?" means nothing there.
      smallButton("ph:chat-circle Continue in Chat", "Ask this in Chat", async () => {
        statsCard.close?.({ stay: true });
        await switchTab("chat");
        sendChatMessage(done.asked || question);
      }),
    );
    for (const button of row.children) button.classList.add("quiet");
    more.appendChild(row);
    if (done.next?.length) more.appendChild(chips(done.next, ask));
    turn.appendChild(more);
    return turn;
  }

  //: The box and the visit's thread. `starters` is this notebook's own first questions, redrawn with the period.
  function statsAskBox(open) {
    const node = el("section", "stats-ask");
    node.setAttribute("aria-label", "Ask about your statistics");
    const form = el("form", "search-field stats-ask-form");
    const input = el("input", "search-field-input");
    Object.assign(input, { id: "stats-ask-input", type: "text", maxLength: STATS_ASK_MAX, autocomplete: "off", placeholder: "Ask about your statistics" });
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

    const clear = smallButton("Clear", "Clear these questions and answers", () => {
      thread.replaceChildren();
      asked.length = 0;
      before = "";
      latest = null;
      said.textContent = "";
      starters.hidden = false;
      clear.hidden = true;
      input.focus();
    });
    clear.classList.add("quiet", "stats-ask-clear");
    clear.hidden = true;

    const ask = async (question, after = before) => {
      const text = question.trim();
      if (!text || send.disabled) return;
      setBusy(send, true, "");
      try {
        const done = await apiJson("/statistics/ask", { method: "POST", body: JSON.stringify({ question: text, before: after }), readOnly: true, silent: true });
        if (asked[0] !== text) asked.unshift(text);
        at = -1;
        latest = [text, after];
        before = done.asked || before;
        input.value = "";
        //: The last answer keeps its chart and its next questions; an older one keeps its words.
        thread.querySelector(".stats-turn-more")?.remove();
        thread.prepend(answered(text, done, open, ask));
        form.scrollIntoView({ block: "nearest" });
        said.textContent = done.text;
        starters.hidden = true;
        clear.hidden = false;
      } catch {
        toast(voiceLine("failed", "answer that"), true, { action: ["Try again", () => ask(text)] });
      } finally {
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
    node.append(form, starters, said, thread, clear);
    return { node, ask, last: () => latest, starters: (questions) => starters.replaceChildren(chips(questions, ask)) };
  }

  Object.assign(window, { statsAskBox });
})();
