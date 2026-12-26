// dash-day.js: the dashboard's day digest line, moved out of dashboard.js on 2026-10-12 for the boot gzip budget; `LAZY_ENTRY_POINTS.dashDay` (app.js) stands in, nobody reads its return.

//: **The day, from the engine** (CHAT_PLAN section 2, the dashboard row):
//: what is due, the open questions, what changed since yesterday and the
//: topics gone quiet, from `/insights/day` with no model. Every line is a
//: count or words quoted from one note or reminder, and a quote opens where
//: it came from. The model's week stays below, on request.
(() => {
  async function renderDayDigest(box, refined = false) {
    let day;
    try {
      day = await apiJson(refined ? "/insights/day?refine=1" : "/insights/day", { silent: true });
    } catch {
      box.replaceChildren();
      return;
    }
    //: The dashboard's own list (`.dash-list`): every line opens where it came
    //: from, a quote its note or the reminders, a count the list it counted.
    const list = document.createElement("ul");
    list.className = "dash-list digest-day-lines";
    const opens = {
      //: The reminder a line quotes, or the first of the ones a number counts (`opens`), in its list.
      due: (line, at = 0) => openThing("reminder", line.source?.reminder_id ?? line.opens?.[at]),
      questions: async () => {
        await switchTab("notes");
        showNotesSection("questions");
      },
      changed: () => switchTab("notes"),
      numbers: (line) => ensureModule("inbox").then(() => openKeptNumbers(line.key)),
      quiet: async (line) => {
        await switchTab("notes");
        showCategoryNotes(line.category);
      },
    };
    for (const line of day.lines || []) {
      //: **A sentence the composer wrote is a sentence, not a button** (INBOX
      //: 904 B83: "One note written and one note edited since this time
      //: yesterday" took the row's hover and click like a control). It is read,
      //: and the quotes under it are what open; a quiet topic's line links its
      //: category name, the one thing in it there is to open.
      if (line.kind !== "quote") {
        list.appendChild(digestSaidLine(line, opens));
        continue;
      }
      const li = document.createElement("li");
      li.className = line.kind === "quote" ? "digest-day-line muted text-sm" : "digest-day-line";
      li.dataset.kind = line.kind;
      li.dataset.part = line.part;
      const source = line.source || {};
      const open = source.entry_id ? () => flashEntry(source.entry_id) : () => opens[line.part](line);
      //: The link is inside the item: an `li` given `role="link"` stops being a
      //: list item, and axe's `list` rule (serious) fails the `ul` for it. The
      //: whole row still takes the click; the words take the keys.
      const link = document.createElement("span");
      link.setAttribute("role", "link");
      link.tabIndex = 0;
      //: A quote is the note's own words, Markdown and all: plain here (INBOX 820).
      link.textContent = notePreviewText(flattenNoteMarkdown(line.text));
      link.addEventListener("keydown", (event) => {
        if (event.key === "Enter") open();
      });
      li.appendChild(link);
      li.addEventListener("click", open);
      list.appendChild(li);
    }
    if (!list.childElementCount) {
      const quiet = document.createElement("p");
      quiet.className = "muted";
      quiet.textContent = day.empty || "";
      box.replaceChildren(quiet);
      return;
    }
    box.replaceChildren(list);
    //: **The model refines after the first paint** (L-chat-200, decision 53): the
    //: engine's lines show at once; with a model running (and Save power off) the
    //: count lines are reworded by it only where every number and link survived,
    //: so a slow model never holds the dashboard back.
    if (!refined && !box.dataset.refined) {
      box.dataset.refined = "1";
      pageArrives.after(() => renderDayDigest(box, true));
    }
    //: **One feature you have not used, once a week** (CHAT_PLAN section 9 row 5): the
    //: server picks it (`/usage/offer`: ninety days unused, never again within seven
    //: days) and this says it under the day's lines with a way in and a way out.
    //: The pick is kept on the box so a re-render shows it again, never a second ask.
    async function offerUnused() {
      await ensureModule("usageLedger");
      const labels = await usageLabels();
      if (box.dataset.offer === undefined) {
        const query = Object.keys(labels).map((n) => `known=${encodeURIComponent(n)}`).join("&");
        box.dataset.offer = (await apiJson(`/usage/offer?${query}`, { silent: true })).name || "";
      }
      const name = box.dataset.offer;
      if (!name || !labels[name] || box.querySelector(".digest-offer")) return;
      const line = document.createElement("p");
      line.className = "muted text-sm digest-offer";
      line.append(`You have not used ${labels[name]} in a while. `);
      const act = (label, run) => {
        const link = document.createElement("a");
        link.href = "#";
        link.className = "digest-day-open";
        link.textContent = label;
        link.addEventListener("click", (event) => {
          event.preventDefault();
          line.remove();
          run();
        });
        return link;
      };
      const open = () => {
        if (name.startsWith("tab:")) return switchTab(name.slice(4));
        //: The palette's rows are in a lazy bundle (app-features.js), loaded first as Find anything does.
        ensureModule("appPalette").then(() => paletteCommands().find((c) => usageFeatureName(c.label) === name)?.run());
      };
      line.append(act("Try it", open), " or ", act("not now", () => {}), ".");
      box.appendChild(line);
    }
    //: Asked once, in the pass that stays on screen (the first pass hands over to it).
    if (refined) offerUnused().catch(() => {});
  }

  function digestSaidLine(line, opens) {
    const li = document.createElement("li");
    li.className = "digest-day-line digest-day-said";
    li.dataset.kind = line.kind;
    li.dataset.part = line.part;
    const text = String(line.text || "");
    //: Every counted phrase opens the list it counted (B23: "every number links
    //: to its list"); the sentence around it stays text (INBOX 904 B83), so the
    //: link is the words that hold the number, never the row.
    const spans = [];
    for (const phrase of line.links || []) {
      const at = text.toLowerCase().indexOf(String(phrase).toLowerCase());
      if (at !== -1 && !spans.some((s) => at < s.end && at + phrase.length > s.at)) spans.push({ at, end: at + phrase.length, nth: line.links.indexOf(phrase) });
    }
    spans.sort((a, b) => a.at - b.at);
    if (!spans.length) {
      li.textContent = text;
      return li;
    }
    let from = 0;
    for (const { at, end, nth } of spans) {
      li.appendChild(document.createTextNode(text.slice(from, at)));
      const link = document.createElement("a");
      link.href = "#";
      link.className = "digest-day-open";
      link.textContent = text.slice(at, end);
      link.addEventListener("click", (event) => {
        event.preventDefault();
        opens[line.part](line, nth);
      });
      li.appendChild(link);
      from = end;
    }
    li.appendChild(document.createTextNode(text.slice(from)));
    return li;
  }

  //: **The dashboard's pattern** (INBOX 904 B84, the owner: "What's the meaning
  //: or use of them?? Can I view them"): its words read as a sentence
  //: ("university came up 4 times since 16 July") and open the notes it
  //: counted (its subject, filtered) or Tidy, which lists every pattern whole.
  //: Confirm and Not right (CHAT_PLAN decision 60) stay behind words at the
  //: end of the line: "Is this right?", or "Change" for a confirmed one, which
  //: has its Edit, Not right and Remove there instead (B9). Lazy, with the day
  //: digest, for the boot gzip budget.
  function dashSortBit(bit) {
    const link = document.createElement("a");
    link.href = "#";
    link.className = "dash-pattern-open";
    link.textContent = bit.textContent.replace(/^ · /, "");
    link.addEventListener("click", (event) => {
      event.preventDefault();
      openTidySheet("shelves");
    });
    bit.replaceChildren(bit.textContent.startsWith(" · ") ? " · " : "", link);
  }

  function dashPatternBit(bit, pattern) {
    //: The words are one box and the question another, so the line's gap is between them wherever it wraps
    //: (L-general-4814: a negative margin took the gap back, and the focus ring touched the underline).
    const words = document.createElement("span");
    words.className = "dash-pattern-words";
    words.append(...bit.childNodes);
    const link = words.appendChild(document.createElement("a"));
    link.href = "#";
    link.className = "dash-pattern-open";
    link.textContent = pattern.short;
    link.addEventListener("click", (event) => {
      event.preventDefault();
      const subject = pattern.slots?.subject;
      if (subject) showNotesFilter(subject);
      else openTidySheet();
    });
    const send = (verdict) =>
      insightSend(pattern, verdict)
        .then((result) => dashPatternSettled(bit, pattern, verdict, result))
        .catch((error) => toast(error.message, true));
    const items = insightVerdictItems(pattern).map((item) => ({ label: item.label, title: item.title, description: item.description, run: () => send(item.verdict) }));
    const known = Boolean(pattern.confirmed_id);
    const question = known ? "Change" : "Is this right?";
    const ask = kebabMenu(null, question);
    const opener = ask.firstElementChild;
    opener.classList.remove("icon-only", "kebab-opener");
    opener.classList.add("ghost", "dash-pattern-ask");
    opener.removeAttribute("title");
    setLabel(opener, `${question} ph:caret-down`);
    bit.replaceChildren(words, ask);
    if (!known) {
      const pace = adaptPace.rows("insight").map((row) => ({ ...row, group: "pace" }));
      return void kebabMenu.fill(ask, [...items, ...pace], "This pattern");
    }
    //: A confirmed one carries Edit, Not right and Remove (B9) where its pair was.
    //: A failed load (false) keeps the pair's own items.
    lazyScript("/js/confirmed-patterns.js").then((ready) => {
      const rows = [...items, ...(ready ? confirmedPatternItems(pattern) : [])];
      if (rows.length) kebabMenu.fill(ask, rows, "This pattern");
      else ask.remove();
    });
  }

  //: An answer is said where it was given, with its Undo, and the line stays: the next pattern used to take its place
  //: at once, asking again with nothing said. Undo is also the app's own (Ctrl+Z), and puts the question back.
  function dashPatternSettled(bit, pattern, verdict, result) {
    const said = { confirm: "Confirmed.", dismiss: "Not right, so it won't be shown again.", done: "Done, so it won't be shown again." }[verdict];
    const ids = result?.correction_ids || [];
    const back =
      verdict === "confirm" && result?.id != null
        ? () => apiJson(`/insights/confirmed/${result.id}`, { method: "DELETE" })
        : verdict === "dismiss" && ids.length
          ? () => Promise.all(ids.map((id) => apiJson(`/learned/corrections/${id}`, { method: "DELETE" })))
          : null;
    const words = bit.querySelector(".dash-pattern-words");
    const note = document.createElement("span");
    note.className = "dash-pattern-said";
    note.textContent = said;
    bit.replaceChildren(words, note);
    announce(said);
    if (back) {
      const undo = async () => {
        await back();
        if (!bit.isConnected) return void renderDashSubmessage();
        const held = bit.contains(document.activeElement);
        bit.replaceChildren("Pattern: ");
        dashPatternBit(bit, pattern);
        if (held) bit.querySelector(".dash-pattern-ask")?.focus();
      };
      const action = pushUndo("Answered a pattern", undo, () => insightSend(pattern, verdict).then((again) => dashPatternSettled(bit, pattern, verdict, again)));
      const button = smallButton("ph:arrow-counter-clockwise Undo", "Take that answer back", () => {
        settleUndoFromToast(action);
        undo().catch((error) => toast(error.message, true));
      });
      button.classList.add("ghost", "dash-pattern-ask");
      bit.append(button);
    }
    //: To the pattern, not to Undo: the next Space would take the answer back.
    words.querySelector("a")?.focus({ preventScroll: true });
  }

  //: The composed line under the greeting (`/insights/today-line`,
  //: `composer_voice.today_line`; INBOX 1300): `seed` is the draw the caller
  //: is in, so the same draw is the same words. Empty when the notebook is.
  async function dashTodayLine(seed) {
    const got = await apiJson(`/insights/today-line?seed=${encodeURIComponent(seed)}`, { silent: true });
    return got?.text || "";
  }

  //: **The backup card's words** (L591): the daily backup's last success and
  //: when the next is due, from `/backups` (newest) and `/jobs/last-runs`, so
  //: "did last night's backup work?" is answered on the dashboard and not only
  //: in Settings, Import & export (settings-data.js `backupScheduleWords`).
  //: A failed last try is said even when an older backup exists.
  function dashBackupWords(run, newest, now = new Date()) {
    const at = newest ? parseServerTime(newest.created_at) : null;
    if (!at) return { state: "none", big: "No backup yet", sub: run?.schedule || "Once a day, at the start or while the app is open." };
    const sub = [run?.schedule || "Once a day, at the start or while the app is open."];
    const failed = run?.ran && run.status === "failed";
    if (failed) sub.push(`The last try failed${run.error ? `: ${run.error}` : ""}.`);
    const due = new Date(at.getTime() + 24 * 3600 * 1000);
    sub.push(due.getTime() <= now.getTime() ? "Due now." : `Next due ${due.toLocaleString(undefined, { weekday: "long", hour: "numeric", minute: "2-digit", ...clockOptions() })}.`);
    return { state: failed ? "failed" : "ok", big: `Last backup ${relativeTime(newest.created_at)}`, sub: sub.join(" ") };
  }
  //: end dashBackupWords

  async function renderBackupsWidget(body) {
    const [list, runs] = await Promise.all([
      apiJson("/backups", { silent: true }),
      apiJson("/jobs/last-runs", { silent: true, cacheMs: 1000 }).catch(() => null),
    ]);
    const run = runs?.jobs?.find((job) => job.kind === "backup");
    const words = dashBackupWords(run, list?.find((b) => b.latest) || list?.[0] || null);
    const big = document.createElement("p");
    big.className = "dash-big";
    big.textContent = words.big;
    const sub = document.createElement("p");
    sub.className = "muted";
    sub.textContent = words.sub;
    const open = document.createElement("button");
    open.type = "button";
    open.className = "ghost small";
    setLabel(open, "ph:gear Backup settings");
    open.addEventListener("click", () => openSettingsModal("data", "backup-schedule"));
    body.append(big, sub, open);
  }

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { dashPatternBit, dashSortBit, dashTodayLine, renderBackupsWidget, renderDayDigest });
})();
