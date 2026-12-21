// The model bench in Settings, Models (WORLD_CLASS_PLAN I8, H3).
//
// Loaded on the first open of the Models section (settings.js,
// `showSettingsSection`), never at boot. The bench itself is ai/bench.py,
// behind `/models/bench` (routes_bench.py); this file draws the choice of
// models, the Run and Stop pair, and the report: one row per model, best
// first, its numbers on a facts line and the first failures under it, so the
// recommendation can be checked rather than trusted. "Use this one" is the
// same `POST /models/chat-model` the model picker calls.

(() => {
  const benchPoll = { timer: null };

  function benchPercent(value) {
    return value === null || value === undefined ? "–" : `${Math.round(value * 100)}%`;
  }

  function benchFailureText(failure) {
    const what = { filing: "Filing", citation: "Answer", tools: "Tool call" }[failure.task] || failure.task;
    return `${what}: expected ${failure.expected}, got ${failure.got || "nothing"}`;
  }

  function benchRow(row, recommended, chatModel) {
    const li = document.createElement("li");
    li.className = "bench-row";
    const body = document.createElement("div");
    body.className = "bench-row-body";
    const title = document.createElement("div");
    title.className = "bench-row-title";
    const name = document.createElement("span");
    name.textContent = row.model;
    title.append(name);
    if (row.model === recommended) title.append(chip("Recommended", "item-label is-ok"));
    if (row.model === chatModel) title.append(chip("In use for chat", "item-label is-yours"));
    const facts = document.createElement("p");
    facts.className = "library-file-meta bench-row-meta";
    const parts = [
      `Filing ${benchPercent(row.filing)}`,
      `Answers ${benchPercent(row.citation)}`,
      `Tools ${benchPercent(row.tools)}`,
    ];
    if (row.answer_ms !== null && row.answer_ms !== undefined) parts.push(`${(row.answer_ms / 1000).toFixed(1)} s an answer`);
    if (row.tokens) parts.push(`${row.tokens} tokens`);
    if (row.errors) parts.push(`${row.errors} failed call${row.errors === 1 ? "" : "s"}`);
    facts.textContent = row.stopped ? "Stopped before it finished, so no score." : parts.join(" · ");
    body.append(title, facts);
    if (row.failures && row.failures.length) {
      const list = document.createElement("ul");
      list.className = "bench-failures muted text-sm";
      for (const failure of row.failures.slice(0, 3)) {
        const item = document.createElement("li");
        item.textContent = benchFailureText(failure);
        item.title = failure.question || "";
        list.append(item);
      }
      body.append(list);
    }
    const actions = document.createElement("div");
    actions.className = "bench-row-actions";
    if (row.model !== chatModel) {
      const use = document.createElement("button");
      use.type = "button";
      use.className = "ghost small";
      use.textContent = "Use this one";
      use.addEventListener("click", async () => {
        use.disabled = true;
        try {
          await apiJson("/models/chat-model", { method: "POST", body: JSON.stringify({ name: row.model }) });
          toast(`${row.model} now answers in chat.`);
          renderModelBench();
        } catch (error) {
          toast(error.message || voiceLine("failed", "switch the chat model"), true);
          use.disabled = false;
        }
      });
      actions.append(use);
    }
    li.append(body, actions);
    return li;
  }

  function benchShowReport(report, chatModel) {
    const host = $("bench-results");
    host.replaceChildren();
    if (!report || !report.models || !report.models.length) return;
    for (const row of report.models) host.append(benchRow(row, report.recommended, chatModel));
  }

  function benchStatusLine(state) {
    if (state.running) {
      const p = state.progress;
      return p ? `ph:spin Testing ${p.model}, task ${p.done + 1} of ${p.total}…` : "ph:spin Starting…";
    }
    const report = state.report;
    //: No report yet (a fresh notebook): the next step, so the box is not blank (L-chat-1466).
    if (!report) return state.short || "Not tested yet. Test my models runs the ticked ones on your filed notes, then suggests one.";
    if (report.stopped === "budget") return `Stopped at the time limit after ${report.seconds} s, so no recommendation.`;
    if (report.stopped) return "Stopped, so no recommendation.";
    const tested = `Tested on ${report.items} of your notes in ${Math.round(report.seconds)} s.`;
    return report.recommended || !report.models?.length ? tested : `${tested} None of these passed.`;
  }

  //: **A default model from the last bench** (L-chat-834, L-chat-1650): the one installed model the report
  //: recommended, in one line above the rows. It only offers: "Use this one" is the click that switches the
  //: chat model (with Undo), "Not now" drops the line, and nothing downloads.
  async function renderBenchSuggestion(before) {
    const said = (await apiJson("/models/bench/suggestion").catch(() => null))?.suggestion;
    const host = $("bench-results");
    host.parentNode.querySelector(".bench-suggestion")?.remove();
    if (!said || said.model === before) return;
    const row = document.createElement("div");
    row.className = "bench-suggestion";
    const line = document.createElement("p");
    line.className = "muted text-sm";
    line.textContent = `Suggested chat model: ${said.model}. ${said.reason}`;
    const use = smallButton("Use this one", `Answer in chat with ${said.model}; nothing is downloaded`, async () => {
      use.disabled = true;
      const set = (name) => apiJson("/models/chat-model", { method: "POST", body: JSON.stringify({ name }) });
      try {
        await set(said.model);
        offerUndo("Changed the chat model", `${said.model} now answers in chat.`, () => set(before), () => set(said.model));
        renderModelBench();
      } catch (error) {
        toast(error.message || voiceLine("failed", "switch the chat model"), true);
        use.disabled = false;
      }
    }, false);
    const later = smallButton("Not now", "Keep the current chat model", () => row.remove());
    row.append(line, use, later);
    host.before(row);
  }

  //: Blind A and B (L-chat-822): two columns, each a model, a response length and an optional
  //: instruction, answer one prompt; the answers show as A and B in a random order and the names
  //: stay hidden until the vote. ai/bench_blind.py holds the order and the tally.
  const blind = { id: null, built: false };

  function blindSelect(label, options) {
    const select = document.createElement("select");
    select.setAttribute("aria-label", label);
    for (const [value, text] of options) select.append(new Option(text, value));
    return select;
  }

  function blindColumn(name, installed, modes, pick) {
    const box = document.createElement("fieldset");
    box.className = "bench-blind-column";
    const legend = document.createElement("legend");
    legend.textContent = name;
    const model = blindSelect(`${name}: model`, installed.map((m) => [m, m]));
    model.value = pick || installed[0] || "";
    const mode = blindSelect(`${name}: answer length`, modes.map((m) => [m.id, m.label]));
    mode.value = "normal";
    const instruction = document.createElement("input");
    instruction.type = "text";
    instruction.placeholder = "Instruction, optional";
    instruction.setAttribute("aria-label", `${name}: instruction`);
    box.append(legend, model, mode, instruction);
    box.read = () => ({ model: model.value, mode: mode.value, instruction: instruction.value });
    return box;
  }

  function blindStandings(rows) {
    const list = document.createElement("ul");
    list.className = "bench-results";
    for (const row of rows) {
      const li = document.createElement("li");
      li.className = "library-file-meta";
      li.textContent = `${row.model}: ${row.wins} won, ${row.losses} lost, ${row.ties} tied`;
      list.append(li);
    }
    return list;
  }

  function blindReveal(host, result) {
    const said = result.revealed.map((c) => `${c.slot} was ${c.model}`).join(", ");
    const line = document.createElement("p");
    line.className = "status";
    line.textContent = `${said}.`;
    host.replaceChildren(line, blindStandings(result.tally));
  }

  function blindAnswers(host, result) {
    blind.id = result.id;
    const cards = document.createElement("div");
    cards.className = "bench-blind-answers";
    for (const answer of result.answers) {
      const card = document.createElement("article");
      card.className = "bench-blind-answer";
      const head = document.createElement("h4");
      head.textContent = `Answer ${answer.slot}`;
      const text = document.createElement("p");
      text.textContent = answer.text;
      card.append(head, text);
      cards.append(card);
    }
    const votes = document.createElement("div");
    votes.className = "row gap";
    const verdict = document.createElement("div");
    const cast = (pick) => async () => {
      votes.querySelectorAll("button").forEach((b) => { b.disabled = true; });
      try {
        const result = await apiJson("/models/bench/blind/vote", { method: "POST", body: JSON.stringify({ id: blind.id, pick }) });
        blindReveal(verdict, result);
        //: The vote is a count in the tally; Undo takes it back off, Redo counts it again.
        const step = (path) => async () => {
          const after = await apiJson(path, { method: "POST", body: JSON.stringify(result.vote) });
          verdict.lastElementChild?.replaceWith(blindStandings(after.tally));
        };
        offerUndo("Blind vote", "Vote counted.", step("/models/bench/blind/vote/undo"), step("/models/bench/blind/vote/redo"));
      } catch (error) {
        toast(error.message || voiceLine("failed", "record the vote"), true);
      }
    };
    votes.append(
      smallButton("A is better", "Vote for answer A", cast("A")),
      smallButton("B is better", "Vote for answer B", cast("B")),
      smallButton("About the same", "Vote a tie", cast("tie")),
    );
    host.replaceChildren(cards, votes, verdict);
  }

  async function renderBlind(installed) {
    const host = $("bench-blind");
    if (!host || blind.built || installed.length < 2) return;
    blind.built = true;
    const summary = await apiJson("/models/bench/blind");
    const lead = document.createElement("p");
    lead.className = "muted";
    lead.textContent = "Compare two, blind: both answer one prompt, you vote, then see which was which.";
    const samples = document.createElement("select");
    samples.setAttribute("aria-label", "Sample prompts");
    samples.append(new Option("Sample prompts", ""));
    for (const group of summary.samples) {
      const optgroup = document.createElement("optgroup");
      optgroup.label = group.group;
      for (const prompt of group.prompts) optgroup.append(new Option(prompt, prompt));
      samples.append(optgroup);
    }
    const prompt = document.createElement("textarea");
    prompt.rows = 2;
    prompt.placeholder = "A prompt for both";
    prompt.setAttribute("aria-label", "Prompt for both models");
    samples.addEventListener("change", () => { if (samples.value) prompt.value = samples.value; });
    const columns = [blindColumn("Column 1", installed, summary.modes, installed[0]), blindColumn("Column 2", installed, summary.modes, installed[1])];
    const pair = document.createElement("div");
    pair.className = "bench-blind-answers";
    pair.append(...columns);
    const out = document.createElement("div");
    const go = smallButton("Compare", "Ask both models, names hidden", async () => {
      go.disabled = true;
      setLabel(out, "Both models are answering.");
      try {
        //: A read, so a GET (the server's log scrubs query strings).
        const query = new URLSearchParams({ prompt: prompt.value });
        columns.forEach((column, n) => {
          const side = n ? "b" : "a";
          for (const [key, value] of Object.entries(column.read())) query.set(`${side}_${key}`, value || "");
        });
        blindAnswers(out, await apiJson(`/models/bench/blind/answers?${query}`));
      } catch (error) {
        setLabel(out, error.message || voiceLine("failed", "compare the models"));
      } finally {
        go.disabled = false;
      }
    });
    host.replaceChildren(lead, samples, prompt, pair, go, out);
    if (summary.standings.length) host.append(blindStandings(summary.standings));
  }

  async function renderModelBench() {
    const box = $("bench-box");
    if (!box) return;
    let status;
    let state;
    try {
      [status, state] = await Promise.all([apiJson("/models/status", { cacheMs: 600 }), apiJson("/models/bench")]);
    } catch {
      box.classList.add("hidden");
      return;
    }
    const installed = (status.installed_models || []).map((m) => m.name).filter((n) => n && !/embed/i.test(n));
    box.classList.toggle("hidden", !status.ollama_running || installed.length === 0 || !state.enabled);
    const picks = $("bench-models");
    const chosen = new Set([...picks.querySelectorAll("input:checked")].map((i) => i.value));
    if (!chosen.size) for (const name of installed.slice(0, 3)) chosen.add(name);
    picks.replaceChildren(
      ...installed.map((name) => {
        const label = document.createElement("label");
        label.className = "setting-check";
        const input = document.createElement("input");
        input.type = "checkbox";
        input.value = name;
        input.checked = chosen.has(name);
        const span = document.createElement("span");
        span.textContent = name;
        label.append(input, span);
        return label;
      })
    );
    $("bench-run").disabled = Boolean(state.running);
    $("bench-stop").classList.toggle("hidden", !state.running);
    setLabel($("bench-status"), benchStatusLine(state));
    benchShowReport(state.report, status.chat_model);
    if (!state.running) renderBenchSuggestion(status.chat_model);
    if (status.ollama_running && state.enabled) renderBlind(installed).catch(() => {});
    clearTimeout(benchPoll.timer);
    if (state.running && !box.closest(".hidden")) benchPoll.timer = setTimeout(renderModelBench, 1500);
  }

  async function runModelBench() {
    const models = [...$("bench-models").querySelectorAll("input:checked")].map((i) => i.value);
    if (!models.length) {
      setLabel($("bench-status"), "Pick at least one model to test.");
      return;
    }
    $("bench-run").disabled = true;
    try {
      await apiJson("/models/bench", { method: "POST", body: JSON.stringify({ models }) });
    } catch (error) {
      $("bench-status").textContent = error.message || "Couldn't start the test.";
      $("bench-run").disabled = false;
      return;
    }
    renderModelBench();
  }

  $("bench-run")?.addEventListener("click", runModelBench);
  $("bench-stop")?.addEventListener("click", () => {
    apiJson("/models/bench/stop", { method: "POST" })
      .catch((error) => toast(error.message || voiceLine("failed", "stop the bench"), true))
      .finally(renderModelBench);
  });

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { renderModelBench });
})();
