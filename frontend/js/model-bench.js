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
  lazyScript("/css/bench-lazy.css");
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

  function benchMinutes(seconds) {
    return seconds < 90 ? `${Math.round(seconds)} s` : `${Math.round(seconds / 60)} minutes`;
  }

  function benchStatusLine(state) {
    if (state.running) {
      const p = state.progress;
      return p ? `ph:spin Testing ${p.model}, task ${p.done + 1} of ${p.total}…` : "ph:spin Starting…";
    }
    const report = state.report;
    //: No report yet (a fresh notebook): the next step, so the box is not blank (L-chat-1466).
    if (!report) return state.short || "Not tested yet. A test runs the ticked models on your filed notes, then suggests one.";
    const minutes = benchMinutes(report.seconds);
    //: A run the time limit ended is still a comparison once every model has finished the same notes (ai/bench.py, rounds).
    const compared = report.stopped === "budget" && report.models?.length && report.models.every((row) => !row.stopped);
    if (report.stopped === "budget" && !compared) return `Stopped at the time limit after ${minutes}, so no recommendation.`;
    if (report.stopped && !compared) return "Stopped, so no recommendation.";
    const tested = `Tested on ${report.items} of your notes in ${minutes}${compared ? ", the time limit" : ""}.`;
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

    function blindPick(label, index, installed) {
      const wrap = document.createElement("div");
      wrap.className = "field";
      const select = document.createElement("select");
      select.setAttribute("aria-label", `Model ${label}`);
      for (const name of installed) select.append(new Option(name, name));
      select.selectedIndex = Math.min(index, installed.length - 1);
      const length = document.createElement("select");
      length.setAttribute("aria-label", `Answer length of model ${label}`);
      const note = document.createElement("input");
      note.type = "text";
      note.maxLength = 300;
      note.placeholder = `Instruction for model ${label} (optional)`;
      note.setAttribute("aria-label", `Instruction for model ${label}`);
      wrap.append(select, length, note);
      return { wrap, select, length, note };
    }

  //: Blind A and B comparison (L-chat-822, routes_blind.py): the server keeps which model is behind A and B until the vote.
  function openBlindCompare(installed) {
    openSheet({
      label: "Compare two models",
      sub: "Read two answers without their names, vote, then see who wrote which.",
      name: "blind-compare",
      build: (card) => {
        const a = blindPick("A", 0, installed);
        const b = blindPick("B", 1, installed);
        const columns = document.createElement("div");
        columns.className = "row gap blind-columns";
        columns.append(a.wrap, b.wrap);
        const prompt = document.createElement("textarea");
        prompt.rows = 3;
        prompt.maxLength = 800;
        prompt.dataset.noMention = "";
        prompt.placeholder = "A question or a task for both models";
        prompt.setAttribute("aria-label", "Prompt");
        const samples = document.createElement("select");
        samples.setAttribute("aria-label", "Sample prompts");
        samples.append(new Option("Sample prompts", ""));
        apiJson("/models/blind/prompts").then(({ groups, lengths, default_length }) => {
          for (const column of [a, b]) {
            column.length.replaceChildren(...lengths.map((l) => new Option(`${l.label} answer`, l.id)));
            column.length.value = default_length;
          }
          for (const group of groups) {
            const set = document.createElement("optgroup");
            set.label = group.name;
            for (const text of group.prompts) set.append(new Option(text.length > 70 ? `${text.slice(0, 70)}…` : text, text));
            samples.append(set);
          }
        }).catch(() => {});
        samples.onchange = () => { if (samples.value) prompt.value = samples.value; };
        const go = smallButton("Compare", "Ask both models", () => compare(), false);
        const status = document.createElement("p");
        status.className = "muted";
        status.setAttribute("role", "status");
        const shown = document.createElement("div");
        const board = document.createElement("ul");
        board.className = "bench-results";
        card.append(columns, samples, prompt, go, status, shown, board);

        async function scores() {
          const { models = [], votes = 0 } = await apiJson("/models/blind/tally").catch(() => ({}));
          board.replaceChildren(...models.map((m) => Object.assign(document.createElement("li"), { textContent: `${m.model}: ${m.wins} won, ${m.losses} lost, ${m.ties} tied` })));
          return votes;
        }

        async function compare() {
          if (!prompt.value.trim()) return;
          go.disabled = true;
          shown.replaceChildren();
          status.textContent = "Both models are answering…";
          const query = new URLSearchParams({ prompt: prompt.value, a: a.select.value, b: b.select.value, note_a: a.note.value, note_b: b.note.value });
          for (const [key, column] of [["length_a", a], ["length_b", b]]) if (column.length.value) query.set(key, column.length.value);
          try {
            const round = await apiJson(`/models/blind/round?${query}`);
            status.textContent = "Which answer is better?";
            for (const side of ["a", "b"]) {
              const box = document.createElement("div");
              const title = document.createElement("strong");
              title.textContent = side.toUpperCase();
              const text = document.createElement("p");
              text.className = "blind-reply";
              text.textContent = round[side] || "(no answer)";
              box.append(title, text);
              shown.append(box);
            }
            const votes = document.createElement("div");
            votes.className = "row gap";
            for (const [choice, label] of [["a", "A is better"], ["tie", "Tie"], ["b", "B is better"]]) votes.append(smallButton(label, "Vote and show the names", () => vote(round.round, choice, votes)));
            shown.append(votes);
          } catch (error) {
            status.textContent = error.message || "Couldn't ask the models.";
          }
          go.disabled = false;
        }

        async function vote(token, choice, votes) {
          votes.querySelectorAll("button").forEach((button) => { button.disabled = true; });
          try {
            const cast = await apiJson(`/models/blind/round/${token}/vote`, { method: "POST", body: JSON.stringify({ choice }) });
            status.textContent = `A was ${cast.a_model}. B was ${cast.b_model}.`;
            pushUndo("Blind vote", async () => { await apiJson(`/models/blind/votes/${cast.id}`, { method: "DELETE" }); scores(); },
              async () => { await apiJson("/models/blind/votes", { method: "POST", body: JSON.stringify(cast) }); scores(); });
            scores();
          } catch (error) {
            status.textContent = error.message || "Couldn't save the vote.";
          }
        }
        scores();
      },
    });
  }

  //: The one-click llama-server sheet (L-chat-873, routes_llama_server.py): download the pinned program,
  //: then start it on a model file and stop it. Each step has its inverse as the Undo.
  function openLlamaEngine() {
    openSheet({
      label: "Local engine",
      sub: "llama.cpp's server, downloaded once on your say-so and run on this computer only.",
      name: "llama-engine",
      build: (card) => {
        const status = document.createElement("p");
        status.setAttribute("role", "status");
        const path = document.createElement("input");
        path.type = "text";
        path.placeholder = "Full path to a .gguf model file";
        path.setAttribute("aria-label", "Model file");
        const row = document.createElement("div");
        row.className = "row gap";
        //: Which release to fetch is chosen here, from the program's own release page (no file to edit).
        const field = (words) => Object.assign(document.createElement("input"), { type: "text", placeholder: words, ariaLabel: words });
        const url = field("Download address of llama-server for this computer");
        const sha = field("Its SHA-256, shown beside it");
        const page = Object.assign(document.createElement("a"), { target: "_blank", rel: "noopener", textContent: "Open llama.cpp's releases" });
        card.append(status, page, url, sha, path, row);

        const ops = { download: ["POST", "/download", "remove"], start: ["POST", "/start", "stop"], stop: ["POST", "/stop", "start"], remove: ["DELETE", "", "download"] };
        let lastModel = "";
        let pin = {};

        async function engine(op, quiet = false) {
          const [method, tail, inverse] = ops[op];
          const waiting = { download: "Downloading.", start: "Starting. A large model can take a minute." }[op];
          if (waiting) status.textContent = waiting;
          const body = op === "start" ? { model_path: op === "start" && !quiet ? path.value.trim() : lastModel } : null;
          try {
            //: The pinned release as it stands is not written back: that would replace a hand-kept entry with guesses.
            if (op === "download" && !quiet && (url.value !== pin.url || sha.value !== pin.sha)) await apiJson("/models/llama-server/release", { method: "PUT", body: JSON.stringify({ url: url.value, sha256: sha.value }) });
            await apiJson(`/models/llama-server${tail}`, { method, ...(body ? { body: JSON.stringify(body) } : {}) });
            if (op === "start") lastModel = body.model_path;
            if (!quiet) pushUndo(`${op} llama-server`, () => engine(inverse, true), () => engine(op, true));
          } catch (error) {
            toast(error.message, true);
          }
          show();
        }

        async function show() {
          const s = await apiJson("/models/llama-server").catch(() => null);
          if (!s) return;
          if (s.model) lastModel = s.model;
          status.textContent = s.running ? `Running on port ${s.port}.`
            : s.downloaded ? "Downloaded, not running."
              : s.offline_lock ? "The Offline lock is on, so nothing can be downloaded."
                : s.pinned ? `Ready to download: ${s.version ? `llama.cpp ${s.version}` : s.platform}${s.size ? `, ${window.BackupsKit.humanBytes(s.size)}` : ""}.`
                  : `To download it, paste the address and SHA-256 of the ${s.platform} file from llama.cpp's releases.`;
          page.href = s.releases;
          page.hidden = url.hidden = sha.hidden = s.downloaded || s.offline_lock;
          if (s.pinned) pin = { url: s.url, sha: s.sha256 };
          if (s.pinned && !url.value && !sha.value) [url.value, sha.value] = [s.url, s.sha256];
          const buttons = [];
          if (!s.downloaded && !s.offline_lock) buttons.push(smallButton("Download", "Fetch the program at that address, and check it arrived unchanged", () => engine("download"), false));
          if (s.downloaded && !s.running) buttons.push(smallButton("Start", "Run it on the model file above", () => engine("start"), false));
          if (s.running) buttons.push(smallButton("Stop", "Stop the program", () => engine("stop"), false));
          if (s.downloaded && !s.running) buttons.push(smallButton("Remove", "Delete the downloaded program", () => engine("remove")));
          row.replaceChildren(...buttons);
        }
        show();
      },
    });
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
    const installed = answeringNames(status);
    box.classList.toggle("hidden", !status.ollama_running || installed.length === 0);
    //: Its own switch stands on the group it turns off (it was under Stop learning, on another page).
    const allow = $("pref-model-bench");
    allow.checked = Boolean(state.enabled);
    $("bench-body").classList.toggle("hidden", !state.enabled);
    if (!allow.dataset.wired) {
      allow.dataset.wired = "1";
      allow.addEventListener("change", async () => {
        const put = (on) => ["/learned/switches", "PUT", { model_bench: on }];
        const on = allow.checked;
        try {
          await apiJson(put(on)[0], { method: "PUT", body: JSON.stringify(put(on)[2]) });
          pushRequestUndo("Model test", "/learned/switches", "PUT", put(!on)[2], put(on)[2], renderModelBench);
        } catch (error) {
          toast(error.message, true);
        }
        renderModelBench();
      });
    }
    if (!state.enabled) return;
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
    const blindRow = $("bench-run").parentElement;
    if (!blindRow.querySelector("[data-blind]") && installed.length > 1) {
      const blind = smallButton("Compare two models blind", "Read two answers without their names and vote", () => openBlindCompare(installed));
      blind.dataset.blind = "1";
      blindRow.append(blind);
    }
    $("bench-run").disabled = Boolean(state.running);
    $("bench-stop").classList.toggle("hidden", !state.running);
    setLabel($("bench-status"), benchStatusLine(state));
    benchShowReport(state.report, status.chat_model);
    if (!state.running) renderBenchSuggestion(status.chat_model);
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
      .catch((error) => toast(error.message || voiceLine("failed", "stop the test"), true))
      .finally(renderModelBench);
  });

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  ensureModule.llamaEngine = openLlamaEngine;
  ensureModule.blindCompare = async () => {
    const status = await apiJson("/models/status").catch(() => ({}));
    const names = answeringNames(status);
    if (names.length < 2) toast("Install two models first, in Settings, Models.", "info");
    else openBlindCompare(names);
  };
  Object.assign(window, { renderModelBench });
})();
