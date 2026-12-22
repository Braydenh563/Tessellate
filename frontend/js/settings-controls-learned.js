// settings-controls-learned.js: what the AI learned, its switches, list and the check pass.
// Split out of settings-controls.js (L-world-class-914): wrapped, sharing `window.SettingsControlsKit` (`SC`) with its siblings, loaded after it in the `settingsControls` bundle (lazy-entries.js), in the order that list gives.

(() => {
  const SC = window.SettingsControlsKit;
  const { wire } = SC;
  // =============================================================================
  // Learned from your notes (WORLD_CLASS_PLAN I9)
  // =============================================================================
  //
  // **The backend has been complete since 2026-09-13 and nothing called it.**
  // Found by scanning all 319 routes against every path the frontend fetches:
  // `GET /learned`, `GET|PUT /learned/switches`, `PATCH|DELETE /learned/{id}`,
  // `POST /learned/{id}/reset`, `GET /learned/export` and `DELETE /learned` had
  // no caller anywhere, so a person could not see the model being wrong and say so.
  //
  // Built against what the backend ships rather than against the whole spec.
  // The bulk actions waited for `POST /learned/bulk` (2026-09-23) rather than
  // being a client-side loop over N rows, which is N requests that can half
  // fail: the route changes every selected row in one transaction.

  //: One page. 50 rather than the route's 100 default: this is a settings
  //: panel inside a modal, and a hundred rows is a scroll nobody finishes.
  const LEARNED_PAGE = 50;

  //: What each switch is, in the words a person would use. The keys are
  //: `ai/facts.py`'s `SWITCHES`, and a key that appears there and not here
  //: still renders, under its own name, rather than vanishing: a switch the
  //: person cannot see is a switch they cannot turn off, which is the one
  //: thing this section exists to prevent.
  //: The third word is what a model changes, read from the code (L-chat-294): "works" runs by rule with none, "better" has a
  //: rule pass and asks a model for more, "needs" cannot run without one (the bench compares installed models).
  const LEARNED_SWITCH_COPY = {
    night_shift: ["Night shift", "Reads notes you have added or changed and works out what they claim.", "better"],
    margin_reader: ["Margin reader", "Adds notes in the margin of a note as you read it.", "works"],
    open_questions: ["Open questions", "Collects the questions your notes leave unanswered.", "better"],
    resurfacing: ["Resurfacing", "Brings notes you have not looked at in a while back to the dashboard.", "works"],
    evidence_checks: ["Evidence checks", "Shows each sentence of an answer beside the passage in your notes it came from.", "works"],
    corrections: ["Learning from corrections", "Remembers when you refile a note or dismiss a suggestion, and stops repeating it.", "works"],
    model_bench: ["Model bench", "Compares your installed models on your own notes.", "needs"],
  };
  const LEARNED_MODEL_LINE = { works: "Works without a model.", better: "Better with a model.", needs: "Needs a model." };


  //: The master, which is not one of the seven: `facts.switches()` reports it
  //: alongside them and, when it is on, reports every other one as off.
  const LEARNED_MASTER = "paused";

  //: What a derived kind is called. `ai/facts.py`'s `KINDS` is ("claim",
  //: "question") today and the plan adds more (tensions, duplicates, entities,
  //: dates); an unknown kind shows its own name rather than being dropped.
  const LEARNED_KIND_COPY = {
    claim: "Claim",
    question: "Open question",
    date: "Date",
    entity: "Name",
    duplicate: "Repeated note",
    //: The person's own word (decision 60, B31, B32).
    confirmed: "Confirmed by you",
    pinned: "Pinned as true",
    wrong: "Marked wrong",
  };

  //: `ai/facts.py` `VERDICT_KINDS`: the kinds that are a sentence of the note.
  const LEARNED_VERDICT_KINDS = ["claim", "date"];

  let learnedOffset = 0;
  let learnedTotal = 0;
  //: The filter typing debounce, so a search box does not fire a request per
  //: keystroke against a table that can hold thousands of rows.
  let learnedSearchTimer = null;

  function learnedKindLabel(kind) {
    return LEARNED_KIND_COPY[kind] || String(kind || "").replace(/_/g, " ") || "Fact";
  }

  //: **Learn about me** (L-ui-modernisation-2930): stopping all of it took two switches. This one is read
  //: from the two under it and writes both, so nothing new is stored and neither can disagree with it.
  let learnedPaused = false;

  function paintLearnAll() {
    const all = $("pref-learn-all");
    if (all) all.checked = $("pref-adapt-on").checked || !learnedPaused;
  }

  wire("pref-learn-all").addEventListener("change", async (event) => {
    const on = event.target.checked;
    const put = async (you, notes) => {
      await Promise.all([
        api("/adapt/switch", { method: "PUT", body: JSON.stringify({ on: you }) }),
        apiJson("/learned/switches", { method: "PUT", body: JSON.stringify({ [LEARNED_MASTER]: !notes }) }),
      ]);
      await Promise.all([renderAdapt(), renderLearnedSwitches()]);
    };
    const was = [$("pref-adapt-on").checked, !learnedPaused];
    try {
      await put(on, on);
      offerUndo("Learn about me", on ? "Learning is on." : "Nothing new is learned about you.", () => put(...was), () => put(on, on));
    } catch (error) {
      toast(error.message, true);
      renderAdapt().then(paintLearnAll);
    }
  });

  async function renderLearnedSwitches() {
    const host = $("learned-switches");
    const banner = $("learned-paused-banner");
    if (!host) return;
    showSkeletons(host, 2);
    const switches = await apiJson("/learned/switches").catch(() => null);
    clearSkeletons(host);
    if (!switches) {
      host.replaceChildren();
      return;
    }
    const paused = Boolean(switches[LEARNED_MASTER]);
    host.replaceChildren();
    learnedPaused = paused;
    paintLearnAll();

    //: **`.setting-check`, the app's own on/off recipe** (DESIGN.md's index:
    //: "An on/off setting: `label.setting-check` with the switch first").
    //: `.setting-check` is a three-column grid whose label column is a flex
    //: column, so the hint lands under its own title with the switch centred
    //: beside both, and the row fills with `--accent-soft` when it is on.
    const learnedRow = (title, hint) => {
      const row = document.createElement("label");
      row.className = "setting-check";
      const box = document.createElement("input");
      box.type = "checkbox";
      const text = document.createElement("span");
      //: The space is not decoration. `<small>` is a flex item in this column
      //: so it draws on its own line either way, but the accessible name is
      //: `textContent`, which without it reads "Night shiftReads notes you have
      //: added or changed" to a screen reader. The markup rows in index.html
      //: get the same space for free from their own indentation.
      text.append(document.createTextNode(hint ? `${title} ` : title));
      if (hint) {
        const small = document.createElement("small");
        small.className = "muted";
        small.textContent = hint;
        text.appendChild(small);
      }
      row.append(box, text);
      return { row, box };
    };

    //: The master first and set apart, because it is the answer to "stop all of
    //: this now" and a person looking for that is not going to read seven rows
    //: to find it.
    const master = learnedRow(
      "Learn from your notes",
      "Off, nothing more is worked out from them. What already was is kept.",
    );
    master.row.classList.add("learned-master");
    master.box.id = "learned-from-notes-on";
    //: On is learning, like every switch beside it; the server stores the same thing the other way up, as `paused`.
    master.box.checked = !paused;
    master.box.addEventListener("change", async () => {
      await learnedSetSwitch(LEARNED_MASTER, !master.box.checked);
    });
    host.appendChild(master.row);

    //: **The seven live in their own box, and that is a layout decision with a
    //: rule behind it.** 07-whiteboard-misc.css makes consecutive `.setting-check`
    //: rows one stack: hairline between, square where they meet, rounded only
    //: at the two outer ends. That is right for the seven, which are one set of
    //: choices. It is wrong across the master, which is set apart by a gap, and
    //: a row separated by a gap with a square top edge and a stack hairline on
    //: it looks like a mistake rather than a boundary. Putting the seven in a
    //: container means the adjacent-sibling rules simply stop at the master, so
    //: it keeps all four of its corners and the seven get their own stack.
    const stack = document.createElement("div");
    stack.className = "learned-switch-stack";
    host.appendChild(stack);

    for (const [name, value] of Object.entries(switches)) {
      if (name === LEARNED_MASTER || name === "model_bench") continue; // the bench has its switch on Models, Test my models
      const [title, hint, needs] = LEARNED_SWITCH_COPY[name] || [name.replace(/_/g, " "), "", ""];
      //: A switch that needs a model says so, and with none connected it is greyed with the reason, as the chat picker does.
      const noModel = needs === "needs" && aiIsOff();
      const { row, box } = learnedRow(title, [hint, LEARNED_MODEL_LINE[needs], noModel ? "No model is connected, so it cannot run." : ""].filter(Boolean).join(" "));
      box.checked = Boolean(value);
      if (noModel) row.dataset.needsModelOff = "1";
      //: Disabled rather than hidden while paused: the master says these are
      //: off, and a row that disappeared would leave no way to see what the
      //: master is holding down. `.disabled-row` is the app's own class for
      //: exactly this ("a row whose parent control is switched off"), so the
      //: seven dim together rather than each switch greying on its own.
      box.disabled = paused || noModel;
      row.classList.toggle("disabled-row", paused || noModel);
      box.addEventListener("change", async () => {
        await learnedSetSwitch(name, box.checked);
      });
      stack.appendChild(row);
    }

    if (banner) {
      banner.classList.toggle("hidden", !paused);
      banner.textContent = paused
        ? `Off. ${learnedTotal ? `${nounCount(learnedTotal, "thing")} already worked out ${learnedTotal === 1 ? "is" : "are"} kept, and can be edited above.` : "Nothing has been worked out yet."}`
        : "";
    }
  }

  //: A model connecting or going away changes which row is greyed (the Model bench), so the list is read again.
  document.addEventListener("mm-model-gate", () => {
    if ($("learned-switches")?.childElementCount) renderLearnedSwitches();
  });

  async function learnedSetSwitch(name, value) {
    try {
      //: Undo sends back the one switch (the master only masks the other seven in the reply, it does not store them off) (L694).
      const before = await apiJson("/learned/switches", { silent: true }).catch(() => null);
      await apiJson("/learned/switches", {
        method: "PUT",
        body: JSON.stringify({ [name]: value }),
      });
      if (before && Boolean(before[name]) !== Boolean(value)) {
        pushRequestUndo("Learning switch", "/learned/switches", "PUT", { [name]: before[name] }, { [name]: value }, renderLearnedSwitches);
      }
    } catch (error) {
      toast(error.message, true);
    }
    //: Re-read rather than trust the click: the master turns the other seven
    //: off in the *reply*, not in the request, so the only correct picture of
    //: the switches after any write is the one the server just sent back.
    //: The answers' evidence view reads Evidence checks again too.
    if (typeof evidenceSwitchReset === "function") evidenceSwitchReset();
    await renderLearnedSwitches();
  }

  //: The ticked rows on the page on screen. Cleared whenever the page is
  //: redrawn: a selection you cannot see is one you cannot check before
  //: deleting it, so it never survives a page turn or a new search.
  const learnedSelected = new Map();

  function syncLearnedSelectbar() {
    const bar = $("learned-selectbar");
    if (!bar) return;
    const count = learnedSelected.size;
    bar.classList.toggle("hidden", count === 0);
    $("learned-selected-count").textContent = `${count} selected`;
    //: Reset only means something for a row you edited; offering it over a
    //: selection with none would be a button that does nothing.
    const edited = [...learnedSelected.values()].filter((fact) => fact.edited_by_user).length;
    $("learned-bulk-reset").classList.toggle("hidden", edited === 0);
  }

  async function learnedBulk(action) {
    const ids = [...learnedSelected.keys()];
    if (!ids.length) return;
    if (action === "delete") {
      const ok = await confirmDialog(
        `Forget ${ids.length === 1 ? "this" : `these ${ids.length}`} and never work ${ids.length === 1 ? "it" : "them"} out again?\n\nYour notes are not touched. That is remembered, so the next run will not derive the same things.`,
        { confirmLabel: "Forget" }
      );
      if (!ok) return;
    }
    try {
      const picked = [...learnedSelected.values()];
      const reply = await apiJson("/learned/bulk", {
        method: "POST",
        body: JSON.stringify({ ids, action }),
      });
      const bulk = (what) => ["/learned/bulk", "POST", { ids, action: what }];
      if (action === "delete") {
        pushRoutePairUndo(`Forgot ${ids.length} learned thing${ids.length === 1 ? "" : "s"}`, bulk("restore"), bulk("delete"), () => renderLearnedList());
      } else {
        //: A reset puts the model's words back; Undo writes each edited text again.
        const edited = picked.filter((fact) => fact.edited_by_user);
        pushUndo(
          `Reset ${edited.length} learned thing${edited.length === 1 ? "" : "s"}`,
          async () => {
            for (const fact of edited) await apiJson(`/learned/${fact.id}`, { method: "PATCH", body: JSON.stringify({ text: fact.text }) });
            renderLearnedList();
          },
          async () => {
            await apiJson("/learned/bulk", { method: "POST", body: JSON.stringify({ ids: edited.map((fact) => fact.id), action: "reset" }) });
            renderLearnedList();
          }
        );
      }
      const verb = action === "delete" ? "Forgot" : "Reset";
      const gone = reply.missing?.length ? `, ${reply.missing.length} already gone` : "";
      toast(`${verb} ${reply.done}${gone}.`);
      if (action === "delete" && learnedOffset > 0 && learnedTotal - reply.done <= learnedOffset) {
        learnedOffset = Math.max(0, learnedOffset - LEARNED_PAGE);
      }
      renderLearnedList();
    } catch (error) {
      toast(error.message, true);
    }
  }

  function learnedRow(fact) {
    const li = document.createElement("li");
    li.className = "entry-item learned-row";
    li.dataset.factId = String(fact.id);
    rowEdit.row(li, fact.id);

    const head = document.createElement("div");
    head.className = "row align-center learned-row-head";
    const pick = document.createElement("input");
    pick.type = "checkbox";
    pick.className = "learned-select select-check";
    pick.setAttribute("aria-label", `Select: ${fact.text.slice(0, 60)}`);
    pick.checked = learnedSelected.has(fact.id);
    pick.addEventListener("change", () => {
      if (pick.checked) learnedSelected.set(fact.id, fact);
      else learnedSelected.delete(fact.id);
      syncLearnedSelectbar();
    });
    head.appendChild(pick);
    const kind = document.createElement("span");
    kind.className = "chip";
    chipWords(kind, learnedKindLabel(fact.kind));
    head.appendChild(kind);
    if (fact.edited_by_user) {
      const edited = document.createElement("span");
      edited.className = "chip";
      chipWords(edited, "Edited by you");
      edited.title = "No later run overwrites this";
      head.appendChild(edited);
    }
    li.appendChild(head);

    const text = document.createElement("p");
    text.className = "learned-text";
    text.textContent = fact.text;
    li.appendChild(text);

    //: Where it came from, which is the whole difference between a claim you
    //: can check and a sentence an app asserted at you.
    const meta = document.createElement("p");
    meta.className = "muted learned-meta";
    const parts = [];
    if (fact.model) parts.push(fact.model);
    if (typeof fact.confidence === "number") parts.push(`${Math.round(fact.confidence * 100)}% sure`);
    if (fact.computed_at) parts.push(relativeTime(fact.computed_at));
    meta.textContent = parts.join(" · ");
    li.appendChild(meta);

    const acts = [];
    if (fact.entry_id) {
      acts.push({
        label: "ph:arrow-square-out Open the note",
        title: "Open the note this came from",
        description: fact.text.slice(0, 80),
        run: () => {
          closeSettingsModal();
          flashEntry(fact.entry_id);
        },
      });
    }
    if (LEARNED_VERDICT_KINDS.includes(fact.kind) && fact.entry_id && !fact.edited_by_user) {
      for (const item of INSIGHT_VERDICT_ITEMS) {
        acts.push({
          label: item.label,
          title: item.verdict === "confirm" ? "Right: answers say it as your word" : "Not right: answers leave it out",
          run: () => learnedVerdict(fact, item.verdict === "confirm" ? "pinned" : "wrong"),
        });
      }
    }
    acts.push({ label: "ph:pencil-simple Edit", title: "Correct what this says", run: () => learnedEdit(fact) });
    if (fact.edited_by_user) {
      acts.push({
        label: "ph:arrow-counter-clockwise Reset",
        title: "Put the model's own words back",
        run: () => learnedReset(fact),
      });
    }
    acts.push({
      label: "ph:trash Forget",
      title: "Forget this, and never work it out again",
      run: () => learnedDelete(fact),
      danger: true,
    });
    const actions = rowActions(acts, `More for: ${fact.text.slice(0, 40)}`);
    actions.classList.add("learned-acts");
    li.appendChild(actions);
    return li;
  }

  async function renderLearnedList() {
    const list = $("learned-list");
    const empty = $("learned-empty");
    const count = $("learned-count");
    if (!list) return;
    const kind = $("learned-kind")?.value || "";
    const q = $("learned-search")?.value.trim() || "";
    const query = new URLSearchParams({ limit: String(LEARNED_PAGE), offset: String(learnedOffset) });
    if (kind) query.set("kind", kind);
    if (q) query.set("q", q);
    showSkeletons(list, 3, "li");
    const data = await apiJson(`/learned?${query}`).catch(() => null);
    clearSkeletons(list);
    if (!data) {
      list.replaceChildren();
      if (count) count.textContent = "Couldn't load what it learned.";
      return;
    }
    learnedTotal = Number(data.total) || 0;
    learnedSelected.clear();
    syncLearnedSelectbar();
    rowEdit.fill(list, data.items.map(learnedRow));
    const narrowed = Boolean(q || kind);
    if (empty) empty.classList.toggle("hidden", data.items.length > 0 || narrowed);
    learnedAround(count, data.items.length, narrowed);
  }

  //: What stands around the list: how many, the filter, the check and the pager.
  function learnedAround(count, shown, narrowed) {
    const none = narrowed ? "Nothing matches." : "";
    if (count) count.textContent = learnedTotal ? `${learnedOffset + 1} to ${learnedOffset + shown} of ${learnedTotal}` : none;
    const prev = $("learned-prev");
    const next = $("learned-next");
    if (prev) prev.disabled = learnedOffset <= 0;
    if (next) next.disabled = learnedOffset + LEARNED_PAGE >= learnedTotal;
    //: The pager disappears rather than sitting there greyed out when one page
    //: is the whole table, which is every notebook until it is not.
    //: With nothing worked out there is nothing to filter or to check.
    const bare = !learnedTotal && !narrowed;
    for (const id of ["learned-kind", "learned-check"]) $(id)?.closest(".row, .setting-row").classList.toggle("hidden", bare);
    $("learned-pager")?.classList.toggle("hidden", learnedTotal <= LEARNED_PAGE);
  }

  function learnedEdit(fact) {
    rowEdit.open({
      list: $("learned-list"),
      key: fact.id,
      label: "this claim",
      title: "Correct what this says",
      fields: [
        { name: "text", label: "What it should say", value: fact.text, rows: 2, max: 300, required: "Write what it should say, or cancel and press Forget.", hint: "No later run overwrites words you wrote." },
      ],
      save: async ({ text }) => {
        const path = `/learned/${fact.id}`;
        await apiJson(path, { method: "PATCH", body: JSON.stringify({ text }) });
        //: A first edit is undone by the reset, so the row is the model's again and not its old words marked as yours.
        pushRoutePairUndo("Edited a learned claim", fact.edited_by_user ? [path, "PATCH", { text: fact.text }] : [`${path}/reset`, "POST"],
          [path, "PATCH", { text }], () => renderLearnedList(), voiceLine("done", "Saved. No later run will overwrite it"));
        await renderLearnedList();
      },
    });
  }

  //: Confirm or Not right on a row (L-ui-modernisation-2932): the verdict a cited line of an answer takes, so the
  //: filter's "Pinned as true" and "Marked wrong" can be reached from the list that offers them.
  async function learnedVerdict(fact, verdict) {
    const mark = () => apiJson(`/learned/${fact.id}/verdict`, { method: "POST", body: JSON.stringify({ verdict }) });
    try {
      let made = await mark();
      offerUndo(
        verdict === "pinned" ? "Confirmed a learned claim" : "Marked a learned claim not right",
        verdict === "pinned" ? "Confirmed: your answers say it as your word from now on." : "Marked not right: your answers leave it out from now on.",
        async () => {
          await api(`/learned/${made.id}`, { method: "DELETE" });
          await api(`/learned/${fact.id}/restore`, { method: "POST" });
          await renderLearnedList();
        },
        async () => {
          made = await mark();
          await renderLearnedList();
        }
      );
      await renderLearnedList();
    } catch (error) {
      toast(error.message, true);
    }
  }

  async function learnedReset(fact) {
    try {
      await apiJson(`/learned/${fact.id}/reset`, { method: "POST" });
      pushUndo(
        "Put the model's words back",
        async () => {
          await apiJson(`/learned/${fact.id}`, { method: "PATCH", body: JSON.stringify({ text: fact.text }) });
          renderLearnedList();
        },
        async () => {
          await apiJson(`/learned/${fact.id}/reset`, { method: "POST" });
          renderLearnedList();
        }
      );
      toast(voiceLine("done", "Put the model's own words back"));
      renderLearnedList();
    } catch (error) {
      toast(error.message, true);
    }
  }

  async function learnedDelete(fact) {
    const at = [...$("learned-list").children].findIndex((li) => li.dataset.factId === String(fact.id));
    try {
      await api(`/learned/${fact.id}`, { method: "DELETE" });
      const show = async () => {
        await renderLearnedList();
        renderLearnedSwitches();
        const rows = $("learned-list").children;
        (rows[Math.min(at, rows.length - 1)]?.querySelector(".kebab-opener") || $("memory-new")).focus();
      };
      pushRoutePairUndo("Forgot a learned thing", [`/learned/${fact.id}/restore`, "POST"], [`/learned/${fact.id}`, "DELETE"], show, "Forgotten, and never worked out again. Your note is not touched.");
      //: The page can be left holding nothing if the last row of the last page
      //: went, which reads as a bug ("it deleted everything"). Step back one
      //: page first, exactly as the note list does.
      if (learnedOffset > 0 && learnedTotal - 1 <= learnedOffset) {
        learnedOffset = Math.max(0, learnedOffset - LEARNED_PAGE);
      }
      await show();
    } catch (error) {
      toast(error.message, true);
    }
  }

  //: The corrections go with it, and what they taught is listed on the same page.
  const learnedAndFromYou = () => Promise.all([renderLearned(), renderAdapt()]);

  async function learnedForget() {
    const ok = await confirmDialog(
      "Forget what it learned?\n\nEvery claim and question it worked out from your notes goes, and your corrections with them. Your notes, their history and what it remembers are untouched. Undo brings it all back until the app is reloaded or closed.",
      { confirmLabel: "Forget what it learned" }
    );
    if (!ok) return;
    try {
      const gone = await apiJson("/learned", {
        method: "DELETE",
        body: JSON.stringify({ confirm: true }),
      });
      pushTokenUndo("Forgot what it learned", [{ del: ["/learned", "DELETE", { confirm: true }], restore: "/learned/unforget", token: gone.undo_token }], learnedAndFromYou, "Forgotten. Your notes are exactly as they were.");
      learnedOffset = 0;
      learnedAndFromYou();
    } catch (error) {
      toast(error.message, true);
    }
  }

  async function learnedExport() {
    try {
      const data = await apiJson("/learned/export");
      const day = new Date().toISOString().slice(0, 10);
      await downloadJson(`tessellate-learned-${day}.json`, data);
    } catch (error) {
      toast(error.message, true);
    }
  }

  //: **One pass, now.** `POST /night/run` is the manual half of I1 and had no
  //: caller: the pass ran on its own schedule and a person who wanted to know
  //: what their notebook would make of a note they had just written had to
  //: wait for it. The reply is the pass's own report, and it is worth showing
  //: in full: `{paused}` when the switch above is off (which is the honest
  //: answer, not an error), and otherwise how many notes were read, how many
  //: things came out and why it stopped, because "it did nothing" and "it read
  //: four thousand notes and found nothing new" are different answers and this
  //: is the one screen that can tell them apart.
  async function learnedRunNow() {
    const button = $("learned-run-now");
    const note = $("learned-run-note");
    if (!button) return;
    button.disabled = true;
    if (note) note.textContent = "Reading\u2026";
    try {
      const result = await apiJson("/night/run", {
        method: "POST",
        body: JSON.stringify({ budget: 20000 }),
      });
      if (result.paused) {
        if (note) note.textContent = "Night shift is off. Turn it on above and press this again.";
      } else {
        const derived = Number(result.derived) || 0;
        const scanned = Number(result.scanned) || 0;
        const stopped = result.stopped_reason === "budget" ? ", stopped at this run's budget" : "";
        if (note) {
          note.textContent = derived
            ? `Read ${nounCount(scanned, "note")}, worked out ${derived} new thing${derived === 1 ? "" : "s"}${stopped}.`
            : `Read ${nounCount(scanned, "note")}, nothing new${stopped}.`;
        }
        if (derived) renderLearnedList();
      }
    } catch (error) {
      if (note) note.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  }

  //: Built once, with the modal, not per open: these are static controls and
  //: rebinding them on every visit is how a settings panel ends up with six
  //: copies of one listener.
  function wireLearnedSection() {
    const kind = $("learned-kind");
    if (kind && kind.options.length <= 1) {
      for (const [value, label] of Object.entries(LEARNED_KIND_COPY)) {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = label;
        kind.appendChild(option);
      }
    }
    kind?.addEventListener("change", () => {
      learnedOffset = 0;
      renderLearnedList();
    });
    $("learned-search")?.addEventListener("input", () => {
      clearTimeout(learnedSearchTimer);
      learnedSearchTimer = setTimeout(() => {
        learnedOffset = 0;
        renderLearnedList();
      }, 250);
    });
    $("learned-prev")?.addEventListener("click", () => {
      learnedOffset = Math.max(0, learnedOffset - LEARNED_PAGE);
      renderLearnedList();
    });
    $("learned-next")?.addEventListener("click", () => {
      learnedOffset += LEARNED_PAGE;
      renderLearnedList();
    });
    $("learned-run-now")?.addEventListener("click", learnedRunNow);
    $("learned-export")?.addEventListener("click", learnedExport);
    $("learned-forget")?.addEventListener("click", learnedForget);
    $("knows-forget")?.addEventListener("click", () => SC.forgetEverything());
    $("learned-bulk-delete")?.addEventListener("click", () => learnedBulk("delete"));
    $("learned-bulk-reset")?.addEventListener("click", () => learnedBulk("reset"));
    $("learned-bulk-done")?.addEventListener("click", () => {
      learnedSelected.clear();
      for (const box of document.querySelectorAll("#learned-list .learned-select")) box.checked = false;
      syncLearnedSelectbar();
    });
  }

  //: The "Learned from you" line (WORLD_CLASS_PLAN row 20, I7), from
  //: `GET /learned/summary`: corrections counted and filing accuracy read off
  //: the rows (`learning.filing_accuracy`), never estimated. Hidden while there
  //: is nothing to say, so a new notebook does not open on "0 corrections".
  function learnedFromYouText(sum) {
    if (!sum || (!sum.corrections && !sum.notes)) return "";
    const n = Number(sum.corrections) || 0;
    const head = `Learned from you: ${nounCount(n, "correction")}.`;
    if (!sum.notes || sum.accuracy == null) return `${head} No notes filed by Atlas yet.`;
    const over = `over the last ${nounCount(sum.notes, "note")} it filed`;
    if (sum.earlier != null && sum.later != null) {
      return `${head} Filing accuracy ${sum.earlier}% to ${sum.later}% ${over}.`;
    }
    return `${head} Filing accuracy ${sum.accuracy}% ${over}.`;
  }

  async function renderLearnedFromYou() {
    const line = $("learned-from-you");
    if (!line) return;
    const sum = await apiJson("/learned/summary").catch(() => null);
    const text = learnedFromYouText(sum);
    line.textContent = text;
    line.classList.toggle("hidden", !text);
    //: Answers marked not right (L225): a count and one button, kept only on this device.
    const marks = (await apiJson("/learned/answer-verdicts").catch(() => null))?.count || 0;
    let row = line.parentElement.querySelector(".learned-not-right");
    if (!marks) return void row?.remove();
    if (!row) {
      row = document.createElement("p");
      row.className = "muted row learned-not-right";
      line.after(row);
    }
    const clear = smallButton("ph:eraser Clear answers marked not right", "Forget every answer you marked not right", async () => {
      await api("/learned/answer-verdicts", { method: "DELETE" });
      renderLearnedFromYou();
    }, true);
    row.replaceChildren(`${nounCount(marks, "answer mark")} kept on this device. `, clear);
  }

  async function renderLearned() {
    //: The list first, so the switches' "N things kept" line has a number.
    await renderLearnedList();
    await renderLearnedSwitches();
    await renderLearnedFromYou();
  }


  // ---- Check what it learned (CHAT_PLAN decision 68) ----
  //
  // The button on What it learned's bar runs `POST /learned/audit/run`: every
  // open claim and question is re-read against its note, what no longer holds is
  // retired (a tombstone, with its reason) or flagged. Here, and not in the boot
  // files, because the panel cannot be seen before Settings opens. What a check
  // retired, a scheduled one included, is read back from `GET /learned/audit/last`
  // so its Undo is in the panel whoever ran it; a flag is a mark on the list's row.
  const LEARNED_CHECK = { flags: {}, loaded: false };

  function learnedCheckSentence(words) {
    const text = String(words || "").trim();
    return text ? `${text.charAt(0).toUpperCase()}${text.slice(1)}.` : "";
  }

  function learnedCheckLine(item) {
    const li = document.createElement("li");
    li.className = "entry-item learned-row";
    const text = document.createElement("p");
    text.className = "learned-text";
    text.textContent = item.text;
    const why = document.createElement("p");
    why.className = "muted learned-meta";
    why.textContent = `Retired: ${item.reason}`;
    li.append(text, why);
    return li;
  }

  //: The box: the sentence, what the last check retired, and its Undo.
  function learnedCheckShow(last, summary) {
    const box = $("learned-check-result");
    if (!box) return;
    const retired = last?.retired || [];
    const flagged = Object.keys(LEARNED_CHECK.flags).length;
    let words = summary;
    if (!words && retired.length) words = `The last check retired ${nounCount(retired.length, "thing")}.`;
    if (!words && flagged) words = `${nounCount(flagged, "thing is", "things are")} flagged below for your eye.`;
    box.classList.toggle("hidden", !words);
    $("learned-check-summary").textContent = words || "";
    $("learned-check-list").replaceChildren(...retired.map(learnedCheckLine));
    const undo = $("learned-check-undo");
    undo.classList.toggle("hidden", !retired.length);
    undo.dataset.run = last?.run || "";
    undo.dataset.count = String(retired.length);
  }

  //: A flagged row says why, beside its own words.
  function learnedCheckMark() {
    for (const li of document.querySelectorAll("#learned-list [data-fact-id]")) {
      const reason = LEARNED_CHECK.flags[li.dataset.factId];
      if (!reason || li.querySelector(".learned-flag")) continue;
      const note = document.createElement("p");
      note.className = "muted learned-meta learned-flag";
      note.textContent = `Check this: ${reason}`;
      //: Keep it (L584): the flag goes and no later check raises it again.
      const keep = document.createElement("button");
      keep.type = "button";
      keep.className = "ghost small";
      keep.textContent = "Keep it";
      keep.title = "This one stands";
      keep.setAttribute("aria-description", "Clear the flag and do not flag it again");
      keep.addEventListener("click", async () => {
        keep.disabled = true;
        const body = JSON.stringify({ fact_id: Number(li.dataset.factId) });
        const post = (path) => apiJson(path, { method: "POST", body });
        const refresh = () => learnedCheckRefresh().then(renderLearnedList);
        try {
          await post("/learned/audit/keep");
          offerUndo(
            "Keep a flagged item",
            "Kept. It will not be flagged again.",
            async () => {
              await post("/learned/audit/unkeep");
              await refresh();
            },
            async () => {
              await post("/learned/audit/keep");
              await refresh();
            }
          );
          await learnedCheckRefresh();
          li.querySelector(".learned-flag")?.remove();
        } catch {
          keep.disabled = false;
        }
      });
      note.append(" ", keep);
      li.appendChild(note);
    }
  }

  async function learnedCheckRefresh(summary = "") {
    const last = await apiJson("/learned/audit/last").catch(() => null);
    const flags = await apiJson("/learned/audit/flags").catch(() => null);
    LEARNED_CHECK.flags = flags?.flags || {};
    learnedCheckShow(last, summary);
    learnedCheckMark();
  }

  async function learnedCheckRun() {
    const button = $("learned-check");
    button.disabled = true;
    const refresh = () => {
      renderLearnedList();
      return learnedCheckRefresh();
    };
    try {
      const done = await apiJson("/learned/audit/run", { method: "POST" });
      const run = { run: done.run };
      if (done.retired.length) {
        pushRoutePairUndo(
          `Check what it learned, ${nounCount(done.retired.length, "thing")} retired`,
          ["/learned/audit/undo", "POST", run],
          ["/learned/audit/redo", "POST", run],
          refresh
        );
      }
      await learnedCheckRefresh(learnedCheckSentence(done.summary));
      renderLearnedList();
    } catch (error) {
      toast(error.message, true);
    } finally {
      button.disabled = false;
    }
  }

  //: The box's Undo: put back what the last check retired, whoever ran it, and
  //: leave a step on the stack that retires it again.
  async function learnedCheckPutBack() {
    const button = $("learned-check-undo");
    const run = { run: button.dataset.run };
    const count = Number(button.dataset.count) || 0;
    const post = (path) => apiJson(path, { method: "POST", body: JSON.stringify(run) });
    const refresh = () => {
      renderLearnedList();
      return learnedCheckRefresh();
    };
    try {
      await post("/learned/audit/undo");
    } catch (error) {
      toast(error.message, true);
      return;
    }
    pushUndo(
      `Put back ${nounCount(count, "thing")} the check retired`,
      async () => {
        await post("/learned/audit/redo");
        await refresh();
      },
      async () => {
        await post("/learned/audit/undo");
        await refresh();
      }
    );
    toast(`Put back ${nounCount(count, "thing")}.`);
    await refresh();
  }

  wire("learned-check").addEventListener("click", learnedCheckRun);
  wire("learned-check-undo").addEventListener("click", learnedCheckPutBack);
  //: The list is drawn on every filter, page and edit (`renderLearnedList`, a
  //: boot file that cannot know this one): the draw is wrapped, so the marks
  //: follow it, and the first draw reads what the last check did (a scheduled
  //: one too). A wrapper and not a MutationObserver: nothing here may add a wake source.
  const learnedListDrawn = renderLearnedList;
  renderLearnedList = async function renderLearnedListMarked() {
    const drawn = await learnedListDrawn();
    if (LEARNED_CHECK.loaded) learnedCheckMark();
    else {
      LEARNED_CHECK.loaded = true;
      await learnedCheckRefresh();
    }
    return drawn;
  };

  Object.assign(SC, { paintLearnAll, wireLearnedSection, renderLearnedFromYou });
  Object.assign(window, { renderLearned });
})();
