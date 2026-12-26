// tab-order.js: changing the order of the main tabs (L-general-4506): the drag, the menu and the keys' moves. Not a
// boot script: navigation-tabs.js draws the saved order (`tabBarOrder`), and it fetches this a few seconds later.
// `tabOrder` is mirrored to the notebook with the other preferences.

//: pure:start
//: Whether this much travel is a drag. A mouse drags once it moves; a finger must hold first, so a swipe stays a
//: swipe. A press with no travel is never a drag, however long.
function tabDragStarts(type, travel, held) {
  return type === "touch" ? held >= 300 && travel > 9 : travel > 6;
}
//: pure:end

(() => {
  const bar = $("tab-bar");
  //: `home[0]` (the Dashboard) stays first: it has no moves, and no tab goes before it.
  const { home, names, apply } = tabBarOrder;
  const all = () => [...bar.querySelectorAll("button[data-tab]")];
  //: Simple mode (usage-ledger.js) takes the `data-extra` tabs away.
  const shown = () => {
    const simple = document.documentElement.dataset.simple === "on";
    return all().filter((b) => !(simple && b.hasAttribute("data-extra"))).map((b) => b.dataset.tab);
  };

  //: Draws the saved order again (a drag given up), More's lit state with it.
  const redraw = (order) => {
    const focused = document.activeElement;
    apply(order);
    if (bar.contains(focused)) focused.focus({ preventScroll: true });
    syncPhoneMoreButton(bar.querySelector(".active")?.dataset.tab);
  };
  const save = (order) => {
    prefs.set("tabOrder", order.join() === home.join() ? "" : order.join());
    redraw(order);
  };
  //: One place earlier or later among the tabs on show.
  tabBarOrder.move = (name, step) => {
    const visible = shown();
    const other = visible[visible.indexOf(name) + step];
    if (!other || [name, other].includes(home[0])) return;
    const order = names().filter((n) => n !== name);
    order.splice(order.indexOf(other) + (step > 0 ? 1 : 0), 0, name);
    save(order);
  };
  tabBarOrder.reset = () => {
    const was = names();
    if (was.join() === home.join()) return toast("The tabs are already in their first order.");
    save([...home]);
    toast("The tabs are back in their first order.", false, { action: ["Undo", () => save(was)] });
  };

  tabBarOrder.menu = (name, x, y, returnFocus = null) => {
    finish(false);
    const visible = shown();
    const at = visible.indexOf(name);
    const box = returnFocus?.getBoundingClientRect();
    const keyed = !x && !y && box; //: The Menu key and Shift+F10 carry no point: the menu opens under the tab.
    openMenuAtPoint(
      [
        at > 1 && { label: "ph:arrow-left Move left", run: () => tabBarOrder.move(name, -1) },
        at > 0 && at < visible.length - 1 && { label: "ph:arrow-right Move right", run: () => tabBarOrder.move(name, 1) },
        { label: "ph:arrow-counter-clockwise Reset the tab order", run: tabBarOrder.reset },
      ].filter(Boolean),
      `${bar.querySelector(`[data-tab="${name}"] .tab-label`).textContent.trim()} tab`,
      keyed ? box.left : x,
      keyed ? box.bottom : y,
      returnFocus,
    );
  };

  //: A right-click, the Menu key, Shift+F10 or a finger held still.
  const tabOf = (event) => event.target.closest("button[data-tab]");
  bar.addEventListener("contextmenu", (event) => {
    const tab = tabOf(event);
    if (!tab) return;
    event.preventDefault();
    tabBarOrder.menu(tab.dataset.tab, event.clientX, event.clientY, tab);
  });
  wireLongPress(
    bar,
    (event, at) => tabBarOrder.menu(tabOf(event).dataset.tab, at.x, at.y, tabOf(event)),
    { selector: "button[data-tab]" },
  );
  //: Ctrl+Shift+Left or Right moves the focused tab; captured, ahead of the bar's own arrow keys.
  bar.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    const tab = tabOf(event);
    if (!step || !tab || !event.shiftKey || !(event.ctrlKey || event.metaKey)) return;
    event.preventDefault();
    event.stopPropagation();
    tabBarOrder.move(tab.dataset.tab, step);
  }, true);

  //: The drag. The held tab stays where it is in the page and its neighbours cross it: a node taken out and put back
  //: loses the pointer. The drop saves; Escape or a cancelled pointer puts the saved order back.
  let drag = null;
  const swallow = (event) => {
    event.preventDefault();
    event.stopImmediatePropagation();
  };
  const carry = (x) => {
    const visible = all().filter((b) => b.offsetWidth);
    const at = visible.indexOf(drag.tab);
    const middle = (b) => b.getBoundingClientRect().left + b.offsetWidth / 2;
    const to = Math.max(1, visible.filter((b) => b !== drag.tab && middle(b) < x).length);
    if (to > at) for (const b of visible.slice(at + 1, to + 1)) bar.insertBefore(b, drag.tab);
    if (to < at) for (const b of visible.slice(to, at).reverse()) drag.tab.after(b);
  };
  const move = (event) => {
    if (event.pointerId !== drag.id) return;
    if (!drag.live) {
      const travel = Math.hypot(event.clientX - drag.x, event.clientY - drag.y);
      const held = performance.now() - drag.at;
      if (!tabDragStarts(drag.type, travel, held)) {
        if (drag.type === "touch" && travel > 9) finish(false);
        return;
      }
      drag.live = true;
      drag.tab.classList.add("tab-dragging");
      closeActionMenus();
    }
    carry(event.clientX);
  };
  const up = (event) => event.pointerId === drag.id && finish(true);
  const cancel = (event) => event.pointerId === drag.id && finish(false);
  const escape = (event) => {
    if (event.key !== "Escape" || !drag.live) return;
    swallow(event);
    finish(false);
  };
  function finish(dropped) {
    if (!drag) return;
    const { tab, live } = drag;
    drag = null;
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", up);
    document.removeEventListener("pointercancel", cancel);
    document.removeEventListener("keydown", escape, true);
    if (!live) return;
    tab.classList.remove("tab-dragging");
    //: The click that ends a drag is not a press on the tab.
    bar.addEventListener("click", swallow, true);
    setTimeout(() => bar.removeEventListener("click", swallow, true));
    if (dropped) save(names());
    else redraw();
  }
  bar.addEventListener("pointerdown", (event) => {
    const tab = tabOf(event);
    if (!tab || tab.dataset.tab === home[0] || event.button !== 0 || drag) return;
    drag = { tab, id: event.pointerId, type: event.pointerType, x: event.clientX, y: event.clientY, at: performance.now(), live: false };
    document.addEventListener("pointermove", move);
    document.addEventListener("pointerup", up);
    document.addEventListener("pointercancel", cancel);
    document.addEventListener("keydown", escape, true);
  });
  //: A held finger that then moves is this drag, not a scroll of the strip.
  bar.addEventListener("touchmove", (event) => {
    if (drag && (drag.live || performance.now() - drag.at >= 300)) event.preventDefault();
  }, { passive: false });
  document.addEventListener("click", (event) => {
    if (event.target.closest("#tab-order-reset")) tabBarOrder.reset();
  });
})();
