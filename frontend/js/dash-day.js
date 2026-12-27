// dash-day.js: the dashboard's day digest line, moved out of dashboard.js on 2026-10-12 for the boot gzip budget; `LAZY_ENTRY_POINTS.dashDay` (app.js) stands in, nobody reads its return.

//: **The day, from the engine** (CHAT_PLAN section 2, the dashboard row):
//: what is due, the open questions, what changed since yesterday and the
//: topics gone quiet, from `/insights/day` with no model. Every line is a
//: count or words quoted from one note or reminder, and a quote opens where
//: it came from. The model's week stays below, on request.
(() => {
  //: `quietBox` takes the categories nothing was added to: the least pressing lines, so they stand last.
  async function renderDayDigest(box, quietBox, refined = false) {
    let day;
    try {
      day = await apiJson(refined ? "/insights/day?refine=1" : "/insights/day", { silent: true });
    } catch {
      //: A failed re-ask keeps the digest already shown.
      if (!refined) box.replaceChildren();
      return;
    }
    //: The dashboard's own list (`.dash-list`): every line opens where it came
    //: from, a quote its note or the reminders, a count the list it counted.
    const list = document.createElement("ul");
    list.className = "dash-list digest-day-lines";
    const opens = {
      //: The reminder a line quotes, or the first of the ones a number counts (`opens`), in its list.
      due: (line, at = 0) => openThing("reminder", line.source?.reminder_id ?? line.opens?.[at]),
      meetings: (line) => openThing("meeting", line.source.entry_id),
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
    const quiet = (day.lines || []).filter((line) => line.part === "quiet");
    quietBox.replaceChildren(...digestQuiet(quiet, opens.quiet));
    for (const line of day.lines || []) {
      if (line.part === "quiet") continue;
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
      const open = source.entry_id && line.part !== "meetings" ? () => flashEntry(source.entry_id) : () => opens[line.part](line);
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
    if (!list.childElementCount && day.empty) {
      const nothing = document.createElement("p");
      nothing.className = "muted";
      nothing.textContent = day.empty;
      box.replaceChildren(nothing);
      return;
    }
    box.replaceChildren(...(list.childElementCount ? [list] : []));
    //: **The model refines after the first paint** (L-chat-200, decision 53): the
    //: engine's lines show at once; with a model running (and Save power off) the
    //: count lines are reworded by it only where every number and link survived,
    //: so a slow model never holds the dashboard back.
    const again = refined && day.later && (box.dayTries = (box.dayTries || 0) + 1) < 5;
    if (again) setTimeout(() => box.isConnected && renderDayDigest(box, quietBox, true), day.later * 1000 + 500);
    if (!refined && !box.dataset.refined) {
      box.dataset.refined = "1";
      pageArrives.after(() => renderDayDigest(box, quietBox, true));
    }
    //: **One feature you have not used, once a week** (CHAT_PLAN section 9 row 5): the
    //: server picks it (`/usage/offer`: ninety days unused, never again within seven
    //: days) and this says it under the day's lines with a way in and a way out.
    //: The pick is kept on the box so a re-render shows it again, never a second ask.
    async function offerUnused() {
      //: Asked first whether one is due: most days none is, and the few hundred names are then neither read nor sent.
      if (box.dataset.offer === "" || (box.dataset.offer === undefined && !(await apiJson("/usage/offer", { silent: true })).due)) return void (box.dataset.offer = "");
      await ensureModule("usageLedger");
      const labels = await usageLabels();
      if (box.dataset.offer === undefined) {
        const body = JSON.stringify({ known: Object.keys(labels) });
        box.dataset.offer = (await apiJson("/usage/offer", { method: "POST", body, silent: true, readOnly: true })).name || "";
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

  //: The categories gone quiet, as rows under one label: the name opens its notes, the facts stand to the right.
  function digestQuiet(lines, open) {
    if (!lines.length) return [];
    const head = document.createElement("p");
    head.className = "eyebrow";
    head.textContent = "Gone quiet";
    const list = document.createElement("ul");
    list.className = "dash-list digest-quiet";
    for (const line of lines) {
      const [days, notes] = line.counts;
      const row = document.createElement("li");
      row.className = "digest-day-line digest-day-said";
      row.dataset.part = line.part;
      const name = document.createElement("a");
      name.href = "#";
      name.className = "digest-day-open";
      name.textContent = line.category;
      name.title = `Show the notes in ${line.category}`;
      name.addEventListener("click", (event) => {
        event.preventDefault();
        open(line);
      });
      const facts = document.createElement("span");
      facts.className = "muted text-sm";
      facts.textContent = `${notes} ${notes === 1 ? "note" : "notes"}, last one ${days} days ago`;
      row.append(name, facts);
      list.appendChild(row);
    }
    return [head, list];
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
    const said = { confirm: "Confirmed.", dismiss: "Not right, so it won't be shown again.", done: "Marked done everywhere it shows." }[verdict];
    const back = insightDone.back(pattern, verdict, result);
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
  // The weekly digest stays (the owner, 2026-12-24: "instantly cleared when I switch tabs"). A week written with no model
  // was never kept, so leaving the tab threw it away; and a kept one went at midnight UTC, mid-morning here. Every
  // finished digest is now kept for the seven days it is about, per space, with when it was written and its source.
  // Generation is a module-level promise, so leaving the Dashboard never cancels it.
  const DIGEST_KEY = "digestCache";
  const DIGEST_KEPT_DAYS = 7;
  let digestPromise = null; // the in-flight generation, shared across renders

  //: The kept digest of the space in view, `{text, source, at}`, or null.
  function loadDigestCache() {
    const kept = prefs.json(DIGEST_KEY, {})[activeSpaceId()];
    return kept?.text && Date.now() - kept.at < DIGEST_KEPT_DAYS * 86400000 ? kept : null;
  }

  function keepDigest(space, digest) {
    const live = Object.entries(prefs.json(DIGEST_KEY, {})).filter(([, one]) => Date.now() - one?.at < DIGEST_KEPT_DAYS * 86400000);
    prefs.set(DIGEST_KEY, JSON.stringify({ ...Object.fromEntries(live), [space]: digest }));
  }

  // Kicks off (or reuses) one generation, streaming each chunk to `onDelta`, and resolves with the digest.
  // One the model broke off (`cacheable` false with no source) is shown and not kept.
  function generateDigest(onDelta, composed = false) {
    const space = activeSpaceId();
    digestPromise ??= streamDigest(onDelta, composed)
      .then(({ text, cacheable }) => {
        const digest = { text, source: streamDigest.source, at: Date.now() };
        if (cacheable || digest.source) keepDigest(space, digest);
        return digest;
      })
      .finally(() => {
        digestPromise = null;
      });
    return digestPromise;
  }

  //: `streamDigest.source` is the caption the last streamed digest came with ("" when a model wrote it).
  async function streamDigest(onDelta, composed = false) {
    const response = await api(`/insights/digest/stream${composed ? "?composed=true" : ""}`, { method: "POST" });
    let text = "";
    let cacheable = true;
    streamDigest.source = "";
    // NDJSON: one JSON object per line, same shape as the chat stream.
    await ensureModule("ndjson");
    await api.ndjson(response, (event) => {
        if (event.type === "answer") {
          text += event.delta;
          if (onDelta) onDelta(text);
        } else if (event.type === "answer_final") {
          //: The server took a greeting or an announcement off the digest
          //: (`routes_insights`, `trim_assistant_padding`). The words already
          //: drawn are replaced once, and the trimmed text is what is cached.
          text = event.text || text;
          if (onDelta) onDelta(text);
        } else if (event.type === "done") {
          cacheable = event.cacheable !== false;
        } else if (event.type === "source") {
          //: With no model the server says so ("Your notes, no AI", CHAT_PLAN P7).
          streamDigest.source = event.label || "";
        }
    }, { label: "Digest stream" });
    return { text, cacheable };
  }


  async function renderDigestWidget(outer) {
    const dayBox = document.createElement("div");
    const body = document.createElement("div");
    const quietBox = document.createElement("div");
    outer.classList.add("digest-widget");
    outer.replaceChildren(dayBox, body, quietBox);
    //: Awaited at the end, not dropped (dashcls-1031): the widget counted as
    //: drawn while the day's lines were still in flight, so a revisit swapped in
    //: a 119px body that grew to 259px a fetch later and pushed every card below.
    const dayDrawn = renderDayDigest(dayBox, quietBox);
    //: **The week under its own label, its source as a footnote** (the owner, 2026-11-04: "clicking
    //: generate this week's digest only shows the line, from your notes, no ai"). The week was all
    //: there, under the card's fold, and its first line was the source caption at body size, so the
    //: one line in view read as the whole answer. Now "This week" labels it, the caption is a muted
    //: footnote, and a click scrolls the card to the week.
    const weekHead = () => {
      const head = document.createElement("p");
      head.className = "eyebrow";
      head.textContent = "This week";
      return head;
    };
    const toWeek = (head) => {
      for (let el = body.parentElement; el && el !== document.body; el = el.parentElement) {
        if (el.scrollHeight > el.clientHeight + 1 && nearestScrollParent.scrolls(el)) {
          el.scrollTop += head.getBoundingClientRect().top - el.getBoundingClientRect().top;
          return;
        }
      }
    };
    const showDigest = ({ text, source, at }, scroll = false) => {
      const head = weekHead();
      const out = document.createElement("div");
      renderMarkdown(out, text.trimStart());
      out.className = "digest-week";
      //: One quiet foot: when it was written, how long it stays on hover, and Regenerate at the end of the line.
      const foot = document.createElement("div");
      foot.className = "digest-foot";
      const note = document.createElement("small");
      note.className = "muted";
      const until = clockOptions.day(new Date(at + DIGEST_KEPT_DAYS * 86400000), { weekday: "long", day: "numeric", month: "long" });
      note.textContent = `Written ${relativeTime(new Date(at).toISOString())}`;
      note.title = [source, `Kept until ${until}`].filter(Boolean).join(". ");
      foot.append(note, smallButton("ph:arrows-clockwise Regenerate", "Rebuild this week's digest now", runGeneration));
      body.replaceChildren(head, out, foot);
      if (scroll) toWeek(head);
    };

    const runGeneration = () => {
      const thinking = document.createElement("p");
      thinking.className = "muted";
      setLabel(thinking, "ph:spin Thinking about your week…");
      body.replaceChildren(thinking);
      // Live-render the text as it streams in; the ring stays until the first
      // token arrives, then the words take over.
      const live = document.createElement("div");
      const liveHead = weekHead();
      let started = false;
      generateDigest((soFar) => {
        if (!body.isConnected) return;
        renderMarkdown(live, soFar.trimStart());
        if (!started) {
          started = true;
          body.replaceChildren(liveHead, live);
          toWeek(liveHead);
        }
      })
        .then((digest) => {
          // The widget may have been left or redrawn while we waited: only paint if this body is still on screen.
          if (body.isConnected) showDigest(digest, true);
        })
        .catch((error) => {
          if (!body.isConnected) return;
          //: A failed Regenerate leaves the week that was there.
          const before = loadDigestCache();
          if (before) showDigest(before);
          else body.replaceChildren(smallButton("ph:sparkle Generate this week's digest", "", runGeneration));
          toast(error.message, true);
        });
    };

    const cached = loadDigestCache();
    if (cached !== null) {
      showDigest(cached);
      //: One no model wrote costs nothing to say again, so what was ticked since is never still to do in it.
      if (cached.source) {
        generateDigest(null, true)
          .then((digest) => body.isConnected && showDigest(digest))
          .catch(() => {}); // the kept week stays
      }
    } else if (digestPromise) {
      runGeneration(); // one is already running (from before a tab switch)
    } else {
      //: Never gated on a model (owner-1026b K3): with none, the server
      //: composes the week from the notes' own rows (`activity.week`), and a
      //: model, once on, writes the next one.
      //: Ghost: the Dashboard has one filled button, Save in Quick capture
      //: (unslop 1103, 11: two at once, 208x32 and 58x32).
      const generate = smallButton("ph:sparkle Generate this week's digest", "", runGeneration);
      body.append(generate);
    }
    await dayDrawn;
  }

  Object.assign(window, { dashPatternBit, dashSortBit, dashTodayLine, renderBackupsWidget, renderDigestWidget });
})();
