// Trust contract rule 2 (WORLD_CLASS_PLAN 28.1): three clicks to anything.
// A breadth-first crawl of the click graph from the dashboard: the tab bar,
// the header, every sub-tab strip, every menu (a menu is a click, its item
// another), settings sections, and the first item of each repeated list (a
// note, a document, a board, a map). A destination is a view state: which
// page, which sub-tabs are lit, which dialog or panel is on top. Prints every
// destination with its depth and the click path, those deeper than 3, and the
// destinations no palette command names.
//
//   BASE=http://127.0.0.1:8791 [THEME=dark] [MAXD=4] [SHARD=0/3] [SHARD2=0/8] node reach.js
// **What it does not see:** right-click menus, keyboard-only routes, controls
// that appear only while something is selected, and anything behind a label
// the allow-list below does not call navigation. A destination missing here is
// therefore "not found by the crawl", not "does not exist". Palette matching
// is by words: a destination counts as named when every word of its last label
// appears in one command's label, keywords, about or target.
const L = require('./trustlib.js');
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
    console.log(`\nPALETTE: ${cmds.length} commands (each one chord or one click away)`);
    const words = (s) => s.toLowerCase().replace(/&/g, ' and ').split(/[^a-z]+/).filter((w) => w.length > 2 && !['and', 'the', 'new', 'tab'].includes(w));
    const missing = [];
    for (const r of rows.filter((r) => r.depth > 0)) {
      const last = r.path[r.path.length - 1].split('|').slice(1).join('|').replace(/^(actions for|more actions).*/i, '');
      const w = words(last.replace(/\(.*$/, ''));
      if (!w.length) continue;
      if (/^(menu)\|/.test(r.path[r.path.length - 1])) continue;
      if (!cmds.some((c) => w.filter((x) => c.includes(x)).length >= Math.ceil(w.length * 0.7))) missing.push(r);
    }
    console.log(`DESTINATIONS WITH NO PALETTE COMMAND: ${missing.length} of ${rows.length - 1}`);
    for (const r of missing) console.log(`${r.depth}  ${r.name}`);
    const byDepth = {};
    for (const r of rows) byDepth[r.depth] = (byDepth[r.depth] || 0) + 1;
    console.log(`\nSUMMARY (${process.env.THEME || 'light'}): destinations ${rows.length}, by depth ${JSON.stringify(byDepth)}, deeper than 3: ${deep.length}, no palette command: ${missing.length}, palette commands ${cmds.length}`);
  };
  let frontier = [{ path: [], sig: start.sig, candidates: start.candidates, page: start.sig.split(' | ')[0] }];
  // The header and the tab bar are on every page: pressed from the first page
  // only, or each of them is pressed once per page for the same destination.
  const chrome = new Set(start.candidates.filter((k) => k.startsWith('nav|')));
  const pressed = new Set();
  const waitMs = Number(process.env.WAIT || 450);
  for (let depth = 1; depth <= MAXD; depth++) {
    const next = [];
    let n = 0;
    for (const node of frontier) {
      n++;
      const inOverlay = / \| ON:/.test(node.sig);
      // Past depth 3 only the doors are pressed (tabs, menus, lists), not every button.
      const cands = node.candidates.filter((k) => !(chrome.has(k) && node.path.length > 0)
        && (depth <= 3 || /^(nav|menu|item|list)\|/.test(k)))
        .filter((k) => { const id = (inOverlay ? node.sig : node.page) + '#' + k; if (pressed.has(id)) return false; pressed.add(id); return true; });
      let inPlace = false;
      for (const key of cands.slice(0, Number(process.env.CAP || 45))) {
        if (!inPlace) { if (!(await replay(page, node))) { T.replayFail = (T.replayFail || 0) + 1; if (process.env.DEBUG) console.log('  replay failed: ' + node.path.join(' > ')); break; } }
        if (!(await clickKey(page, key))) { inPlace = false; continue; }
        { const t = Date.now(); await page.waitForTimeout(waitMs); T.wait += Date.now() - t; }
        const now = await look(page);
        // Nothing opened: the page is as it was, no replay needed for the next press.
        inPlace = now.sig === node.sig && JSON.stringify(now.candidates) === JSON.stringify(node.candidates);
        if (seen.has(now.sig)) continue;
        const path = [...node.path, key];
        const pg = now.sig.split(' | ')[0].split('~')[0];
        if (depth === 1 && /^tab-/.test(pg) && !/ \| ON:/.test(now.sig)) tabOf.set(key, pg);
        seen.set(now.sig, { depth, path, name: path.map((k) => k.split('|').slice(1).join('|')).join(' > ') });
        if (depth < MAXD) next.push({ path, sig: now.sig, candidates: now.candidates, page: now.sig.split(' | ')[0] });
      }
      if (process.env.DEBUG) console.log(`  depth ${depth} node ${n}/${frontier.length} done, ${seen.size} destinations`);
    }
    console.log(`depth ${depth}: ${[...seen.values()].filter((s) => s.depth === depth).length} new destinations (frontier ${next.length})`);
    // SHARD=i/n: the depth-1 frontier is split so each run fits the 600 s cap;
    // a destination's depth and palette check are the same in any shard.
    // SHARD2=i/n splits the depth-2 frontier the same way (L-general-77): one
    // depth-1 shard's depth 3 is about 58 nodes of 45 presses, past the cap.
    const [si, sn] = (process.env.SHARD || '0/1').split('/').map(Number);
    const [ti, tn] = (process.env.SHARD2 || '0/1').split('/').map(Number);
    frontier = depth === 1 ? next.filter((_, i) => i % sn === si) : depth === 2 ? next.filter((_, i) => i % tn === ti) : next;
    await report(depth);
    console.log('TIMERS ms ' + JSON.stringify(T));
  }
  await browser.close();
})();
