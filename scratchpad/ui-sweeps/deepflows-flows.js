// The flows deepflows.js runs. Each is `async (env) => {...}` and throws on a
// broken expectation; page errors, bad responses and overflow are collected by
// the runner. See deepflows.js for the env fields.
const flows = {};

//: Poll `fn` (run in the page) until it returns something truthy, up to `ms`.
async function until(env, fn, arg, ms = 8000) {
  const end = Date.now() + ms;
  for (;;) {
    const v = await env.js(fn, arg);
    if (v) return v;
    if (Date.now() > end) return null;
    await env.wait(250);
  }
}

//: A note made through the API, as a fixture for flows that are not about making one.
async function fixtureNote(env, text, extra = {}) {
  return env.js(async ([content, more]) => apiJson('/entries', { method: 'POST', body: JSON.stringify({ content, ...more }) }), [text, extra]);
}

//: Phone: the open note page goes back to the list.
async function closeNotePage(env) {
  const back = env.page.locator('.sheet-overlay[data-sheet="note"] .sheet-close');
  if (await back.count()) {
    await back.first().click();
    await env.wait(450);
  }
}

//: Press the dark confirm button of a confirmDialog (the one that is not Cancel).
async function confirmYes(env) {
  const yes = env.page.locator('.confirm-overlay .confirm-actions button:not(:has-text("Cancel"))').last();
  await yes.waitFor({ state: 'visible', timeout: 4000 });
  await yes.click();
  await env.wait(700);
}

//: A note's row in the Your notes list, by id.
const rowSel = (id) => `#entry-list > li[data-id="${id}"]`;

async function showNotesList(env) {
  await closeNotePage(env);
  await env.js(() => switchTab('notes'));
  await env.wait(500);
  await env.js(() => loadEntries());
  await env.js(() => document.querySelector('[data-section="browse"]')?.click());
  await env.wait(1200);
}

//: Save a new note the way a person does: New note, type, Save.
async function createNote(env, text) {
  await env.js(() => switchTab('notes'));
  await env.wait(400);
  //: On a phone the floating button goes once the page has seen its "Add a note" bar on screen (`bar-in-sight`), a moment
  //: after a slow runner had found it visible (CI 2026-12-24): ask where the bar is, which does not wait for that.
  const bar = env.phone && (await env.js(() => { const r = document.getElementById('capture-bar').getBoundingClientRect(); return r.height > 0 && r.bottom > 0 && r.top < innerHeight; }));
  if (!bar && (await env.page.isVisible('#notes-new-note'))) await env.page.click('#notes-new-note');
  else await env.js(() => startNewNote());
  await env.wait(900);
  env.at('click the capture box');
  await env.page.locator('#capture .cm-content').first().click({ timeout: 6000 });
  env.at('type the note');
  await env.page.keyboard.type(text);
  await env.page.click('#save-btn');
  const found = await until(env, async (s) => {
    const body = await apiJson('/entries?limit=10');
    const list = Array.isArray(body) ? body : body.entries || [];
    return list.find((e) => e.content.includes(s)) || null;
  }, text, 20000);
  if (!found) throw new Error('saved note never reached /entries');
  return found;
}

//: Open the row's "More actions" menu and press the item whose text contains `label`. Labels are
//: matched by prefix: a card's icon buttons end in the note's name (audit 1029 N17, entry-card.js).
async function rowMenu(env, id, label, group = null) {
  await openRow(env, id);
  await actionsOf(env, id).locator('button[aria-label^="More actions"]').first().click();
  await env.wait(250);
  if (group) {
    await env.page.locator('[role="menuitem"]:visible', { hasText: new RegExp(`^\\s*${group}\\s*›?\\s*$`) }).first().click();
    await env.wait(300);
  }
  const item = env.page.locator('[role="menuitem"]:visible', { hasText: label }).first();
  await item.waitFor({ state: 'visible', timeout: 4000 });
  await item.click();
  await env.wait(500);
}

//: The list re-renders after a write (a new link, a save), which replaces the
//: row's element; acting on it mid-render detaches it. Wait until the same
//: element has stood for 300ms before scrolling to it.
async function settledRow(env, id) {
  const sel = rowSel(id);
  await env.page.waitForFunction((s) => {
    const el = document.querySelector(s);
    const w = window.__dfSettle || (window.__dfSettle = {});
    const now = performance.now();
    if (!el) { w[s] = null; return false; }
    if (!w[s] || w[s].el !== el) { w[s] = { el, at: now }; return false; }
    return now - w[s].at >= 300;
  }, sel, { timeout: 5000, polling: 100 });
  return env.page.locator(sel);
}

//: A write event that lands after the 300ms settle (a slow server under load) renders the list once more
//: and detaches the row mid-scroll (CI 2026-12-12, link flow). Settle again and retry; the row must still be there.
async function scrollSettled(env, id) {
  for (let i = 0; ; i++) {
    const li = await settledRow(env, id);
    try { await li.scrollIntoViewIfNeeded({ timeout: 3000 }); return li; } catch (e) {
      if (i >= 2 || !/not attached|not stable/.test(String(e && e.message))) throw e;
    }
  }
}

//: Make a row's actions reachable. Desktop: click the card. Phone: the tap
//: opens the note as a page, whose actions are in the thumb bar.
async function openRow(env, id) {
  if (env.phone) {
    //: One page at a time: another note's page is put away first.
    const open = await env.page.$('.sheet-overlay[data-sheet="note"] .sheet-title, .sheet-overlay[data-sheet="note"] h2');
    if (open && !(await env.page.locator('.sheet-overlay[data-sheet="note"] .note-page-list > li').first().getAttribute('data-id').then((v) => v === String(id), () => false))) await closeNotePage(env);
    if (await env.page.$('.sheet-overlay[data-sheet="note"] .note-page-bar')) return;
    const li = await scrollSettled(env, id);
    //: What the page saw of the tap, for the day it opens nothing (CI 2026-12-26, link flow at 390, not seen again in six
    //: local runs): no event, a press on something else, or one of the list's own reasons to leave a tap alone.
    await env.js(() => {
      window.__dfTap = [];
      const mark = (e) => window.__dfTap.push(`${e.type} on ${e.target.tagName}.${e.target.className}`);
      for (const type of ['touchstart', 'touchcancel', 'click']) document.addEventListener(type, mark, { capture: true, once: true });
    });
    await li.locator('.entry-content').first().tap({ position: { x: 20, y: 8 } });
    await env.page.waitForSelector('.sheet-overlay[data-sheet="note"] .note-page-bar', { timeout: 4000 }).catch(async (error) => {
      const seen = await env.js((s) => ({
        events: window.__dfTap, row: document.querySelector(s)?.className ?? 'gone', selecting: selectMode, selected: String(getSelection()).slice(0, 60),
        known: allEntries.some((e) => document.querySelector(s)?.dataset.id === String(e.id)), sheets: [...document.querySelectorAll('.sheet-overlay')].map((o) => o.className),
      }), rowSel(id));
      throw new Error(`the tap on the row opened no note page: ${JSON.stringify(seen)} (${error.message.split('\n')[0]})`);
    });
    return;
  }
  const li = await scrollSettled(env, id);
  if (!(await li.locator('button[aria-label^="More actions"]').first().isVisible().catch(() => false))) {
    await li.locator('.entry-content').first().click({ position: { x: 20, y: 8 } });
    await env.wait(500);
  }
}

//: Where a note's own action buttons are: on its row, or in the phone page's bar.
const actionsOf = (env, id) => env.page.locator(env.phone ? '.sheet-overlay[data-sheet="note"] .note-page-bar' : rowSel(id));

