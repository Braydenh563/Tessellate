// Every anchored surface, with reduced motion on and off (the companion's
// menu, 2026-09-27: the reduced-motion blanket gave every element a 0.01ms
// transition on every property, so a box read right after a move was where
// the element had been, and a surface placed from it landed hundreds of
// pixels from its anchor; the owner has reduced motion on).
//
// For each surface, opened the way a person opens it, the gap between the
// surface's box and its anchor's (0 when they touch or overlap; a point for
// a surface opened at the pointer), and the surface's own top left, in both
// motion settings. A case fails when its gap is past its limit in either
// setting, or when the two settings put the surface more than 2px apart.
//
//   surfaces  a note card's kebab, a Library card's kebab (escaped), a
//             select's list, a '?' help popover, a row menu at the pointer,
//             the graph's node panel, the tour card, the command palette,
//             the text selection popup, the chat's citation peek (with the
//             fake answer model), and the companion's menu
//   not here  the date and time fields are the browser's own pickers; the
//             graph's node tooltip is the canvas's `title`
//
//   BASE=http://127.0.0.1:8830 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers \
//     node scratchpad/ui-sweeps/anchorsmotion.js        (exits 1 on a miss)
//   SIZES=1440x900,1440x600  ONLY=kebab,help,...  NOPEEK=1 skips the chat
//   OVERRIDE_CSS=02-chat-graph.css=<file> measures an older stylesheet
const path = require('path');
const http = require('http');
const { spawn } = require('child_process');
const { boot } = require('./lib.js');

const ROOT = path.resolve(__dirname, '..', '..');
const PY = process.env.SWEEP_PY || require('./lib.js').venvPython();
const FAKE_PORT = Number(process.env.FAKE_PORT || 8932);
const FAKE = `http://127.0.0.1:${FAKE_PORT}/v1`;
const SIZES = (process.env.SIZES || '1440x900,1440x600').split(',');
const ONLY = process.env.ONLY ? new Set(process.env.ONLY.split(',')) : null;
const NOTES = [
  'Kyoto trip: book the ryokan in Arashiyama six months out; the trains can wait.',
  'Half marathon week 4: easy pace is still too fast, slow the Tuesday run until it is boring.',
  'Questions for Thursday: who owns the migration after launch, and the old export format.',
  'Sourdough, third attempt: a 20 hour cold proof gave a better crumb, the base is still pale.',
];

//: How far a surface may sit from its anchor. A menu hangs 4px under its
//: opener; a popover 10px; a panel at the pointer 12px; the tour card beside
//: its control within its own gap; the palette has no anchor (its limit is
//: only the agreement between the two settings).
const LIMIT = { kebab: 8, libkebab: 8, select: 8, help: 14, rowmenu: 4, graph: 16, tour: 24, palette: Infinity, selection: 16, peek: 14, companion: 8 };

