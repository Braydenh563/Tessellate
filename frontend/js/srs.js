// srs.js: the spaced-repetition sheet (L-chat-828, routes_review.py). Loaded on first use by
// `LAZY_MODULES.utilities` (lazy-entries.js) from the palette row "Review due cards".
//
// One card at a time: the question, Show answer, then Again, Hard, Good or Easy, which reschedules it
// (core/spaced.py). Notes join by category here; a card's words are read from the note each time.
(() => {
  async function reviewCategories(select) {
    const rows = await apiJson("/categories");
    select.replaceChildren(new Option("Add a category's notes", ""));
    for (const row of Array.isArray(rows) ? rows : rows.categories || []) select.append(new Option(row.name, String(row.id)));
  }

  function reviewButton(label, run, extra = "ghost small") {
    const button = document.createElement("button");
    button.type = "button";
    button.className = extra;
    button.textContent = label;
    button.onclick = run;
    return button;
  }

  //: A category's notes into the queue, with Undo; `load` redraws the sheet.
  function reviewAddRow(load) {
    const add = document.createElement("div");
    add.className = "row field-row";
    const pick = document.createElement("select");
    pick.setAttribute("aria-label", "Category to add");
    const addGo = reviewButton("Add", async () => {
      if (!pick.value) return;
      try {
        const body = JSON.stringify({ category_id: Number(pick.value) });
        const made = await apiJson("/review/notes", { method: "POST", body });
        toast(made.added ? `${made.added} cards added.` : "Nothing new to add from that category.");
        if (made.added) {
          let ids = made.card_ids;
          pushUndo("Add review cards", async () => { await apiJson("/review/drop", { method: "POST", body: JSON.stringify({ card_ids: ids }) }); load(); },
            async () => { ids = (await apiJson("/review/notes", { method: "POST", body })).card_ids; load(); });
        }
      } catch (error) {
        toast(error.message, true);
      }
      load();
    });
    add.append(pick, addGo);
    return { add, pick };
  }

  //: **The keyboard is the sheet's quickest way**: Space or Enter shows the answer, 1 to 4 grade it (L-12200). A key
  //: aimed at a control (the category list, Add, a grade button) stays that control's own.
  const GRADES = [["again", "Again"], ["hard", "Hard"], ["good", "Good"], ["easy", "Easy"]];

  function reviewKey(event, answer, actions, rate) {
    if (event.ctrlKey || event.metaKey || event.altKey || event.target.closest("input, select, textarea")) return;
    const shown = !answer.classList.contains("hidden");
    if (!shown && (event.key === " " || event.key === "Enter") && !event.target.closest("button")) {
      event.preventDefault();
      actions.querySelector("button")?.click();
    } else if (shown && /^[1-4]$/.test(event.key)) {
      event.preventDefault();
      rate(GRADES[Number(event.key) - 1][0]);
    }
  }

  //: Once shown, the four grades, each with its key in the tooltip; focus stays on the answer, so the Space that
  //: showed it does not also grade it.
  function showAnswer(answer, actions, rate) {
    answer.classList.remove("hidden");
    actions.replaceChildren(...GRADES.map(([grade, label], i) => {
      const button = reviewButton(label, () => rate(grade));
      button.setAttribute("aria-keyshortcuts", String(i + 1));
      button.title = `${label} (${i + 1})`;
      return button;
    }));
    answer.focus();
  }

  function openReview() {
    const close = openSheet({
      label: "Review",
      sub: "Cards from your notes, asked again just before you would forget them.",
      name: "review",
      build: (card) => {
        const status = document.createElement("p");
        status.className = "muted";
        status.setAttribute("role", "status");
        const question = document.createElement("p");
        const answer = document.createElement("p");
        answer.tabIndex = -1;
        answer.className = "review-answer hidden";
        //: Where the question came from, and the way back to it: a card is a note's, not a thing of its own.
        const source = reviewButton("", () => {
          if (!current) return;
          const id = current.note_id;
          close();
          switchTab("notes");
          flashEntry(id);
        }, "linklike text-sm review-source hidden");
        const actions = document.createElement("div");
        actions.className = "row";
        const { add, pick } = reviewAddRow(() => load());
        //: A read that failed says so with Try again (`loadSurface`): "Nothing is due" over a server that did not answer was not true.
        const failed = document.createElement("div");
        failed.className = "empty-state hidden";
        card.append(failed, status, question, source, answer, actions, add);
        let current = null;
        const pile = [];
        let due = 0;

        function show() {
          actions.replaceChildren();
          answer.classList.add("hidden");
          current = pile.shift() || null;
          if (!current) {
            question.textContent = "";
            source.classList.add("hidden");
            return;
          }
          question.textContent = current.q;
          source.textContent = `From ${current.title}`;
          source.classList.remove("hidden");
          answer.textContent = current.a;
          actions.append(reviewButton("Show answer", () => showAnswer(answer, actions, rate)));
          actions.querySelector("button").focus();
        }

        //: One grade a card: a second press while the first is being saved graded it twice and skipped the next card.
        let saving = false;
        async function rate(grade) {
          if (saving) return;
          saving = true;
          const done = current;
          try {
            const { before } = await apiJson(`/review/${done.id}/grade`, { method: "POST", body: JSON.stringify({ grade }) });
            pushUndo("Grade a review card", async () => { await apiJson(`/review/${done.id}/restore`, { method: "POST", body: JSON.stringify(before) }); load(); },
              async () => { await apiJson(`/review/${done.id}/grade`, { method: "POST", body: JSON.stringify({ grade }) }); load(); });
          } catch (error) {
            toast(error.message, true);
            return;
          } finally {
            saving = false;
          }
          if (grade === "again") pile.push(done);
          else status.textContent = `${--due} due.`;
          show();
          if (!current) load();
        }

        async function fill() {
          if (!pick.options.length) await reviewCategories(pick);
          const { cards = [], due: waiting = 0 } = await apiJson("/review/queue?limit=20");
          due = waiting;
          failed.classList.add("hidden");
          pile.splice(0, pile.length, ...cards);
          status.textContent = cards.length ? `${due} due.` : "Nothing is due. Add a category's notes below, or come back later.";
          show();
          return true;
        }

        card.addEventListener("keydown", (event) => current && reviewKey(event, answer, actions, rate));

        async function load() {
          if (!(await loadSurface(failed, "your review cards", fill))) status.textContent = "";
        }
        load();
      },
    });
  }
  ensureModule.review = openReview;
})();
