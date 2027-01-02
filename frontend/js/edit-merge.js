// edit-merge.js: a form's save that keeps what changed under it. Loaded with the forms that use it.
//
// A form held open sends every field it shows, so a title the page's fetch filled in, or a phone number added in
// another window or by Chat, went back to what the form opened with. Three copies decide instead: `base` (what the
// form opened with), `now` (what is kept) and `mine` (what the form says).

(() => {
  const clean = (value) => (Array.isArray(value) ? value.map(clean) : typeof value === "string" ? value.trim() : value ?? "");
  const keyOf = (value) => {
    const said = clean(value);
    if (!said || typeof said !== "object" || Array.isArray(said)) return JSON.stringify(said);
    return JSON.stringify(Object.keys(said).filter((k) => said[k] !== "" && said[k] != null).sort().map((k) => [k, clean(said[k])]));
  };
  const keysOf = (list) => JSON.stringify((list || []).map(keyOf));
  const same = (a, b) => (Array.isArray(a) || Array.isArray(b) ? keysOf(a) === keysOf(b) : keyOf(a) === keyOf(b));

  /** `list` without one of each of `gone`. */
  function without(list, gone) {
    const left = gone.map(keyOf);
    return list.filter((item) => {
      const at = left.indexOf(keyOf(item));
      if (at >= 0) left.splice(at, 1);
      return at < 0;
    });
  }

  /** A list changed on both sides keeps both changes: what I took out goes, what I put in is added, a line I only
      reworded keeps its place. */
  function lists(base, now, mine) {
    const added = without(now, base).map(keyOf);
    if (base.length === mine.length && !mine.some((item) => added.includes(keyOf(item)))) {
      const left = base.map(keyOf);
      return now.map((item) => {
        const at = left.indexOf(keyOf(item));
        if (at < 0) return item;
        left[at] = null;
        return mine[at];
      });
    }
    const kept = without(now, without(base, mine));
    return [...kept, ...without(without(mine, base), without(now, base))];
  }

  /** `{changes, clashes}`: the fields to send, and those both sides changed to different words. */
  function editMerge(base, now, mine) {
    const changes = {};
    const clashes = [];
    for (const key of Object.keys(mine)) {
      if (same(base[key], mine[key]) || same(now[key], mine[key])) continue;
      if (same(base[key], now[key])) changes[key] = mine[key];
      else if (Array.isArray(mine[key])) changes[key] = lists(base[key] || [], now[key] || [], mine[key]);
      else clashes.push(key);
    }
    return { changes, clashes };
  }

  /** The fields to send after asking about each clash, or null to go on editing. `names` is what the form calls them. */
  editMerge.settle = async (base, now, mine, names) => {
    const { changes, clashes } = editMerge(base, now, mine);
    for (const key of clashes) {
      const theirs = clean(now[key]);
      const answer = await confirmDialog(`${names[key]} changed while you were editing.\n\n${theirs ? `It now says “${clipText(theirs, 240)}”.` : "It is empty now."}`, {
        confirmLabel: "Keep mine", alt: "Keep the other", cancelLabel: "Go on editing", danger: false,
      });
      if (!answer) return null;
      if (answer === true) changes[key] = mine[key];
    }
    return changes;
  };

  /** The kept values of `changes`' fields, for an undo that puts back only those. */
  editMerge.before = (now, changes) => Object.fromEntries(Object.keys(changes).map((key) => [key, now[key] ?? (Array.isArray(changes[key]) ? [] : "")]));

  const write = (path, method, body) => apiJson(path, { method, body: JSON.stringify(body) });

  /** Save what `mine` changed of `base` at `path`: `{made, before, after}` (`after` empty when nothing was), or null to go
      on editing. `also` goes with whatever is sent. */
  editMerge.save = async (path, method, base, mine, names, also = {}) => {
    const now = await apiJson(path);
    const after = await editMerge.settle(base, now, mine, names);
    if (!after) return null;
    const made = Object.keys(after).length ? await write(path, method, { ...after, ...also }) : now;
    return { made, before: editMerge.before(now, after), after };
  };

  /** Undo or redo of a save: a list that grew since keeps what was added, a word changed since stays as it is now. */
  editMerge.turn = async (path, method, from, to) => {
    const { changes } = editMerge(from, await apiJson(path), to);
    if (Object.keys(changes).length) await write(path, method, changes);
  };

  window.editMerge = editMerge;
})();
