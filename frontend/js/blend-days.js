// The blended design's Reminders and Timeline (design/blend/system.md, "Days"), after blend.js: what is coming stands large
// and near, what is far stands small, each in its subject's colour, with its time in a column of its own. The rows, their
// menus and what a press does are the app's.
(() => {
  //: When, in a column: the clock under a heading that names the day, the weekday this week, else the date.
  const whenShort = (at, timed = true) => {
    const clock = at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", ...clockOptions() });
    const days = blend.dayGap(new Date(), at);
    if (timed && (days === 0 || days === 1)) return clock;
    if (Math.abs(days) < 7) return `${days ? at.toLocaleDateString(undefined, { weekday: "short" }) : "Today"}${timed ? ` ${clock}` : ""}`;
    return at.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(Math.abs(days) < 300 ? {} : { year: "numeric" }) });
  };
  const colour = (node, subject) => subject && node.style.setProperty("--subject", categoryDotColour(subject));
  const sourced = (li) => {
    const from = li.querySelector(".reminder-facts > .chip.link .ph-text") || li.querySelector(".reminder-facts > .chip.link");
    const named = /“(.+)”/.exec(from?.parentElement.title || "")?.[1];
    if (from?.textContent === "Open the note" && named) from.textContent = `from ${named}`;
    else if (from?.childElementCount === 0) from.textContent = from.textContent.replace(/^(?:Note|Document|Board|Map): /, "from ");
  };
  const dress = (li, reminder, label) => {
    const due = li.querySelector(".reminder-facts > .entry-date");
    const at = due && parseServerTime(reminder.due_at);
    if (!at) return li;
    const short = blend.el("span", "blend-at", whenShort(at));
    short.title = reminderDueText(at);
    short.ariaHidden = "true"; // the whole time is read from the row's own words
    li.querySelector(".entry-meta").prepend(short);
    //: An event keeps its end, and a late one how late it is, among its facts.
    due.classList.toggle("is-told", reminder.kind !== "event" && label !== "Overdue");
    if (label === "Overdue" && reminder.kind !== "event") due.textContent = relativeWhen(reminder.due_at).replace(/ ago$/, " late");
    sourced(li);
    blend.read().then(({ byId }) => colour(li, byId.get(reminder.entry_id)?.subject));
    return li;
  };
  //: A day only a note names stands in the same column, and says how far off it is or how often it comes.
  const dressNoted = (li, date) => {
    const day = new Date(`${date.on}T00:00:00`);
    const month = date.precision === "month";
    li.querySelector(".entry-meta").prepend(blend.el("span", "blend-at", month ? day.toLocaleDateString(undefined, { month: "long" }) : whenShort(day, false)));
    const said = li.querySelector(".entry-date");
    said.title = said.textContent;
    if (!month) said.textContent = date.repeats ? date.repeats[0].toUpperCase() + date.repeats.slice(1) : said.textContent.split(" · ").pop();
    said.classList.toggle("is-told", month);
    sourced(li);
    blend.read().then(({ byId }) => colour(li, byId.get(date.entry_id)?.subject));
  };
  //: The days of the small calendar wear what falls on them, three at the most.
  const dots = (day, rows) => blend.read().then(({ byId }) => {
    const row_ = blend.el("span", "blend-dots");
    row_.ariaHidden = "true";
    for (const row of rows.slice(0, 3)) {
      const dot = blend.el("i", "");
      colour(dot, byId.get(row.entry_id)?.subject);
      row_.append(dot);
    }
    day.append(row_);
  });
  //: **One form.** The sentence is its first field, and every setting is under it: the box reads a day out of the words
  //: and several lines as several reminders, so there is no short way to go back to (`quickAddAttach`, quickadd.js).
  const oneForm = () => {
    $("reminder-more").open = true;
    const words_ = $("reminder-text");
    words_.placeholder = $("reminder-magic").placeholder;
    $("reminder-people").placeholder = "Names, with commas";
    const problem = $("reminder-form-error");
    const keep = blend.el("button", "ghost small blend-undated", "Keep without a date");
    keep.type = "button";
    keep.addEventListener("click", async () => {
      await ensureModule("quickAdd");
      await quickLines.keep(words_, problem, words_.value.trim());
      problem.classList.toggle("hidden", !problem.textContent);
      if (!words_.value) reminderComposeSheetClose?.();
    });
    keep.title = "Add it to the Inbox in Notes, Tasks";
    keep.disabled = true;
    words_.addEventListener("input", () => (keep.disabled = !words_.value.trim()));
    //: The words fill in more than the day: how often, and how long before. What was set by hand stays as it was set.
    const follow = (select, value, word) => {
      const none = select.options[0].value;
      if (![none, select.dataset.read].includes(select.value)) return;
      const next = String(value || none);
      if (![...select.options].some((o) => o.value === next)) select.add(new Option(word, next));
      select.value = select.dataset.read = next;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    };
    ensureModule("quickAdd").then(() => {
      const due = quickAddAttach.edit.dueFromWords;
      quickAddAttach.edit.dueFromWords = (slots) => {
        due(slots);
        follow($("reminder-recurring"), slots?.recurring, "As written");
        follow($("reminder-alert"), slots?.alert, `${slots?.alert} minutes before`);
      };
    });
    const foot = blend.el("div", "blend-end");
    $("reminder-add").before(foot);
    foot.append(keep, $("reminder-add"));
  };

  blend.days = () => {
    blend.dots = dots;
    const LISTS = { open: "To do", still: "Still open", done: "Done", all: "All" };
    const still = () => !$("still-open").classList.contains("hidden");
    const words = blend.el("div", "blend-words");
    words.role = "group";
    words.ariaLabel = "Which list";
    for (const [key, word] of Object.entries(LISTS)) {
      const b = blend.el("button", "", blend.el("span", "", word));
      b.type = "button";
      b.dataset.list = key;
      words.append(b);
    }
    words.addEventListener("click", ({ target }) => {
      const key = target.closest("button")?.dataset.list;
      if (key === "still") return $("still-open-tab").click();
      if (!key) return;
      if (still()) $("reminders-list-tab").click();
      $("reminder-filter").querySelector(`[data-filter="${key}"]`).click();
    });
    //: One line of words for the page's lists; the app's own two rows of them are what a press here presses.
    const read = () => {
      const on = still() ? "still" : $("reminder-filter").querySelector(".active")?.dataset.filter;
      for (const b of words.children) b.ariaPressed = String(b.dataset.list === on);
      const count = $("still-open-tab").textContent.replace(/\D/g, "");
      const said = words.querySelector('[data-list="still"]');
      said.querySelector("small")?.remove();
      if (count) said.append(blend.el("small", "", count));
    };

    const drawn = reminderItem;
    reminderItem = Object.assign((reminder, label) => dress(drawn(reminder, label), reminder, label), drawn); // eslint-disable-line no-func-assign

    onSurface("reminders", () => {
      //: The form is the sheet New reminder opens, at every width: what fills it in opens it.
      lazyScript("/js/shell-reminders-late.js").then(() => {
        const reveal = revealReminderMore;
        revealReminderMore = () => (reveal(), openReminderCompose()); // eslint-disable-line no-func-assign
      });
      for (const id of ["reminders-views", "reminder-filter"]) blend.watch($(id), { attributes: true, attributeFilter: ["class", "aria-selected"], childList: true, subtree: true }, read);
      blend.watch($("still-open"), { attributes: true, attributeFilter: ["class"] }, () => blend.shell.place());
      blend.watch($("still-open-groups"), { childList: true }, () => blend.read().then(({ notes }) => {
        const named = new Map(notes.map((n) => [n.name, n.subject]));
        for (const row of $("still-open-groups").querySelectorAll(".open-row")) colour(row, named.get((row.querySelector(".open-note") || row.querySelector(".open-what")).textContent.trim()));
      }));
      oneForm();
      //: They come after the list does, all at once.
      blend.watch($("reminder-groups"), { childList: true }, () => {
        const box = $("dates-ahead");
        if (!box || box.querySelector(".blend-at")) return;
        [...box.querySelectorAll("li")].forEach((li, i) => dressNoted(li, appState.get("datesNoted")[i]));
      });
      //: Once one row is chosen, a press on any other chooses it too, its box included: nothing is ticked off by mistake.
      $("reminder-groups").addEventListener("click", (event) => {
        const li = event.target.closest("li[data-id]");
        if (!li || !document.querySelector("#reminder-list-card .row-selectbar:not(.hidden)")) return;
        event.preventDefault();
        event.stopPropagation();
        document.dispatchEvent(new CustomEvent("rows:select", { detail: li }));
      }, true);
      read();
      if (authToken()) loadReminders();
    });

    const aside = blend.el("p", "blend-aside", "Loose ends from all your notes. Tick one here and its note says so too.");
    blend.reminders = {
      page: () => (still() ? "#still-open" : "#reminder-list-card"),
      //: On the line beside its name's place, or at the head of a phone's page.
      place(here) {
        if (blend.wide.matches) {
          const line = here.querySelector(":scope > .is-here");
          const kind = $("still-open-kind").closest(".select-shell");
          line?.prepend(words);
          if (kind && still()) words.after(kind);
          $("still-open").after(aside);
        }
        else $("tab-reminders").prepend(words);
        blend.tuck($("reminders-more-menu"), $("reminder-filter").querySelector('[data-filter="all"]'), "list-bullets", "All, with what is done", true);
        read();
      },
    };
  };
})();
