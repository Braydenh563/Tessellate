// meetings-page-model.js: the meeting page's parts and how they are kept (L-general-8509): the clock, the model of the
// note's agenda, notes, decisions and actions, saving the changed ones through `PUT /entries/{id}/meeting`, and one Undo
// step for each act. Classic script, wrapped; loads after meetings.js, sharing `window.MeetingsKit` (`kit.page`).
(() => {
  const kit = window.MeetingsKit;
  kit.page = kit.page || {};
  //: How long typing rests before it is saved.
  const SAVE_AFTER_MS = 600;
  const PARTS = ["agenda", "notes", "decisions", "actions"];
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const copy = (value) => JSON.parse(JSON.stringify(value));

  // --- the clock ------------------------------------------------------------------------------------------------
  // Stored start times, never a counter: it survives the page closing and a reload. Numbers only, so nothing of a
  // private meeting's words is left in this browser.
  const clockKey = (id) => `meetingClock.${id}`;
  const clockRead = (id) => prefs.json(clockKey(id), null);
  const clockWrite = (id, clock) => (clock ? prefs.setJSON(clockKey(id), clock) : prefs.remove(clockKey(id)));
  const usedMs = (clock, at, now = Date.now()) => (clock?.spent?.[at] || 0) + (clock && clock.at === at ? now - clock.since : 0);

  //: The clock moved to another point: the one it leaves keeps its time.
  function clockMove(clock, at, now = Date.now()) {
    if (clock.at >= 0) clock.spent[clock.at] = usedMs(clock, clock.at, now);
    clock.at = at;
    clock.since = now;
    return clock;
  }

  //: Points reordered, added or removed: the times follow their points.
  function clockRemap(clock, from, to, now = Date.now()) {
    const where = (at) => to.indexOf(from[at]);
    const spent = {};
    for (const [at, ms] of Object.entries(clock.spent)) if (where(Number(at)) >= 0) spent[where(Number(at))] = ms;
    const at = clock.at >= 0 ? where(clock.at) : -1;
    return { ...clock, spent, at, since: at < 0 ? now : clock.since };
  }

  //: "4 of 10 min", and past the time "2 min over", in words.
  function timeSaid(ms, minutes) {
    const used = Math.floor(ms / 60000);
    if (minutes === null || minutes === undefined) return `${used} min so far`;
    return used > minutes ? `${used - minutes} min over (${used} of ${minutes})` : `${used} of ${minutes} min`;
  }
  Object.assign(kit.page, { SAVE_AFTER_MS, PARTS, same, copy, clockRead, clockWrite, usedMs, clockMove, clockRemap, timeSaid });
})();

