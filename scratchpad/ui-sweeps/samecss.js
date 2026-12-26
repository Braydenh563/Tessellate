// Are two versions of the stylesheets the same on screen? (computeddump.js did this for one root at a time.)
//
// The app is walked once and its DOM kept: gaps.js opens every tab, sub-tab, Settings page, dialog, sheet, popover, menu
// and disclosure, and this file, as its PROBE, writes the page down each time something new is in it. A change to the
// sheets is then replayed over that DOM: the same elements, the old sheets and the new, every computed value compared.
// Nothing but the sheets can differ, so a difference is the change's own and zero means zero.
//
//   node seed.js, then  DOMS=/tmp/doms PROBE=./samecss.js BASE=... W=1440,390 STATES=rest,empty node gaps.js
//   DOMS=/tmp/doms [REF=origin/main] [ALL=1] [SHARD=1/4] node samecss.js     # REF against the working tree
//
// It reads each element at rest, hovered (all of it, then only the boxes round the controls), focused, pressed,
// disabled and chosen, in light, dark, glass and high contrast, at 1440 and at 390 with a finger. The states are
// classes put in place of `:hover` and the rest, which have the same weight, so every element is in the state at once.
// Without ALL only what a changed rule matches is read, and only what it sets: minutes, and nothing is missed, since a
// value that a changed rule neither sets now nor set before cannot have moved. QUICK=1 reads an element once for the
// five boxes it stands in, not for its whole way up, in light and high contrast: for the steps between, not the last
// run. Exits 1 on a difference.
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const zlib = require('zlib');
const crypto = require('crypto');
const DOMS = process.env.DOMS || '/tmp/samecss';
const ROOT = path.join(__dirname, '..', '..');

// ---- the walk -------------------------------------------------------------------------------------------------------
// In the page: the document as text, less every branch that was in an earlier one (a shell of it stays, for the sibling
// rules), with the sheets in the order they stand in.
const TAKE = () => {
  const seen = (window.__sameSeen ||= new Set());
  const hash = (s, h) => { for (let i = 0; i < s.length; i++) h = (Math.imul(h, 31) + s.charCodeAt(i)) | 0; return h; };
  const esc = (s) => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
  const VOID = /^(area|base|br|col|embed|hr|img|input|link|meta|source|track|wbr)$/;
  let fresh = 0;
  const open = (el) => {
    const name = el.localName;
    let at = '';
    for (const a of el.attributes) {
      if (/^(src|srcset|href|xlink:href|poster|srcdoc|nonce|open|checked)$/.test(a.name) || (a.name === 'd' && a.value.length > 40)) { if (a.name === 'href') at += ' href="#"'; continue; }
      if (/^[\w:@.-]+$/.test(a.name)) at += ` ${a.name}="${esc(a.value.slice(0, 400))}"`;
    }
    if (el.checked) at += ' checked=""';
    if (el.open === true) at += ' open=""';
    return `<${name}${at}>`;
  };
  const sigOf = (el, up) => {
    let s = `>${el.localName}#${(el.id || '').replace(/\d+/g, '')}.${[...el.classList].sort().join('.')}`;
    for (const a of el.attributes) if (!/^(id|class|style|title|d|src|href|for|value|placeholder|alt|x\d?|y\d?|cx|cy|r|width|height|transform|points|viewBox|aria-(label|controls|labelledby|describedby)|tabindex)$/.test(a.name)) s += `[${a.name}=${a.value.replace(/\d+/g, '').slice(0, 24)}]`;
    if (el.disabled) s += ':disabled';
    if (el.checked) s += ':checked';
    if (el.open === true) s += ':open';
    return hash(s, up);
  };
  const walk = (el, up) => {
    if (/^(script|style|link|noscript|template|iframe|head)$/.test(el.localName)) return '';
    const sig = sigOf(el, up);
    const here = fresh;
    if (!seen.has(sig)) { seen.add(sig); fresh += 1; }
    if (VOID.test(el.localName)) return { html: open(el), sig, isNew: fresh > here };
    let inner = '', last = null, run = 0;
    for (const n of el.childNodes) {
      if (n.nodeType === 3) { if (n.data.trim()) inner += esc(n.data.trim().slice(0, 12)); continue; }
      if (n.nodeType !== 1) continue;
      const got = walk(n, sig);
      if (!got) continue;
      if (!got.isNew && got.sig === last) { run += 1; if (run > 2) continue; } else run = 0;
      last = got.sig;
      inner += got.html;
    }
    const isNew = fresh > here;
    if (!isNew && inner) inner = '.';
    return { html: `${open(el)}${inner}</${el.localName}>`, sig, isNew };
  };
  const body = walk(document.body, 7);
  if (!body.isNew) return null;
  const attrs = (el) => Object.fromEntries([...el.attributes].map((a) => [a.name, a.value]));
  const text = (s) => { try { return [...s.cssRules].map((r) => r.cssText).join('\n'); } catch (e) { return ''; } };
  const sheets = [...document.styleSheets].map((s) => (s.href ? { href: new URL(s.href).pathname, media: s.media.mediaText } : { text: text(s), media: s.media.mediaText }));
  for (const s of document.adoptedStyleSheets) sheets.push({ text: text(s), media: '' });
  return { fresh, html: body.html.replace(/^<body[^>]*>/, '').replace(/<\/body>$/, ''), root: attrs(document.documentElement), body: attrs(document.body), sheets };
};
let taken = 0;
async function measure(page, at) {
  const got = await page.evaluate(TAKE).catch((e) => (console.log(`?? ${at}: ${e.message.split('\n')[0]}`), null));
  if (!got) return;
  fs.mkdirSync(DOMS, { recursive: true });
  for (const s of got.sheets) if (s.text !== undefined) {
    const id = crypto.createHash('md5').update(s.text).digest('hex').slice(0, 12);
    if (!fs.existsSync(path.join(DOMS, `${id}.css`))) fs.writeFileSync(path.join(DOMS, `${id}.css`), s.text);
    s.own = `${id}.css`; delete s.text;
  }
  const { width } = page.viewportSize();
  const tag = `${width}-${process.env.SHARD ? process.env.SHARD[0] : 0}-${String(taken++).padStart(4, '0')}`;
  fs.writeFileSync(path.join(DOMS, `${tag}.json.gz`), zlib.gzipSync(JSON.stringify({ at, width, ...got })));
}

