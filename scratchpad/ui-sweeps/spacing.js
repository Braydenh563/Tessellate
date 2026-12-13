// Spacing faults, counted (lane W, the owner 2026-12-13: "there are a lot of ui
// gap and spacing issues around"). Four kinds, each measured with
// getBoundingClientRect and getComputedStyle on every surface the owner named:
//
//   (a) cramped: two interactive controls side by side on one line whose gap is
//       under var(--space-1), where at least one draws a box (a fill or an edge at
//       rest, or a fill on hover), so the boxes or the hover veil touch.
//   (b) hugging: a button or link with words and a fill (at rest, or from a
//       :hover/:active rule that matches it) whose inline padding is zero, so the
//       fill ends at the first and last letter.
//   (c) touching: text inside a card, pill or chip (a class token ending in
//       card, pill or chip that draws a fill or an edge) within 2px of that edge.
//   (d) orphan: an icon-only button alone on its own line, with nothing beside it
//       to say what it acts on.
//
// Joined controls (tab rows, segmented wells, split buttons) touch on purpose and
// are not counted. Exits 1 when any count is above zero.
//
//   BASE=http://127.0.0.1:8781 THEME=dark node scratchpad/ui-sweeps/spacing.js
//   WIDTHS=1440,1920,390 (390 runs with touch); ONLY=settings to run one surface.
const { boot, newBoard } = require('./lib.js');

const WIDTHS = (process.env.WIDTHS || '1440,1920,390').split(',').map(Number);
const ONLY = process.env.ONLY || '';
const TABS = ['dashboard', 'notes', 'chat', 'graph', 'timeline', 'reminders', 'documents', 'library'];
const LIBRARY = ['documents', 'docs', 'whiteboard', 'media', 'recordings', 'skills', 'links', 'contents'];