(() => {
  const kit = window.MeetingsKit;
  const { copy } = kit.page;
  // --- the model and saving it ----------------------------------------------------------------------------------
  //: One per meeting, kept after the page closes: an Undo still has something to act on, and a failed save its words.
  const sessions = new Map();

  const modelOf = (data) => ({
    agenda: copy(data.agenda || []),
    notes: data.notes || "",
    decisions: copy(data.decision_rows || []),
    //: The line as it was written, marks and links too: what an edit is written over. `what` is it as said.
    actions: (data.actions || []).map((a) => ({ ...a, text: a.words })),
  });

  function session(id) {
    let s = sessions.get(id);
    if (!s) sessions.set(id, (s = { id, dirty: new Set(), saving: Promise.resolve(), draw: null, fields: {} }));
    return s;
  }

  function take(s, data) {
    s.data = data;
    s.hash = data.content_hash;
    s.base = modelOf(data);
    s.model = modelOf(data);
    s.dirty.clear();
  }

  async function load(id) {
    const s = session(id);
    const data = await apiJson(`/entries/${id}/meeting`);
    //: Words that never reached the server are kept over what it says now; the save then finds out if they clash.
    if (!s.dirty.size) {
      take(s, data);
      putBackKept(s, await readKept(id));
    } else if (data.content_hash === s.hash) s.data = data;
    return s;
  }

  // --- what has not reached the server --------------------------------------------------------------------------
  // **Nothing typed is lost** (L-general-12002): the changed parts, and the words in a field not yet entered, wait in
  // this browser until a save answers, so a reload or a server that is away loses none of them. A private meeting's
  // words are sealed (held-files.js), never written as they are.
  const keptKey = (id) => `meeting-draft:${id}`;
  function keep(s) {
    clearTimeout(s.keepLater);
    s.keepLater = 0;
    const parts = new Set([...s.dirty, ...(s.sending || [])]);
    const fields = Object.fromEntries(Object.entries(s.fields).filter(([, words]) => words.trim()));
    if (!parts.size && !Object.keys(fields).length) {
      s.kept = "";
      return prefs.remove(keptKey(s.id));
    }
    const kept = { hash: s.hash, base: s.base, parts: Object.fromEntries([...parts].map((part) => [part, s.model[part]])), fields };
    const text = (s.kept = JSON.stringify(kept));
    if (!s.data.private) return prefs.set(keptKey(s.id), text);
    return ensureModule("heldFiles").then(async () => {
      const sealed = await heldFilesKeep.seal(text, await heldFilesKeep.scope());
      //: Typed on, or saved, while it was sealed: the later turn writes that.
      if (sealed && s.kept === text) prefs.setJSON(keptKey(s.id), { sealed });
    });
  }
  const keepSoon = (s) => (s.keepLater ||= setTimeout(() => keep(s), 200));

  async function readKept(id) {
    const held = prefs.json(keptKey(id), null);
    if (!held?.sealed) return held;
    await ensureModule("heldFiles");
    const text = await heldFilesKeep.unseal(held.sealed);
    return text ? JSON.parse(text) : null;
  }

  //: The note moved on since: the save is refused, and `resolve` merges or asks, as for any other clash.
  function putBackKept(s, kept) {
    s.fields = kept?.fields || {};
    const parts = Object.keys(kept?.parts || {});
    if (parts.length && kept.hash !== s.hash) {
      s.hash = kept.hash;
      s.base = kept.base;
    }
    for (const part of parts) {
      s.model[part] = kept.parts[part];
      s.dirty.add(part);
    }
    //: An adder's words already in their part (the save was still on its way) are not offered a second time.
    for (const [name, part] of [["points", "agenda"], ["decisions", "decisions"], ["actions", "actions"]]) {
      if (kept?.parts?.[part]?.some((item) => item.text === s.fields[name]?.trim())) delete s.fields[name];
    }
  }
  window.addEventListener("pagehide", () => sessions.forEach((s) => s.keepLater && keep(s)));
  //: Saves that failed: sent when the server answers again, page open or not, and a reload before that is asked about.
  const unsaved = () => [...sessions.values()].filter((s) => s.unsent && s.dirty.size);
  document.addEventListener("server-back", () => unsaved().forEach((s) => kit.page.flush(s)));
  //: An edit in place is the one thing not kept: the item keeps its old words, so leaving mid-edit is asked about.
  const midEdit = () => [...sessions.values()].some((s) => s.draw && s.editDirty?.());
  window.addEventListener("beforeunload", (event) => (unsaved().length || midEdit()) && event.preventDefault());
  Object.assign(kit.page, { session, take, load, modelOf, keep, keepSoon });
})();

