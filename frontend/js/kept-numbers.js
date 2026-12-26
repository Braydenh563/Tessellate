// kept-numbers.js: Numbers you keep, the sheet (ai/kept_numbers.py).
//
// Lazy, in the suggestions inbox's bundle (lazy-entries.js, `LAZY_MODULES.inbox`):
// `openKeptNumbers()` lists every number written down again and again (a blood
// pressure, a 5k time, a boiler's gauge) and `openKeptNumbers(key)` shows one
// whole: its line over time, a box that adds today's, and every reading
// opening the note it was written in. Opened from Find anything, a note's
// Connections, the day digest and an answer's chart.
//
// The numbers are read from the notes on each open; the only thing kept is
// which were put away. A new reading is an ordinary note, in the words the
// person uses.

(() => {
  let keptClose = null;

  function keptDay(iso, { lower = false } = {}) {
    const at = new Date(`${iso}T00:00:00`);
    const now = new Date();
    const gap = Math.round((new Date(now.getFullYear(), now.getMonth(), now.getDate()) - at) / 864e5);
    if (gap === 0 || gap === 1) return lower ? ["today", "yesterday"][gap] : ["Today", "Yesterday"][gap];
    return at.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: at.getFullYear() === now.getFullYear() ? undefined : "numeric" });
  }

  function keptText(className, text, tag = "p") {
    const el = document.createElement(tag);
    el.className = className;
    el.textContent = text;
    return el;
  }

  async function openKeptNumbers(key = "") {
    if (key) return openOne(key);
    const got = await apiJson("/kept-numbers").catch(() => null);
    if (!got) return toast(voiceLine("failed", "read the numbers in your notes"), true, { action: ["Try again", () => openKeptNumbers()] });
    keptClose?.();
    keptClose = openSheet({
      label: "Numbers you keep",
      sub: "Written down in three notes or more, read from your own words.",
      name: "kept-numbers",
      onClose: () => {
        keptClose = null;
      },
      build: (card) => {
        card.classList.add("inbox-card");
        const list = document.createElement("div");
        list.className = "sheet-list inbox-body";
        for (const number of got.numbers) {
          const row = sheetRow("ph ph-hash", number.label, () => openOne(number.key));
          row.title = number.summary;
          row.append(keptText("muted entity-count", `${number.said}, ${keptDay(number.day, { lower: true })}`, "span"));
          list.append(row);
        }
        if (!got.numbers.length)
          list.append(keptText("muted inbox-empty", "None yet. Write a number the same way in three notes, like “Weight 82.4kg” or “Ran 5k 31:20”, and it shows here."));
        if (got.hidden.length) list.append(awayFold(got.hidden));
        card.append(list);
      },
    });
  }

  //: The ones put away, folded under the list, each with its way back.
  function awayFold(hidden) {
    const fold = document.createElement("details");
    const summary = document.createElement("summary");
    summary.className = "fold-summary";
    summary.textContent = `Put away (${hidden.length})`;
    fold.append(summary);
    for (const number of hidden) {
      const row = document.createElement("div");
      row.className = "row kept-away";
      row.append(
        keptText("", number.label, "span"),
        smallButton("Bring back", `Show ${number.label} again`, async () => {
          if (await setAway(number, false)) openKeptNumbers();
        })
      );
      fold.append(row);
    }
    return fold;
  }

  //: Puts a number away or brings it back; `undo` keeps the other way round on the undo bar.
  async function setAway(number, away, { undo = true } = {}) {
    try {
      await apiJson("/kept-numbers/away", { method: "PUT", body: JSON.stringify({ key: number.key, away }) });
      const again = (way) => setAway(number, way, { undo: false });
      return undo ? pushUndo(`${away ? "Put away" : "Brought back"} ${number.label}`, () => again(!away), () => again(away)) : true;
    } catch (error) {
      toast(error.message, true);
      return false;
    }
  }

  async function putAway(number) {
    const action = await setAway(number, true);
    if (!action) return;
    keptClose?.();
    toastAction(`${number.label} is put away. Its notes are unchanged.`, "Undo", async () => {
      settleUndoFromToast(action);
      if (await setAway(number, false, { undo: false })) openOne(number.key);
    });
  }

  async function copyList(number) {
    if (await copyToClipboard(number.text)) toast(`Copied ${nounCount(number.count, "reading")}.`);
  }

  async function openOne(key) {
    const [number] = await Promise.all([
      apiJson(`/kept-numbers/one?key=${encodeURIComponent(key)}`).catch((error) => {
        toast(error.message, true);
        return null;
      }),
      ensureModule("chartMaker"),
    ]);
    if (!number) return;
    keptClose?.();
    keptClose = openSheet({
      label: number.label,
      sub: number.summary,
      name: "kept-number",
      onClose: () => {
        keptClose = null;
      },
      build: (card) => {
        card.classList.add("inbox-card");
        const head = card.querySelector(".sheet-head");
        const actions = document.createElement("span");
        actions.className = "dialog-head-actions";
        const menu = kebabMenu(
          [
            { label: "ph:copy Copy as a list", run: () => copyList(number) },
            { label: "ph:hash All your numbers", run: () => openKeptNumbers() },
            number.hidden
              ? { label: "ph:eye Bring back", run: async () => (await setAway(number, false)) && openOne(key) }
              : { label: "ph:eye-slash Put away", run: () => putAway(number) },
          ],
          `Actions for ${number.label}`
        );
        menu.querySelector("button")?.classList.add("dialog-head-btn");
        actions.append(menu, head.querySelector(".sheet-close"));
        head.append(actions);
        const body = document.createElement("div");
        body.className = "inbox-body";
        if (number.chart) {
          const chart = document.createElement("div");
          chart.className = "ask-chart";
          body.append(chart);
          //: The readings below are its table, each opening its note.
          drawAskChart(chart, { ...number.chart, series: "", bare: true });
        }
        body.append(addForm(number), readingList(number));
        card.append(body);
        //: The page is read first: focus on its box put a phone's keyboard over the chart.
        afterFrames(() => card.querySelector(".kept-reading")?.focus({ preventScroll: true }), 1);
      },
    });
  }

  function addForm(number) {
    const form = document.createElement("form");
    form.className = "row kept-add";
    const input = document.createElement("input");
    input.id = "kept-add-value";
    input.type = "text";
    input.setAttribute("aria-label", `Today's ${number.label}`);
    input.autocomplete = "off";
    input.maxLength = 40;
    input.placeholder = `Today's, like ${number.example}`;
    const add = document.createElement("button");
    add.type = "submit";
    add.className = "small";
    setLabel(add, "ph:plus Add today's");
    const status = keptText("status error kept-add-status", "");
    status.id = "kept-add-status";
    status.setAttribute("role", "alert");
    input.setAttribute("aria-describedby", status.id);
    input.addEventListener("input", () => {
      status.textContent = "";
      input.removeAttribute("aria-invalid");
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const typed = input.value.trim();
      if (!typed) return input.focus();
      add.disabled = true;
      try {
        const { line } = await apiJson("/kept-numbers/line", { method: "POST", body: JSON.stringify({ key: number.key, typed }) });
        const saved = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: line, defer_filing: true }) });
        announceSavedNote(saved, "", { message: `Saved the note “${line}”.`, undoLabel: `Added ${line}` });
        openOne(number.key);
      } catch (error) {
        status.textContent = error.message;
        input.setAttribute("aria-invalid", "true");
        input.focus();
      } finally {
        add.disabled = false;
      }
    });
    form.append(input, add, status);
    return form;
  }

  function readingList(number) {
    const section = document.createElement("section");
    section.className = "entity-section";
    section.append(keptText("entity-section-title", "Every reading", "h3"));
    const list = document.createElement("ul");
    list.className = "kept-readings";
    for (const reading of number.readings) {
      const item = document.createElement("li");
      const open = document.createElement("button");
      open.type = "button";
      open.className = "sheet-row kept-reading";
      open.title = "Open its note at this sentence";
      open.append(
        keptText("muted kept-day", keptDay(reading.day), "span"),
        keptText("kept-said", reading.said, "span"),
        keptText("muted kept-words", reading.words, "span")
      );
      open.addEventListener("click", () => {
        keptClose?.();
        openNoteAtPassage(reading.note_id, reading.words);
      });
      item.append(open);
      list.append(item);
    }
    section.append(list);
    return section;
  }

  //: The file's whole surface.
  Object.assign(window, { openKeptNumbers });
})();