//: Each opener runs in the page, opens its surface, and returns
//: { anchor: [l, t, r, b] } or { point: [x, y] }, plus how to find the
//: surface; `surface` below reads it once things have settled.
// Wait for what the next step needs, not for a count of seconds: this sweep ran 2 motions x 2 sizes x
// 12 surfaces with a fixed pause before each, most of it spent looking at a page that was ready.
const until = (page, fn, arg, timeout = 15000) => page.waitForFunction(fn, arg, { timeout, polling: 25 }).catch(() => null);
// A page is ready when what the step will measure has stopped moving: `key` returns a string for the
// thing (its rect, say) and it must read the same for five polls in a row (200 ms). A list that re-renders
// once its rows have come, a modal growing in, a smooth scroll, all read as "there" to `until` alone and
// then moved the opener out from under the click (kebab 1440x600 gap 115, the help popover 100px low).
const stable = (page, key) => page.waitForFunction(({ src }) => {
  const k = String(new Function(`return (${src})()`)());
  const w = window.__sweepStable || (window.__sweepStable = { k: '', n: 0 });
  w.n = k === w.k && k !== '' && k !== 'null' ? w.n + 1 : 0;
  w.k = k;
  return w.n >= 5;
}, { src: key.toString() }, { timeout: 8000, polling: 40 }).catch(() => null);
const OPEN = {
  async kebab(page) {
    await page.evaluate(() => switchTab('notes'));
    // A pause, not a condition: the Notes list reflows a second after its rows are in (the first opener
    // moves from x=1184 to x=869 at 1440x600), and a condition that read "there" took the early one.
    await page.waitForTimeout(1200);
    const at = await page.evaluate(() => {
      const opener = [...document.querySelectorAll('#entry-list > li .menu-wrap > button[aria-haspopup]')].find((b) => b.getClientRects().length);
      if (!opener) return null;
      opener.scrollIntoView({ block: 'center' });
      const r = opener.getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2];
    });
    if (!at) return null;
    await page.mouse.move(at[0], at[1]);
    await page.mouse.click(at[0], at[1]);
    return { anchorSel: '#entry-list [aria-expanded="true"]', surfaceSel: '.action-menu:not(.hidden)' };
  },
  async libkebab(page) {
    await page.evaluate(() => switchTab('library'));
    await until(page, () => document.querySelector('#library-grid .library-card .library-card-menu > button'));
    await stable(page, () => JSON.stringify([...document.querySelectorAll('#library-grid .library-card')].map((c) => c.getBoundingClientRect().top | 0)));
    const at = await page.evaluate(() => {
      const cards = [...document.querySelectorAll('#library-grid .library-card')].filter((c) => c.getClientRects().length);
      //: The lowest card on screen, so the menu has to flip or escape.
      const card = cards.filter((c) => c.getBoundingClientRect().bottom < innerHeight - 40)[0];
      const opener = card?.querySelector('.library-card-menu > button');
      if (!opener) return null;
      const r = opener.getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2];
    });
    if (!at) return null;
    await page.mouse.move(at[0], at[1]);
    await page.waitForTimeout(100);
    await page.mouse.click(at[0], at[1]);
    return { anchorSel: '#library-grid [aria-expanded="true"]', surfaceSel: '.action-menu:not(.hidden)' };
  },
  async select(page) {
    await page.evaluate(() => switchTab('library'));
    await until(page, () => document.getElementById('library-sort')?.closest('.select-shell')?.querySelector('.select-opener')?.getClientRects().length);
    const ok = await page.evaluate(() => Boolean(document.getElementById('library-sort')?.closest('.select-shell')?.querySelector('.select-opener')?.getClientRects().length));
    if (!ok) return null;
    await page.click('#library-sort ~ .select-opener');
    return { anchorSel: '.select-opener[aria-expanded="true"]', surfaceSel: '.select-menu:not(.hidden)' };
  },
  async help(page) {
    //: Settings, where most of the '?'s are, and a dialog narrower than the
    //: window, which is what the popover clamps itself to. The lowest one
    //: whose button is on screen and on top, so it has to choose a side.
    await page.evaluate(() => openSettingsModal('models'));
    // A pause: the Models page builds its lower sections lazily and the lowest '?' on screen is the one
    // this picks, so reading early chose a different trigger (the popover 100px higher).
    await page.waitForTimeout(1200);
    const id = await page.evaluate(() => {
      const shown = [...document.querySelectorAll('#settings-modal [data-help-for]')].filter((b) => {
        const r = b.getBoundingClientRect();
        return r.width && r.top > 40 && r.bottom < innerHeight - 40 && b.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2));
      });
      const trigger = shown.pop();
      if (!trigger) return null;
      trigger.dataset.sweepHelp = '1';
      return trigger.dataset.helpFor;
    });
    if (!id) return null;
    await page.click('[data-sweep-help="1"]');
    return { anchorSel: '[data-sweep-help="1"]', surfaceSel: `#${id}`, close: async () => { await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.evaluate(() => { if (typeof closeSettingsModal === 'function') closeSettingsModal(); }).catch(() => null); } };
  },
  async rowmenu(page) {
    await page.evaluate(() => switchTab('library'));
    await until(page, () => document.querySelector('#library-grid .library-card'));
    await stable(page, () => JSON.stringify([...document.querySelectorAll('#library-grid .library-card')].map((c) => c.getBoundingClientRect().top | 0)));
    const at = await page.evaluate(() => {
      const card = [...document.querySelectorAll('#library-grid .library-card')].filter((c) => c.getClientRects().length && c.getBoundingClientRect().bottom < innerHeight - 40)[0];
      if (!card) return null;
      const r = card.getBoundingClientRect();
      return [Math.round(r.left + 30), Math.round(r.top + r.height / 2)];
    });
    if (!at) return null;
    await page.mouse.click(at[0], at[1], { button: 'right' });
    return { point: at, surfaceSel: '.action-menu:not(.hidden)' };
  },
  async graph(page) {
    await page.evaluate(() => switchTab('graph'));
    await until(page, () => typeof graphNodesRef !== 'undefined' && graphNodesRef && graphNodesRef.length && document.getElementById('graph-box')?.getBoundingClientRect().width, null, 20000);
    await page.waitForTimeout(500);
    const at = await page.evaluate(async () => {
      //: Pressed on the node itself: an undragged popup stands beside its own node (INBOX 1413,
      //: `graphPopupFollowSpot`), so a press at a fixed point away from it measured the distance
      //: to that point, not to the anchor (L-ui-modernisation-60: 135px).
      const s = typeof gcTab !== 'undefined' ? gcTab : null;
      const box = document.getElementById('graph-box').getBoundingClientRect();
      const c = s?.canvas?.getBoundingClientRect();
      const t = s?.transform;
      const at = (n) => [c.left + n.x * t.k + t.x, c.top + n.y * t.k + t.y];
      const inside = ([x, y]) => x > box.left + box.width * 0.2 && x < box.left + box.width * 0.7 && y > box.top + box.height * 0.2 && y < box.bottom - box.height * 0.2;
      const node = c && t ? [...(s.byId?.values() || [])].sort((a, b) => String(a.id).localeCompare(String(b.id))).find((n) => Number.isFinite(n.x) && inside(at(n))) : null;
      if (!node) return null;
      const [x, y] = at(node).map(Math.round);
      await openGraphPopup({ clientX: x, clientY: y, stopPropagation() {}, preventDefault() {} }, node);
      return [x, y];
    });
    if (!at) return null;
    //: An undragged popup stands beside its own node, not at the click (INBOX 1413, `graphPopupFollowSpot`:
    //: the node's radius plus 12px, on the right, else the left, under, over), and follows it as the map
    //: settles. The click point was the anchor until then and read 107 to 132px off. The anchor is the
    //: node's own box on screen, read in the same breath as the surface.
    return {
      anchorFn: () => {
        const s = gcTab;
        const node = s && s.byId && graphPopupId != null ? s.byId.get(graphPopupId) : null;
        if (!node) return null;
        const c = s.canvas.getBoundingClientRect();
        const t = s.transform;
        const x = c.left + node.x * t.k + t.x;
        const y = c.top + node.y * t.k + t.y;
        const r = Math.max(4, (node.r || 6) * t.k);
        return [x - r, y - r, x + r, y + r].map((v) => Math.round(v));
      },
      surfaceSel: '#graph-popup:not(.hidden)',
    };
  },
  async tour(page) {
    await page.evaluate(() => switchTab('dashboard'));
    await page.waitForTimeout(800);
    const ok = await page.evaluate(() => { if (typeof openTour !== 'function') return false; openTour(); return true; });
    if (!ok) return null;
    await page.waitForTimeout(1500);
    //: A step that points at a control (the first one may be a welcome).
    for (let i = 0; i < 4; i += 1) {
      const has = await page.evaluate(() => Boolean(openTour.sweep.run && openTour.sweep.run.el));
      if (has) break;
      await page.click('#tour-next').catch(() => null);
      await page.waitForTimeout(1200);
    }
    await page.evaluate(() => { const run = openTour.sweep.run; if (run?.el) run.el.dataset.sweepTour = '1'; });
    return { anchorSel: '[data-sweep-tour="1"]', surfaceSel: '#tour-card:not(.hidden)', close: async () => { await page.evaluate(() => { document.querySelector('[data-sweep-tour]')?.removeAttribute('data-sweep-tour'); if (typeof closeTour === 'function') closeTour(); else document.getElementById('tour-skip')?.click(); }); } };
  },
  async palette(page) {
    await page.evaluate(() => switchTab('dashboard'));
    await page.waitForTimeout(200);
    await page.evaluate(() => openPalette());
    return { surfaceSel: '#palette-overlay:not(.hidden) .palette-card, #palette-overlay:not(.hidden) > *' };
  },
  async selection(page) {
    await page.evaluate(() => switchTab('notes'));
    // A pause: the Notes list reflows about a second after its rows are in (see `kebab`), and a drag
    // measured before that selected nothing ("could not open", once in four runs).
    await page.waitForTimeout(1000);
    const found = await page.evaluate(() => {
      const body = [...document.querySelectorAll('#entry-list > li .entry-content, #entry-list > li .entry-body, #entry-list > li p')].find((el) => el.textContent.trim().length > 30 && el.getClientRects().length);
      if (!body) return null;
      body.scrollIntoView({ block: 'center', behavior: 'instant' });
      return true;
    });
    // The list scrolls smoothly (the app's own scroll-behavior), so the card is measured after it has
    // stopped; measured at once, the pointer went where the text had been 117px away.
    await page.waitForTimeout(900);
    const rect = !found ? null : await page.evaluate(() => {
      const body = [...document.querySelectorAll('#entry-list > li .entry-content, #entry-list > li .entry-body, #entry-list > li p')].find((el) => el.textContent.trim().length > 30 && el.getClientRects().length);
      const r = body.getBoundingClientRect();
      // The popup sits at the pointer's release (selection.js, "off the cursor"), so the drag ends on the
      // first line's own last character: a drag that runs past a short line parked the pointer, and the
      // popup, 117px from the text the anchor is measured on.
      const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
      let node = walker.nextNode();
      while (node && !node.textContent.trim()) node = walker.nextNode();
      const line = document.createRange();
      line.selectNodeContents(node);
      const first = line.getClientRects()[0];
      return [r.left + 4, first.top + first.height / 2, Math.min(r.left + 200, first.right - 2)];
    });
    if (!rect) return null;
    await page.mouse.move(rect[0], rect[1]);
    await page.mouse.down();
    await page.mouse.move(rect[2], rect[1], { steps: 6 });
    await page.mouse.up();
    const sel = await page.evaluate(() => {
      const s = getSelection();
      if (!s || s.isCollapsed) return null;
      const r = s.getRangeAt(0).getBoundingClientRect();
      return [r.left, r.top, r.right, r.bottom];
    });
    if (!sel) return null;
    return { anchor: sel, surfaceSel: '#selection-popup:not(.hidden), .selection-popup:not(.hidden)' };
  },
  async companion(page) {
    await page.evaluate(() => switchTab('dashboard'));
    await until(page, () => document.querySelector('#nm-buddy .nm-buddy-face') && !(nmb.anim && nmb.anim.playState === 'running'));
    //: The ledge it is dropped on is the nearest one, and the Dashboard's widgets fill in for a second
    //: (a ledge appears at x=660): dropped before that, 'reduced' put it 360px from where 'full' did.
    await stable(page, () => JSON.stringify([...document.querySelectorAll('#tab-dashboard .card')].map((c) => { const r = c.getBoundingClientRect(); return [r.left | 0, r.top | 0, r.height | 0]; })));
    await page.waitForTimeout(500);
    const at = await page.evaluate(() => {
      const buddy = document.getElementById('nm-buddy');
      if (!buddy || typeof nameMarkBuddyDrop !== 'function') return null;
      nameMarkBuddyMoveTo(buddy, nameMarkBuddyDrop(300, innerHeight - 45), true);
      clearTimeout(nmb.timer);
      clearTimeout(nmb.placeTimer);
      nmb.placeTimer = 1;
      return true;
    });
    if (!at) return null;
    await until(page, () => !(nmb.anim && nmb.anim.playState === 'running'), null, 8000);
    //: Drawn and takes the pointer: a right-click on a figure still coming in landed on the dashboard card
    //: under it (elementFromPoint gave a card's div) and opened nothing, in either setting.
    await until(page, () => { const f = document.querySelector('#nm-buddy .nm-buddy-face'); const r = f.getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height * 0.45); return !!e && f.contains(e); }, null, 8000);
    await page.waitForTimeout(100);
    const face = await page.evaluate(() => { const r = document.querySelector('#nm-buddy .nm-buddy-face').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * 0.45]; });
    await page.mouse.click(face[0], face[1], { button: 'right' });
    // The menu is lazy (companion-menu.js): read it once its file has come.
    await page.waitForFunction(() => nmb.menu && !nmb.menu.classList.contains('hidden'), null, { timeout: 15000 }).catch(() => null);
    return { anchorSel: '#nm-buddy .nm-buddy-face', surfaceSel: '.action-menu:not(.hidden)' };
  },
};

