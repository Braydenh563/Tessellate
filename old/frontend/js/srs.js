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

  function openReview() {
    openSheet({
      label: "Review",
      sub: "Cards from your notes, asked again just before you would forget them.",
      name: "review",
      build: (card) => {
        const status = document.createElement("p");
        status.className = "muted";
        status.setAttribute("role", "status");
        const question = document.createElement("p");
        const answer = document.createElement("p");
        answer.className = "hidden";
        const source = document.createElement("p");
        source.className = "muted text-sm";
        const actions = document.createElement("div");
        actions.className = "row";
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
        //: A read that failed says so with Try again (`loadSurface`): "Nothing is due" over a server that did not answer was not true.
        const failed = document.createElement("div");
        failed.className = "empty-state hidden";
        card.append(failed, status, question, source, answer, actions, add);
        let current = null;
        const pile = [];

        function show() {
          actions.replaceChildren();
          answer.classList.add("hidden");
          current = pile.shift() || null;
          if (!current) {
            question.textContent = "";
            source.textContent = "";
            return;
          }
          question.textContent = current.q;
          source.textContent = `From ${current.title}`;
          answer.textContent = current.a;
          actions.append(reviewButton("Show answer", () => {
            answer.classList.remove("hidden");
            actions.replaceChildren(...[["again", "Again"], ["hard", "Hard"], ["good", "Good"], ["easy", "Easy"]].map(([grade, label]) => reviewButton(label, () => rate(grade))));
          }));
        }

        async function rate(grade) {
          const done = current;
          try {
            const { before } = await apiJson(`/review/${done.id}/grade`, { method: "POST", body: JSON.stringify({ grade }) });
            pushUndo("Grade a review card", async () => { await apiJson(`/review/${done.id}/restore`, { method: "POST", body: JSON.stringify(before) }); load(); },
              async () => { await apiJson(`/review/${done.id}/grade`, { method: "POST", body: JSON.stringify({ grade }) }); load(); });
          } catch (error) {
            toast(error.message, true);
            return;
          }
          if (grade === "again") pile.push(done);
          show();
          if (!current) load();
        }

        async function fill() {
          if (!pick.options.length) await reviewCategories(pick);
          const { cards = [], due = 0 } = await apiJson("/review/queue?limit=20");
          failed.classList.add("hidden");
          pile.splice(0, pile.length, ...cards);
          status.textContent = cards.length ? `${due} due.` : "Nothing is due. Add a category's notes below, or come back later.";
          show();
          return true;
        }

        async function load() {
          if (!(await loadSurface(failed, "your review cards", fill))) status.textContent = "";
        }
        load();
      },
    });
  }
  ensureModule.review = openReview;
})();