flows.note = async (env) => {
  const text = `Deep flow note ${env.STAMP}${env.width} ${env.theme}`;
  const made = await createNote(env, text);
  env.at('find the new note in the list');
  await showNotesList(env);
  if (!(await env.page.isVisible(rowSel(made.id)))) throw new Error('new note is not in the list');
  await env.overflow('list with the new note');
  env.at('open the row and press Edit');
  await openRow(env, made.id);
  await actionsOf(env, made.id).locator('button[aria-label^="Edit this note"]').first().click();
  await env.wait(800);
  await env.overflow('edit form');
  env.at('type into the edit form');
  const edited = `${text} EDITED`;
  const surface = env.page.locator('#entry-list .note-edit-box ~ .cm-editor .cm-content, #entry-list li .cm-content').first();
  if (await surface.count()) {
    await surface.click();
    await env.page.keyboard.press('End');
    await env.page.keyboard.type(' EDITED');
  } else {
    await env.page.locator('#entry-edit-content').fill(edited);
  }
  await env.wait(400);
  //: Home inside the tags box moves the caret in the box (the notes list used to take
  //: it for "go to the first note" and move the focus away).
  env.at('Home in the tags box');
  const tagsBox = env.page.locator('#entry-list .note-edit-tag-input').first();
  await tagsBox.click();
  await env.page.keyboard.type('ab');
  await env.page.keyboard.press('Home');
  await env.page.keyboard.type('X');
  const tagsNow = await tagsBox.inputValue();
  if (!tagsNow.startsWith('Xab')) throw new Error(`Home in the tags box did not move the caret: ${JSON.stringify(tagsNow)}`);
  await tagsBox.fill('');
  env.at('Save changes');
  await env.page.locator('#entry-list button:has-text("Save changes")').first().click();
  await env.wait(1200);
  const after = await env.js(async (id) => (await apiJson(`/entries/${id}`)).content, made.id);
  if (!after.includes('EDITED')) throw new Error(`edit did not save: ${after.slice(0, 80)}`);
  env.at('Move to bin');
  // Delete: bin, then Undo from the toast restores it.
  await showNotesList(env);
  await rowMenu(env, made.id, 'Move to bin');
  await env.wait(900);
  //: A binned note answers 404 on its own route (the bin is read through the
  //: Library), so the 404 is the expected sign and the flow says so.
  env.expect(404, `/entries/${made.id}`);
  const live = (id) => env.js(async (i) => { const r = await fetch(`/entries/${i}`, { headers: { 'X-Auth-Token': authToken() } }); return r.status === 200; }, id);
  if (await live(made.id)) throw new Error('after Move to bin the note is still live');
  await env.overflow('after bin');
  env.at('Undo');
  await env.page.getByRole('button', { name: 'Undo' }).first().click();
  await env.wait(1200);
  if (!(await live(made.id))) throw new Error('Undo did not restore the note');
  // Bin it again, and bring it back from the Library's Bin.
  env.at('restore from the Library bin');
  await env.js(async (id) => { await api(`/entries/${id}`, { method: 'DELETE' }); }, made.id);
  await env.js(() => switchTab('library'));
  await env.wait(1200);
  //: The bin is a switch in the Filter menu ("Include the bin"), not a chip.
  //: Open the menu and tick it, then the binned note is in the grid.
  await env.page.locator('#tab-library summary', { hasText: 'Filter' }).first().click();
  if (!(await env.page.isChecked('#library-show-binned'))) await env.page.locator('label:has(#library-show-binned)').click();
  await env.wait(600);
  await env.page.locator('#tab-library summary', { hasText: 'Filter' }).first().click(); // close the menu
  await env.wait(500);
  await env.page.locator(`#tab-library button[aria-label^="Actions for ${text.slice(0, 30)}"]`).first().click();
  await env.page.locator('[role="menuitem"]:visible', { hasText: 'Restore' }).first().click();
  await env.wait(1200);
  if (!(await live(made.id))) throw new Error('Restore in the Library bin did not bring the note back');
  await env.overflow('library bin');
  // Clean up behind ourselves: gone for good, so nothing sits in the bin.
  await env.js(async (id) => { await api(`/entries/${id}`, { method: 'DELETE' }); await api(`/entries/${id}/purge`, { method: 'DELETE' }); }, made.id);
};

flows.private = async (env) => {
  const made = await fixtureNote(env, `Private flow ${env.STAMP}${env.width}${env.theme} secret text`);
  //: A backup that holds the note's readable text, so the offer to replace it always comes: in CI the day's own backup
  //: sometimes landed here, and the offer then stood over the list with nobody to answer it (#427).
  await env.js(() => apiJson('/backups', { method: 'POST' }));
  await showNotesList(env);
  env.at('Make private');
  await rowMenu(env, made.id, 'Make private', 'Manage'); // Manage holds who reads it since L-ui-modernisation-332
  await confirmYes(env);
  const offer = env.page.locator('.confirm-overlay', { hasText: 'Replace older backups?' });
  await offer.waitFor({ state: 'visible', timeout: 6000 });
  await offer.locator('button', { hasText: 'Cancel' }).click(); // the seeded notebook keeps its backups
  await env.wait(800);
  let now = await env.js(async (id) => (await apiJson(`/entries/${id}`)).is_private, made.id);
  if (!now) throw new Error('note is not private after Make private');
  await showNotesList(env);
  const chip = await env.page.locator(`${rowSel(made.id)} >> text=/^\\s*private/`).count();
  if (!chip) throw new Error('the row has no private chip');
  await env.overflow('a private row');
  env.at('Make readable');
  await rowMenu(env, made.id, 'Make readable', 'Manage');
  await env.wait(900);
  now = await env.js(async (id) => (await apiJson(`/entries/${id}`)).is_private, made.id);
  if (now) throw new Error('note is still private after Make readable');
  const text = await env.js(async (id) => (await apiJson(`/entries/${id}`)).content, made.id);
  if (!text.includes('secret text')) throw new Error(`the text did not survive the round trip: ${text.slice(0, 60)}`);
  await env.js(async (id) => { await api(`/entries/${id}`, { method: 'DELETE' }); await api(`/entries/${id}/purge`, { method: 'DELETE' }); }, made.id);
};

flows.link = async (env) => {
  const a = await fixtureNote(env, `Link flow A ${env.STAMP}${env.width}${env.theme}`);
  const b = await fixtureNote(env, `Link flow B ${env.STAMP}${env.width}${env.theme}`);
  await showNotesList(env);
  //: "Link to another" opens a note picker (L-ui-modernisation-328); the old two-step link mode is the Guide's only.
  env.at('Link to another on A, pick B in the picker');
  await rowMenu(env, a.id, 'Link to another', 'Connect');
  const dialog = env.page.locator('[role="dialog"][aria-label="Link to which note?"]');
  await dialog.locator('input[type="search"]').fill(`Link flow B ${env.STAMP}${env.width}${env.theme}`);
  await env.wait(600);
  await dialog.locator('[role="option"]').first().click();
  await env.wait(1200);
  const links = await env.js(async (id) => (await apiJson(`/entries/${id}`)).links.map((l) => l.entry_id), a.id);
  if (!links.includes(b.id)) throw new Error(`A is not linked to B: ${JSON.stringify(links)}`);
  await showNotesList(env);
  await env.overflow('linked rows');
  // A [[wiki link]] typed in a note makes a link too, and an aliased one draws its shown words.
  const c = await fixtureNote(env, `Link flow C ${env.STAMP}${env.width}${env.theme} points at [[Link flow B ${env.STAMP}${env.width}${env.theme}|the second one]]`);
  await showNotesList(env);
  const label = await env.js((id) => document.querySelector(`#entry-list > li[data-id="${id}"] .wiki-link`)?.textContent || null, c.id);
  if (label !== 'the second one') throw new Error(`an aliased [[A|B]] link draws "${label}", not "the second one"`);
  const cLinks = await env.js(async (id) => (await apiJson(`/entries/${id}`)).links.map((l) => l.entry_id), c.id);
  if (!cLinks.includes(b.id)) throw new Error('the [[wiki|alias]] link was not stored');
  for (const n of [a, b, c]) await env.js(async (id) => { await api(`/entries/${id}`, { method: 'DELETE' }); await api(`/entries/${id}/purge`, { method: 'DELETE' }); }, n.id);
};