function box(page, sel) {
  return page.evaluate((s) => {
    const el = [...document.querySelectorAll(s)].find((e) => e.getClientRects().length && e.getBoundingClientRect().width);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return [r.left, r.top, r.right, r.bottom].map((v) => Math.round(v));
  }, sel);
}

function gapBetween(a, b) {
  const dx = Math.max(0, b[0] - a[2], a[0] - b[2]);
  const dy = Math.max(0, b[1] - a[3], a[1] - b[3]);
  return Math.max(dx, dy);
}

async function closeAll(page) {
  await page.keyboard.press('Escape');
  await page.keyboard.press('Escape');
  await page.evaluate(() => {
    document.querySelector('[data-sweep-help]')?.removeAttribute('data-sweep-help');
    if (typeof closeActionMenus === 'function') closeActionMenus();
    if (typeof closeHelpPopovers === 'function') closeHelpPopovers();
    getSelection()?.removeAllRanges();
    document.getElementById('graph-popup')?.classList.add('hidden');
    if (typeof closePalette === 'function' && !document.getElementById('palette-overlay')?.classList.contains('hidden')) closePalette();
  }).catch(() => null);
  //: The pointer parked in the corner: the selection drag leaves it over the list, and the companion
  //: (which looks and walks toward a pointer) was then found 360px from where the next step put it.
  const vp = page.viewportSize();
  if (vp) await page.mouse.move(vp.width - 3, 3);
  await page.waitForTimeout(120);
}