(() => {
  const kit = window.MeetingsKit;
  const { SAVE_AFTER_MS, PARTS, modelOf, keep, keepSoon } = kit.page;
  function payload(s, parts) {
    const body = { base_hash: s.hash };
    const m = s.model;
    if (parts.has("agenda")) body.agenda = m.agenda.map(({ key = null, text, minutes = null, done = false, took = null, notes = "", sub = null, typed }) => {
      return { key, text, minutes, done, took, notes, sub, typed };
    });
    if (parts.has("notes")) body.notes = m.notes;
    if (parts.has("decisions")) body.decisions = m.decisions;
    if (parts.has("actions")) body.actions = m.actions.filter((a) => !a.fixed).map(({ line = null, text, done = false }) => ({ line, text, done }));
    return body;
  }

  const rename = (sent, fresh) => sent.forEach((item, at) => Object.assign(item, { key: fresh[at]?.key, line: fresh[at]?.line }));

  //: The server's answer, taken part by part; one typed in while it was on its way keeps its words.
  function settle(s, data) {
    const fresh = modelOf(data);
    const sent = s.sent;
    s.data = data;
    s.hash = data.content_hash;
    for (const part of PARTS) {
      if (!s.dirty.has(part)) s.model[part] = fresh[part];
      //: Still being typed: only the names the next write calls each item by move on.
      else if (part !== "notes" && sent[part]) rename(sent[part], fresh[part]);
    }
    s.base = fresh;
  }

  //: One Undo step for a run of typing in one notes field, however many saves it took (its words are read when undone).
  function typedUndo(s) {
    const run = s.fresh;
    if (!run) return;
    s.fresh = null;
    const put = (words) => kit.page.change(s.id, (model) => {
      const point = model.agenda.find((p) => p.text === run.point);
      //: A point gone since: its words are not put over the general notes.
      if (run.point !== null && !point) return [];
      if (point) point.notes = words();
      else model.notes = words();
      return point ? "agenda" : "notes";
    });
    pushUndo("Edited the meeting notes", () => put(() => run.before), () => put(() => run.after));
  }

  async function send(s, { tidy = false, keepalive = false } = {}) {
    if (!s.dirty.size && !tidy) return true;
    const parts = new Set(s.dirty);
    //: A tick names a line of the text as it was read, so words go first and the tick after, on the new text.
    if (parts.has("actions") && parts.size > 1) parts.delete("actions");
    const body = payload(s, parts);
    if (tidy && parts.size === s.dirty.size) body.tidy = true;
    s.sent = { agenda: s.model.agenda.slice(), decisions: s.model.decisions.slice(), actions: s.model.actions.slice() };
    for (const part of parts) s.dirty.delete(part);
    s.sending = parts;
    try {
      const data = await apiJson(`/entries/${s.id}/meeting`, { method: "PUT", body: JSON.stringify(body), keepalive });
      settle(s, data);
      s.sending = null;
      s.unsent = false;
      keep(s);
      typedUndo(s);
    } catch (error) {
      s.sending = null;
      for (const part of parts) s.dirty.add(part);
      keep(s);
      if (error.status !== 409) throw error;
      if (!(await kit.page.resolve(s))) return false;
    }
    s.draw?.saved();
    refreshEntries([s.id]).catch(() => {});
    return send(s, { tidy: tidy && !body.tidy, keepalive });
  }

  //: One save at a time, in order; a failure is said on the page and tried again with the next.
  function flush(s, options) {
    clearTimeout(s.timer);
    s.saving = s.saving.then(() => send(s, options)).catch((error) => {
      const said = error.message || voiceLine("failed", "save the meeting");
      s.unsent = true;
      if (s.draw) s.draw.failed(said);
      else toastAction(said, "Try again", () => flush(s));
      return false;
    });
    return s.saving;
  }

  function touch(s, part) {
    s.dirty.add(part);
    keepSoon(s);
    clearTimeout(s.timer);
    s.timer = setTimeout(() => flush(s), SAVE_AFTER_MS);
  }
  Object.assign(kit.page, { send, flush, touch });
})();

(() => {
  const kit = window.MeetingsKit;
  const { PARTS, same, modelOf, take } = kit.page;
  //: **Changed somewhere else** (409). Parts only one side changed are merged; a part both changed is asked about, as a
  //: note's editor asks. Nothing is written over without that press.
  async function resolve(s) {
    const data = await apiJson(`/entries/${s.id}/meeting`);
    const theirs = modelOf(data);
    const mine = s.model;
    const merged = {};
    const clash = [];
    for (const part of PARTS) {
      const changed = s.dirty.has(part) && !same(mine[part], s.base[part]);
      const moved = !same(theirs[part], s.base[part]);
      merged[part] = changed ? mine[part] : theirs[part];
      if (changed && moved && !same(mine[part], theirs[part])) clash.push(part);
    }
    if (clash.length) {
      const said = (list) => list.map((item) => [item.text, item.notes].filter(Boolean).join("\n")).join("\n");
      const words = (model) => clash.map((part) => (part === "notes" ? model.notes : said(model[part]))).join("\n\n");
      await ensureModule("editConflict");
      const answer = await editConflictPrompt({ noun: "meeting", mine: words(mine), theirs: words(theirs) });
      if (answer === "theirs") for (const part of clash) merged[part] = theirs[part];
      else if (answer !== "mine") {
        s.draw?.failed("Not saved: it changed somewhere else. Your words are still here.");
        return false;
      }
    }
    //: Items keep their own words but take the names the newer text gives them.
    for (const part of ["agenda", "decisions", "actions"]) {
      if (merged[part] === theirs[part]) continue;
      for (const item of merged[part]) {
        const found = theirs[part].find((other) => other.text === item.text);
        item.key = found ? found.key : null;
        item.line = found ? found.line : null;
      }
    }
    const dirty = PARTS.filter((part) => !same(merged[part], theirs[part]));
    take(s, data);
    Object.assign(s.model, merged);
    for (const part of dirty) s.dirty.add(part);
    //: With nothing left to send, the draft goes too: left behind, it came back over newer words with its old hash.
    kit.page.keep(s);
    s.draw?.all();
    return true;
  }
  Object.assign(kit.page, { resolve });
})();

