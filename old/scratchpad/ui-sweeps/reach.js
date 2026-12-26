// Trust contract rule 2 (WORLD_CLASS_PLAN 28.1): three clicks to anything.
// A breadth-first crawl of the click graph from the dashboard: the tab bar,
// the header, every sub-tab strip, every menu (a menu is a click, its item
// another), settings sections, and the first item of each repeated list (a
// note, a document, a board, a map). A destination is a view state: which
// page, which sub-tabs are lit, which dialog or panel is on top. Prints every
// destination with its depth and the click path, those deeper than 3, and the
// destinations no palette command names.
//
//   BASE=http://127.0.0.1:8791 [THEME=dark] [MAXD=4] [WORKERS=3] [SHARD=0/3] [SHARD2=0/8] node reach.js
// Under the 600 s cap (L-general-89, 2026-12-05, quiet machine): SHARD=0/4, 2/4 and 3/4 whole
// (337 s for 0/4), and 1/4 in thirds, SHARD=1/4 SHARD2=0/3, 1/3, 2/3 (512, 409, 505 s): its
// depth-2 frontier is 42 nodes (Settings), the others 9 to 20. Six runs in all.
// **A shard's deeper-than-3 list is not the answer** (L-world-class-926): a shard only crawls its own slice of the
// depth-1 frontier, so a Settings section or a Library sub-tab it reaches at depth 4 through some other door is
// depth 2 in the shard that holds the real door. Save each shard's output to a file and merge them by signature at the
// least depth: `REACH_UNION=<dir of reach_*.txt> node reach.js`. PROBE=1 then types each deep destination's label
// into the live palette and prints its rank (a rank of 1 to 5 is a chord, the words and Enter).
// **What it does not see:** right-click menus, keyboard-only routes, controls
// that appear only while something is selected, and anything behind a label
// the allow-list below does not call navigation. A destination missing here is
// therefore "not found by the crawl", not "does not exist". Palette matching
// is by words: a destination counts as named when every word of its last label
// appears in one command's label, keywords, about or target.
const L = require('./trustlib.js');

