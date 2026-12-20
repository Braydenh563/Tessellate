// search-filters.js: Find anything's kind row (L-chat-724), out of search.js (the 800-line bar, LEDGER L624).
// One row that never wraps and never scrolls: Everything, then the kinds this query found, most first with the count on
// each, as many as fit; the rest are in a "More" menu (counts shown, kinds with no match greyed at its end). With no
// query the row holds the kinds used most. The `search` bundle loads it after search.js, which calls `finderState.filters`.

(() => {
  const USE_KEY = "finder-kind-use";
  //: With no query there is nothing to rank by, so the row shows the five kinds this person reaches for most.
  const EMPTY_SHOWN = 5;
  let moreWrap = null;
  let moreSig = "";

  function kindUse() {
    return prefs.json(USE_KEY, {});
  }
  //: What a press on a kind teaches the empty row: counted when a kind is chosen, never when it is cleared.
  function noteUse(key) {
    const use = kindUse();
    use[key] = (use[key] || 0) + 1;
    prefs.setJSON(USE_KEY, use);
  }

  function pick(key) {
    finderKind = finderKind === key ? "" : key;
    if (finderKind) noteUse(finderKind);
    finderSearch();
  }

  //: The kinds in the order the row reads them: with a query, those with matches by count (ties keep the kinds' own
  //: order), then those without; with none, by how often each was chosen.
  function ranked(query) {
    const spot = (kind) => FINDER_KINDS.indexOf(kind);
    if (!query) {
      const use = kindUse();
      return { matched: [...FINDER_KINDS].sort((a, b) => (use[b.key] || 0) - (use[a.key] || 0) || spot(a) - spot(b)), none: [] };
    }
    const count = (kind) => finderCounts[kind.key] ?? 0;
    const matched = FINDER_KINDS.filter((kind) => count(kind) > 0).sort((a, b) => count(b) - count(a) || spot(a) - spot(b));
    return { matched, none: FINDER_KINDS.filter((kind) => count(kind) === 0) };
  }

  function chipFor(bar, key) {
    let chip = bar.querySelector(`:scope > [data-kind="${key}"]`);
    if (chip) return chip;
    chip = document.createElement("button");
    chip.type = "button";
    //: `.library-chip`, the app's own interactive filter chip (not `.chip`, a display badge: UI_MODERNISATION_PLAN Phase 2).
    chip.className = "library-chip finder-chip";
    chip.dataset.kind = key;
    chip.addEventListener("click", () => pick(key));
    bar.appendChild(chip);
    return chip;
  }

  //: A chip's words: the kind and, once there is a query, how many it found. Kept quiet at zero (a fact, not a filter).
  function paintChip(chip, kind, query) {
    const label = kind ? kind.many.charAt(0).toUpperCase() + kind.many.slice(1) : "Everything";
    const count = kind ? finderCounts[kind.key] ?? 0 : null;
    chip.textContent = kind && query ? `${label} ${count}` : label;
    const key = kind ? kind.key : "";
    chip.classList.toggle("is-zero", Boolean(kind && query && count === 0 && finderKind !== key));
    //: `aria-pressed` for a screen reader; `.active` paints from the same fact.
    chip.setAttribute("aria-pressed", String(finderKind === key));
    chip.classList.toggle("active", finderKind === key);
    return label;
  }

  //: How many of `fits` (widths in row order) the row holds beside Everything and a More button, the chosen kind
  //: always among them, in the last slot when it was not already inside.
  function visibleKeys(order, widths, room, chosen) {
    const { gap, everything, more, avail } = room;
    const total = order.reduce((sum, key) => sum + gap + widths.get(key), everything);
    if (total <= avail && order.length === room.all) return order;
    let used = everything + gap + more;
    const keep = [];
    for (const key of order) {
      if (used + gap + widths.get(key) > avail) break;
      used += gap + widths.get(key);
      keep.push(key);
    }
    if (!chosen || keep.includes(chosen) || !order.includes(chosen)) return keep;
    //: Chosen from More: it takes the last visible slot, the others give way for it.
    const others = order.filter((key) => key !== chosen);
    let left = everything + gap + more + gap + widths.get(chosen);
    const fit = [];
    for (const key of others) {
      if (left + gap + widths.get(key) > avail) break;
      left += gap + widths.get(key);
      fit.push(key);
    }
    return [...fit, chosen];
  }

  function moreItems(hidden, query) {
    const byKey = Object.fromEntries(FINDER_KINDS.map((kind) => [kind.key, kind]));
    return hidden.map((key, index) => {
      const kind = byKey[key];
      const count = finderCounts[key] ?? 0;
      const none = Boolean(query && count === 0);
      const word = kind.many.charAt(0).toUpperCase() + kind.many.slice(1);
      return {
        label: `${kind.icon} ${query ? `${word} ${count}` : word}`,
        title: query ? `${nounCount(count, kind.one)} for this search` : `Only ${kind.many}`,
        run: () => pick(key),
        //: Kinds with nothing found sit after the others, set off by a hairline, and are muted (`run` still answers "No x hold ...").
        group: none ? "none" : "found",
        disabled: none,
        current: finderKind === key,
        index,
      };
    });
  }

  function paintMore(bar, hidden, query) {
    const sig = hidden.map((key) => `${key}:${query ? finderCounts[key] ?? 0 : ""}`).join(",") + `|${finderKind}`;
    if (sig === moreSig && moreWrap?.isConnected) return;
    moreSig = sig;
    const fresh = labelledMenu("More", moreItems(hidden, query), "More kinds", "library-chip finder-chip finder-more");
    if (moreWrap?.isConnected) moreWrap.replaceWith(fresh);
    else bar.appendChild(fresh);
    moreWrap = fresh;
  }

  //: Built once, updated in place: the chip just pressed is the same node afterwards (a rebuilt row reported itself
  //: unpressed and dropped a keyboard user's focus on <body>), so a reorder puts focus back on the kind that had it.
  function render() {
    const bar = document.getElementById("finder-filters");
    if (!bar) return;
    const query = Boolean(finderQuery.trim());
    const { matched, none } = ranked(query);
    const everything = chipFor(bar, "");
    paintChip(everything, null, query);
    const chips = new Map();
    for (const kind of FINDER_KINDS) {
      const chip = chipFor(bar, kind.key);
      paintChip(chip, kind, query);
      chips.set(kind.key, chip);
    }
    const order = [...matched, ...none].map((kind) => kind.key);
    fit(bar, everything, order, matched.length, chips, query);
    if (!bar.dataset.watched) {
      bar.dataset.watched = "1";
      //: The row's own width is what decides how many fit (the dialog's, less Sort), so a resize re-fits it.
      observeSize(bar, () => render(), true);
    }
  }

  function fit(bar, everything, order, foundCount, chips, query) {
    //: The candidates: kinds with matches (with no query, the five used most).
    const wantShown = query ? order.slice(0, foundCount) : order.slice(0, EMPTY_SHOWN);
    const chosen = finderKind && order.includes(finderKind) ? finderKind : "";
    //: Shown to be measured: a hidden chip has no width. The More button is made first so its width is the real one.
    for (const key of order) chips.get(key).classList.toggle("hidden", !wantShown.includes(key) && key !== chosen);
    if (!moreWrap?.isConnected) paintMore(bar, order, query);
    moreWrap.classList.remove("hidden");
    const avail = bar.clientWidth;
    let shown = [...wantShown];
    if (chosen && !shown.includes(chosen)) shown = [...shown, chosen];
    if (avail) {
      const widths = new Map(shown.map((key) => [key, chips.get(key).offsetWidth]));
      const room = {
        gap: parseFloat(getComputedStyle(bar).columnGap) || 0,
        avail,
        everything: everything.offsetWidth,
        more: moreWrap.offsetWidth,
        all: order.length,
      };
      shown = visibleKeys(shown, widths, room, chosen);
    }
    const hidden = order.filter((key) => !shown.includes(key));
    for (const key of order) chips.get(key).classList.toggle("hidden", !shown.includes(key));
    //: Row order: Everything, the visible kinds as ranked (a kind chosen from More last), then More.
    const sequence = [everything, ...shown.map((key) => chips.get(key)), ...hidden.map((key) => chips.get(key))];
    const had = document.activeElement?.closest?.("#finder-filters > [data-kind]");
    if (sequence.some((el, i) => bar.children[i] !== el)) {
      for (const el of sequence) bar.insertBefore(el, moreWrap);
      if (had && document.activeElement !== had) had.focus({ preventScroll: true });
    }
    if (hidden.length) paintMore(bar, hidden, query);
    moreWrap.classList.toggle("hidden", !hidden.length);
  }

  finderState.filters = { render };
})();
