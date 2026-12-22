// dash-home.js: Home adapts (L-general-2323): widgets and the starting tab follow what gets used (routes_adapt.py, `/adapt/home`).
// The learned order is asked for once a load, so cards never jump mid-session, and is shown, not saved: a save
// (a move, a resize) makes the saved order the screen's again. A moved widget is locked where it was put.
// Hung on `dashLayout`, so it adds no name to the shared scope; loaded by the first `renderDashboard`, so the boot does not carry it.

(() => {
  let rank = null;
  let asked = null;
  let spent = false;
  let started = false;
  const counted = new Set();
  const tabNames = () => [...document.querySelectorAll('[id^="tab-btn-"]')].map((b) => b.id.slice(8));

  const home = {
    async load() {
      const layout = dashLayout();
      //: The widgets on the page, not the hidden ones: a hidden one ranked first slid a moved one off its place.
      const shown = layout.order.filter((n) => !layout.hidden.includes(n));
      const query = new URLSearchParams({ widgets: shown.join(), tabs: tabNames().join(), locked: layout.locked.join() });
      asked ||= apiJson(`/adapt/home/view?${query}`).catch((error) => console.debug("home adapts:", error));
      const view = await asked;
      if (!view) return;
      if (!spent) rank = view.order;
      //: The tab used most opens, once: not over an address (a reload is one) and not once the person has gone anywhere,
      //: or their first press of Dashboard after opening on Notes sent them off it again.
      if (!started && tabHistory.fresh && tabHistory.stack.length < 2 && view.tab && view.tab !== "dashboard" && document.body.dataset.tab === "dashboard") switchTab(view.tab);
      started = true;
    },
    order(names) {
      if (!rank) return names;
      //: Only the ranked ones trade places. A hidden widget has no rank: sorted last, it came back at the page's end.
      const ranked = rank.filter((n) => names.includes(n));
      const known = new Set(ranked);
      return names.map((n) => (known.has(n) ? ranked.shift() : n));
    },
    saved() {
      rank = null;
      spent = true;
    },
    //: The layout being saved carries the held place, so Undo and Reset of the layout take it too.
    lock(name, layout) {
      return { ...layout, locked: [...new Set([...layout.locked, name])] };
    },
    forget() {
      rank = asked = null;
      spent = false;
    },
  };
  dashLayout.home = home;

  document.addEventListener(
    "click",
    (event) => {
      const tab = event.target.closest?.('[id^="tab-btn-"]');
      //: The usage ledger carries the count (no write of its own); a press only, never the boot's switch.
      if (tab) return void usageCount(`home:tab:${tab.id.slice(8)}`);
      const widget = event.target.closest?.("#dash-grid .dash-body")?.closest(".dash-widget");
      //: One widget counts once a load: ten presses in a card are one use of it.
      if (!widget || counted.has(widget.dataset.widget)) return;
      counted.add(widget.dataset.widget);
      usageCount(`home:widget:${widget.dataset.widget}`);
    },
    true,
  );
})();