// ---- the replay -----------------------------------------------------------------------------------------------------
const STATES = {
  rest: [], hover: ['h'], hoverbox: ['hbox'], focus: ['f', 'v', 'w', 'h'], focusbox: ['wbox'], press: ['h', 'a', 'f', 'w'],
  disabled: ['dis'], disabledhover: ['dis', 'h'], chosen: ['on'], chosenhover: ['on', 'h', 'f', 'v', 'w'],
};
const LOOKS = {
  light: { 'data-theme': 'light', 'data-mode': 'light', 'data-glass': 'off' },
  dark: { 'data-theme': 'dark', 'data-mode': 'dark', 'data-glass': 'off', 'data-motion': null },
  glass: { 'data-theme': 'light', 'data-mode': 'light', 'data-glass': 'on', 'data-palette': null, 'data-motion': null },
  contrast: { 'data-theme': 'dark', 'data-mode': 'dark', 'data-glass': 'on', 'data-contrast': 'on', 'data-palette': null },
};
//: A transition would hold the old value while it runs, and an animation move it: both are kept as custom properties,
//: which cascade alike and do nothing.
const restate = (css) => css.replace(/:focus-visible/g, '.zz-v').replace(/:focus-within/g, '.zz-w').replace(/:focus(?![-\w])/g, '.zz-f')
  .replace(/:hover(?![-\w])/g, '.zz-h').replace(/:active(?![-\w])/g, '.zz-a')
  .replace(/([\s;{])(transition|animation)(-[a-z-]+)?(\s*):/g, '$1--zz-$2$3$4:');
const STILL = ['transition', 'animation'].flatMap((p) => ['', '-duration', '-delay', '-timing-function', '-name', '-property', '-iteration-count', '-play-state'].map((t) => `--zz-${p}${t}`));

const REPLAY = {
  // The sheets as this page had them, both versions of each that changed, and the changed rules: per sheet, what is in
  // one version and not the other, and what stands in another order.
  stand: ([list, still]) => {
    const kept = (window.__sheets ||= new Map());
    if (!kept.size) { const s = document.createElement('style'); s.textContent = still; document.body.before(s); }
    const now = new Set(list.map((l) => l.key));
    for (const [k, l] of kept) if (!now.has(k)) { for (const s of l.els) s.remove(); kept.delete(k); }
    let at = document.head.firstChild;
    for (const { key, media, ab } of list) {
      let l = kept.get(key);
      if (!l) {
        const [a, b] = ab;
        l = { els: [], rules: [] };
        for (const [v, css] of [['a', a], ['b', b]]) {
          if (css === null || (v === 'b' && a === b)) continue;
          const s = document.createElement('style');
          s.dataset.k = key; s.media = media; s.textContent = css;
          if (b !== null && a !== b) s.dataset.v = v;
          document.head.insertBefore(s, at);
          l.els.push(s);
        }
        if (l.els.length === 2) l.rules = changed(...l.els);
        kept.set(key, l);
      } else if (l.els[0] === at) at = l.els.at(-1).nextSibling;
      else for (const s of l.els) document.head.insertBefore(s, at);
    }
    function flat(sheet) {
      const out = [];
      const go = (rules, ctx) => { for (const r of rules) {
        if (r.selectorText !== undefined && r.style) { out.push({ key: `${ctx}|${r.cssText}`, sel: r.selectorText, props: [...r.style] }); if (r.cssRules?.length) go(r.cssRules, `${ctx}|${r.selectorText}`); }
        else if (r.cssRules) go(r.cssRules, `${ctx}|${r.conditionText || r.name || ''}`);
      } };
      go(sheet.cssRules, '');
      return out;
    }
    function changed(x, y) {
      const rules = [];
      const a = flat(x.sheet), b = flat(y.sheet);
      const count = (l) => { const m = new Map(); for (const r of l) m.set(r.key, (m.get(r.key) || 0) + 1); return m; };
      const ca = count(a), cb = count(b);
      const both = (l, other) => l.filter((r) => other.has(r.key));
      rules.push(...a.filter((r) => (cb.get(r.key) || 0) !== ca.get(r.key)), ...b.filter((r) => (ca.get(r.key) || 0) !== cb.get(r.key)));
      const sa = both(a, cb), sb = both(b, ca);
      let lo = 0, hi = 0;
      while (lo < sa.length && lo < sb.length && sa[lo].key === sb[lo].key) lo += 1;
      while (hi < sa.length - lo && hi < sb.length - lo && sa[sa.length - 1 - hi].key === sb[sb.length - 1 - hi].key) hi += 1;
      rules.push(...sa.slice(lo, sa.length - hi));
      return rules;
    }
    const rules = [...kept.values()].flatMap((l) => l.rules);
    const split = (sel) => { const out = []; let d = 0, from = 0; for (let i = 0; i < sel.length; i++) { const c = sel[i]; if (c === '\\') i += 1; else if (c === '"') { while (sel[++i] !== '"'); } else if (c === '(' || c === '[') d += 1; else if (c === ')' || c === ']') d -= 1; else if (c === ',' && !d) { out.push(sel.slice(from, i)); from = i + 1; } } out.push(sel.slice(from)); return out.map((s) => s.trim()); };
    const seen = new Map();
    for (const r of rules) for (const one of split(r.sel)) {
      const m = one.match(/::?(before|after|placeholder|marker|backdrop|file-selector-button|selection)\s*((:where\(.*\))?)$/);
      const where = m ? one.slice(0, m.index) || '*' : one.includes('::') ? null : one;
      if (!where) continue;
      const key = `${where}@${m ? `::${m[1]}` : ''}`;
      const set = seen.get(key) || seen.set(key, new Set()).get(key);
      for (const p of r.props) set.add(p);
    }
    window.__rules = [...seen].map(([k, props]) => { const at = k.lastIndexOf('@'); return { sel: k.slice(0, at), any: k.slice(0, at).replace(/:not\(\s*(\.zz-[hvwfa]|:disabled|:checked|:enabled)\s*\)/g, ':is(*)').replace(/\.zz-[hvwfa](?![\w-])|:disabled|:enabled/g, ':is(*)'), pseudo: k.slice(at + 1) || null, props: [...props] }; });
    return window.__rules.length;
  },
  // One saved page in one look: every state, both versions.
  compare: ([html, root, body, look, states, all, still, quick]) => {
    const doc = document.documentElement;
    if (html !== null) {
      for (const [el, at] of [[doc, root], [document.body, body]]) { for (const a of [...el.attributes]) el.removeAttribute(a.name); for (const [k, v] of Object.entries(at)) el.setAttribute(k, v); }
      document.body.innerHTML = html;
      window.__els = [doc, document.body, ...document.body.querySelectorAll('*')];
      const ACT = 'button,a,input,select,textarea,summary,[tabindex],[contenteditable],[role="button"],[role="menuitem"],[role="option"],[role="tab"]';
      window.__act = new Set(window.__els.filter((e) => e.matches(ACT)));
      window.__box = new Set(window.__els.filter((e) => !e.closest(ACT)));
      window.__has = new Set(window.__els.filter((e) => window.__act.has(e) || e.querySelector(ACT)));
      // What to read: an element, the pseudo-element or none, and the properties. An element is asked for in any state it
      // could be in, and once: the same one in the same place on a later page is the same answer.
      const mark = (e) => { let m = ''; for (let x = e; x; x = x.parentElement) m += `>${x.localName}#${x.id.replace(/\d+/g, '')}.${x.getAttribute('class') || ''}${x.disabled ? '!' : ''}${x.hasAttribute('open')}${[...x.attributes].filter((a) => /^(data-|aria-(sel|pre|che|exp|cur)|hidden|role|type)/.test(a.name)).map((a) => a.name + a.value.replace(/\d+/g, '').slice(0, 20))}`; return quick ? m.split('>').slice(1, 6).join('>') : `${m}|${e.childElementCount}${e.previousElementSibling?.className}`; };
      const done = (window.__done ||= new Set());
      const marks = new Map();
      const fresh = (e, pseudo) => { let m = marks.get(e); if (m === undefined) marks.set(e, m = mark(e)); return !done.has(`${m}${pseudo}`); };
      const want = (window.__want = new Map());
      const add = (e, pseudo, props) => { if (!fresh(e, pseudo)) return; const m = want.get(e) || want.set(e, new Map()).get(e); const set = m.get(pseudo) || m.set(pseudo, new Set()).get(pseudo); if (props) for (const p of props) set.add(p); };
      if (all) for (const e of window.__els) for (const p of [null, '::before', '::after']) add(e, p, null);
      else for (const r of window.__rules) { let l = []; try { l = document.querySelectorAll(r.any); } catch (e) { (window.__bad ||= new Set()).add(r.any); } for (const e of l) add(e, r.pseudo, r.props); }
      for (const [e, m] of want) for (const pseudo of m.keys()) done.add(`${marks.get(e)}${pseudo}`);
      window.__pristine = window.__els.map((e) => [e.getAttribute('class'), ['aria-selected', 'aria-pressed', 'aria-checked', 'aria-current', 'aria-expanded'].filter((n) => e.hasAttribute(n)).map((n) => [n, e.getAttribute(n)]), !!e.disabled]);
    }
    for (const [k, v] of Object.entries(look)) if (v === null) doc.removeAttribute(k); else doc.setAttribute(k, v);
    const swap = (v) => { for (const s of document.querySelectorAll('style[data-v]')) s.disabled = s.dataset.v !== v; };
    const els = window.__els;
    const want = window.__want;
    const diffs = [];
    let read = 0;
    if (!want.size) return { read, diffs };
    for (const [state, on] of states) {
      els.forEach((e, i) => {
        const [cls, aria, dis] = window.__pristine[i];
        let c = cls || '';
        for (const s of on) {
          if (s === 'h' || s === 'a') c += ` zz-${s}`;
          else if (s === 'hbox') { if (window.__box.has(e)) c += ' zz-h'; }
          else if (s === 'f' || s === 'v') { if (window.__act.has(e)) c += ` zz-${s}`; }
          else if (s === 'w') { if (window.__has.has(e)) c += ' zz-w'; }
          else if (s === 'wbox') { if (window.__has.has(e) && !window.__act.has(e)) c += ' zz-w'; }
          else if (s === 'on' && window.__act.has(e)) c += ' active is-active selected is-selected';
        }
        if (c !== (e.getAttribute('class') || '')) e.setAttribute('class', c);
        for (const [n, v] of aria) e.setAttribute(n, on.includes('on') ? 'true' : v);
        if ('disabled' in e) e.disabled = dis || on.includes('dis');
      });
      const take = () => {
        const out = [];
        for (const [e, m] of want) for (const [pseudo, set] of m) {
          const cs = getComputedStyle(e, pseudo);
          if (all && pseudo && cs.content === 'none') { out.push('none'); continue; }
          const props = all ? [...cs, ...still] : set;
          let s = '';
          for (const p of props) s += `${p}:${cs.getPropertyValue(p)};\u0001`;
          out.push(s);
        }
        return out;
      };
      swap('a'); const a = take();
      swap('b'); const b = take();
      read += a.length;
      let i = 0;
      for (const [e, m] of want) for (const pseudo of m.keys()) {
        if (a[i] !== b[i]) {
          const pa = a[i].split('\u0001'), pb = b[i].split('\u0001');
          const name = (x) => `${x.localName}${x.id ? `#${x.id}` : ''}${[...x.classList].filter((c) => !c.startsWith('zz-')).map((c) => `.${c}`).join('')}`;
          diffs.push({ state, el: name(e), up: e.parentElement ? name(e.parentElement) : '', pseudo, what: pa.map((x, j) => (x === pb[j] ? null : `${x.slice(0, 90)} -> ${(pb[j] || '').replace(/^[^:]*:/, '').slice(0, 70)}`)).filter(Boolean).slice(0, 6) });
        }
        i += 1;
      }
    }
    return { read, diffs };
  },
};

async function replay() {
  const { chromium } = require('playwright');
  const REF = process.env.REF || 'HEAD';
  const ALL = !!process.env.ALL;
  const [SHARD, SHARDS] = (process.env.SHARD || '1/1').split('/').map(Number);
  const only = (process.env.ONLY || '').split(',').filter(Boolean);
  const old = (href) => { try { return execFileSync('git', ['show', `${REF}:frontend${href}`], { cwd: ROOT, maxBuffer: 1 << 28, stdio: ['ignore', 'pipe', 'ignore'] }).toString(); } catch (e) { return ''; } };
  const now = (href) => { try { return fs.readFileSync(path.join(ROOT, 'frontend', href), 'utf8'); } catch (e) { return ''; } };
  const cache = new Map();
  const both = (href) => cache.get(href) || cache.set(href, [old(href), now(href)]).get(href);
  const files = fs.readdirSync(DOMS).filter((f) => f.endsWith('.json.gz')).sort().filter((f, i) => i % SHARDS === SHARD - 1);
  const browser = await chromium.launch();
  const found = new Map();
  const t0 = Date.now();
  let read = 0, pages = 0;
  for (const W of [1440, 390]) {
    const phone = W < 600;
    const ctx = await browser.newContext({ viewport: { width: W, height: phone ? 844 : 900 }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
    const page = await ctx.newPage();
    await page.setContent('<!doctype html><html><head></head><body></body></html>');
    let order = null, rules = 0;
    for (const f of files.filter((x) => x.startsWith(`${W}-`))) {
      const dom = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(DOMS, f))));
      if (only.length && !only.some((o) => dom.at.includes(o))) continue;
      const stand = JSON.stringify(dom.sheets);
      if (stand !== order) {
        order = stand;
        // The sheets are kept between pages and only what came or went is touched: reading them all again is most of a run.
        const list = dom.sheets.map((s, i) => ({ key: `${s.href || s.own || i}|${s.media}`, media: s.media, ab: null, s }));
        const have = new Set(await page.evaluate(() => [...document.querySelectorAll('style[data-k]')].map((s) => s.dataset.k)));
        for (const l of list) if (!have.has(l.key)) l.ab = (l.s.href?.startsWith('/css/') ? both(l.s.href) : [l.s.own ? fs.readFileSync(path.join(DOMS, l.s.own), 'utf8') : '', null]).map((c) => c && restate(c));
        rules = await page.evaluate(REPLAY.stand, [list.map(({ key, media, ab }) => ({ key, media, ab })), STILL.map((n) => `@property ${n}{syntax:"*";inherits:false}`).join('')]);
      }
      if (!rules) continue;
      let html = dom.html;
      for (const [name, look] of Object.entries(LOOKS).filter(([n]) => !process.env.QUICK || /light|contrast/.test(n))) {
        const got = await page.evaluate(REPLAY.compare, [html, dom.root, dom.body, look, Object.entries(STATES), ALL, STILL, !!process.env.QUICK]);
        html = null;
        read += got.read;
        for (const d of got.diffs) {
          const key = `${d.el}${d.pseudo || ''} | ${d.what.map((w) => w.split(':')[0]).join(',')}`;
          const row = found.get(key) || { ...d, n: 0, in: new Set(), at: `${f} ${dom.at}` };
          row.n += 1; row.in.add(`${W}/${name}/${d.state}`);
          found.set(key, row);
        }
      }
      pages += 1;
      if (process.env.TRACE) console.log(`${Math.round((Date.now() - t0) / 1000)}s ${f} ${read}`);
    }
    await ctx.close();
  }
  await browser.close();
  const rows = [...found.values()].sort((a, b) => b.n - a.n);
  for (const r of rows.slice(0, Number(process.env.SHOW || 40))) console.log(`${r.up} > ${r.el}${r.pseudo || ''}\n    ${r.what.join('\n    ')}\n    ${r.n}x in ${[...r.in].slice(0, 5).join(' ')} | ${r.at}`);
  console.log(`${rows.length} differences (${pages} pages, ${read} readings, ${Math.round((Date.now() - t0) / 1000)}s)`);
  process.exit(rows.length ? 1 : 0);
}

module.exports = { measure };
if (require.main === module) replay();
