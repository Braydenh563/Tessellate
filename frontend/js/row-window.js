// row-window.js: `windowRows`, the one windowed list Notes and the Timeline both draw into.
// A classic boot script
// loaded just before it, so every caller finds it.

(() => {
  //: **One windowed list, for Notes and the Timeline** (audit 1029 N9, audit 1028
  //: S16 and S53). `renderIncrementally` (library.js) only ever added: a list
  //: scrolled to its end held every card, 300 notes 12,126 elements, and the
  //: Timeline's own paging did the same with 8 elements a row, 27,500 nodes at
  //: 2,000 rows. Here every row is an empty `<li class="row-shell">` holding its
  //: place (its key, the height it last drew at), and only the rows within
  //: `ROW_WINDOW_MARGIN` of the scroller's window are built; a built row that is
  //: `ROW_WINDOW_FAR` past the window becomes a shell again once the scroll
  //: settles. A shell is one element, so a notebook costs one node a row plus
  //: the screenful. The keyboard builds the row it moves to (`fill`), the
  //: selection lives in `selectedIds` and not in the rows, and a row being
  //: edited, holding focus, open or with a menu open is never hollowed
  //: (`stays`), nor the one Tab stop. One instance serves any number of lists (the Timeline has a
  //: list a day) and `add` appends, which is how a page of the Timeline lands.
  //: **Heights are learned** (L-world-class-844, N4): a row never drawn is a shell as tall as `o.guess`, and a
  //: guess short of the real height made a flick back up thrash (every card built above the window grew,
  //: pushed the list down and brought the next shell in). Once rows have been measured the guess is their
  //: mean (`learned`), and the shells and runs a render has just made are re-tuned to it.
  //: **Runs** (`o.run`, L-world-class-873): a shell is still an element the browser
  //: styles and lays out on every show of the tab, 4,380 of them on a 4,628-note
  //: Notes switch (74 to 100ms of style). Rows that are not built land as one
  //: `row-run` spacer per `o.run` rows, as tall as the shells it stands for; a
  //: run that nears the window opens into its shells, and far shells fold back
  //: into runs once the scroll settles. A run has no key, so a lookup by key goes
  //: through `rowFor`, which opens the run holding it.
  const ROW_WINDOW_MARGIN_PX = 1200;
  const ROW_WINDOW_MARGIN = `${ROW_WINDOW_MARGIN_PX}px 0px`;
  //: **Two cards a frame** (L-world-class-844, N4): the observer used to build a shell and the five beyond
  //: it in one callback, six cards in one frame, which at 4x CPU was a long task per frame in a flick
  //: (p95 frame 150 ms down, 333 ms up). The shells that come near now queue, and each frame builds the two
  //: nearest the window, so a frame costs two cards however fast the scroll goes.
  const ROW_WINDOW_PER_FRAME = 2;
  const ROW_WINDOW_REST_MS = 400;
  const ROW_WINDOW_FAR = 3000;
  const ROW_WINDOW_CARRY = ["rail-subject", "flash"];

  //: A row's carried state (focus place, rail subject, flash) moves onto what replaces it.
  function rowWindowCarry(to, from) {
    if (!from) return to;
    to.tabIndex = from.tabIndex;
    for (const name of ROW_WINDOW_CARRY) if (from.classList.contains(name)) to.classList.add(name);
    return to;
  }

  //: `o.shell` names the shell's tag: a `<tbody>` takes `tr` (L491, the Timeline table).
  //: Hidden inline, not by a rule: the boot stylesheets are at their cap.
  function rowWindowShellEl(o, item, guess) {
    const li = document.createElement(o.shell || "li");
    li.className = "row-shell";
    li.setAttribute("aria-hidden", "true");
    li.style.cssText = `visibility:hidden;height:${o.heights.get(o.keyOf(item)) || guess}px`;
    li.tabIndex = -1;
    o.tag(li, item);
    return li;
  }

  //: One spacer for rows `i` to `to - 1`, as tall as their shells would be.
  //: `o.gap` is the space between two rows (a margin, so not in their heights).
  function rowWindowRunEl(o, items, i, to, guess) {
    const li = document.createElement(o.shell || "li");
    li.className = "row-shell row-run";
    li.setAttribute("aria-hidden", "true");
    li.style.cssText = `visibility:hidden;height:${rowWindowRunHeight(o, items, i, to, guess)}`;
    li.tabIndex = -1;
    li.dataset.run = to - i;
    return li;
  }

  function rowWindowRunHeight(o, items, i, to, guess) {
    let height = 0;
    for (let k = i; k < to; k++) height += o.heights.get(o.keyOf(items[k])) || guess;
    const gaps = o.gap && to - i > 1 ? ` + ${to - i - 1} * ${o.gap}` : "";
    return `calc(${height}px${gaps})`;
  }

  //: The built rows over ROW_WINDOW_FAR from the window, with their heights (dropping the gone ones
  //: from `live`): all read before any is replaced.
  function rowWindowFarRows(live, box, stays) {
    const far = [];
    for (const li of live) {
      if (!li.isConnected) live.delete(li);
      else if (li.tabIndex !== 0 && !stays(li)) {
        const r = li.getBoundingClientRect();
        if (r.bottom < box.top - ROW_WINDOW_FAR || r.top > box.bottom + ROW_WINDOW_FAR) far.push([li, r.height]);
      }
    }
    return far;
  }

  //: **The row being read stays put across a fold** (L-general-3133): a run is sized by today's guess and the
  //: shells it takes were drawn at an older one, so thousands of pixels could leave the list above the window.
  function rowWindowHold(root, live, box) {
    for (const li of live) {
      const at = li.getBoundingClientRect();
      if (at.bottom <= box.top || at.top >= box.bottom) continue;
      return () => {
        const moved = li.getBoundingClientRect().top - at.top;
        if (moved) (root || window).scrollBy(0, moved);
      };
    }
    return () => {};
  }

  //: Unbuilt rows `from` to `to - 1` as spacers of `size` rows: `spacer(k, end)` makes each.
  function rowWindowSpacers(size, from, to, spacer) {
    const out = [];
    for (let k = from; k < to; k += size) out.push(spacer(k, Math.min(k + size, to)));
    return out;
  }

  //: Far shells and runs side by side, in groups of two or more: the window folds each back into runs,
  //: so a list scrolled end to end goes back to a few dozen spacers. Positions first, one layout.
  function rowWindowFoldGroups(list, box, known) {
    const far = (el) => {
      const r = el.getBoundingClientRect();
      return r.bottom < box.top - ROW_WINDOW_FAR || r.top > box.bottom + ROW_WINDOW_FAR;
    };
    const free = (el) => el.classList.contains("row-shell") && el.tabIndex !== 0
      && !ROW_WINDOW_CARRY.some((name) => el.classList.contains(name)) && known(el);
    const groups = [];
    let group = [];
    for (const el of list.children) {
      if (free(el) && far(el)) group.push(el);
      else { if (group.length > 1) groups.push(group); group = []; }
    }
    if (group.length > 1) groups.push(group);
    return groups;
  }

  //: The mean of every height learned so far (`o.heights` may already hold some from an earlier draw):
  //: `learn(key, height)` records one, `guess()` is the mean once three are known and `o.guess` before.
  function rowWindowHeights(o) {
    const tally = { sum: 0, n: 0 };
    for (const h of o.heights.values()) { tally.sum += h; tally.n++; }
    const learn = (key, height) => {
      const old = o.heights.get(key);
      if (old) { tally.sum -= old; tally.n--; }
      o.heights.set(key, height);
      tally.sum += height;
      tally.n++;
    };
    return { learn, guess: () => (tally.n >= 3 ? Math.round(tally.sum / tally.n) : o.guess), n: () => tally.n };
  }

  //: The first rows drawn tell the height of the rest (once, while nothing has been measured): the
  //: spacers an `add` made from the guess are re-cut to it, all below what is on screen, so nothing moves.
  function rowWindowRetune(o, { info, runs, heights }, items, drawn, cut, before) {
    const seen = drawn.map((li) => [li, li.getBoundingClientRect().height]);
    for (const [li, height] of seen) {
      const at = info.get(li);
      const key = o.keyOf(at.items[at.i]);
      if (height && !o.heights.has(key)) heights.learn(key, height);
    }
    const now = heights.guess();
    if (now === before) return;
    for (const el of cut) {
      const at = info.get(el);
      //: The height alone: a list that places its rows (the Notes gallery) keeps their places.
      if (runs.has(el)) el.style.height = rowWindowRunHeight(o, items, at.i, at.to, now);
      else if (!o.heights.has(o.keyOf(at.items[at.i]))) el.style.height = `${now}px`;
    }
  }

  //: The shells that came near, built `ROW_WINDOW_PER_FRAME` a frame, the nearest the window first. **No reads
  //: in the frame** (L-general-160): each shell's distance from the window is the one the observer measured
  //: when it reported (`near(shell, entry)`), after the browser's own layout. Reading positions in the frame
  //: forced a style and layout pass every frame of a Timeline scroll (59 of 191 recalcs in 15 wheel ticks at
  //: 4x CPU). A shell that drifts out of the margin is reported again and let go; one already past it is let
  //: go here. One frame at a time, through prefs.js's `afterFrames` (the app's single frame loop for "after it has drawn").
  //: **A batch at a time** (`o.batch`, L-general-160): two rows a frame put a DOM change, and so a whole page
  //: repaint, in every frame of a wheel scroll (80 repaints in 15 ticks at 4x on the Timeline). A light row
  //: waits in the queue until `o.batch` have come within the margin, or one is within half of it, or the
  //: rows stop arriving for `ROW_WINDOW_REST_MS` (how far the list has come since a row was reported counts: a
  //: flick was on a waiting row before six had come), and the batch is built in one frame: a row enters the
  //: margin 1,200px early, so the batch is built before any of it is on screen. Its rows are drawn ahead
  //: (`draw`, off the page), two a frame as they come near, and go in together: drawn all at once, six note
  //: cards were 10 to 25 ms of the batch's own frame at 4x CPU (L-general-10950).
  function rowWindowQueue(runs, { draw, fill }, isOff, batch = 0) {
    const shells = new Map(); // shell -> its gap from the window when last reported, and where the list was then
    let at = 0; // where the list is scrolled to, read as the observer reports (a clean layout)
    const drawn = new WeakMap(); // shell -> its row, off the page
    let framed = false; // a `pump` is waiting for its frame
    let rest = 0; // builds a part batch once rows stop arriving
    let rested = false;
    const frame = () => { framed = true; afterFrames(pump, 1); };
    const due = () => !batch || shells.size >= batch || [...shells.values()].some(([gap, from]) => gap - Math.abs(at - from) < ROW_WINDOW_MARGIN_PX / 2);
    function wake(now = at) {
      at = now;
      clearTimeout(rest);
      if (framed || !shells.size) return;
      if (due() || ![...shells.keys()].every((shell) => drawn.has(shell))) frame();
      else rest = setTimeout(() => { rested = true; frame(); }, ROW_WINDOW_REST_MS);
    }
    function near(shell, { boundingClientRect: r, rootBounds }, now) {
      //: `rootBounds` is the root grown by the margin, so the window is that less the margin: measured against
      //: it every queued shell read 0 and every batch was due at once (L-general-160).
      const box = rootBounds ? { top: rootBounds.top + ROW_WINDOW_MARGIN_PX, bottom: rootBounds.bottom - ROW_WINDOW_MARGIN_PX } : { top: 0, bottom: innerHeight };
      const gap = Math.max(box.top - r.bottom, r.top - box.bottom, 0);
      if (gap > ROW_WINDOW_MARGIN_PX * 1.5) shells.delete(shell);
      else shells.set(shell, [gap, now]);
    }
    function pump() {
      framed = false;
      if (isOff()) return;
      const order = [];
      for (const [shell, [gap]] of shells) {
        if (!shell.isConnected || !shell.classList.contains("row-shell") || runs.has(shell)) shells.delete(shell);
        else order.push([gap, shell]);
      }
      order.sort((a, b) => a[0] - b[0]);
      if (rested || due()) {
        for (const [, shell] of order.slice(0, batch || ROW_WINDOW_PER_FRAME)) {
          shells.delete(shell);
          fill(shell, drawn.get(shell));
        }
      } else {
        for (const [, shell] of order.filter(([, shell]) => !drawn.has(shell)).slice(0, ROW_WINDOW_PER_FRAME)) {
          drawn.set(shell, draw(shell));
        }
      }
      rested = false;
      wake();
    }
    const stop = () => { clearTimeout(rest); shells.clear(); };
    return { shells, wake, near, stop };
  }

  //: Far shells and runs side by side fold back into spacers of `o.run` rows (the groups `rowWindowFoldGroups` found).
  function rowWindowFold(o, { info, runs, observer, spacers }, list, box) {
    for (const g of rowWindowFoldGroups(list, box, (el) => info.has(el))) {
      if (g.every((el) => runs.has(el)) && g.length <= Math.ceil(g.reduce((n, el) => n + Number(el.dataset.run), 0) / o.run)) continue;
      const first = info.get(g[0]);
      const last = info.get(g[g.length - 1]);
      for (const el of g) { runs.delete(el); observer.unobserve(el); }
      g[0].before(...spacers(first.items, first.i, last.to ?? last.i + 1));
      for (const el of g) el.remove();
    }
  }

  //: One `add`'s rows into `fragment`: `now(item, i)` rows built, the stretches between them as spacers (runs of
  //: `o.run`) or shells. Returns the rows built and the spacers and shells made from the guess.
  function rowWindowGather(o, { items, from, more, now, fragment, make, spacers, shell }) {
    const drawn = [];
    const cut = [];
    let gap = -1; // first unbuilt row of the stretch being gathered
    const close = (to) => {
      if (gap < 0) return;
      const made = o.run ? spacers(items, gap, to) : Array.from({ length: to - gap }, (_, n) => shell(gap + n));
      for (const el of made) fragment.appendChild(el);
      cut.push(...made);
      gap = -1;
    };
    more.forEach((item, k) => {
      const i = from + k;
      if (!now(item, i)) { if (gap < 0) gap = i; return; }
      close(i);
      drawn.push(make(items, i));
      fragment.appendChild(drawn[drawn.length - 1]);
    });
    close(items.length);
    return { drawn, cut };
  }

  //: The run spacer that stands for the row `key` (dropping the ones no longer in the page), or null.
  function rowWindowRunHolding(o, runs, info, key) {
    for (const run of runs) {
      const at = info.get(run);
      if (!run.isConnected) { runs.delete(run); continue; }
      for (let k = at.i; k < at.to; k++) if (o.keyOf(at.items[k]) === key) return run;
    }
    return null;
  }

  //: One row drawn afresh where it stands (a note opened in a list that has not changed, `flashEntry.inPlace`).
  function rowWindowAgain(o, { rowFor, fill, info, make, live, observer }, key) {
    const was = rowFor(key);
    if (!was || was.classList.contains("row-shell")) return was && fill(was);
    const at = info.get(was);
    const li = make(at.items, at.i, was);
    live.delete(was);
    observer.unobserve(was);
    was.replaceWith(li);
    o.onFill?.(li);
    return li;
  }

  //: Inside `windowRows`: a run opens into its shells and the observer builds the ones in the window;
  //: `rowFor(key)` opens the run holding a row first. A shell is hidden, so it cannot take focus: the
  //: keyboard (Home, End, the arrows) has `fill` build the row it moves to first (a run's last when
  //: coming from below); the observer's shells are built two a frame by `pump`. Rows are emptied once the scroll settles, never on
  //: the frame they left: a row read a moment ago and scrolled back to is kept, and every position is
  //: read before any row is replaced, so it is one layout. `add(list, more, now)`: `now(item, i)` says
  //: which rows are built as they land, the rest are shells, or runs of `o.run` (a lone row stays a shell).
  function windowRows(root, o) {
    const info = new WeakMap(); // row -> { items, i }
    const lists = new WeakMap(); // list -> its items
    const live = new Set(); // rows built now
    const runs = new Set(); // run spacers now
    const els = new Map(); // key -> its row or shell now
    const owned = new Set(); // lists this window serves
    let timer = 0;
    let off = false;
    const carry = rowWindowCarry;
    const heights = rowWindowHeights(o);
    const { learn, guess } = heights;
    const shellFor = (items, i, from) => {
      const li = rowWindowShellEl(o, items[i], guess());
      info.set(li, { items, i });
      els.set(o.keyOf(items[i]), li);
      return carry(li, from);
    };
    const make = (items, i, from, drawn) => {
      const li = carry(drawn || o.build(items[i], i), from);
      info.set(li, { items, i });
      els.set(o.keyOf(items[i]), li);
      live.add(li);
      observer.observe(li);
      return li;
    };
    const runFor = (items, i, to) => {
      const li = rowWindowRunEl(o, items, i, to, guess());
      info.set(li, { items, i, to });
      runs.add(li);
      observer.observe(li);
      return li;
    };
    function open(run) {
      const at = info.get(run);
      runs.delete(run);
      observer.unobserve(run);
      if (!at || !run.parentElement) return [];
      const shells = [];
      for (let k = at.i; k < at.to; k++) {
        const shell = shellFor(at.items, k);
        observer.observe(shell);
        shells.push(shell);
      }
      run.replaceWith(...shells);
      return shells;
    }
    function rowFor(key) {
      const el = els.get(key);
      if (el?.isConnected) return ahead?.show(el), el; //: a row to go to is there to go to
      const run = rowWindowRunHolding(o, runs, info, key);
      if (!run) return null;
      open(run);
      return els.get(key) || null;
    }
    const spacers = (items, from, to) => rowWindowSpacers(o.run, from, to, (k, end) => (end - k > 1 ? runFor(items, k, end) : observed(shellFor(items, k))));
    function fill(shell, last = false, drawn = null) {
      if (runs.has(shell)) {
        const opened = open(shell);
        if (!opened.length) return shell;
        shell = opened[last ? opened.length - 1 : 0];
      }
      const at = info.get(shell);
      if (!at || !shell.classList.contains("row-shell") || !shell.parentElement) return shell;
      const li = make(at.items, at.i, shell, drawn);
      shell.replaceWith(li);
      o.onFill?.(li);
      return li;
    }
    const again = (key) => rowWindowAgain(o, { rowFor, fill, info, make, live, observer }, key);
    let ahead = null; //: the rows off screen, empty while the list is hidden (`windowRows.lead`, notes-list-view-late.js)
    //: The queue's own rows, drawn ahead of their batch; a row asked for by key is drawn then, from what its note says now.
    const queue = rowWindowQueue(runs, {
      draw: (shell) => { const { items, i } = info.get(shell); return o.build(items[i], i); },
      fill: (shell, drawn) => fill(shell, false, drawn),
    }, () => off, o.batch);
    const queued = queue.shells;
    function settle() {
      if (off) return;
      const box = root ? root.getBoundingClientRect() : { top: 0, bottom: innerHeight };
      const held = rowWindowHold(root, live, box);
      for (const [li, height] of rowWindowFarRows(live, box, o.stays)) {
        const at = info.get(li);
        if (height) learn(o.keyOf(at.items[at.i]), height);
        const shell = shellFor(at.items, at.i, li);
        li.replaceWith(shell);
        live.delete(li);
        observer.observe(shell);
      }
      if (o.run) for (const list of owned) fold(list, box);
      held();
      if (o.lead) (ahead ||= windowRows.lead?.(info, o.stays, root))?.see(live);
      o.onSettle?.();
    }
    const fold = (list, box) => (list.isConnected
      ? rowWindowFold(o, { info, runs, observer, spacers }, list, box)
      : owned.delete(list));
    const observer = new IntersectionObserver((seen) => {
      if (off) return;
      if (ahead && !root.checkVisibility()) return ahead.hide(live);
      ahead?.wake();
      const now = (root || document.scrollingElement).scrollTop;
      for (const entry of seen) {
        const { target, isIntersecting } = entry;
        const at = info.get(target);
        if (!at || !target.parentElement) continue;
        //: A built row reported its height: kept, so the shell that replaces it is as tall.
        if (!target.classList.contains("row-shell")) {
          const height = entry.boundingClientRect.height;
          if (height) learn(o.keyOf(at.items[at.i]), height);
        }
        else if (isIntersecting && runs.has(target)) open(target);
        else if (isIntersecting) queue.near(target, entry, now);
        else queued.delete(target);
      }
      queue.wake(now);
      clearTimeout(timer);
      //: After a frame: beside whatever else had just written to the page, its reads laid all of it out (45 ms of a first Notes at 4x).
      timer = setTimeout(() => afterFrames(settle, 1), 300);
    }, { root, rootMargin: ROW_WINDOW_MARGIN });
    function add(list, more, now = () => false) {
      const items = lists.get(list) || [];
      lists.set(list, items);
      const from = items.length;
      for (const item of more) items.push(item);
      owned.add(list);
      const fragment = document.createDocumentFragment();
      const { drawn, cut } = rowWindowGather(o, { items, from, more, now, fragment, make, spacers, shell: (i) => observed(shellFor(items, i)) });
      const before = guess();
      list.appendChild(fragment);
      //: Read after the frame that draws the rows, not in the call that appended them: the height read of a row just added laid the page out
      //: inside the handler that added it (L-ui-modernisation-367). The spacers below the screen are re-cut a frame later, nothing on screen moves.
      if (heights.n() < 3) afterFrames(() => { if (!off) rowWindowRetune(o, { info, runs, heights }, items, drawn, cut, before); }, 1);
    }
    const observed = (el) => (observer.observe(el), el);
    function stop() {
      off = true;
      observer.disconnect();
      clearTimeout(timer);
      queue.stop();
      ahead?.stop();
      runs.clear();
      els.clear();
      owned.clear();
    }
    const keys = (list) => (lists.get(list) || []).map(o.keyOf);
    return { add, fill, rowFor, again, keys, stop };
  }

  //: **Keyed rows** (L462: a refresh redrew every row, so nothing could fade in or out). A list calls
  //: `begin(scope)` before it clears its box, `row(id, sig, make)` for each row it draws and `end(box)`
  //: after: a row whose `sig` is unchanged is the same node put back (nothing is rebuilt); a row new
  //: since the last pass wears `.row-enter`, and one that is gone stays a beat as `.row-leave` at its old
  //: place. **Never on the first render**: nothing fades until a pass has painted, after a change of
  //: `scope` (a filter flip is another list, not rows arriving) or while the box is not on screen.
  //: `enterOnly` keeps ids, not nodes (the Library: cards read the selection, the thumbnails and the
  //: columns, so a node is never reused and nothing leaves): only the fade in of a new id, and `end(box, ids)`
  //: is told every id of the pass because its rows arrive in chunks.
  windowRows.keyed = function keyed(enterOnly = false) {
    const seen = new Map();
    let used = new Set();
    let painted = false;
    let scope = null;
    let live = false;
    //: Enter-only: ids that arrived in the last paint, for a list that builds its rows later (windowed shells).
    let fresh = new Set();
    return {
      begin(next, box) {
        live = painted && next === scope && box.offsetParent !== null;
        if (next !== scope) { seen.clear(); painted = false; }
        scope = next;
        used = new Set();
        //: Each list numbered once: a row's place asked of its list was a scan of the whole of it, a row.
        const placed = new Map();
        for (const [, e] of seen) {
          const ul = e.node?.parentNode;
          if (ul && !placed.has(ul)) placed.set(ul, new Map([...ul.children].map((row, i) => [row, i])));
          e.at = ul ? { group: ul.dataset.group, index: placed.get(ul).get(e.node) } : null;
        }
      },
      row(id, sig, make) {
        const old = seen.get(id);
        used.add(id);
        //: A row says its times by the 12 or 24 hour setting, so a kept row is good for that choice only (L-general-4738).
        sig += ` ${clockOptions.choice()}`;
        if (enterOnly) {
          const node = make();
          if (live && (!old || fresh.has(id))) node.classList.add("row-enter");
          return node;
        }
        if (old && old.sig === sig) {
          old.node.classList.remove("row-enter");
          return old.node;
        }
        const node = make();
        if (live && !old) node.classList.add("row-enter");
        seen.set(id, { node, sig, at: null });
        return node;
      },
      end(box, ids, quiet = false) {
        if (enterOnly) {
          //: `quiet` marks a later page as seen without calling it new (the timeline's next page).
          if (!quiet) fresh = new Set(live ? ids.filter((id) => !seen.has(id)) : []);
          if (!quiet) seen.clear();
          for (const id of ids) seen.set(id, {});
          painted = true;
          return;
        }
        for (const [id, e] of [...seen]) {
          if (used.has(id)) continue;
          seen.delete(id);
          const ul = live && e.at && (box.dataset.group === e.at.group ? box : box.querySelector(`ul[data-group="${e.at.group}"]`));
          if (!ul) continue;
          e.node.classList.remove("row-enter");
          e.node.classList.add("row-leave");
          e.node.setAttribute("aria-hidden", "true");
          e.node.inert = true;
          ul.insertBefore(e.node, ul.children[e.at.index] || null);
          //: A timer, not `animationend` (under reduced motion the animation is `none` and never ends), and no
          //: computed-style read here: a read after a class write is a layout per row (test_css_invalidation).
          setTimeout(() => e.node.remove(), 200);
        }
        painted = true;
      },
    };
  };

  //: **The first draw is one screenful** (L-general-780): twelve 53-element Notes cards were laid out
  //: on a tab just shown where 7 fit (3 on a phone). The card heights and the 230px above the list are
  //: estimates; a short count costs nothing, as the window builds the next cards two a frame.
  windowRows.firstScreenful = (mode, width, height, max) => {
    const card = mode === "rows" ? 50 : width < 600 ? 170 : 88;
    return Math.min(max, Math.max(2, Math.ceil((height - 230) / card)));
  };

  Object.assign(window, { windowRows });
})();
