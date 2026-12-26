// dashboard-follow.js: the dashboard keeps up with the notes while it is on screen. Lazy: only a note written there asks.

//: **A note written while the dashboard is up shows on it** (Alt+N, Quick capture, a sketch, another window): ten notes
//: saved from here left "0 of 3 done" and an empty page until the next visit. The first note, and the last one gone,
//: change the page's shape, so it is drawn whole; else only what reads the notes, each in its place. Never under a box
//: being typed in: that waits for the hand to leave it. A burst (filing answers a moment after the save) is one draw.
renderDashboard.moved = () => {
  clearTimeout(renderDashboard.movedSoon);
  renderDashboard.movedSoon = setTimeout(async () => {
    const grid = await renderDashboard.filled();
    if (!grid || dashEditMode) return;
    const at = document.activeElement;
    if (grid.contains(at) && at.matches("textarea, input:not([type='checkbox']), [contenteditable='true']")) {
      return at.addEventListener("blur", renderDashboard.moved, { once: true });
    }
    if (grid.dataset.shape !== dashGridShape(dashLayout())) return renderDashboard();
    renderDashSubmessage();
    renderDashGlance();
    renderDashMore();
    renderFirstStepsLazy();
    refreshDashWidgets(grid, (widget) => widget.whole || widget.colours || widget.notes);
  }, 300);
};