//: Where graph nodes, and the middle of links, are on the screen, best first.
//: Read from the canvas's own state (`gcTab`, graph-canvas.js). The hit-test
//: functions are private to that file's closure (the surface ratchet), so the
//: flow does not call them: it clicks each candidate, as a person would, and
//: keeps the first that does what a click on a node or a link should.
const graphPoints = () => {
  const sw = renderGraphCanvas.sweep;
  const s = gcTab;
  const r = s.canvas.getBoundingClientRect();
  const t = s.transform || d3.zoomIdentity;
  const onScreen = ([x, y]) => x > r.left + 20 && x < r.right - 20 && y > r.top + 20 && y < r.bottom - 20;
  const screen = (x, y) => { const p = t.apply([x, y]); return [r.left + p[0], r.top + p[1]]; };
  const nodes = s.nodes.filter((n) => Number.isFinite(n.x) && onScreen(screen(n.x, n.y)) && (n.degree || 0) > 0)
    .sort((a, b) => (b.degree || 0) - (a.degree || 0)).slice(0, 12)
    .map((n) => { const [x, y] = screen(n.x, n.y); return { id: n.id, x, y, preview: n.preview }; });
  //: A drawn link's middle, and a spot either side of it: on the curve when links bow (graph-canvas.js `gcBowPoint` is
  //: its control point), or a click lands beside the line it was meant for. A spot a note claims is the note's (a finger's
  //: target round a dot is 20px, GC_SLOP_PX), so it is no spot for a link.
  const links = [];
  const curved = sw.curvedLinks(s);
  for (const e of s.edges) {
    if (e.kind !== 'link' || !e.source || !e.target || !Number.isFinite(e.source.x)) continue;
    const a = e.source; const b = e.target;
    const c = curved ? sw.bowPoint(a, b) : { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
    for (const f of [0.5, 0.35, 0.65]) {
      const on = (k) => (1 - f) ** 2 * a[k] + 2 * f * (1 - f) * c[k] + f * f * b[k];
      const sp = screen(on('x'), on('y'));
      if (onScreen(sp) && !sw.nodeAtWorld(on('x'), on('y'), s)) links.push({ x: sp[0], y: sp[1], a: a.id, b: b.id });
    }
  }
  return { nodes, links: links.slice(0, 60), total: s.nodes.length, edges: s.edges.length };
};

//: The points once the map stands still: a cold layout on a slow machine is still drifting at three seconds, and a spot
//: read then is empty by the time it is clicked. Still is every point within half a pixel between two reads.
async function stillPoints(env) {
  let pts = await env.js(graphPoints);
  let last = '';
  for (let i = 0; i < 100; i++) {
    await env.wait(400);
    const again = await env.js(graphPoints);
    const was = new Map(pts.nodes.map((n) => [n.id, n]));
    const still = again.nodes.length > 0 && again.nodes.every((n) => was.has(n.id) && Math.hypot(n.x - was.get(n.id).x, n.y - was.get(n.id).y) < 0.5);
    //: What moved last, for the log of a run that gives up: a drift, a list that keeps changing, or none on screen.
    const far = again.nodes.map((n) => (was.has(n.id) ? Math.hypot(n.x - was.get(n.id).x, n.y - was.get(n.id).y) : null));
    last = `${again.nodes.length} of ${again.total} on screen, ${far.filter((d) => d === null).length} new, furthest ${Math.max(0, ...far).toFixed(1)}px`;
    pts = again;
    if (still) return pts;
  }
  const at = await env.js(() => { const s = gcTab; const t = s.transform || {}; return `alpha ${s.simulation?.alpha?.()}, zoom ${t.k}, ${s.canvas.clientWidth}x${s.canvas.clientHeight}`; }).catch((e) => String(e).slice(0, 80));
  throw new Error(`the graph was still moving after 40s: ${last}; ${at}`);
}

flows.graph = async (env) => {
  await env.js(() => switchTab('graph'));
  env.at('wait for the graph to draw');
  const ready = await until(env, () => typeof gcTab !== 'undefined' && gcTab.nodes && gcTab.nodes.length > 5 && gcTab.canvas.width > 0, null, 15000);
  if (!ready) throw new Error('the graph never drew nodes');
  await env.wait(3000); // let the layout settle
  await env.overflow('graph');
  let pts = await stillPoints(env);
  if (!pts.nodes.length) throw new Error(`no node on screen among ${pts.total}`);
  env.at('click a node');
  let popup = null;
  for (const n of pts.nodes) {
    await env.page.mouse.click(n.x, n.y);
    await env.wait(700);
    popup = await env.js(() => typeof graphPopupId !== 'undefined' ? graphPopupId : null);
    if (popup != null) break;
  }
  if (popup == null) throw new Error(`clicking ${pts.nodes.length} nodes (${pts.nodes[0].preview} first) opened no popup`);
  await env.overflow('node popup');
  await env.page.keyboard.press('Escape');
  await env.wait(500);
  pts = await stillPoints(env);
  if (!pts.links.length) throw new Error(`no link middle on screen among ${pts.edges} edges`);
  env.at('click a link');
  let peek = false;
  let tried = 0;
  for (const l of pts.links) {
    tried++;
    await env.page.mouse.click(l.x, l.y);
    await env.wait(500);
    if (await env.page.$('#graph-link-peek')) { peek = true; break; }
    await env.page.keyboard.press('Escape');
  }
  if (!peek) throw new Error(`clicking ${pts.links.length} link spots opened no peek`);
  if (tried > 3) throw new Error(`a link's own line took ${tried} clicks to open its peek`);
  await env.overflow('link peek');
  await env.page.keyboard.press('Escape');
  await env.wait(300);
};

//: Library > Boards & maps, then open the board called `title`.
async function openBoardByTitle(env, title) {
  await env.js(() => switchTab('library'));
  await env.wait(900);
  await env.js(() => document.querySelector('#library-subtabs [data-target="library-view-whiteboard"]')?.click());
  await env.wait(1500);
  await env.page.locator('#library-view-whiteboard').getByText(title, { exact: true }).first().click();
  await env.page.waitForSelector('#wb-back-to-boards', { state: 'visible', timeout: 8000 });
  await env.wait(1500);
}

const boardId = (env, title) => env.js(async (t) => (await apiJson('/whiteboard/boards')).find((b) => b.title === t)?.id, title);

flows.mindmap = async (env) => {
  const id = await boardId(env, 'Bubble tea');
  if (!id) throw new Error('the seeded map is missing (run deepflows-seed.js)');
  const flat = (i) => env.js(async (b) => {
    const out = [];
    const walk = (list) => { for (const n of list || []) { out.push(n); walk(n.children); } };
    walk((await apiJson(`/whiteboard/boards/${b}/tree`)).roots);
    return out.map((n) => ({ id: n.id, text: n.text }));
  }, i);
  const count = async () => (await flat(id)).length;
  const before = await count();
  env.at('open the map');
  await openBoardByTitle(env, 'Bubble tea');
  await env.overflow('map open');
  env.at('select the root topic');
  await env.page.locator('.wb-map-node, [data-map-node], .wb-card').filter({ hasText: /^Bubble tea/ }).first().click({ position: { x: 20, y: 10 } });
  await env.wait(700);
  env.at('Add a child topic');
  const add = env.page.locator('button[aria-label="Add a child topic"]:visible').first();
  await add.click();
  await env.wait(700);
  //: Home and the arrows belong to the text while a topic is being typed, not to the map.
  //: Short, so it stays on one visual line: Home goes to the start of the
  //: visual line, and a long stamp wraps in a narrow topic.
  await env.page.keyboard.type('opic');
  await env.page.keyboard.press('Home');
  await env.page.keyboard.type('T');
  await env.page.keyboard.press('End');
  await env.page.keyboard.type(` ${env.STAMP}${env.width}${env.theme}`);
  //: Enter is a new line in a name (the owner, 2026-10-10); Escape keeps it.
  await env.page.keyboard.press('Escape');
  await env.wait(1500);
  const after = await count();
  if (after !== before + 1) throw new Error(`the map has ${after} topics, wanted ${before + 1}`);
  const typed = (await flat(id)).find((n) => /^T?opic df/.test(n.text || ''));
  if (!typed || !(typed.text || '').startsWith(`Topic ${env.STAMP}`)) throw new Error(`Home inside a topic's text did not move the caret: the topic reads ${JSON.stringify(typed && typed.text)}`);
  await env.overflow('after adding a topic');
  // Leave the map as found.
  const added = (await flat(id)).filter((n) => /^Topic df/.test(n.text || '')).map((n) => n.id);
  for (const nid of added) await env.js(async (n) => { await api(`/whiteboard/objects/${n}`, { method: 'DELETE' }); }, nid);
  await env.js(() => document.getElementById('wb-back-to-boards')?.click());
  await env.wait(500);
};

flows.whiteboard = async (env) => {
  const id = await boardId(env, 'Launch plan');
  if (!id) throw new Error('the seeded board is missing (run deepflows-seed.js)');
  const objects = (i) => env.js(async (b) => (await apiJson(`/whiteboard/?board_id=${b}`)).objects.map((o) => ({ id: o.id, kind: o.kind, data: o.data })), i);
  //: A sticky an earlier, failed run left on the board goes first.
  for (const stray of (await objects(id)).filter((o) => /S?ticky df\d/.test(JSON.stringify(o.data)))) {
    await env.js(async (n) => { await api(`/whiteboard/objects/${n}`, { method: 'DELETE' }); }, stray.id);
  }
  const before = await objects(id);
  env.at('open the board');
  await openBoardByTitle(env, 'Launch plan');
  await env.overflow('board open');
  env.at('Insert > Sticky note');
  await env.page.locator('button[title="Add something to the board"]:visible').first().click();
  await env.page.locator('[role="menuitem"]:visible', { hasText: 'Sticky note' }).first().click();
  await env.wait(400);
  const stage = await env.page.locator('#wb-stage, #whiteboard-stage, .wb-stage, #wb-canvas').first().boundingBox().catch(() => null);
  const x = stage ? stage.x + stage.width * 0.55 : env.width * 0.55;
  const y = stage ? stage.y + stage.height * 0.5 : 400;
  env.at('click the canvas to drop the sticky');
  await env.page.mouse.click(x, y);
  await env.wait(700);
  await env.page.keyboard.type(`ticky ${env.STAMP}${env.width}${env.theme}`);
  //: Ctrl+Home, not Home: the text wraps in a sticky, and Home is the start of the line shown.
  await env.page.keyboard.press('Control+Home');
  await env.page.keyboard.type('S');
  await env.page.keyboard.press('Escape');
  await env.wait(1500);
  const after = await objects(id);
  const made = after.filter((o) => !before.some((b) => b.id === o.id));
  if (made.length !== 1) throw new Error(`wanted one new object, found ${made.length}: ${JSON.stringify(made).slice(0, 160)}`);
  if (!JSON.stringify(made[0].data).includes(`Sticky ${env.STAMP}`)) throw new Error(`the sticky holds no text: ${JSON.stringify(made[0]).slice(0, 160)}`);
  await env.overflow('sticky placed');
  for (const o of made) await env.js(async (n) => { await api(`/whiteboard/objects/${n}`, { method: 'DELETE' }); }, o.id);
  await env.js(() => document.getElementById('wb-back-to-boards')?.click());
  await env.wait(500);
};

flows.document = async (env) => {
  const original = '# Trip plan\n\nFlights, hotel and a list of places to see.';
  const doc = await env.js(async () => (await apiJson('/documents')).find((d) => d.title === 'Trip plan'));
  if (!doc) throw new Error('the seeded document is missing (run deepflows-seed.js)');
  const restore = () => env.js(async ([id, text]) => { await api(`/documents/${id}`, { method: 'PUT', body: JSON.stringify({ title: 'Trip plan', content: text }) }); }, [doc.id, original]);
  const content = () => env.js(async (id) => (await apiJson(`/documents/${id}`)).content, doc.id);
  try {
    env.at('open the document');
    await env.js(() => switchTab('library'));
    await env.wait(900);
    await env.js(() => document.querySelector('#library-subtabs [data-target="library-view-docs"]')?.click());
    await env.wait(1500);
    //: The row's title: its small page (L-documents-54) prints the heading too, 7px tall, and was first.
    await env.page.locator('#library-view-docs .doc-list-title').getByText('Trip plan', { exact: true }).first().click();
    //: A phone opens a document to read it; Edit is one press away.
    await env.page.waitForSelector('#doc-back', { state: 'visible', timeout: 8000 });
    await env.wait(1000);
    if (!(await env.page.isVisible('#tab-documents .cm-content'))) {
      await env.page.locator('button[title="Edit the document"]:visible').first().click();
    }
    await env.page.waitForSelector('#tab-documents .cm-content', { state: 'visible', timeout: 8000 });
    await env.wait(800);
    await env.overflow('document open');
    env.at('type into the document');
    await env.page.locator('#tab-documents .cm-content').first().click();
    await env.page.keyboard.press('Control+End');
    await env.page.keyboard.type(` Typed ${env.STAMP}${env.width}${env.theme}. See [[Alpha project|the alpha note]] for more.`);
    env.at('add a properties block');
    await env.page.keyboard.press('Control+Home');
    await env.page.keyboard.type('---\nstatus: draft\n---\n');
    await env.page.waitForSelector('.doc-props input.doc-prop-input', { state: 'visible', timeout: 5000 });
    await env.overflow('properties panel');
    env.at('set the property');
    const field = env.page.locator('.doc-props input.doc-prop-input:not(.doc-prop-new-input)').first();
    await field.fill('done');
    await field.press('Enter');
    await env.wait(2500); // autosave
    const text = await content();
    if (!/status:\s*done/.test(text)) throw new Error(`the property did not reach the file: ${JSON.stringify(text.slice(0, 60))}`);
    if (!text.includes(`Typed ${env.STAMP}${env.width}${env.theme}.`)) throw new Error('typed text did not save');
    //: An aliased [[A|B]] link draws B in the live view (the caret is off its
    //: line, so the brackets and target are hidden) and in the Read view.
    env.at('the [[A|B]] link in the live view');
    await env.page.locator('#tab-documents .cm-content').first().click();
    await env.page.keyboard.press('Control+Home');
    await env.page.keyboard.press('Control+Home');
    await env.wait(400);
    const live = await env.js(() => [...document.querySelectorAll('#tab-documents .cm-md-wiki')].map((e) => e.textContent));
    if (!live.includes('the alpha note')) throw new Error(`the live view draws the aliased link as ${JSON.stringify(live)}`);
    env.at('the [[A|B]] link in the Read view');
    await env.page.locator('button[aria-description^="The finished document on its own"]:visible').first().click();
    await env.wait(800);
    const read = await env.js(() => [...document.querySelectorAll('#tab-documents .wiki-link')].map((e) => e.textContent));
    if (!read.includes('the alpha note')) throw new Error(`the Read view draws the aliased link as ${JSON.stringify(read)}`);
    await env.overflow('document read view');
    // Back to the list through the document's own back button.
    await env.js(() => document.getElementById('doc-back')?.click());
    await env.wait(600);
  } finally {
    await restore();
  }
};

//: No model is connected in the sandbox, so the answer is the graceful one: the
//: notes' own words and a way to connect a model, never an error.
flows.ask = async (env) => {
  await env.js(() => switchTab('notes'));
  await env.wait(600);
  await env.js(() => document.querySelector('[data-section="ask"]')?.click());
  await env.wait(900);
  env.at('type the question');
  await env.page.fill('#question', 'What is in Alpha project?');
  await env.page.press('#question', 'Enter');
  env.at('wait for the answer');
  const answer = await until(env, () => {
    const t = document.querySelector('#ai-answer')?.innerText || '';
    return t.trim().length > 30 && !/Searching your notes|Stargazing/.test(t) ? t : null;
  }, null, 20000);
  if (!answer) throw new Error('no answer was drawn');
  //: With no model the composer answers from the notes' own sentences (it no
  //: longer announces the missing model in the answer itself).
  if (!/Alpha project|Body text|no model|isn.t running|not running|not connected/i.test(answer)) throw new Error(`the no-model answer neither quotes the note nor says why: ${answer.slice(0, 120)}`);
  if (/error|traceback|undefined|\[object/i.test(answer)) throw new Error(`the answer carries a raw error: ${answer.slice(0, 160)}`);
  await env.overflow('ask answer');
  const connect = await env.page.locator('button:has-text("Connect a model")').count();
  if (!connect) throw new Error('the no-model state offers no way to connect one');
};

flows.notifications = async (env) => {
  const k = `${env.STAMP}${env.width}${env.theme}`;
  await env.js(([key]) => {
    recordNotification({ kind: 'job', title: `Sweep one ${key}`, detail: 'first', key: `sweep:${key}:1` });
    recordNotification({ kind: 'job', title: `Sweep two ${key}`, detail: 'second', key: `sweep:${key}:2` });
  }, [k]);
  env.at('open the bell');
  await env.page.locator('#notif-btn').click();
  await env.page.waitForSelector('#notif-panel:not(.hidden)', { timeout: 4000 });
  await env.wait(500);
  const rows = () => env.js((key) => [...document.querySelectorAll('#notif-list > li')].filter((li) => li.textContent.includes(key)).length, k);
  //: The panel paints on the next frame after the bell opens it: a loaded machine is slower than the fixed wait.
  for (let i = 0; i < 16 && (await rows()) !== 2; i++) await env.wait(250);
  if ((await rows()) !== 2) throw new Error(`the panel shows ${await rows()} of the 2 notifications`);
  await env.overflow('notifications panel');
  env.at('remove one');
  //: The row's remove button is revealed by pointing at the row (always there on touch).
  await env.page.locator(`#notif-list > li:has-text("Sweep one ${k}")`).hover();
  await env.page.locator(`#notif-panel button[aria-label="Remove: Sweep one ${k}"]`).click();
  await env.wait(500);
  if ((await rows()) !== 1) throw new Error('Remove did not take the row out');
  const stored = await env.js((key) => storedNotifications().filter((n) => String(n.title).includes(key)).map((n) => n.title), k);
  if (stored.length !== 1 || !stored[0].includes('two')) throw new Error(`the wrong one is left in storage: ${JSON.stringify(stored)}`);
  env.at('mark the other read');
  await env.page.locator(`#notif-list > li:has-text("${k}")`).first().hover();
  await env.page.locator(`#notif-list > li:has-text("${k}") button.notif-read-toggle`).first().click();
  await env.wait(400);
  env.at('close the panel');
  await env.page.locator('#notif-close').click();
  await env.wait(400);
  if (await env.page.isVisible('#notif-panel')) throw new Error('the panel did not close');
  //: notifications.js is wrapped (L-world-class-921), so its dismiss is not a global: the run's rows go by the store.
  await env.js((key) => prefs.set(NOTIFICATIONS_KEY, JSON.stringify(storedNotifications().filter((x) => !String(x.title).includes(key)))), k);
};

//: The dashboard on a notebook with properties and private notes: every widget
//: draws, none prints a `---` block as a note's words.
flows.dashboard = async (env) => {
  await env.js(() => switchTab('dashboard'));
  await env.wait(3500);
  const bad = await env.js(() => [...document.querySelectorAll('#tab-dashboard .dash-list-text, #tab-dashboard .random-note, #tab-dashboard .dash-list li')]
    .map((e) => e.innerText.trim()).filter((t) => /^---|status: active|priority: \d+/.test(t)).slice(0, 2));
  if (bad.length) throw new Error(`the dashboard prints a properties block as words: ${JSON.stringify(bad).slice(0, 160)}`);
  await env.overflow('dashboard');
};

//: A full reload, then back in the way `lib.js` boots: the lock field when the
//: app asks, otherwise straight to the app.
async function reloadApp(env) {
  await env.page.reload({ waitUntil: 'domcontentloaded' });
  const way = await (await env.page.waitForFunction(() => {
    const field = document.getElementById('lock-password');
    const overlay = document.getElementById('lock-overlay');
    const splash = document.getElementById('boot-splash');
    if (field && overlay && !overlay.classList.contains('hidden') && field.offsetParent !== null) return 'lock';
    const settled = !splash || splash.classList.contains('hidden');
    if (settled && overlay && overlay.classList.contains('hidden') && localStorage.getItem('token')) return 'app';
    return false;
  }, null, { timeout: 20000, polling: 100 })).jsonValue();
  if (way === 'lock') {
    await env.page.fill('#lock-password', 'testpassword123');
    await env.page.click('#lock-submit');
  }
  await env.wait(2500);
  await env.js(() => { const o = document.getElementById('onboarding-overlay'); if (o) o.classList.add('hidden'); });
}

//: Settings sections, in nav order, from the nav itself.
const settingsSections = (env) => env.js(() => [...document.querySelectorAll('#settings-nav button[data-section]')].map((b) => b.dataset.section));

//: Every press of a switch raises a toast, and a phone stacks them into a "+N more"
//: button over the middle of Settings: put them away before looking for a switch under them.
//: No wait for the leave animation: `dismissToast` marks the card `.is-leaving`, which is
//: `pointer-events: none` at once (01-forms-settings.css), so a press goes through it straight away.
//: The 500 ms this waited per call, twice a switch, put 390 dark settings at 294 s of the 300 s
//: shard deadline (CI, deepflows SHARD=7 on #289).
async function clearToasts(env) {
  await env.js(() => document.querySelectorAll('.toast').forEach((t) => dismissToast(t)));
}

//: Go to a section the way the screen offers it: the nav on a desktop, the
//: "Jump to a settings section" menu on a phone.
async function goSettings(env, name) {
  if (env.phone) await env.page.selectOption('#settings-jump', name);
  else {
    try { await env.page.locator(`#settings-nav button[data-section="${name}"]`).click(); } catch (e) {
      const state = await env.js((n) => { const b = document.querySelector(`#settings-nav button[data-section="${n}"]`); const r = b && b.getBoundingClientRect(); return b ? { w: r.width, h: r.height, hidden: b.hidden, cls: b.className, parent: b.parentElement.className } : null; }, name);
      throw new Error(`cannot press the ${name} section in the nav: ${JSON.stringify(state)} ${String(e.message).split('\n')[0]}`);
    }
  }
  await env.wait(450);
  //: Packages draws its rows from the server and then hides the controls of
  //: what is not installed (the voice options): before that, the raw HTML is
  //: on screen, and a switch read or pressed then is not the real one.
  if (name === 'extras' && !(await until(env, () => document.querySelector('#settings-modal .extras-row') !== null, null, 10000))) throw new Error('the Packages list never drew');
  //: A section that loads its values from the server (Profile, General) shows
  //: the form's defaults until the answer lands. Wait until what the switches
  //: say stops changing, or a run reads defaults as the notebook's own state
  //: (it did, and left three preferences switched on).
  let last = null;
  for (let tries = 0; tries < 10; tries++) {
    const now = JSON.stringify((await switchesHere(env)).map((s) => [s.i, s.on]));
    if (now === last) break;
    last = now;
    await env.wait(350);
  }
}

//: A section the nav does not show cannot be pressed (a pane hidden or folded away after a reload).
const sectionShown = (env, name) => env.js((n) => { const b = document.querySelector(`#settings-nav button[data-section="${n}"]`); return Boolean(b && b.offsetParent); }, name);

async function openSettingsByGear(env) {
  await env.reset();
  if (env.phone) await env.js(() => openSettingsModal());
  else await env.page.click('#settings-btn');
  await env.page.waitForSelector('#settings-modal:not(.hidden)', { timeout: 5000 });
  await env.wait(700);
}

//: What the sweep leaves alone, and why: turning these changes how the app is
//: reached or what it does to the machine, not how it looks or behaves for the
//: person at the screen.
//: Simple mode hides the Graph, Timeline and Reminders tabs, so a run that turned it on could not reach them;
//: tests/test_usage_ledger.py covers it.
//: `#mcp-client-*` are the Make a link form's fields, read once when the link is made and cleared after:
//: not a saved preference, so a reload resets them by design.
//: `design-toggle` reads the page again in the other design, so the switches after it are gone (L row: a flow of its own).
const SETTINGS_SKIP = /pref-simple-mode|design-toggle|mcp-client-|password when the app opens|other devices on this network|newer version|Update automatically|newest changes|SearXNG|autonomous optimization/i;

//: Every switch visible in the current section: its index, label and state.
//: With `want` ({ label, nth }), the element of that switch instead, found in the
//: same page call that lists them, so nothing drawn in between can move it (L-general-74).
function switchesInPage(want) {
  const found = [...document.querySelectorAll('#settings-modal input[type="checkbox"]')]
  .map((c, i) => ({ c, i }))
  .filter(({ c }) => {
    if (c.disabled) return false;
    //: A row's selection tick (Extras' `.select-check`, settings-packages.js) picks rows for the
    //: bar's actions; it is not a preference and is not meant to outlive a reload.
    if (c.classList.contains('select-check')) return false;
    //: The model bench's picks choose which models one test run compares; each opening picks the
    //: first three again (renderModelBench), so they are not kept either. They show only while the
    //: learning switch "Model bench" is on, which a later section turns off: a fresh notebook then
    //: failed the put-back ("cannot find llama3.2:latest in models", 2 of 2 locally, base too).
    if (c.closest('#bench-models')) return false;
    const label = c.closest('label') || c;
    //: Reachable the way a person reaches it: it has a box, and what is at its
    //: middle is it (a switch in a closed fold, or under another panel, is not).
    //: 'center', not 'center': a row scrolled in from above lands under the section's sticky heading and fails the hit test below. // not 'nearest': a row at the edge sits under the sticky tools filter or the phone header
    label.scrollIntoView({ block: 'center' });
    const r = label.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return false;
    const hit = document.elementFromPoint(r.x + Math.min(r.width / 2, 120), r.y + r.height / 2);
    return Boolean(hit && label.contains(hit));
  })
  .map(({ c, i }) => ({
    c,
    i,
    id: c.id || '',
    label: ((c.closest('label') || c.parentElement).textContent || '').trim().replace(/\s+/g, ' ').replace(/ \(\d+ [a-z ]+\)$/, '').slice(0, 70), // a count in the words ("(3 hidden)") moves with the state
    on: c.checked,
  }))
  //: `i` is the index among every checkbox in the modal, and it moves when a
  //: list elsewhere (the tools, the skills) has or has not drawn yet: after a
  //: reload it is not the number it was. A switch is found again by its words
  //: and which of the same words it is in its section (`nth`).
  .map((sw, k, all) => ({ ...sw, nth: all.slice(0, k).filter((o) => o.label === sw.label).length }));
  if (!want) return found.map(({ c, ...sw }) => sw);
  const sw = found.filter((x) => x.label === want.label)[want.nth];
  return sw ? (sw.c.closest('label') || sw.c) : null;
}
const switchesHere = (env) => env.js(switchesInPage, null);

//: The switch a `toggled` record means, in a fresh listing.
//: A label may carry a live count ("Hide models too big for this computer (3 hidden)",
//: settings-models.js) that the press itself changes: compare without it.
const bareLabel = (s) => s.replace(/\s*\([^()]*\)\s*$/, '');
const findSw = (here, t) => here.filter((x) => bareLabel(x.label) === bareLabel(t.label))[t.nth];
//: A list drawn from the server (the tools, the skills) can still be empty when the section's
//: switches first read as settled: look again for up to three seconds before calling it gone.
async function findSwSoon(env, t, here) {
  for (let tries = 0; tries < 6; tries++) {
    const sw = findSw(here || (await switchesHere(env)), t);
    if (sw) return sw;
    here = null;
    await env.wait(500);
  }
  return null;
}

//: A switch that saves to the server raises its toast once the save lands, and under load that is
//: later than any fixed wait: a press made while a save is pending meets the toast mid-click (CI on
//: #246, 390 dark: "Hide the No model connected notices" read unchanged after "Keep Atlas on this
//: machine", whose PUT then toast). So each press waits for the page's writes to land, counted at
//: `fetch` (only writes: the status polls are GETs), then clears what they raised. The count is
//: installed before every press (a reload drops it), so the press's own write is counted.
async function countWrites(env) {
  await env.js(() => {
    if (window.__dfWrites != null) return;
    window.__dfWrites = 0;
    const send = window.fetch;
    window.fetch = function (input, init) {
      const method = String((init && init.method) || (input && input.method) || 'GET').toUpperCase();
      if (method === 'GET' || method === 'HEAD') return send.apply(this, arguments);
      window.__dfWrites++;
      //: Counted down in a later task, not in the answer's own: the app reads the body and raises its
      //: toast in microtasks that run before it, so a zero means the save's toast is already on the page
      //: (deepflows SHARD=7, 390 dark: "Keep Atlas on this machine" raised its toast after the count
      //: reached zero and the toast took the next press).
      return send.apply(this, arguments).finally(() => setTimeout(() => { window.__dfWrites--; }, 0));
    };
  });
}

async function settleSaves(env) {
  await env.page.waitForFunction(() => window.__dfWrites === 0, null, { timeout: 8000, polling: 50 }).catch(() => {});
  //: The count above reaches zero after the toast is raised; one frame lets it draw.
  await env.js(() => new Promise((done) => requestAnimationFrame(() => done())));
  if (env.phone && await env.page.locator('.toast').count()) await clearToasts(env);
}

//: Presses a switch found by `switchesHere`: by its id, or without one by its words
//: and `nth`, found in the same page call that takes its handle. An index from an
//: earlier call is stale once a list above it draws (Models' gated controls, deepflows
//: SHARD=7), and pressing it then presses the next switch (L-general-74).
async function clickSwitch(env, sw) {
  const handle = sw.id
    ? await env.page.evaluateHandle((id) => { const c = document.getElementById(id); return c && (c.closest('label') || c); }, sw.id)
    : await env.page.evaluateHandle(switchesInPage, { label: sw.label, nth: sw.nth });
  const el = handle.asElement();
  if (!el) throw new Error(`"${sw.label.slice(0, 40)}" is not on screen to press`);
  await countWrites(env);
  //: CI only (L-general-788, 1440 dark): the click met #settings-modal itself, the switch's middle not yet
  //: the hit target (the pane still settling after a section change). Wait for what the click needs, the
  //: label under its own middle, not for a timeout; a miss names what is there.
  //: The words' middle, as a person presses a row; where a label's own '?' stands there, the switch itself. What
  //: covers the row covers both.
  const reach = () => el.evaluate((n) => {
    n.scrollIntoView({ block: 'center' });
    const r = n.getBoundingClientRect();
    const b = (n.querySelector('input') || n).getBoundingClientRect();
    const spots = [[Math.min(r.width / 2, 120), r.height / 2], [b.x + b.width / 2 - r.x, b.y + b.height / 2 - r.y]];
    return spots.find(([x, y]) => {
      const hit = document.elementFromPoint(r.x + x, r.y + y);
      return hit && n.contains(hit) && !hit.closest('button, a');
    }) || null;
  });
  let reached = null;
  for (let tries = 0; tries < 30 && !reached; tries++) {
    reached = await reach();
    if (!reached) await env.wait(100);
  }
  if (!reached) {
    const at = await el.evaluate((n) => { const r = n.getBoundingClientRect(); const h = document.elementFromPoint(r.x + Math.min(r.width / 2, 120), r.y + r.height / 2); return h ? `${h.tagName}#${h.id}.${String(h.className).slice(0, 40)}` : 'nothing'; });
    throw new Error(`"${sw.label.slice(0, 40)}" is covered by ${at} for 3 s`);
  }
  //: Press the very point that was checked, not the box's middle.
  await el.click({ timeout: 4000, position: { x: reached[0], y: reached[1] } });
}

//: Press back every switch the run pressed (`toggled`: { section, i, id, label, was }).
const putBackMisses = [];
const putBackSkips = [];
//: Last pressed, first put back: a switch that turns another off or greys it out (a tool
//: another tool needs) is undone before the one it held.
async function putBack(env, sections, toggled) {
  for (const section of [...sections].reverse()) {
    const mine = toggled.filter((t) => t.section === section).reverse();
    if (!mine.length) continue;
    await goSettings(env, section);
    for (const t of mine) {
      //: A master switch put back redraws its list a moment later (the tools list
      //: is disabled while "use tools" is off): wait for the switch to be there.
      let sw = null;
      for (let tries = 0; tries < 12 && !sw; tries++) {
        sw = findSw(await switchesHere(env), t);
        if (!sw) { await clearToasts(env); await env.wait(250); }
      }
      if (!sw) throw new Error(`cannot find "${t.label.slice(0, 40)}" in ${section} to put it back; in ${section} now: ${JSON.stringify((await switchesHere(env)).map((x) => x.label.slice(0, 25)))}; pressed here: ${JSON.stringify(mine.map((x) => x.label.slice(0, 25)))}`);
      if (sw.on !== t.was) {
        //: The toast a server-saved switch raises lands about 350 ms after its press, over the next
        //: switch at 390: the toggle pass clears it before and after each press, and so must this one
        //: (CI 390 dark: "Echo cancellation pressed from false to false", the press taken by a toast).
        //: Only a phone: wider, the toast sits clear of the switches, and the 1.3 s a press this
        //: cost put 1440 dark past the 300 s shard deadline (CI, deepflows SHARD=3, 293 s).
        if (env.phone && await env.page.locator('.toast').count()) await clearToasts(env);
        await clickSwitch(env, sw);
        await env.wait(120);
        //: What the press did to the box, as the press left it: a miss names itself in the failure line (L-general-74).
        const after = await env.js((id) => (id ? { box: document.getElementById(id)?.checked, at: Math.round(performance.now()) } : null), t.id || null);
        if (after && after.box !== t.was) putBackMisses.push(`${t.label.slice(0, 20)} pressed from ${sw.on} to ${after.box}@${after.at}`);
        await settleSaves(env);
      } else {
        putBackSkips.push(`${t.label.slice(0, 20)} read ${sw.on}`);
      }
    }
  }
}

//: A failed run still puts the notebook back as it found it.
flows.settings = async (env) => {
  const toggled = [];
  //: The web search card asks for the SearXNG status, which answers 503 ("Still checking Docker") while its
  //: Docker probe takes longer than its 250ms budget: designed and pinned (test_model_deadline_1029), read silently.
  env.expect(503, '/websearch/searxng/status');
  //: Every write to a kept-on-this-device switch is logged (key, value, ms since load, kept across
  //: reloads in sessionStorage), so a switch that reads wrong names the write that left it so.
  await env.page.addInitScript(() => {
    const keep = /^(mic|captionsKeepAudio|searchSuggest$)/;
    const put = Storage.prototype.setItem;
    Storage.prototype.setItem = function (k, v) {
      if (this === window.localStorage && keep.test(k)) {
        try {
          const log = JSON.parse(sessionStorage.getItem('__prefLog') || '[]');
          log.push(`${k}=${v}@${Math.round(performance.now())}`);
          sessionStorage.setItem('__prefLog', JSON.stringify(log.slice(-40)));
        } catch (e) { /* the log is a diagnostic only */ }
      }
      return put.call(this, k, v);
    };
  });
  //: Web search asks whether Docker is up through a probe with a 0.25 s budget and
  //: answers 503 "Still checking" on the first slow one (routes_websearch.py,
  //: STATUS_BUDGET); every caller treats that as "no answer yet".
  try {
    await settingsBody(env, toggled);
  } catch (e) {
    try {
      await openSettingsByGear(env);
      await putBack(env, await settingsSections(env), toggled);
      await env.wait(2000);
    } catch (again) { /* the first failure is the one worth reading */ }
    throw e;
  }
};

async function settingsBody(env, toggled) {
  await openSettingsByGear(env);
  const sections = await settingsSections(env);
  const skipped = [];
  env.at('toggle every switch');
  for (const section of sections) {
    await goSettings(env, section);
    //: A fold's heading row holds its words, chevron and '?' (nothing sticking out of the summary).
    //: A lone first section's head is clipped on purpose (`fold-echo`): not a row until a keyboard reaches it.
    const spill = await env.js(() => [...document.querySelectorAll('#settings-modal summary')].filter((s) => s.offsetParent && !s.matches('details.fold-echo[open] > summary:not(:focus-visible)')).map((s) => {
      const sr = s.getBoundingClientRect();
      const worst = [...s.querySelectorAll('*')].filter((e) => e.offsetParent).reduce((m, e) => { const r = e.getBoundingClientRect(); return Math.max(m, r.bottom - sr.bottom, sr.top - r.top); }, 0);
      return { text: s.textContent.trim().replace(/\s+/g, ' ').slice(0, 40), spill: Math.round(worst) };
    }).filter((x) => x.spill > 2));
    for (const s of spill) env.report(`settings ${section}: the fold "${s.text}" has content ${s.spill}px outside its heading row`);
    const here = await switchesHere(env);
    for (const sw of here) {
      //: Extras are installs (a package, a model download), not preferences: pressing one runs it, and it reads back from the machine.
      if (section === 'extras' || SETTINGS_SKIP.test(`${sw.id} ${sw.label}`)) { skipped.push(`${section}: ${sw.label.slice(0, 40)}`); continue; }
      //: An earlier switch can switch this one off ("Pause all learning").
      if (!(await switchesHere(env)).some((x) => (sw.id ? x.id === sw.id : x.i === sw.i))) { skipped.push(`${section}: ${sw.label.slice(0, 40)} (turned off by another)`); continue; }
      //: The toast an earlier press raised sits over the next switch at 390 ("Keep Atlas on this
      await settleSaves(env);
      //: machine" says so in two lines): the press lands on the toast (deepflows SHARD=7, measured hit
      //: `toast` at 194,722). A person waits for it to go; the run puts it away, before and after each press.
      //: Only a phone: wider, the toast sits clear of the switches, and the 1.3 s a press costs put
      //: 1440 dark at 293 s of the 300 s shard deadline (CI, deepflows SHARD=3).
      if (env.phone && await env.page.locator('.toast').count()) await clearToasts(env);
      try { await clickSwitch(env, sw); } catch (e) { throw new Error(`could not press "${sw.label}" in ${section}: ${String(e.message).split('\n')[0]}`); }
      await env.wait(150);
      //: A switch that asks first (a dialog) is answered No: it is not a plain preference.
      const asked = await env.page.locator('.confirm-overlay:visible').count();
      if (asked) {
        await env.page.locator('.confirm-overlay .confirm-actions button:has-text("Cancel")').first().click();
        await env.wait(300);
        skipped.push(`${section}: ${sw.label.slice(0, 40)} (asks first)`);
        continue;
      }
      //: Read back by its id (by its words without one): `i` moves when a press redraws a list above it
      //: (Models' gated controls), and the switch then at that index is another (deepflows SHARD=7, 390 dark).
      const now = sw.id
        ? { on: await env.js((id) => document.getElementById(id)?.checked, sw.id) }
        : findSw(await switchesHere(env), sw);
      if (!now || now.on === sw.on) throw new Error(`pressing "${sw.label}" in ${section} did not change it (was ${sw.on}, now ${now && now.on}; pressed so far here: ${JSON.stringify(toggled.filter((t) => t.section === section).map((t) => t.label.slice(0, 25)))})`);
      toggled.push({ section, i: sw.i, id: sw.id, label: sw.label, nth: sw.nth, was: sw.on });
      //: A switch that saves to the server says so in a toast once the save lands, after the read-back above.
      await settleSaves(env);
    }
  }
  await env.overflow('settings after toggling');
  env.at('reload and read them back');
  await env.wait(2500); // the autosave is debounced
  await reloadApp(env);
  await openSettingsByGear(env);
  const lost = [];
  const absent = [];
  for (const section of sections) {
    const mine = toggled.filter((t) => t.section === section);
    if (!mine.length) continue;
    if (!env.phone && !(await sectionShown(env, section))) { skipped.push(`${section}: hidden by Simple mode after reload`); continue; }
    await goSettings(env, section);
    const here = await switchesHere(env);
    for (const t of mine) {
      const sw = await findSwSoon(env, t, here);
      //: A switch another pressed switch withdraws (Pause all learning takes the memory tools out of
      //: /chat/tools) is absent here, not lost: the put-back below must find it, or it fails there.
      if (!sw) { absent.push(`${section}: ${t.label.slice(0, 30)}`); continue; }
      if (sw.on === t.was) lost.push(`${section}: "${t.label.slice(0, 40)}" went back to ${t.was ? 'on' : 'off'}`);
    }
  }
  // Put every one back, and read that back too.
  env.at('put them back');
  await putBack(env, sections, toggled);
  await env.wait(2500);
  await reloadApp(env);
  await openSettingsByGear(env);
  const stuck = [];
  for (const section of sections) {
    const mine = toggled.filter((t) => t.section === section);
    if (!mine.length) continue;
    if (!env.phone && !(await sectionShown(env, section))) continue;
    await goSettings(env, section);
    const here = await switchesHere(env);
    for (const t of mine) {
      const sw = await findSwSoon(env, t, here);
      if (!sw || sw.on !== t.was) {
        //: Read again after a pause: a later read that matches means the first read ran before the section drew.
        await env.wait(1500);
        const later = findSw(await switchesHere(env), t);
        //: The two that failed this way (CI, 390 dark) are kept on this device: what the box and the store say.
        const kept = await env.js((id) => { const key = id ? id.split('-').pop() : ''; return ({ box: id ? document.getElementById(id)?.checked : null, suggest: localStorage.getItem('searchSuggest'), keepAudio: localStorage.getItem('captionsKeepAudio'), micEcho: localStorage.getItem('micEcho'), writes: JSON.parse(sessionStorage.getItem('__prefLog') || '[]').filter((w) => w.startsWith(key + '=')).slice(-6) }); }, t.id || null);
        //: A late match still fails: a late draw is a bug a user sees, named so (Hub 2026-11-29).
        const late = later && later.on === t.was ? ' drew late' : '';
        stuck.push(`${section}: "${t.label.slice(0, 40)}"${sw ? '' : ' (not found)'}${late} (was ${t.was}, read ${sw && sw.on}, 1.5 s later ${later && later.on}, ${JSON.stringify(kept)}, put back: ${JSON.stringify(putBackMisses.concat(putBackSkips.filter((x) => x.startsWith(t.label.slice(0, 20)))))})`);
      }
    }
  }
  if (absent.length) env.info(`settings: ${absent.length} withdrawn by another switch until put back (${absent.join('; ')})`);
  env.info(`settings: ${toggled.length} switches pressed, ${skipped.length} left alone (${skipped.slice(0, 8).join('; ')})`);
  //: The failure line is cut at 240 characters; this info line is not, and it is where the diagnostic reads in CI.
  if (stuck.length) env.info(`stuck, in full: ${stuck.join(' || ')}`);
  if (lost.length || stuck.length) {
    throw new Error(`${lost.length} did not persist: ${lost.slice(0, process.env.DF_FULL ? 40 : 30).join(' | ')}${stuck.length ? `; ${stuck.length} would not go back: ${stuck.slice(0, 4).join(' | ')}` : ''}`);
  }
}

const activeTab = (env) => env.js(() => [...document.querySelectorAll('.tab-page')].filter((t) => !t.classList.contains('hidden')).map((t) => t.id.replace(/^tab-/, '')));

//: Ctrl+K and `openPalette` open the one Find box (cc2854a66): commands are rows in it, below what the notebook holds.
async function openCommands(env) {
  if (!env.phone) await env.page.keyboard.press('Control+k');
  //: A phone's way in is the More sheet's row; the flow opens the box by its function there and covers the box itself.
  else await env.js(() => openPalette());
  await env.page.waitForSelector('#finder-overlay:not(.hidden)', { timeout: 4000 });
  await env.wait(500);
}

flows.palette = async (env) => {
  const rows = () => env.js(() => [...document.querySelectorAll('#finder-overlay [role="option"]')].filter((e) => e.offsetParent).map((e) => e.textContent));
  env.at('open');
  await openCommands(env);
  const first = await rows();
  if (first.length < 4) throw new Error(`Find lists ${first.length} rows with nothing typed`);
  if (!(await env.js(() => document.activeElement === document.getElementById('finder-input')))) throw new Error('the Find input is not focused on open');
  await env.overflow('commands open');
  env.at('run a command');
  await env.page.keyboard.type('go to graph');
  await until(env, () => (/Go to Graph/.test(document.querySelector('#finder-overlay [role="option"]')?.textContent || '') ? true : null), null, 6000);
  await env.overflow('commands with results');
  await env.page.keyboard.press('Enter');
  await env.wait(1200);
  if (await env.page.isVisible('#finder-overlay')) throw new Error('Find stayed open after running a command');
  const tab = await activeTab(env);
  if (!tab.includes('graph')) throw new Error(`"Go to Graph" left the app on ${tab.join(',')}`);
  env.at('a note leads a command');
  await openCommands(env);
  await env.page.keyboard.type('Alpha project');
  const lead = await until(env, () => (/Alpha project/.test(document.querySelector('#finder-overlay [role="option"]')?.textContent || '') ? true : null), null, 8000);
  if (!lead) throw new Error(`a note's title does not lead the rows: ${(await rows()).slice(0, 3).join(' | ')}`);
  env.at('Escape');
  await env.page.keyboard.press('Escape');
  await env.wait(400);
  if (await env.page.isVisible('#finder-overlay')) throw new Error('Escape did not close Find');
};

flows.tabs = async (env) => {
  const names = ['dashboard', 'notes', 'chat', 'graph', 'library', 'timeline', 'reminders'];
  const moreLabel = { graph: 'Graph', timeline: 'Timeline', reminders: 'Reminders', library: 'Library', chat: 'Chat' };
  if (env.phone) {
    const dock = await env.js(() => { const d = document.getElementById('phone-tab-dock').getBoundingClientRect(); return { bottom: d.bottom, h: innerHeight }; });
    if (Math.abs(dock.bottom - dock.h) > 1.5) throw new Error(`the tab bar is not pinned to the bottom: ends at ${dock.bottom} of ${dock.h}`);
  }
  for (const name of names) {
    env.at(`go to ${name}`);
    const button = env.page.locator(`#tab-bar [data-tab="${name}"]`);
    if (await button.isVisible()) {
      if (env.phone) {
        const box = await button.boundingBox();
        if (box.height < 44 || box.width < 44) throw new Error(`the ${name} tab is ${Math.round(box.width)}x${Math.round(box.height)}, under the 44px touch size`);
        await button.tap();
      } else await button.click();
    } else if (env.phone && moreLabel[name]) {
      await env.page.locator('#phone-more-btn').tap();
      const row = env.page.locator('.sheet-overlay button', { hasText: moreLabel[name] }).first();
      await row.waitFor({ state: 'visible', timeout: 3000 });
      await row.tap();
      await env.wait(500);
    } else throw new Error(`no way to reach ${name}`);
    await env.wait(900);
    const shown = await activeTab(env);
    if (shown.length !== 1 || shown[0] !== name) throw new Error(`pressing ${name} shows ${JSON.stringify(shown)}`);
    if (await button.isVisible()) {
      const selected = await button.getAttribute('aria-selected');
      if (selected !== 'true') throw new Error(`the ${name} tab is not marked selected (aria-selected=${selected})`);
    }
    await env.overflow(name);
  }
};

//: The `[[` picker in the capture box offers the note being named first, even
//: when newer notes mention it, and Enter links to that one.
flows.picker = async (env) => {
  const tag = `Pickerz ${env.STAMP}${env.width}${env.theme}`;
  const made = [];
  made.push(await fixtureNote(env, `# ${tag}\n\nThe note being named.`));
  for (let i = 0; i < 8; i++) made.push(await fixtureNote(env, `# Mention ${i} ${env.STAMP}\n\nPoints at [[${tag}]] again.`));
  try {
    await env.js(() => switchTab('notes'));
    await env.wait(400);
    await env.js(() => loadEntries());
    await env.wait(900);
    await env.js(() => startNewNote());
    await env.wait(1000);
    await env.page.locator('#capture .cm-content').first().click();
    await env.page.keyboard.type(`See [[${tag.slice(0, 14)}`);
    env.at('the picker lists the note being named first');
    const pickerRow = () => { const row = [...document.querySelectorAll('.rich-picker-list li, [role="listbox"] [role="option"]')].filter((e) => e.offsetParent && !/^Notes$/.test(e.textContent.trim()))[0]; return row ? row.textContent.trim().replace(/\s+/g, ' ') : null; };
    const first = await until(env, pickerRow, null, 5000);
    if (!first || !first.includes(tag)) throw new Error(`the first row for [[${tag.slice(0, 14)} is "${first}", not the note by that name`);
    await env.overflow('picker open');
    await env.page.keyboard.press('Enter');
    await env.wait(500);
    const text = await env.js(() => document.querySelector('#capture .cm-content').textContent);
    if (!text.includes(tag)) throw new Error(`Enter linked to something else: ${JSON.stringify(text.slice(0, 80))}`);
  } finally {
    await env.page.keyboard.press('Control+a').catch(() => {});
    await env.page.keyboard.press('Delete').catch(() => {});
    for (const n of made) await env.js(async (id) => { await api(`/entries/${id}`, { method: 'DELETE' }); await api(`/entries/${id}/purge`, { method: 'DELETE' }); }, n.id).catch(() => {});
  }
};

//: Select mode: a press on a note ticks it (and on a phone does not also open its
//: page), the bar counts them, and Tags adds a tag to every one.
flows.select = async (env) => {
  const tag = `swept${env.STAMP.slice(2)}${env.width}${env.theme}`;
  const a = await fixtureNote(env, `Select flow A ${env.STAMP}${env.width}${env.theme}`);
  const b = await fixtureNote(env, `Select flow B ${env.STAMP}${env.width}${env.theme}`);
  try {
    await showNotesList(env);
    env.at('Select');
    //: Folded into the dock's menu on a narrow dock (data-fold-narrow), so the
    //: page's own click reaches it whether it is a button or a menu row.
    await env.js(() => document.getElementById('select-btn').click());
    await env.wait(500);
    for (const n of [a, b]) {
      env.at(`tick note ${n.id}`);
      //: The list repaints when the fixture notes' save events land, which on a
      //: slow runner is after Select is on: a row found before that repaint is
      //: detached by the time it is scrolled to (CI 2026-11-22). Find it again.
      for (let tries = 0; ; tries++) {
        const row = env.page.locator(`${rowSel(n.id)} .entry-content`).first();
        try {
          await row.scrollIntoViewIfNeeded();
          if (env.phone) await row.tap({ position: { x: 30, y: 6 } });
          else await row.click({ position: { x: 30, y: 6 } });
          break;
        } catch (e) {
          if (tries >= 2 || !/not attached/.test(String(e))) throw e;
          await env.wait(300);
        }
      }
      await env.wait(350);
      if (await env.page.$('.sheet-overlay[data-sheet="note"]')) throw new Error('a tap in Select mode opened the note page');
    }
    const count = await env.js(() => document.getElementById('batch-count').textContent);
    if (!/^2 selected/.test(count)) throw new Error(`the bar says "${count}" after ticking two notes`);
    await env.overflow('select bar');
    env.at('Tags for all');
    await env.page.locator('#batch-tag').click();
    const input = env.page.locator('input[placeholder^="Tags, separated"]').first();
    await input.waitFor({ state: 'visible', timeout: 4000 });
    await input.fill(tag);
    await env.overflow('batch tags sheet');
    await env.page.locator('button:has-text("Apply"):visible').first().click();
    await env.wait(1500);
    for (const n of [a, b]) {
      const tags = await env.js(async (id) => (await apiJson(`/entries/${id}`)).tags, n.id);
      if (!tags.includes(tag)) throw new Error(`note ${n.id} has tags ${JSON.stringify(tags)}, wanted ${tag}`);
    }
    //: Applying leaves Select mode by itself; Done is only there while it is on.
    if (await env.page.isVisible('#batch-cancel')) await env.page.locator('#batch-cancel').click();
    await env.wait(400);
  } finally {
    for (const n of [a, b]) await env.js(async (id) => { await api(`/entries/${id}`, { method: 'DELETE' }); await api(`/entries/${id}/purge`, { method: 'DELETE' }); }, n.id).catch(() => {});
  }
};

//: Every Library view and its Create menu, and every Timeline and Reminders
//: view mode: each draws, none sticks out of the screen.
flows.views = async (env) => {
  await env.js(() => switchTab('library'));
  await env.wait(1200);
  const targets = await env.js(() => [...document.querySelectorAll('#library-subtabs button[data-target]')].map((b) => [b.dataset.target, b.textContent.trim()]));
  for (const [target, label] of targets) {
    env.at(`Library: ${label}`);
    await env.js((t) => document.querySelector(`#library-subtabs [data-target="${t}"]`)?.click(), target);
    await env.wait(1100);
    const shown = await env.js((t) => { const v = document.getElementById(t); return Boolean(v && !v.classList.contains('hidden') && v.offsetParent); }, target);
    if (!shown) throw new Error(`the ${label} view is not shown after pressing its tab`);
    const skeletons = await env.js((t) => document.querySelectorAll(`#${t} .skeleton`).length, target);
    if (skeletons) throw new Error(`${skeletons} skeletons still showing in ${label} after a second`);
    await env.overflow(`library ${label}`);
  }
  env.at('Library: Create menu');
  await env.js(() => document.querySelector('#library-subtabs [data-target="library-view-documents"]')?.click());
  await env.wait(900);
  await env.page.locator('#tab-library button:has-text("Create"):visible').first().click();
  await env.wait(500);
  if (!(await env.page.locator('[role="dialog"]:visible button:has-text("New note")').count())) throw new Error('the Create sheet opened without its New note row');
  await env.overflow('library create sheet');
  await env.page.keyboard.press('Escape');
  await env.wait(400);
  if (await env.page.locator('[role="dialog"]:visible button:has-text("New note")').count()) throw new Error('Escape did not close the Create sheet');
  for (const tab of ['timeline', 'reminders']) {
    env.at(`${tab} views`);
    await env.js((t) => switchTab(t), tab);
    await env.wait(1500);
    const buttons = await env.js((t) => [...document.querySelectorAll(`#tab-${t} [aria-pressed], #tab-${t} .seg button, #tab-${t} [role="tab"]`)].filter((b) => b.offsetParent).length, tab);
    for (let i = 0; i < Math.min(buttons, 6); i++) {
      await env.js(([t, k]) => [...document.querySelectorAll(`#tab-${t} [aria-pressed], #tab-${t} .seg button, #tab-${t} [role="tab"]`)].filter((b) => b.offsetParent)[k]?.click(), [tab, i]);
      await env.wait(700);
      await env.overflow(`${tab} view ${i}`);
    }
  }
};

//: Find anything: the notebook-wide search, by the way a person reaches it on this screen (a phone: its button in the header, or below 360
//: the App menu's row, which the header's button takes away).
async function openFind(env) {
  const inHeader = env.page.locator('#top-bar #status-find:visible');
  if (env.phone && (await inHeader.count())) await inHeader.tap();
  else if (env.phone) {
    // The sheet may still be animating out from the last use: wait until no menu rows
    // are showing, open it, and wait for the Find row itself (a real condition).
    const find = env.page.locator('[role="menuitem"]:visible', { hasText: /^Find/ }).first();
    await env.page.waitForFunction(() => ![...document.querySelectorAll('[role="menuitem"]')].some((e) => e.offsetParent), null, { timeout: 5000 });
    if (process.env.FINDTRACE) {
      // Evidence only: what the DOM does around the App menu tap (prefix FT).
      await env.js(() => {
        window.__ft = [];
        const t0 = performance.now();
        const closer = window.closeActionMenus;
        window.closeActionMenus = function () {
          window.__ft.push(Math.round(performance.now() - t0) + ' CLOSE ' + new Error().stack.split('\n').slice(2, 5).join(' < '));
          return closer.apply(this, arguments);
        };
        const d = (n) => (n.nodeType === 1 ? (n.id || n.className || n.tagName).toString().slice(0, 50) : '#text');
        new MutationObserver((rs) => rs.forEach((r) => window.__ft.push([Math.round(performance.now() - t0), r.type, d(r.target), r.attributeName || '', [...r.addedNodes].map(d).join('|'), [...r.removedNodes].map(d).join('|')].join(' ')))).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'hidden', 'aria-expanded', 'data-sheet'] });
      });
    }
    await env.page.locator('button[aria-label="App menu"]:visible').first().tap();
    if (process.env.PROBE) { await env.wait(1200); console.log('PROBE-MENU', JSON.stringify(await env.js(() => ({ items: [...document.querySelectorAll('[role=menuitem]')].filter((e) => e.offsetParent).map((e) => e.textContent.trim().slice(0, 24)), sheets: [...document.querySelectorAll('.sheet-overlay, [role=dialog]')].filter((e) => e.offsetParent).map((e) => (e.dataset.sheet || e.id || e.className).slice(0, 40)), tab: document.body.dataset.tab, appmenu: [...document.querySelectorAll('button[aria-label="App menu"]')].map((b) => [b.offsetParent ? 'vis' : 'hid', b.getAttribute('aria-expanded')]) })))); }
    try {
      await find.waitFor({ state: 'visible', timeout: 8000 });
      await find.tap({ timeout: 8000 });
    } finally {
      if (process.env.FINDTRACE) console.log('FT-LOG\n' + (await env.js(() => (window.__ft || []).join('\n'))));
    }
  } else await env.page.click('#status-find');
  await env.page.waitForSelector('#finder-overlay:not(.hidden)', { timeout: 4000 });
  await env.wait(500);
}