const AUDIT = () => {
  const px = (v) => parseFloat(v) || 0;
  const probe = document.createElement('div');
  probe.style.width = 'var(--space-1)';
  probe.style.position = 'absolute';
  document.body.append(probe);
  const SPACE1 = probe.getBoundingClientRect().width;
  probe.remove();
  const where = (el) => {
    const id = el.id ? `#${el.id}` : '';
    const cls = [...el.classList].slice(0, 2).join('.');
    const text = (el.textContent || el.getAttribute('aria-label') || el.title || '').replace(/\s+/g, ' ').trim().slice(0, 24);
    return `${el.tagName.toLowerCase()}${id}${cls ? '.' + cls : ''}${text ? ' "' + text + '"' : ''}`;
  };
  //: Visible and not clipped away by an overflow ancestor; returns the visible rect.
  const shown = (el) => {
    if (!el.checkVisibility || !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) return null;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return null;
    let { left, top, right, bottom } = r;
    for (let a = el.parentElement; a && a !== document.documentElement; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
        const b = a.getBoundingClientRect();
        left = Math.max(left, b.left); right = Math.min(right, b.right);
        top = Math.max(top, b.top); bottom = Math.min(bottom, b.bottom);
        if (right - left < 1 || bottom - top < 1) return null;
      }
      if (cs.position === 'fixed') break;
    }
    if (right < 0 || bottom < 0 || left > innerWidth) return null;
    //: The clipped rect, so a row cut off at its scroller's edge is not read as beside the status bar.
    return { left, top, right, bottom, width: right - left, height: bottom - top };
  };
  //: Under a dialog: the hit test at its middle lands on something that is not it.
  const covered = (el, r) => {
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return false;
    const hit = document.elementFromPoint(x, y);
    return !!hit && !el.contains(hit) && !hit.contains(el) && !!hit.closest('dialog, [role="dialog"], .lock-overlay, .modal, [aria-modal="true"]') && !el.closest('dialog, [role="dialog"], .lock-overlay, .modal, [aria-modal="true"]');
  };
  const transparent = (c) => !c || c === 'transparent' || /rgba?\([^)]*,\s*0\)$/.test(c) || / \/ 0\)$/.test(c);
  const restBox = (el) => {
    const cs = getComputedStyle(el);
    if (!transparent(cs.backgroundColor) || cs.backgroundImage !== 'none') return true;
    for (const s of ['Top', 'Right', 'Bottom', 'Left']) {
      if (px(cs[`border${s}Width`]) > 0 && cs[`border${s}Style`] !== 'none' && !transparent(cs[`border${s}Color`])) return true;
    }
    return false;
  };
  //: The :hover and :active rules that paint a fill, with those states taken out
  //: of the selector so `matches` answers "would this element get it".
  if (!window.__hoverFill) {
    const out = [];
    const split = (sel) => {
      const parts = []; let depth = 0, cur = '';
      for (const ch of sel) {
        if (ch === '(') depth++; else if (ch === ')') depth--;
        if (ch === ',' && !depth) { parts.push(cur); cur = ''; } else cur += ch;
      }
      parts.push(cur);
      return parts;
    };
    const fills = (st) => {
      const bg = st.getPropertyValue('background-color') || st.getPropertyValue('background');
      return bg && !/^(transparent|none|inherit|initial|unset|rgba\(0,\s*0,\s*0,\s*0\))$/.test(bg.trim());
    };
    const walk = (rules) => {
      for (const r of rules) {
        if (r.media && r.cssRules) { if (matchMedia(r.media.mediaText).matches) walk(r.cssRules); continue; }
        if (r.selectorText === undefined && r.cssRules) { walk(r.cssRules); continue; }
        if (!r.selectorText || !/:hover|:active/.test(r.selectorText) || !fills(r.style)) continue;
        for (const part of split(r.selectorText)) {
          if (!/:hover|:active/.test(part) || /:not\([^)]*:(hover|active)/.test(part)) continue;
          const sel = part.replace(/:(hover|active)\b/g, ':is(*)');
          try { document.querySelector(sel); out.push(sel); } catch (e) {}
        }
      }
    };
    for (const sh of document.styleSheets) { try { walk(sh.cssRules); } catch (e) {} }
    window.__hoverFill = out;
  }
  const hoverCache = new Map();
  const hoverFill = (el) => {
    if (!hoverCache.has(el)) hoverCache.set(el, window.__hoverFill.some((s) => { try { return el.matches(s); } catch (e) { return false; } }));
    return hoverCache.get(el);
  };
  const boxed = (el) => restBox(el) || hoverFill(el);
  //: Joined on purpose: a well of segments, a split control, a tab bar's cells, a table head, and the
  //: code and table bar, which is the `.seg` grammar (one tinted shell, 2px between items; cdf881fba).
  const JOINED = '[role="tablist"], [role="radiogroup"], .seg, .seg-multi, .code-actions, .split-button, .suggested-tag, .value-field, .timeline-days, .tab-bar, #phone-tab-dock, thead, .cm-editor, [role="grid"], [role="menu"], [role="listbox"]';
  const joined = (a, b) => { for (let g = a.closest(JOINED); g; g = g.parentElement && g.parentElement.closest(JOINED)) if (g.contains(b)) return true; return false; };
  //: A text rect cut to what its overflow ancestors (up to `stop`) let show.
  const clip = (t, from, stop) => {
    let { left, right, top, bottom } = t;
    for (let a = from; a; a = a.parentElement) {
      const cs = getComputedStyle(a);
      //: A visually hidden label (clip-path inset 50%, the phone's back-to-boards word) shows nothing.
      if (/inset\(50%/.test(cs.clipPath) || /rect\(0px,? 0px,? 0px,? 0px\)/.test(cs.clip)) return { left: 0, right: 0, top: 0, bottom: 0, width: 0, height: 0 };
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
        const b = a.getBoundingClientRect();
        //: An ellipsis ends the words at the content box; a plain clip at the padding box.
        const e = cs.textOverflow === 'ellipsis';
        left = Math.max(left, b.left + px(cs.borderLeftWidth) + (e ? px(cs.paddingLeft) : 0)); right = Math.min(right, b.right - px(cs.borderRightWidth) - (e ? px(cs.paddingRight) : 0));
        top = Math.max(top, b.top + px(cs.borderTopWidth)); bottom = Math.min(bottom, b.bottom - px(cs.borderBottomWidth));
      }
      if (a === stop) break;
    }
    return { left, right, top, bottom, width: right - left, height: bottom - top };
  };
  const words = (el) => (el.innerText || '').replace(/\s+/g, ' ').trim();

  const out = { cramped: [], hugging: [], touching: [], orphan: [] };
  const controls = [...document.querySelectorAll('button, a[href], select, input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"]), textarea, [role="button"], summary')]
    //: The resize grip is a sticky corner hung in the card's padding (panelMovable): it rides
    //: over the last row by design and has no hover fill, only opacity.
    .filter((el) => !el.closest('[inert], .hidden, [aria-hidden="true"]') && !el.matches('.panel-grip'))
    .map((el) => ({ el, r: shown(el) })).filter((x) => x.r && x.r.width >= 4 && x.r.height >= 4 && !covered(x.el, x.r));

  // (a) cramped neighbours.
  for (let i = 0; i < controls.length; i++) {
    for (let j = 0; j < controls.length; j++) {
      if (i === j) continue;
      const A = controls[i], B = controls[j];
      if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
      const gap = B.r.left - A.r.right;
      if (gap < -0.5 || gap >= SPACE1 - 0.5) continue;
      const overlap = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
      if (overlap < 0.5 * Math.min(A.r.height, B.r.height)) continue;
      if (joined(A.el, B.el)) continue;
      if (!boxed(A.el) && !boxed(B.el)) continue;
      out.cramped.push(`${where(A.el)} | ${where(B.el)} gap ${gap.toFixed(1)}`);
    }
  }

  // (b) a fill that hugs the words.
  for (const { el } of controls) {
    if (!/^(BUTTON|A|SUMMARY)$/.test(el.tagName) && el.getAttribute('role') !== 'button') continue;
    if (!words(el)) continue;
    const cs = getComputedStyle(el);
    if (px(cs.paddingLeft) >= 1 && px(cs.paddingRight) >= 1) continue;
    if (cs.display === 'inline' && !restBox(el)) continue; // a link inside a sentence
    if (!boxed(el)) continue;
    //: Hugging is the words' ink at the fill's edge, measured, not the padding read:
    //: a round status dot has no padding and a glyph well inside it.
    const r = el.getBoundingClientRect();
    let l = Infinity, rt = -Infinity;
    const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = tw.nextNode(); n; n = tw.nextNode()) {
      if (!n.data.trim() || !n.parentElement.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
      const g = document.createRange(); g.selectNodeContents(n);
      for (const raw of g.getClientRects()) { const t = clip(raw, n.parentElement, el); if (t.width >= 2 && t.height >= 2) { l = Math.min(l, t.left); rt = Math.max(rt, t.right); } }
    }
    if (l === Infinity) continue;
    const gl = l - r.left - px(cs.borderLeftWidth), gr = r.right - px(cs.borderRightWidth) - rt;
    if (Math.min(gl, gr) >= 1.5) continue;
    out.hugging.push(`${where(el)} ink ${gl.toFixed(1)}/${gr.toFixed(1)}`);
  }

  // (c) text touching a card, pill or chip edge.
  const isShell = (el) => [...el.classList].some((c) => /(^|[-_])(card|pill|chip)$/.test(c));
  const edged = new Map();
  const edgeOf = (el) => {
    if (!edged.has(el)) edged.set(el, restBox(el));
    return edged.get(el);
  };
  //: Text in a scroller inside the card meets the card's top or bottom only as it scrolls past.
  const scrolled = (el, c) => { for (let a = el; a && a !== c; a = a.parentElement) if (/(auto|scroll|hidden)/.test(getComputedStyle(a).overflowY)) return true; return false; };
  const shells = [...document.querySelectorAll('[class*="card"], [class*="pill"], [class*="chip"]')].filter((el) => isShell(el) && edgeOf(el) && shown(el));
  for (const c of shells) {
    const cr = c.getBoundingClientRect(), cs = getComputedStyle(c);
    const inner = { l: cr.left + px(cs.borderLeftWidth), r: cr.right - px(cs.borderRightWidth), t: cr.top + px(cs.borderTopWidth), b: cr.bottom - px(cs.borderBottomWidth) };
    const card = /card$/.test([...c.classList].find((k) => /(card|pill|chip)$/.test(k)) || '');
    const tw = document.createTreeWalker(c, NodeFilter.SHOW_TEXT);
    let worst = null;
    for (let n = tw.nextNode(); n; n = tw.nextNode()) {
      if (!n.data.trim()) continue;
      let owner = n.parentElement;
      while (owner && owner !== c && !edgeOf(owner)) owner = owner.parentElement;
      if (owner !== c) continue;
      const host = n.parentElement;
      if (!host.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
      const range = document.createRange(); range.selectNodeContents(n);
      for (const raw of range.getClientRects()) {
        const t = clip(raw, host, c);
        if (t.width < 2 || t.height < 2) continue;
        const gaps = [['left', t.left - inner.l], ['right', inner.r - t.right]];
        if (card && !scrolled(host, c)) gaps.push(['top', t.top - inner.t], ['bottom', inner.b - t.bottom]);
        for (const [side, g] of gaps) {
          if (g < 2) worst = `${side} ${g.toFixed(1)}`;
        }
      }
    }
    if (worst) out.touching.push(`${where(c)} ${worst}`);
  }

  // (d) icon-only buttons alone on a line.
  for (const { el, r } of controls) {
    if (el.tagName !== 'BUTTON' && el.getAttribute('role') !== 'button') continue;
    if (words(el)) continue;
    const pos = getComputedStyle(el).position;
    if (pos === 'absolute' || pos === 'fixed') continue;
    let row = el.parentElement;
    while (row && row !== document.body) {
      const others = [...row.children].filter((k) => k !== el && !k.contains(el) && shown(k));
      if (others.length || (row.innerText || '').trim() !== (el.innerText || '').trim()) break;
      row = row.parentElement;
    }
    if (!row || row === document.body) continue;
    const rcs = getComputedStyle(row);
    if (rcs.flexDirection.startsWith('column') && [...row.querySelectorAll('button')].filter((b) => b !== el && !words(b) && shown(b)).length) continue;
    let beside = false;
    //: Its whole box, as the text rects below are whole: a row half scrolled out of the list
    //: read by its visible slice lost the time beside it by scroll offset alone (CI, log rows).
    const box = el.getBoundingClientRect();
    const tw = document.createTreeWalker(row, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    for (let n = tw.nextNode(); n && !beside; n = tw.nextNode()) {
      if (n === el || el.contains(n) || (n.nodeType === 1 && n.contains(el))) continue;
      let rects = [];
      if (n.nodeType === 3) { if (!n.data.trim()) continue; const g = document.createRange(); g.selectNodeContents(n); rects = [...g.getClientRects()]; }
      else if (/^(IMG|SVG|INPUT|SELECT|TEXTAREA|BUTTON|CANVAS|I|A|LABEL)$/i.test(n.tagName) && shown(n)) rects = [n.getBoundingClientRect()];
      for (const t of rects) {
        if (t.width < 1) continue;
        if (Math.min(t.bottom, box.bottom) - Math.max(t.top, box.top) > 0.3 * box.height) { beside = true; break; }
      }
    }
    if (!beside) out.orphan.push(`${where(el)} in ${where(row).slice(0, 60)}`);
  }
  return out;
};

async function sweep(width) {
  const phone = width < 600;
  //: The companion at its default (off): an earlier sweep on the same data dir left it parked asleep
  //: beside the reminders button (CI shard 3), so the count changed with the sweep order.
  const { browser, page } = await boot(phone
    ? { viewport: { width, height: 844 }, hasTouch: true, isMobile: true, buddy: 'off' }
    : { viewport: { width, height: 1000 }, buddy: 'off' });
  const found = {};
  const take = async (view) => {
    if (ONLY && !view.startsWith(ONLY)) return;
    await page.waitForTimeout(500);
    let r = await page.evaluate(AUDIT).catch((e) => ({ error: String(e.message).slice(0, 120) }));
    if (r.error) { console.log(`?? ${width} ${view}: ${r.error}`); return; }
    //: A layout still settling (a fresh notebook's note meta, fitted after the icon font lands) is
    //: measured again after a second; only a fault that is still there counts.
    if (Object.values(r).some((list) => list.length)) {
      await page.waitForTimeout(1000);
      const again = await page.evaluate(AUDIT).catch(() => r);
      if (!again.error) for (const k of Object.keys(r)) r[k] = r[k].filter((f) => (again[k] || []).includes(f));
    }
    for (const [k, list] of Object.entries(r)) for (const f of list) (found[k] ||= new Map()).set(f, `${width} ${view}`);
  };
  const run = async (view, fn) => {
    if (ONLY && !view.startsWith(ONLY)) return;
    try { await fn(); await take(view); } catch (e) { console.log(`?? ${width} ${view}: ${String(e.message).split('\n')[0].slice(0, 100)}`); }
  };
  await page.evaluate(async () => {
    //: The document is made apart from the notes: a notebook that already had three notes (an earlier
    //: sweep's) skipped it, and documents/dock found no document to open (CI, 2026-12-13).
    const docs = await apiJson('/documents?q=Spacing%20doc').catch(() => []);
    if (!(docs.items || docs).some((x) => x.title === 'Spacing doc'))
      await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'Spacing doc', content: '# Spacing doc\n\nA paragraph.' }) }).catch(() => {});
    const have = await apiJson('/entries?limit=3').catch(() => []);
    if ((have.items || have).length >= 3) return;
    for (const c of ['Reading list for the spring term #reading', 'Meeting with the design group about the spacing pass #work', 'Bread recipe: flour, water, salt, yeast #cooking'])
      await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: c, category: 'General' }) }).catch(() => {});
  });
  for (const t of TABS) await run(`tab/${t}`, () => page.evaluate((x) => switchTab(x), t));
  for (const s of LIBRARY) {
    await run(`library/${s}`, async () => {
      await page.evaluate(() => switchTab('library'));
      await page.click(`#library-subtabs [data-target="library-view-${s}"]`, { timeout: 3000 });
    });
  }
  await run('finder', async () => { await page.evaluate(() => openFinder()); await page.waitForSelector('#finder-overlay:not(.hidden)', { timeout: 5000 }); });
  await page.keyboard.press('Escape').catch(() => {});
  const sections = await page.evaluate(() => SETTINGS_SECTIONS.slice()).catch(() => []);
  for (const s of sections) {
    await run(`settings/${s}`, async () => {
      await page.evaluate((x) => openSettingsModal(x), s);
      //: A setting off its default draws its reset: the auto-lock pair (Account) is
      //: where a reset once landed alone under the group's last row.
      if (s === 'account') {
        await page.waitForTimeout(400);
        //: Every group past a pane's first is a fold (DESIGN.md); open the auto-lock one as a person would.
        await page.evaluate(() => { const fold = document.querySelector('#account-idle-ttl')?.closest('details'); if (fold) fold.open = true; });
        await page.selectOption('#account-idle-ttl', '15');
        await page.fill('#account-private-idle', '7');
        await page.press('#account-private-idle', 'Tab');
        await page.waitForTimeout(1200);
      }
    });
  }
  await page.evaluate(() => window.closeSettingsModal && closeSettingsModal()).catch(() => {});
  await run('documents/dock', async () => {
    await page.evaluate(async () => {
      const docs = await apiJson('/documents?q=Spacing%20doc'); const d = (docs.items || docs).find((x) => x.title === 'Spacing doc');
      switchTab('documents'); await openDocument(d.id);
    });
    await page.waitForTimeout(800);
  });
  await run('boards/dock', () => newBoard(page, 'Spacing board'));
  await browser.close();
  return found;
}

(async () => {
  const all = {};
  for (const w of WIDTHS) {
    const f = await sweep(w);
    for (const [k, m] of Object.entries(f)) for (const [sig, at] of m) if (!(all[k] ||= new Map()).has(sig)) all[k].set(sig, at);
  }
  let total = 0;
  for (const k of ['cramped', 'hugging', 'touching', 'orphan']) {
    const m = all[k] || new Map();
    total += m.size;
    console.log(`${k}: ${m.size}`);
    for (const [sig, at] of m) console.log(`  ${at} :: ${sig}`);
  }
  console.log(`total: ${total}`);
  process.exit(total ? 1 : 0);
})();