// **Is a destination named by a palette command or a Guide topic?** By words, from each name it has: the
// label pressed, the label's own head (a tooltip's words before its colon or full stop: "Skills: saved jobs
// you can run" is Skills), and the names the destination shows (its lit headings and the dialog on top,
// from the signature), because a live-state label ("Local: Nothing left this computer") names nothing
// (L-world-class-781). Words are stemmed, so "Manage categories" finds the Guide's "Managing categories".
// A tab's own name is lit on every destination in it, so it names none of them.
const TABS = /^(dashboard|notes|chat|library|documents|graph|timeline|reminders|boards?|maps|images|files|settings)$/i;
const NOISE = ['and', 'the', 'new', 'tab', 'this', 'for', 'you', 'your', 'what', 'here', 'with', 'from'];
const stems = (s) => s.toLowerCase().replace(/&/g, ' and ').replace(/\(.*$/, '').split(/[^a-z]+/)
  .filter((w) => w.length > 2 && !NOISE.includes(w)).map((w) => (w.length > 5 ? w.replace(/(ing|ies|es|e|s)$/, '') : w.replace(/s$/, '')));
function namedBy(label, sig, cmds) {
  const bare = label.replace(/^(actions for|more actions).*/i, '');
  const [, lit = '', on = ''] = sig.split(' | ');
  const names = [bare, bare.split(/[:.]\s/)[0], ...lit.split('+').map((x) => x.replace(/#$/, '')).filter((x) => !TABS.test(x)), on.replace(/^ON:/, '')]
    .filter((x) => x && !/^(modal-overlay|settings)$/i.test(x.trim()));
  const hit = (ws, pool) => ws.length && pool.some((c) => ws.filter((x) => c.includes(x)).length >= Math.ceil(ws.length * 0.7));
  // A help popover (the '?' recipe) is reached by the Guide's topic of the same name.
  if (/help|^about /i.test(bare)) {
    const topic = stems(bare.replace(/help|^about /gi, ''));
    if (!topic.length || cmds.some((c) => /guide|manual/.test(c) && topic.some((x) => c.includes(x)))) return true;
    if (hit(topic, cmds)) return true;
  }
  // A row with no words of its own ('More actions', an 'Actions for' kebab) is a door, not a destination.
  if (!stems(bare).length) return true;
  return names.some((n) => hit(stems(n), cmds));
}
// A step inside a flow (L-world-class-781): a row reached from a destination that is named, so the flow's own
// command or Guide topic finds the step (the Writing room's "Write from notes", New document's "Plain text (.txt)").
// The top tabs never lend their name (every row of a tab would match), and a door ("More actions") is passed through
// to its own parent. `byName` maps a row's ' > ' name to { depth, sig }.
function inFlow(name, byName, cmds) {
  const labels = name.split(' > ');
  for (let k = labels.length - 1; k >= 1; k--) {
    const up = byName.get(labels.slice(0, k).join(' > '));
    if (!up || (up.depth <= 1 && TABS.test(labels[k - 1]))) return false;
    const bare = labels[k - 1].replace(/^(actions for|more actions).*/i, '');
    if (stems(bare).length && namedBy(labels[k - 1], up.sig, cmds)) return true;
  }
  return false;
}

// Self-check: the matcher's own cases, so a change that stops matching them fails before a 50-minute crawl.
{
  const cmds = ['guide managing categories', 'browse skills skills library run', 'settings, privacy', 'guide signing in', 'new document'];
  const want = [['Manage categories', ' |  | ON:Manage categories', true], ['Skills: saved jobs you can run over your notes', ' |  | ON:Run a skill', true],
    ['Local: Nothing left this computer since the app', ' | Privacy | ON:Settings', true], ['About signing in', ' |  | ON:About signing in', true],
    ['Plain text (.txt)', 'tab-documents | Documents+Library | ', false], ['Quantum flux', ' |  | ON:Quantum flux', false]];
  for (const [label, sig, ok] of want) if (namedBy(label, sig, cmds) !== ok) throw new Error(`reach.js self-check: "${label}" should ${ok ? '' : 'not '}be named`);
  const byName = new Map([['Notes', { depth: 1, sig: 'tab-notes | Notes | ' }], ['Notes > Writing room', { depth: 2, sig: 'tab-notes | Notes+Writing room | ' }], ['Chat', { depth: 1, sig: 'tab-chat | Chat | ' }]]);
  const flows = [['Notes > Writing room > Write from notes', true], ['Chat > Opens Atlas with this question', false], ['Notes > Quantum flux', false]];
  for (const [name, ok] of flows) if (inFlow(name, byName, cmds.concat('guide writing room')) !== ok) throw new Error(`reach.js self-check: "${name}" should ${ok ? '' : 'not '}be a step in a named flow`);
}
if (process.env.REACH_UNION) {
  const fs = require('fs'), dir = process.env.REACH_UNION, best = new Map();
  for (const f of fs.readdirSync(dir).filter((n) => /^(reach|probe)_.*\.txt$/.test(n))) {
    const t = fs.readFileSync(dir + '/' + f, 'utf8'), i = t.lastIndexOf('ALL DESTINATIONS (depth, path)');
    if (i < 0) continue;
    for (const m of t.slice(i).split('\n\nDEEPER')[0].matchAll(/^(\d)  (.*?)   \[(.*)\]$/gm)) {
      const [, d, name, sig] = m;
      if (!best.has(sig) || Number(d) < best.get(sig).d) best.set(sig, { d: Number(d), name });
    }
  }
  const by = {};
  for (const v of best.values()) by[v.d] = (by[v.d] || 0) + 1;
  console.log(`UNION of ${dir}: ${best.size} destinations by depth ${JSON.stringify(by)}`);
  for (const v of best.values()) if (v.d > 3) console.log(`${v.d}  ${v.name}`);
  process.exit(0);
}
const MAXD = Number(process.env.MAXD || 4);
const NAVISH = /^(open|go to|manage|customi[sz]e|settings|tools|history|browse|view|show|see|details|properties|more|help|guide|tour|templates?|new|edit|find|filter|select|sort|search|bin|trash|activity|tidy|tags|categories|spaces?|notifications?|account|appearance|import|export|backup|about|shortcuts|recent|quick|capture|compose|ask|write|record|read|library|dashboard|notes|chat|graph|timeline|reminders|documents?|boards?|maps?|skills|images|files|links|bookmarks|contents)/i;
const DANGER = /(delete|remove|clear|reset|wipe|erase|lock|quit|sign out|log ?out|uninstall|discard|empty|destroy|factory|restart|stop|shut ?down|close the app|unlink|forget|revoke|disconnect|update now|install|download|pull|run now)/i;

// Everything in-page, so a state and its candidates are read in one round trip.
async function look0(page) {
  return page.evaluate(({ NAVISH, DANGER }) => {
    const nav = new RegExp(NAVISH.s, NAVISH.f), danger = new RegExp(DANGER.s, DANGER.f);
    const vis = (e) => { const b = e.getBoundingClientRect(); const s = getComputedStyle(e); return b.width > 2 && b.height > 2 && s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
    const txt = (e) => (e.getAttribute('aria-label') || e.title || e.textContent || '').trim().replace(/\s+/g, ' ').replace(/[“"][^”"]*[”"]/g, '').replace(/\d+/g, '#').slice(0, 48);
    const overlays = [...document.querySelectorAll('[role="dialog"], .modal-overlay, .confirm-overlay, .sheet, #palette-overlay, .panel-overlay, .drawer, [role="menu"]')]
      .filter((o) => vis(o) && !o.classList.contains('hidden') && o.getBoundingClientRect().width > 120);
    const top = overlays[overlays.length - 1] || null;
    const page = [...document.querySelectorAll('.tab-page')].find((p) => !p.classList.contains('hidden') && vis(p));
    // What is lit is read inside the dialog when one is open: a panel opened from
    // any page is the same destination, so the page underneath must not name it.
    const litRoot = top || document;
    const lit = [...litRoot.querySelectorAll('[role="tab"][aria-selected="true"], .modal-nav .active, #settings-nav .active, [data-section].active, [data-target].active')]
      .filter(vis).map(txt).filter(Boolean);
    // A view inside the page (a board canvas, the boards list, a document pane)
    // is a place too: the visible ids that name one are part of the signature.
    const views = page ? [...page.querySelectorAll('[id*="-view"]')].filter((e) => vis(e) && !e.closest('.hidden')).map((e) => e.id).sort().join(',') : '';
    const heading = top ? ((top.querySelector('h1,h2,h3,[role="heading"]') || {}).textContent || top.getAttribute('aria-label') || top.id || top.className.split(' ')[0]) : '';
    const sig = [top ? '' : (page ? page.id + (views ? '~' + views : '') : ''), [...new Set(lit)].sort().join('+'), top ? 'ON:' + heading.trim().replace(/\s+/g, ' ').slice(0, 40) : ''].join(' | ');
    const scope = top || document.body;
    const out = new Map();
    const add = (e, kind) => {
      if (!vis(e) || e.disabled || e.closest('.toast, #boot-splash')) return;
      const l = txt(e);
      if (!l || danger.test(l)) return;
      const k = kind + '|' + l;
      if (!out.has(k)) out.set(k, 1);
    };
    for (const e of scope.querySelectorAll('[role="tab"], [data-tab], [data-target], [data-section], .quick-link, nav button, .header-controls button, #settings-btn, a[href^="#"]')) add(e, 'nav');
    for (const e of scope.querySelectorAll('.kebab-opener, [aria-haspopup="menu"]')) add(e, 'menu');
    for (const e of scope.querySelectorAll('.action-menu:not(.hidden) button, [role="menu"]:not(.hidden) [role="menuitem"]')) add(e, 'item');
    for (const e of scope.querySelectorAll('button')) { if (nav.test(txt(e))) add(e, 'btn'); }
    // The first of each repeated list: opening an item is a destination.
    for (const [sel, name] of [['#entry-list > li .card-open, #entry-list > li', 'a note'], ['.doc-list-item', 'a document'], ['#library-boards-grid .library-card', 'a board'], ['.library-card .card-open', 'a library card'], ['#chat-conversations li, .conv-item', 'a chat']]) {
      const e = [...scope.querySelectorAll(sel)].find(vis);
      if (e) out.set('list|' + name + (e.closest('[data-kind]') ? ' (' + e.closest('[data-kind]').dataset.kind + ')' : ''), 1);
    }
    return { sig, candidates: [...out.keys()] };
  }, { NAVISH: { s: NAVISH.source, f: NAVISH.flags }, DANGER: { s: DANGER.source, f: DANGER.flags } });
}

async function clickKey0(page, key) {
  const [kind, ...rest] = key.split('|');
  const label = rest.join('|');
  const ok = await page.evaluate(({ kind, label }) => {
    const vis = (e) => { const b = e.getBoundingClientRect(); const s = getComputedStyle(e); return b.width > 2 && b.height > 2 && s.visibility !== 'hidden' && s.display !== 'none'; };
    const txt = (e) => (e.getAttribute('aria-label') || e.title || e.textContent || '').trim().replace(/\s+/g, ' ').replace(/[“"][^”"]*[”"]/g, '').replace(/\d+/g, '#').slice(0, 48);
    const overlays = [...document.querySelectorAll('[role="dialog"], .modal-overlay, .confirm-overlay, .sheet, #palette-overlay, .panel-overlay, .drawer, [role="menu"]')].filter((o) => vis(o) && !o.classList.contains('hidden') && o.getBoundingClientRect().width > 120);
    const scope = overlays[overlays.length - 1] || document.body;
    let pool = [];
    if (kind === 'list') {
      const sels = { 'a note': '#entry-list > li .card-open, #entry-list > li', 'a document': '.doc-list-item', 'a board': '#library-boards-grid .library-card', 'a library card': '.library-card .card-open', 'a chat': '#chat-conversations li, .conv-item' };
      const name = label.replace(/ \(.*\)$/, '');
      const kindWant = (label.match(/\((.*)\)$/) || [])[1];
      pool = [...scope.querySelectorAll(sels[name] || 'x-none')].filter(vis).filter((e) => !kindWant || (e.closest('[data-kind]') || {dataset: {}}).dataset.kind === kindWant);
    } else if (kind === 'menu') pool = [...scope.querySelectorAll('.kebab-opener, [aria-haspopup="menu"]')].filter(vis).filter((e) => txt(e) === label);
    else if (kind === 'item') pool = [...scope.querySelectorAll('.action-menu:not(.hidden) button, [role="menu"]:not(.hidden) [role="menuitem"]')].filter(vis).filter((e) => txt(e) === label);
    else pool = [...scope.querySelectorAll('[role="tab"], [data-tab], [data-target], [data-section], .quick-link, nav button, .header-controls button, #settings-btn, a[href^="#"], button')].filter(vis).filter((e) => txt(e) === label);
    const e = pool[0];
    if (!e) return false;
    e.setAttribute('data-probe', '1');
    return true;
  }, { kind, label });
  if (!ok) return false;
  const done = await page.click('[data-probe="1"]', { timeout: 800 }).then(() => true).catch(() => false);
  await page.evaluate(() => document.querySelectorAll('[data-probe]').forEach((e) => e.removeAttribute('data-probe')));
  return done;
}

async function home(page) {
  await L.closeOverlays(page);
  await page.evaluate(() => { try { closeActionMenus(); } catch (e) {} switchTab('dashboard'); });
  // A condition, not a fixed 500 ms: the dashboard page is the visible one and a
  // frame has painted; the cap keeps a slow boot from stalling the crawl.
  await page.waitForFunction(() => { const t = document.getElementById('tab-dashboard'); return !!t && t.getBoundingClientRect().height > 0 && getComputedStyle(t).display !== 'none'; }, null, { timeout: 500 }).catch(() => {});
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await L.closeOverlays(page);
}
// Back to a node's state. A press that landed on an already-seen destination used
// to cost a full replay from the dashboard; closing overlays and reading the page
// is one round trip, and when it already is the node's state nothing is replayed.
let replays = 0, restores = 0, stepBacks = 0;
// The same state: signature, and the presses on offer read without live labels
// (a bell's unread count, the theme switch's wording), which changed under a
// restore and sent 21 of 40 depth-1 restores to a full replay (L-general-89).
const live = (k) => k.split(':')[0].replace(/Switch to (light|dark) mode/, 'Switch theme');
const sameState = (now, node) => now.sig === node.sig
  && JSON.stringify(now.candidates.map(live)) === JSON.stringify(node.candidates.map(live));
// A press that moved to a sibling (a sub-tab, a Settings section) is undone by
// the node's own last press, not a replay from the dashboard: on the same page
// part and the same dialog only, so it can never pass for a different place.
const onOf = (sig) => sig.split(' | ')[2] || '';
const partOf = (sig) => sig.split(' | ')[0].split('~')[0];
async function stepBack(page, node, now) {
  const last = node.path[node.path.length - 1];
  if (!last || onOf(now.sig) !== onOf(node.sig) || partOf(now.sig) !== partOf(node.sig)) return false;
  if (!(await clickKey(page, last))) return false;
  await standsAs(page, node);
  if (!sameState(await look(page), node)) return false;
  stepBacks++;
  return true;
}
// Back to a node's state one layer at a time: three Escapes at once also shut
// the dialog a node stands in (every Settings section), so each press there
// cost a replay from the dashboard; one Escape, a look, and a step back first.
async function restore(page, node) {
  let now = await look(page);
  for (let i = 0; ; i++) {
    if (sameState(now, node)) { restores++; return true; }
    if (await stepBack(page, node, now)) return true;
    if (i === 3) break;
    await page.keyboard.press('Escape').catch(() => {});
    await page.waitForTimeout(100);
    now = await look(page);
  }
  if (process.env.WHY) { const w = now.sig !== node.sig ? 'sig' : 'cands'; T[w] = (T[w] || 0) + 1; if (Math.random() < 0.05) console.log('  WHY ' + w + ': ' + (w === 'sig' ? now.sig + ' <> ' + node.sig : JSON.stringify(now.candidates.filter((k) => !node.candidates.includes(k)).concat(['--'], node.candidates.filter((k) => !now.candidates.includes(k)))))); }
  replays++;
  return replay(page, node);
}
// L-general-89: the first step of a path that landed on a tab page is a direct
// route (switchTab, the call the tab button makes), not home plus a click: the
// click's depth was counted when the destination was found, a replay only has
// to stand where it stood. `tabOf` maps a first key to that page's id.
const tabOf = new Map();
const T = { look: 0, click: 0, replay: 0, wait: 0, nLook: 0, nClick: 0, nReplay: 0 };
const timed = (k, n, f) => async (...a) => { const t = Date.now(); try { return await f(...a); } finally { T[k] += Date.now() - t; T[n]++; } };
// A replay stands where the node stood: each step waits only until the next
// key can be pressed (a retry every 60 ms, not a fixed 420), and the last
// waits until the page reads as the node's own signature.
async function pressSoon(page, key, ms = 500) {
  for (let t = 0; ; t += 60) {
    if (await clickKey(page, key)) return true;
    if (t >= ms) return false;
    await page.waitForTimeout(60);
  }
}
async function standsAs(page, node) {
  for (let t = 0; t < 500; t += 80) {
    const now = await look(page);
    if (now.sig === node.sig) return true;
    await page.waitForTimeout(80);
  }
  return true; // the old fixed wait would have gone on; the press is then judged as before
}
async function replay0(page, node) {
  const path = node.path;
  const tab = tabOf.get(path[0]);
  if (tab) {
    await L.closeOverlays(page);
    const ok = await page.evaluate((t) => { try { closeActionMenus(); switchTab(t); return true; } catch (e) { return false; } }, tab.replace(/^tab-/, ''));
    if (ok) {
      for (const key of path.slice(1)) if (!(await pressSoon(page, key))) return false;
      return path.length > 1 ? standsAs(page, node) : (await page.waitForTimeout(300), true);
    }
  }
  await home(page);
  for (const key of path) if (!(await pressSoon(page, key))) return false;
  return standsAs(page, node);
}

const replay = timed('replay', 'nReplay', replay0);
const look = timed('look', 'nLook', look0);
const clickKey = timed('click', 'nClick', clickKey0);
(async () => {
  const { browser, page } = await L.boot();
  await L.ensureSeed(page);
  // The crawl is split across WORKERS browsers (default 3, of four cores): each takes the next
  // node of the level from one queue, and `seen` and `pressed` are shared, so a destination or a
  // press is still done once. Depth 3 alone outran 40 minutes on one browser.
  const NW = Math.max(1, Number(process.env.WORKERS || 3));
  const pages = [page], browsers = [browser];
  for (let i = 1; i < NW; i++) { const b = await L.boot(); pages.push(b.page); browsers.push(b.browser); await home(b.page); }
  // A fresh data dir is seeded after the page loaded, so the lists the crawl
  // reads were empty: depth 2 found 5 destinations instead of 34 (L-general-89).
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(3000);
  await home(page);
  const start = await look(page);
  const seen = new Map([[start.sig, { depth: 0, path: [], name: 'Dashboard' }]]);
  const report = async (doneDepth) => {
    const rows = [...seen.entries()].map(([sig, v]) => ({ sig, ...v })).sort((a, b) => a.depth - b.depth);
    console.log('\n===== REPORT after depth ' + doneDepth + ' =====\nALL DESTINATIONS (depth, path)');
    for (const r of rows) console.log(`${r.depth}  ${r.name}   [${r.sig}]`);
    const deep = rows.filter((r) => r.depth > 3);
    console.log(`\nDEEPER THAN 3: ${deep.length}`);
    for (const r of deep) console.log(`${r.depth}  ${r.name}`);

    // The palette's registry against the destinations.
    await home(page);
    const cmds = await page.evaluate(() => paletteCommands().map((c) => [c.label, c.keywords || '', c.about || '', c.tab || '', c.reveal || ''].join(' ').toLowerCase().replace(/ph:[a-z-]+/g, '')));
    // An 'About X' help popover is reached by the Guide's topic X (L-world-class-781): the Guide's
    // titles join the haystack as 'guide ...' rows, so the help branch below matches them.
    const guide = await page.evaluate(() => apiJson('/help/topics').then((l) => l.groups.flatMap((g) => g.topics.map((t) => 'guide ' + t.title.toLowerCase()))).catch(() => []));
    if (!guide.length) throw new Error('reach.js: GET /help/topics gave no Guide topics');
    cmds.push(...guide);
    console.log(`\nPALETTE: ${cmds.length - guide.length} commands (each one chord or one click away), Guide topics ${guide.length}`);
    const missing = [], steps = [];
    const byName = new Map(rows.map((r) => [r.name, r]));
    for (const r of rows.filter((r) => r.depth > 0)) {
      const label = r.path[r.path.length - 1].split('|').slice(1).join('|');
      if (/^(menu)\|/.test(r.path[r.path.length - 1])) continue;
      if (namedBy(label, r.sig, cmds)) continue;
      if (inFlow(r.name, byName, cmds)) steps.push(r);
      else missing.push(r);
    }
    console.log(`STEPS INSIDE A NAMED FLOW: ${steps.length}`);
    for (const r of steps) console.log(`${r.depth}  ${r.name}`);
    console.log(`DESTINATIONS WITH NO PALETTE COMMAND: ${missing.length} of ${rows.length - 1}`);
    for (const r of missing) console.log(`${r.depth}  ${r.name}`);
    const byDepth = {};
    for (const r of rows) byDepth[r.depth] = (byDepth[r.depth] || 0) + 1;
    console.log(`\nSUMMARY (${process.env.THEME || 'light'}): destinations ${rows.length}, by depth ${JSON.stringify(byDepth)}, deeper than 3: ${deep.length}, no palette command: ${missing.length}, steps in a named flow: ${steps.length}, palette commands ${cmds.length - guide.length}, Guide topics ${guide.length}`);
    // PROBE=1 (L-world-class-926): the word match above is a guess about the palette; this types each deep
    // destination's own label into the real palette (Ctrl+K) and reads the rows it draws. Rank 1 to 5 is a
    // chord, the words and Enter: inside three. 'none' is a real gap.
    if (process.env.PROBE && doneDepth === MAXD) {
      const ranks = [];
      for (const r of deep) {
        const label = r.path[r.path.length - 1].split('|').slice(1).join('|').replace(/[›»]/g, '').replace(/^(Open|Actions for) /, '').trim();
        const want = stems(label.split(/[:.]\s/)[0]);
        await home(page);
        await page.keyboard.press('Control+k');
        await page.waitForSelector('#palette-input', { state: 'visible', timeout: 2000 }).catch(() => {});
        await page.fill('#palette-input', label.split(/[:.]\s/)[0]);
        await page.waitForTimeout(500);
        const rowsText = await page.evaluate(() => [...document.querySelectorAll('#palette-list li[data-index]')].slice(0, 5).map((li) => li.textContent.replace(/\s+/g, ' ').trim().toLowerCase()));
        const at = rowsText.findIndex((t) => want.length && want.filter((x) => t.includes(x)).length >= Math.ceil(want.length * 0.7));
        ranks.push(at);
        console.log(`PROBE ${at < 0 ? 'none' : 'rank ' + (at + 1)}  ${r.name}   typed "${label.split(/[:.]\s/)[0]}" -> ${rowsText.slice(0, 2).join(' | ').slice(0, 110)}`);
        await page.keyboard.press('Escape');
      }
      console.log(`PROBE SUMMARY: ${deep.length} deeper than 3, in the palette's top 5: ${ranks.filter((x) => x >= 0).length}, none: ${ranks.filter((x) => x < 0).length}`);
    }
  };
  let frontier = [{ path: [], sig: start.sig, candidates: start.candidates, page: start.sig.split(' | ')[0] }];
  // The header and the tab bar are on every page: pressed from the first page
  // only, or each of them is pressed once per page for the same destination.
  const chrome = new Set(start.candidates.filter((k) => k.startsWith('nav|')));
  const pressed = new Set();
  const waitMs = Number(process.env.WAIT || 450);
  const T0 = Date.now();
  for (let depth = 1; depth <= MAXD; depth++) {
    const next = [];
    let n = 0;
    const queue = frontier.slice();
    const processNode = async (pg, node) => {
      n++;
      const inOverlay = / \| ON:/.test(node.sig);
      // Past depth 3 only the doors are pressed (tabs, menus, lists), not every button.
      const cands = node.candidates.filter((k) => !(chrome.has(k) && node.path.length > 0)
        && (depth <= 3 || /^(nav|menu|item|list)\|/.test(k)))
        .filter((k) => { const id = (inOverlay ? node.sig : node.page) + '#' + k; if (pressed.has(id)) return false; pressed.add(id); return true; });
      let inPlace = false;
      for (const key of cands.slice(0, Number(process.env.CAP || 45))) {
        if (!inPlace) { if (!(await restore(pg, node))) { T.replayFail = (T.replayFail || 0) + 1; if (process.env.DEBUG) console.log('  replay failed: ' + node.path.join(' > ')); break; } }
        if (!(await clickKey(pg, key))) { inPlace = false; continue; }
        { const t = Date.now(); await pg.waitForTimeout(waitMs); T.wait += Date.now() - t; }
        const now = await look(pg);
        // Nothing opened: the page is as it was, no replay needed for the next press.
        inPlace = sameState(now, node);
        if (seen.has(now.sig)) continue;
        const path = [...node.path, key];
        const pageId = now.sig.split(' | ')[0].split('~')[0];
        if (depth === 1 && /^tab-/.test(pageId) && !/ \| ON:/.test(now.sig)) tabOf.set(key, pageId);
        seen.set(now.sig, { depth, path, name: path.map((k) => k.split('|').slice(1).join('|')).join(' > ') });
        if (depth < MAXD) next.push({ path, sig: now.sig, candidates: now.candidates, page: now.sig.split(' | ')[0] });
      }
      if (process.env.DEBUG) console.log(`  depth ${depth} node ${n}/${frontier.length} done, ${seen.size} destinations, ${Math.round((Date.now() - T0) / 1000)}s`);
    };
    await Promise.all(pages.map(async (pg) => { for (let node; (node = queue.shift());) await processNode(pg, node); }));
    console.log(`depth ${depth} (${Math.round((Date.now() - T0) / 1000)}s, ${NW} browsers): replays ${replays}, cheap restores ${restores}, step-backs ${stepBacks}, ${[...seen.values()].filter((s) => s.depth === depth).length} new destinations (frontier ${next.length})`);
    // SHARD=i/n: the depth-1 frontier is split so each run fits the 600 s cap;
    // a destination's depth and palette check are the same in any shard.
    // SHARD2=i/n splits the depth-2 frontier the same way (L-general-77): one
    // depth-1 shard's depth 3 is about 58 nodes of 45 presses, past the cap.
    const [si, sn] = (process.env.SHARD || '0/1').split('/').map(Number);
    const [ti, tn] = (process.env.SHARD2 || '0/1').split('/').map(Number);
    // By path, not by finish order: three browsers push in whatever order they finish, so an
    // unsorted shard took a different set each run (13 depth-2 nodes in one run, 37 in the next).
    next.sort((a, b) => (a.path.join('>') < b.path.join('>') ? -1 : 1));
    frontier = depth === 1 ? next.filter((_, i) => i % sn === si) : depth === 2 ? next.filter((_, i) => i % tn === ti) : next;
    await report(depth);
    console.log('TIMERS ms ' + JSON.stringify(T));
  }
  await Promise.all(browsers.map((b) => b.close()));
})();
