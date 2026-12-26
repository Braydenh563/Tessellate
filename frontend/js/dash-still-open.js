// dash-still-open.js: the dashboard's Still open widget: the first of what is not finished, promised or answered yet,
// from the list Reminders, Still open reads (`stillOpen`), each row with its own tick and the way to where it stands.
(() => {
  const ROWS = 8;

  function draw(ul, row) {
    const facts = [...stillOpen.factsOf(row).children].map((fact) => fact.textContent);
    dashActionRow(ul, { title: row.what, meta: facts.join(" · "), hint: row.kind === "reminder" ? "Open this reminder" : "Open its note", onOpen: () => stillOpen.openRow(row) });
    const li = ul.lastElementChild;
    renderInlineMarkdown(li.querySelector(".dash-list-title"), row.what, [], true);
    li.classList.toggle("overdue", row.late);
    renderRemindersWidget.check(li, { text: row.what }, () => stillOpen.act(row, "done"));
  }

  renderRemindersWidget.stillOpen = async function renderStillOpenWidget(body) {
    const { groups, kinds } = await stillOpen.read("", ROWS);
    //: What is late whoever it is on, then the person's own, then what they wait for.
    const waiting = [...groups.mine, ...groups.theirs, ...groups.asked];
    const rows = [...waiting.filter((row) => row.late), ...waiting.filter((row) => !row.late)].slice(0, ROWS);
    if (!rows.length) {
      dashEmpty(body, "Nothing is left open.");
      return;
    }
    const ul = document.createElement("ul");
    ul.className = "dash-list";
    for (const row of rows) draw(ul, row);
    const left = Object.values(kinds).reduce((sum, n) => sum + n, 0) - rows.length;
    body.append(ul, smallButton(left > 0 ? `${left} more` : "Open the list", "Open Still open", () => revealFeature("still-open")));
  };
})();