function waitForFake() {
  return new Promise((resolve) => {
    let tries = 0;
    const poke = () => {
      const req = http.get(`${FAKE}/models`, (res) => { res.resume(); resolve(true); });
      req.on('error', () => (++tries > 40 ? resolve(false) : setTimeout(poke, 250)));
    };
    poke();
  });
}

async function openPeek(page) {
  await page.evaluate(() => switchTab('chat'));
  await page.waitForTimeout(300);
  const found = await page.evaluate(async () => {
    const list = await apiJson('/conversations?limit=20');
    for (const conv of list.items || list) {
      await openConversation(conv.id);
      for (let i = 0; i < 20 && !document.querySelector('#chat-messages .answer-citation-link'); i += 1) await new Promise((r) => setTimeout(r, 25));
      if (document.querySelector('#chat-messages .answer-citation-link')) return true;
    }
    return false;
  });
  if (!found) return null;
  await stable(page, () => JSON.stringify(document.querySelector('#chat-messages .answer-citation-link')?.getBoundingClientRect()));
  const at = await page.evaluate(() => {
    const link = document.querySelector('#chat-messages .answer-citation-link');
    link.scrollIntoView({ block: 'center' });
    const r = link.getBoundingClientRect();
    return [r.left + r.width / 2, r.top + r.height / 2];
  });
  await page.mouse.click(at[0], at[1]);
  return { anchorSel: '.answer-citation-link[aria-expanded="true"]', surfaceSel: '#citation-peek' };
}

