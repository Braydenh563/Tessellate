// dash-edit.js: a dashboard widget's layout controls, its head's in Edit layout and its right-click menu.
// Lazy: fetched by the first of either (dashboard-widgets.js), so the drawn page carries none of it.

(() => {
  const TITLE = (name) => DASH_WIDGETS[name].title.replace(PH_LABEL, "").trim();

  //: Where a card stands as placed: its column, and the cards above and below it there.
  function placeOf(name) {
    const grid = $("dash-grid");
    const columns = renderDashboard.columnsNow(grid);
    const cols = getComputedStyle(grid).gridTemplateColumns.split(" ").filter(Boolean).length;
    const cards = [...grid.querySelectorAll(".dash-widget")];
    const from = (card) => columns[card.dataset.widget] ?? 0;
    const span = (card) => Math.min(cols, card.classList.contains("wide") ? 2 : 1);
    const me = cards.find((card) => card.dataset.widget === name);
    if (!me) return null;
    const stack = cards.filter((card) => from(card) < from(me) + span(me) && from(me) < from(card) + span(card));
    const at = stack.indexOf(me);
    return { columns, cols, col: from(me), span: span(me), above: stack[at - 1]?.dataset.widget, below: stack[at + 1]?.dataset.widget };
  }

  //: Saved with every card's column, so nothing but this one moves; the focus follows it, for a second press.
  async function keep(name, layout) {
    await saveDashLayout(dashLayout.home.lock(name, layout));
    renderDashboard.andFocus(name);
  }

  //: Past its neighbour in its own column: by the saved order alone the card swapped with one in the next column,
  //: and nothing on the page moved.
  function pass(name, other, after, columns) {
    const order = dashLayout().order.filter((n) => n !== name);
    order.splice(order.indexOf(other) + (after ? 1 : 0), 0, name);
    return keep(name, { ...dashLayout(), order, columns });
  }

  //: The hidden widget keeps its place in the order, so Undo puts it back where it was.
  async function remove(name) {
    const cards = [...$("dash-grid").querySelectorAll(".dash-widget")].map((card) => card.dataset.widget);
    const at = cards.indexOf(name);
    await toggleDashWidgetHidden(name);
    const next = cards[at + 1] || cards[at - 1];
    renderDashboard.andFocus(next, "button");
    toastAction(`${TITLE(name)} is off your dashboard`, "Undo", async () => {
      if (dashLayout().hidden.includes(name)) await toggleDashWidgetHidden(name);
      renderDashboard();
    }, { record: false });
  }

  //: Only the moves that go somewhere: an edge, one column or an only card offers none that do nothing.
  function moves(name) {
    const at = placeOf(name);
    if (!at) return [];
    const { columns, cols, col, span, above, below } = at;
    const across = (to) => keep(name, { ...dashLayout(), columns: { ...columns, [name]: to } });
    const wide = dashLayout().wide.includes(name);
    return [
      above && { label: "ph:arrow-up Move up", title: "Move above the widget over it", group: "place", run: () => pass(name, above, false, columns) },
      below && { label: "ph:arrow-down Move down", title: "Move below the widget under it", group: "place", run: () => pass(name, below, true, columns) },
      col > 0 && { label: "ph:arrow-left Move left", title: "Move to the column on its left", group: "place", run: () => across(col - 1) },
      col + span < cols && { label: "ph:arrow-right Move right", title: "Move to the column on its right", group: "place", run: () => across(col + 1) },
      cols > 1 && {
        label: wide ? "ph:rows Narrow" : "ph:arrows-out-line-horizontal Wide",
        title: wide ? "Show in one column" : "Span two columns",
        group: "place",
        run: async () => {
          await toggleDashWidgetWide(name);
          renderDashboard.andFocus(name);
        },
      },
    ].filter(Boolean);
  }

  //: **The head's controls while editing** (`renderDashboard.head`). One line whatever the zoom (owner, 2026-11-11):
  //: Remove, the ⋯ and the grip are glyphs, the rest is in the ⋯, and a long title gives way with an ellipsis
  //: (`.dash-edit-actions`, 01-forms-settings.css). Every move the grip makes is in the ⋯ too, for the keyboard and
  //: a finger. The ⋯ is filled when pressed: the cards are not placed yet when the heads are drawn.
  renderDashboard.tools = (header, title, name) => {
    const controls = document.createElement("span");
    controls.className = "entry-actions dash-edit-actions";
    title.title = title.textContent.trim();
    controls.appendChild(smallButton("ph:x", `Remove ${title.title}`, () => remove(name)));
    const label = `Layout options for ${title.title}`;
    const menu = kebabMenu(null, label);
    menu.firstElementChild.addEventListener("click", () => kebabMenu.fill(menu, moves(name), label).press(), { once: true });
    const handle = document.createElement("span");
    handle.className = "drag-handle";
    handle.title = "Drag to move";
    const grip = document.createElement("i");
    grip.className = "ph ph-dots-six-vertical";
    grip.setAttribute("aria-hidden", "true");
    handle.append(grip);
    controls.append(menu, handle);
    header.appendChild(controls);
  };

  //: **The same rows at the pointer, any time**, with Remove and the way into the mode, so taking one widget away is
  //: two presses and not a mode entered and left.
  renderDashboard.menu = (name, x, y) => {
    const items = moves(name);
    items.push({ label: "ph:x Remove", title: `Take ${TITLE(name)} off your dashboard`, group: "page", run: () => remove(name) });
    if (!dashEditMode) items.push({ label: "ph:arrows-out-cardinal Edit layout", title: "Arrange the tiles and widgets", group: "page", run: () => $("dash-edit").click() });
    //: The focus goes back to what held it in the card, or its first control: the menu's own opener is a point.
    const card = $("dash-grid").querySelector(`[data-widget="${name}"]`);
    const held = document.activeElement;
    openMenuAtPoint(items, TITLE(name), x, y, card.contains(held) ? held : renderDashboard.firstControl(card));
  };

  //: Escape leaves the mode, unless something over the page is there to take it first.
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !dashEditMode || event.defaultPrevented || renderDashboard.away()) return;
    if (document.querySelector(".action-menu:not(.hidden), .modal-overlay:not(.hidden), sheet-host:not([hidden]), dialog[open]")) return;
    $("dash-edit").click();
  });
})();