flows.find = async (env) => {
  env.at('open Find');
  await openFind(env);
  if (!(await env.js(() => document.activeElement === document.getElementById('finder-input')))) throw new Error('the Find input is not focused on open');
  await env.overflow('find open');
  env.at('search');
  await env.page.keyboard.type('Alpha project');
  //: The title's own words, each marked where it matched, so no one element inside it holds them all.
  const row = await until(env, () => ([...document.querySelectorAll('#finder-results .finder-row-title')].find((e) => e.offsetParent && /Alpha project/.test(e.textContent)) ? true : null), null, 10000);
  if (!row) throw new Error('searching for a note by its title shows no row for it');
  await env.overflow('find results');
  env.at('open a result');
  await env.page.locator('#finder-results').getByText('Alpha project', { exact: false }).first().click();
  //: The result opens on Notes, and after a slow tab switch the list can land
  //: late and close a menu opened before it: wait for the note's row itself.
  await env.page.waitForFunction(() => document.body.dataset.tab === 'notes' && [...document.querySelectorAll('#entry-list > li')].some((li) => li.offsetParent && /Alpha project/.test(li.textContent)), null, { timeout: 8000 });
  await env.wait(400);
  if (await env.page.isVisible('#finder-overlay')) throw new Error('opening a result left Find open');
  env.at('Escape closes Find');
  await openFind(env);
  await env.page.keyboard.press('Escape');
  await env.wait(400);
  if (await env.page.isVisible('#finder-overlay')) throw new Error('Escape did not close Find');
};

module.exports = flows;