(async () => {
  const T0 = Date.now();
  let fake = null;
  const peek = !process.env.NOPEEK && (!ONLY || ONLY.has('peek'));
  if (peek) {
    fake = spawn(PY, [path.join(ROOT, 'scratchpad', 'fake_answer_server.py'), String(FAKE_PORT)], { cwd: ROOT, stdio: 'ignore' });
    await waitForFake();
  }
  const results = {};
  try {
    for (const motion of ['reduce', 'no-preference']) {
      for (const size of SIZES) {
        const [w, h] = size.split('x').map(Number);
        const { browser, page } = await boot({ viewport: { width: w, height: h }, reducedMotion: motion });
        try {
          //: The page can reload once more after `boot` returns (a new
          //: service worker after a server restart takes over and reloads,
          //: settings-wiring.js), so the setup is tried again after one.
          const ready = async () => {
            await page.waitForFunction(() => typeof switchTab === 'function' && typeof apiJson === 'function', null, { timeout: 20000 });
            await page.waitForTimeout(600);
          };
          await ready();
          const setup = (args) => page.evaluate(async ({ notes, base, withPeek }) => {
            //: Performance mode (on by itself on a small machine) stills the
            //: page too; off, so the two settings are the only difference.
            localStorage.setItem('perf', 'off');
            if (typeof applyAppearance === 'function') applyAppearance();
            const have = await apiJson('/entries?limit=10').catch(() => []);
            const n = (have.items || have).length;
            for (let i = n; i < notes.length; i += 1) await api('/entries', { method: 'POST', body: JSON.stringify({ content: notes[i] }) });
            const b = $('avatar-buddy');
            if (b) { b.value = 'atlas'; b.dispatchEvent(new Event('change', { bubbles: true })); }
            if (withPeek) {
              await api('/models/provider', { method: 'POST', body: JSON.stringify({ provider: 'openai', base_url: base }) }).catch(() => null);
              await api('/models/chat-model', { method: 'POST', body: JSON.stringify({ name: 'fake-answerer' }) }).catch(() => null);
            }
          }, args);
          const args = { notes: NOTES, base: FAKE, withPeek: peek };
          await setup(args).catch(async () => { await ready(); await setup(args); });
          if (peek) {
            //: One answered chat with citation marks, once per data dir.
            const has = await page.evaluate(async () => {
              const list = await apiJson('/conversations?limit=20');
              return (list.items || list).some((c) => /anchors sweep/.test(c.title || ''));
            });
            if (!has) {
              await page.evaluate(() => switchTab('chat'));
              await page.waitForTimeout(800);
              await page.evaluate(() => newChatConversation());
              await page.click('#chat-input');
              await page.keyboard.type('anchors sweep: what do my notes say about the trip, the run and Thursday?');
              await page.keyboard.press('Enter');
              await page.waitForFunction(() => chatController, null, { timeout: 5000 }).catch(() => null);
              await page.waitForFunction(() => !chatController, null, { timeout: 60000, polling: 200 }).catch(() => null);
              await page.waitForTimeout(800);
            }
          }
          const names = [...Object.keys(OPEN), ...(peek ? ['peek'] : [])].filter((n) => !ONLY || ONLY.has(n));
          for (const name of names) {
            await closeAll(page);
            let how = null;
            try {
              how = name === 'peek' ? await openPeek(page) : await OPEN[name](page);
            } catch (e) {
              how = { error: String(e).slice(0, 120) };
            }
            const key = `${name} ${size}`;
            results[key] = results[key] || {};
            if (!how || how.error) {
              results[key][motion] = { skipped: how?.error || 'could not open' };
              continue;
            }
            // The surface is there and has stopped moving (two frames the same), not a fixed 450 ms.
            await page.evaluate(() => { window.__sweepKey = null; });
            await page.waitForFunction((sel) => {
              const el = [...document.querySelectorAll(sel)].find((e) => e.getClientRects().length && e.getBoundingClientRect().width);
              if (!el) return false;
              const r = el.getBoundingClientRect();
              const key = [r.left, r.top, r.width, r.height].map((v) => v.toFixed(1)).join();
              //: Still for 400 ms, not two frames: the graph panel's height changes once its content is in
              //: (409 then 429 px), and it stands from the bottom edge, so its top moved with it.
              if (window.__sweepKey !== key || el.getAnimations().length) { window.__sweepKey = key; window.__sweepSince = performance.now(); return false; }
              return performance.now() - window.__sweepSince >= 400;
            }, how.surfaceSel, { timeout: 4000, polling: 50 }).catch(() => null);
            const surface = await box(page, how.surfaceSel);
            const anchor = how.point ? [how.point[0], how.point[1], how.point[0], how.point[1]] : how.anchor || (how.anchorFn ? await page.evaluate(how.anchorFn) : how.anchorSel ? await box(page, how.anchorSel) : null);
            results[key][motion] = {
              surface,
              anchor,
              gap: surface && anchor ? gapBetween(surface, anchor) : null,
              inside: surface ? surface[0] >= 0 && surface[1] >= 0 && surface[2] <= w && surface[3] <= h : false,
            };
            if (how.close) await how.close();
          }
        } finally {
          await browser.close();
        }
      }
    }
  } finally {
    if (fake) fake.kill();
  }
  let failed = 0;
  for (const [key, both] of Object.entries(results)) {
    const name = key.split(' ')[0];
    const on = both.reduce || {};
    const off = both['no-preference'] || {};
    if (on.skipped || off.skipped) {
      console.log(`skip ${key}: ${on.skipped || off.skipped}`);
      continue;
    }
    const problems = [];
    for (const [label, m] of [['reduced', on], ['full', off]]) {
      if (!m.surface) problems.push(`${label}: no surface`);
      else {
        if (m.gap !== null && m.gap > LIMIT[name]) problems.push(`${label}: ${m.gap}px from its anchor`);
        if (!m.inside) problems.push(`${label}: outside the window`);
      }
    }
    if (on.surface && off.surface) {
      //: Only where the two runs have the same anchor: a row menu is where the card was pressed and a graph
      //: panel is beside its node, and the card (library layout settling) and the node (the force layout is
      //: not the same twice, 17px) are not always where they were in the other run, so the surfaces differ
      //: by the anchors' difference, or are held by the window's edge. The gap limit above is what says the
      //: surface follows its anchor in each setting; the two settings are compared where the anchor agrees.
      const same = !on.anchor || !off.anchor || on.anchor.every((v, i) => Math.abs(v - off.anchor[i]) <= 2);
      const moved = same ? Math.max(Math.abs(on.surface[0] - off.surface[0]), Math.abs(on.surface[1] - off.surface[1])) : 0;
      if (moved > 2) problems.push(`the two settings put it ${moved}px apart`);
    }
    if (problems.length) failed += 1;
    console.log(`${problems.length ? 'FAIL' : 'ok  '} ${key}: gap ${on.gap ?? '-'} / ${off.gap ?? '-'} (reduced / full), surface ${JSON.stringify(on.surface)} / ${JSON.stringify(off.surface)} anchor ${JSON.stringify(on.anchor)} / ${JSON.stringify(off.anchor)}${problems.length ? `: ${problems.join('; ')}` : ''}`);
  }
  console.log(`${Math.round((Date.now() - T0) / 1000)} s`);
  console.log(failed ? `FAIL ${failed}` : 'PASS');
  process.exitCode = failed ? 1 : 0;
})();