(() => {
  const kit = window.MeetingsKit;
  const { copy, clockRead, clockWrite, usedMs, clockMove, clockRemap, session, load, flush, keep } = kit.page;
  // --- acts, each one undo step ---------------------------------------------------------------------------------
  //: A change to the model, saved at once. Undo and redo name items by their words, so they still find them after a
  //: reload or with the page closed.
  async function change(id, mutate) {
    let s = session(id);
    //: With the server away, what is held is changed and kept: the words are not dropped for want of a read.
    if (!s.model || !s.draw) {
      s = await load(id).catch((error) => {
        if (!s.model) throw error;
        return s;
      });
    }
    await flush(s);
    const before = s.model.agenda.slice();
    const parts = [].concat(mutate(s.model) || []);
    const clock = clockRead(id);
    if (clock && parts.includes("agenda")) clockWrite(id, clockRemap(clock, before, s.model.agenda));
    for (const part of parts) s.dirty.add(part);
    keep(s);
    s.draw?.all();
    await flush(s);
  }

  async function act(s, label, mutate, unmutate, message = "") {
    await change(s.id, mutate);
    const undo = () => change(s.id, unmutate);
    const redo = () => change(s.id, mutate);
    if (message) offerUndo(label, message, undo, redo);
    else pushUndo(label, undo, redo);
  }

  const byText = (list, text) => list.findIndex((item) => item.text === text);
  const without = (part, text) => (model) => {
    const at = byText(model[part], text);
    if (at >= 0) model[part].splice(at, 1);
    return part;
  };
  const putBack = (part, item, at) => (model) => {
    model[part].splice(Math.min(at, model[part].length), 0, { ...item, key: null, line: null });
    return part;
  };
  const edit = (part, text, values) => (model) => {
    const item = model[part][byText(model[part], text)];
    if (item) Object.assign(item, values);
    return part;
  };

  function removeItem(s, part, item, label) {
    const at = s.model[part].indexOf(item);
    const kept = copy(item);
    return act(s, `Removed a ${label}`, without(part, kept.text), putBack(part, kept, at), `${label[0].toUpperCase()}${label.slice(1)} removed.`);
  }

  function addPoint(s, words) {
    const point = { key: null, text: words, minutes: null, done: false, took: null, notes: "", typed: true };
    return change(s.id, (model) => (model.agenda.push(point), "agenda")).then(() => {
      //: The server read the minutes off the words; Undo names what it made of them.
      const made = s.model.agenda.at(-1);
      if (!made) return;
      //: With nothing written outside a point, the first one is what the notes are about.
      if (s.sel < 0 && !s.model.notes && s.draw) {
        s.sel = s.model.agenda.length - 1;
        s.draw.all();
      }
      const kept = copy(made);
      pushUndo("Added a point", () => change(s.id, without("agenda", kept.text)), () => change(s.id, putBack("agenda", kept, s.model.agenda.length)));
    });
  }

  function addLine(s, part, text) {
    const item = part === "actions" ? { line: null, text, done: false } : { key: null, text, fixed: false };
    const label = part === "actions" ? "an action" : "a decision";
    return act(s, `Added ${label}`, putBack(part, item, 1e9), without(part, text));
  }

  function movePoint(s, from, to) {
    if (to < 0 || to >= s.model.agenda.length || from === to) return Promise.resolve();
    const text = s.model.agenda[from].text;
    const move = (at) => (model) => {
      const [point] = model.agenda.splice(byText(model.agenda, text), 1);
      model.agenda.splice(at, 0, point);
      return "agenda";
    };
    if (s.sel === from) s.sel = to;
    return act(s, "Moved a point", move(to), move(from));
  }

  //: Ticking the point being talked about writes how long it took and moves the clock to the next one.
  function tickPoint(s, at, done) {
    const point = s.model.agenda[at];
    const was = { done: point.done, took: point.took };
    const clock = clockRead(s.id);
    const took = done && clock && usedMs(clock, at) > 0 ? Math.max(1, Math.round(usedMs(clock, at) / 60000)) : null;
    if (clock && done && clock.at === at) {
      const open = (i) => i !== at && !s.model.agenda[i].done;
      const order = [...s.model.agenda.keys()];
      const next = order.slice(at + 1).find(open) ?? order.find(open) ?? -1;
      clockWrite(s.id, clockMove(clock, next));
      if (next >= 0) s.sel = next;
    }
    return act(s, done ? "Ticked a point" : "Unticked a point", edit("agenda", point.text, { done, took }), edit("agenda", point.text, was));
  }
  Object.assign(kit.page, { change, act, edit, removeItem, addPoint, addLine, movePoint, tickPoint });
})();
