// Things that touch (the owner, 2026-12-22, of the Reminders notice's "How to allow": "no vertical gap. this issue
// appears a lot"). Opens every tab, sub-tab, Settings page, dialog, sheet, popover, menu and disclosure it can reach,
// in the rest, empty, failed and busy states, and measures the drawn things in each against the smallest spacing
// token (`--space-1`). Three kinds:
//
//   (a) touching: two neighbours (a control, a bordered or filled box, a text block) closer than --space-1, one
//       above the other or side by side
//   (b) edge: a thing nearer its box's edge than the box's own padding; where the box has none, nearer than --space-1
//   (c) cut: a control whose focus ring or fill runs past the element that clips it
//
// A text block is measured by its ink's line box (the range's rects), a box by its border, a wrapper that draws
// nothing by what is in it, so a pair is found however deep the markup puts it. Joined on purpose: the JOINED list,
// one reason each, and nothing else. A finding is one pair of recipes (tag, id, classes), counted once however many
// rows and pages draw it. Exits 1 when there is one.
// Before the first fix (2026-12-22, light): 42 at 1440, 89 at 390.
//
//   BASE=http://127.0.0.1:8781 [THEME=dark] [W=1440,390] [TEXT=200] [SHARD=1/4] node scratchpad/ui-sweeps/gaps.js
//   ONLY=settings narrows the views by name; STATES=rest,empty,error,busy picks the states; DEEP=0 presses no
//   openers; JSON=<file> writes the findings with every place; TRACE=1 prints each opener pressed.
//   PROBE=<module> hands every place opened to that module's `measure(page, name)` instead (samecss.js keeps the DOM).
const fs = require('fs');
const { boot, newBoard } = require('./lib.js');

const WIDTHS = (process.env.W || '1440,390').split(',').map(Number);
const TEXT = Number(process.env.TEXT || 100);
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);
const STATES = (process.env.STATES || 'rest,empty,error,busy').split(',');
const DEEP = process.env.DEEP !== '0';
const TRACE = !!process.env.TRACE;
const PROBE = process.env.PROBE ? require(process.env.PROBE) : null;
const [SHARD, SHARDS] = (process.env.SHARD || '1/1').split('/').map(Number);

//: **Joined on purpose**, one line per recipe: a pair inside one of these, or a thing at the edge of one, may touch.
const JOINED = {
  '.seg, .seg-multi, [role="radiogroup"], .doc-view-cluster, #improve-modes': 'a segmented control: one track, its cells side by side',
  '.code-actions': "a code or table bar's buttons: the same grammar, one tinted pill with a 2px inset (05-sidebars-themes.css)",
  '[role="tablist"], .tab-bar, .tabs-line, #phone-tab-dock': 'a tab row: one strip',
  '[role="menu"], [role="listbox"], .action-menu, .doc-dock-menu-list, .sheet-list': 'menu rows: each row is a full-width hover target, the row pads the words',
  'table, [role="grid"], .timeline-days': 'table and calendar cells: the lines are the grid',
  '.split-button, .value-field, .code-actions': 'a split button and a field with its unit: one shell, one hairline between',
  '.chip, .link-connection, .log-source-tag, .log-live, .notif-unread-chip': 'a pill: one line in a set height, with its take and dismiss halves; the line box, not the ink, meets the edge',
  '.note-composer': 'a sheet of paper: title, words and tags are one writing surface with no box of their own',
  '.cm-editor': 'the text being edited',
  '.atlas-mark': 'a picture in its disc: the disc is part of the drawing',
};
//: **Rows that meet on purpose**: a pair of the same recipe, one above the other, each row padding its own words.
const ROWS = {
  '.lightbox-topbar, .lightbox-info, .lightbox-bottom': 'the viewer\'s bars: panes of one frame, a hairline between them',
  '.setting-check': 'settings rows: a hairline divides them',
  '.activity-row': 'activity rows: a hairline divides them',
  '.connection-row, .outline-row, .outline-link': 'full-width rows whose hover fill meets the next, as in a menu',
};

const INSTALL = ([joinedList, rowList]) => {
  const px = (v) => parseFloat(v) || 0;
  const JOIN = joinedList.join(',');
  const probe = document.createElement('div');
  probe.style.cssText = 'position:absolute;height:0';
  document.body.append(probe);
  probe.style.width = 'var(--space-1)';
  // Larger text scales the token too; the floor is what it is at 100%, or every fixed 4px would read as a fault.
  const S1 = Math.min(4, probe.getBoundingClientRect().width);
  probe.remove();
  const EPS = 0.55;
  const CONTROL = 'button, select, textarea, summary, input:not([type="hidden"]), [role="button"], [role="switch"], [role="tab"], [role="menuitem"], [role="option"]';
  const PICTURE = 'img, video, canvas, svg, iframe, picture, meter, progress, hr';
  const SKIP = 'script, style, template, [inert], .hidden, .sr-only, .visually-hidden, .panel-grip, #nm-buddy, .nm-buddy, .cm-editor, .katex, .mermaid, .wb-canvas, #wb-canvas, .graph-stage';
  const clear = (c) => !c || c === 'transparent' || /rgba?\([^)]*,\s*0\)$/.test(c) || / \/ 0(\.0\d*)?\)$/.test(c);

  // One spelling per colour: a `color-mix` answers `color(srgb 1 1 1)` for the card's own white.
  const pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const spelled = new Map();
  const colour = (c) => {
    if (!spelled.has(c)) { pen.clearRect(0, 0, 1, 1); pen.fillStyle = c; pen.fillRect(0, 0, 1, 1); spelled.set(c, [...pen.getImageData(0, 0, 1, 1).data].join()); }
    return spelled.get(c);
  };
  const near = (a, b) => { const x = a.split(','), y = b.split(','); return y.length === 4 && x.every((v, i) => Math.abs(v - y[i]) <= 2); };

  const sig = (el) => {
    if (el.nodeType === 3) return `text in ${sig(el.parentElement)}`;
    const id = el.id && !/\d{2,}/.test(el.id) ? `#${el.id}` : '';
    const cls = [...el.classList].filter((c) => !/\d{2,}|^(active|open|selected|hidden|current|is-)/.test(c)).slice(0, 3).map((c) => `.${c}`).join('');
    return `${el.tagName.toLowerCase()}${id}${cls}`;
  };
  const words = (el) => ((el.nodeType === 3 ? el.data : el.getAttribute('aria-label') || el.textContent || el.title) || '').replace(/\s+/g, ' ').trim().slice(0, 28);

  // One pass: styles are read once per element.
  const styles = new Map();
  const cssOf = (el) => { let c = styles.get(el); if (!c) styles.set(el, c = getComputedStyle(el)); return c; };
  const shown = (el) => el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
  const groundUnder = (el) => {
    for (let a = el.parentElement; a; a = a.parentElement) { const c = cssOf(a); if (!clear(c.backgroundColor)) return colour(c.backgroundColor); if (c.backgroundImage !== 'none') return 'image'; }
    return '';
  };
  //: Which sides of an element are drawn: by a border, by a fill unlike the ground, by a ring of shadow.
  const drawn = new Map();
  const sidesOf = (el) => {
    let d = drawn.get(el);
    if (d) return d;
    const cs = cssOf(el);
    // A gradient a pixel or two high is a row's hairline, not a fill.
    const hairline = /(^|\s)[0-2](\.\d+)?px$/.test(cs.backgroundSize);
    const fill = (cs.backgroundImage !== 'none' && !hairline) || (!clear(cs.backgroundColor) && !near(colour(cs.backgroundColor), groundUnder(el)));
    const ring = /(^|\) )0px 0px 0px [1-9]/.test(cs.boxShadow);
    d = {};
    for (const s of ['Top', 'Right', 'Bottom', 'Left']) d[s] = fill || ring || (px(cs[`border${s}Width`]) > 0 && !/none|hidden/.test(cs[`border${s}Style`]) && !clear(cs[`border${s}Color`]));
    d.fill = fill;
    d.box = fill || ring || (d.Top && d.Bottom) || (d.Left && d.Right);
    drawn.set(el, d);
    return d;
  };
  const cut = (r, el, own) => {
    // The rect inside every clipping ancestor, with the sides that were cut: a row half under its scroller's edge is
    // not "beside" what follows the scroller.
    let { left, top, right, bottom } = r;
    const cuts = {};
    for (let a = el.nodeType === 3 ? el.parentElement : el; a && a !== document.documentElement; a = a.parentElement) {
      if (a !== el || own) {
        const cs = cssOf(a);
        if (/inset\(50%/.test(cs.clipPath) || /rect\(0px,? 0px,? 0px,? 0px\)/.test(cs.clip)) return null;
        if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
          const b = a.getBoundingClientRect();
          if (b.left > left + 0.5) { left = b.left; cuts.l = 1; }
          if (b.right < right - 0.5) { right = b.right; cuts.r = 1; }
          if (b.top > top + 0.5) { top = b.top; cuts.t = 1; }
          if (b.bottom < bottom - 0.5) { bottom = b.bottom; cuts.b = 1; }
          if (right - left < 1 || bottom - top < 1) return null;
        }
      }
      if (cssOf(a).position === 'fixed') break;
    }
    return { left, top, right, bottom, cuts };
  };
  const inline = (el) => /^(inline|contents|ruby)/.test(cssOf(el).display) && cssOf(el).display !== 'inline-flex' && cssOf(el).display !== 'inline-grid';
  const isControl = (el) => el.matches(CONTROL) || (el.matches('a[href]') && (sidesOf(el).box || !inline(el)));
  //: Words and the inline things among them, with nothing drawn inside: one text block.
  const plainText = (el) => {
    if (!/\S/.test(el.textContent)) return false;
    for (const k of el.children) if (!inline(k) || isControl(k) || k.matches(PICTURE) || sidesOf(k).box || !plainInline(k)) return false;
    return true;
  };
  const plainInline = (el) => [...el.children].every((k) => inline(k) && !isControl(k) && !k.matches(PICTURE) && !sidesOf(k).box && plainInline(k));
  const inkOf = (node) => {
    const range = document.createRange();
    range.selectNodeContents(node);
    let out = null;
    const lines = [];
    //: In pre-wrap the spaces at a line's end hang past the padding, drawing nothing: the words alone are the ink.
    const texts = node.nodeType === 3 ? [node] : [...node.childNodes];
    const words = cssOf(node.nodeType === 3 ? node.parentElement : node).whiteSpace === 'pre-wrap' && texts.every((t) => t.nodeType === 3);
    const rects = words ? texts.flatMap((t) => [...t.data.matchAll(/\S+/g)].flatMap((m) => {
      range.setStart(t, m.index);
      range.setEnd(t, m.index + m[0].length);
      return [...range.getClientRects()];
    })) : range.getClientRects();
    for (const r of rects) {
      if (r.width < 1 || r.height < 1) continue;
      lines.push(r);
      out = out ? { left: Math.min(out.left, r.left), top: Math.min(out.top, r.top), right: Math.max(out.right, r.right), bottom: Math.max(out.bottom, r.bottom) } : { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
    }
    if (lines.length > 1) out.lines = lines;
    return out;
  };
  //: **A wrapped run is its lines**, not the rectangle round them: that rectangle overlaps the words the run shares a
  //: line with (a sentence with links in it read as text on text). Two things are near only if some pair of lines is.
  const linesNear = (a, b) => (a.lines || [a]).some((p) => (b.lines || [b]).some((q) => Math.max(q.left - p.right, p.left - q.right, q.top - p.bottom, p.top - q.bottom) < S1 - EPS));
  //: A tick with a bare frame is drawn by its `::before`, centred in a larger target: the mark is what is seen.
  const faceOf = (el) => {
    const r = el.getBoundingClientRect();
    if (!el.matches('input[type="checkbox"], input[type="radio"]') || sidesOf(el).box) return r;
    const b = getComputedStyle(el, '::before'), w = px(b.width), h = px(b.height);
    if (b.content === 'none' || w < 4 || h < 4 || w > r.width || h > r.height) return r;
    const x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2;
    return { left: x - w / 2, right: x + w / 2, top: y - h / 2, bottom: y + h / 2 };
  };
  const atom = (el, kind, rect) => {
    if (!rect || rect.right - rect.left < 2 || rect.bottom - rect.top < 2) return [];
    const c = cut(rect, el, kind === 'text');
    return c ? [{ el, kind, ...c, lines: rect.lines }] : [];
  };
  //: A quiet control draws nothing at rest and is still a box: its hover fill is its border box.
  const memo = new Map();
  const frontier = (el) => {
    if (memo.has(el)) return memo.get(el);
    memo.set(el, []);
    let out = [];
    if (el.matches(SKIP) || !shown(el) || el.getAttribute('aria-hidden') === 'true' && !el.matches('.ph, i') && !words(el)) out = [];
    else if (isControl(el) && !inline(el)) out = atom(el, 'control', faceOf(el));
    else if (el.matches(PICTURE)) out = atom(el, 'box', el.getBoundingClientRect());
    else if (sidesOf(el).box && !inline(el)) out = atom(el, 'box', el.getBoundingClientRect());
    else if (plainText(el)) out = atom(el, 'text', inkOf(el));
    else {
      for (const k of el.childNodes) {
        if (k.nodeType === 3) { if (/\S/.test(k.data)) out.push(...atom(k, 'text', inkOf(k)).map((a) => ({ ...a, el: k }))); }
        else if (k.nodeType === 1 && k instanceof HTMLElement || k instanceof SVGElement) { if (!floats(k)) out.push(...frontier(k)); }
      }
    }
    memo.set(el, out);
    return out;
  };
  //: In a scroller inside the box, with more to come on that side: where it stands now is no place of its own.
  const passing = (from, box, side) => {
    for (let e = from.nodeType === 3 ? from.parentElement : from; e && e !== box; e = e.parentElement) {
      if (!/auto|scroll/.test(cssOf(e).overflow)) continue;
      if (side === 'Top' ? e.scrollTop > 0 : side === 'Bottom' ? e.scrollTop + e.clientHeight < e.scrollHeight - 1 : side === 'Left' ? e.scrollLeft > 0 : e.scrollLeft + e.clientWidth < e.scrollWidth - 1) return true;
    }
    return false;
  };
  //: A bar stuck to its scroller's edge once that scroller has moved: the page passes under it, whatever the distance is now.
  const stuck = (n, box) => {
    let bar = n.nodeType === 3 ? n.parentElement : n;
    while (bar && bar !== box && cssOf(bar).position !== 'sticky') bar = bar.parentElement;
    if (!bar || bar === box) return false;
    let s = bar.parentElement;
    while (s && s !== document.documentElement && !(/auto|scroll/.test(cssOf(s).overflowY) && s.scrollHeight > s.clientHeight)) s = s.parentElement;
    return (s || document.documentElement).scrollTop > 0;
  };
  const floats = (el) => /^(absolute|fixed)$/.test(cssOf(el).position);
  const joined = (el) => { const e = el.nodeType === 3 ? el.parentElement : el; return e.closest(JOIN); };
  const rowOf = (el) => rowList.findIndex((r) => (el.nodeType === 3 ? el.parentElement : el).closest(r));
  // A link among words in a sentence: the space between the words is its gap.
  const inSentence = (a, b) => (a.nodeType === 3 && b.nodeType === 1 && b.matches('.linklike, .link-button, a, kbd, code, strong, em, .reminder-form-word')) || (b.nodeType === 3 && a.nodeType === 1 && inSentence(b, a));
  //: A comma or full stop closes up to the word, link or chip it follows: punctuation, not a neighbour.
  const closesUp = (e) => e.nodeType === 3 && /^\s*[,.;:]/.test(e.data);
  //: A note's words, or a card foot's line: a link or chip among them is part of the sentence, so its line is its spacing.
  const sentence = (e) => { const el = e.nodeType === 3 ? e.parentElement : e; return (e.nodeType === 3 || cssOf(el).display.startsWith('inline')) && el.closest('p.entry-content, .entry-content p, .library-card-meta > span'); };
  const oneSentence = (a, b) => !!sentence(a) && sentence(a) === sentence(b);
  const place = (el) => { let a = el; const out = []; while (a && a !== document.body && out.length < 2) { if (a.id || a.classList.length) out.unshift(sig(a)); a = a.parentElement; } return out.join(' > '); };

  window.__gaps = {
    S1,
    audit(root) {
      styles.clear(); drawn.clear(); memo.clear();
      const out = [];
      const add = (kind, dir, gap, a, b, box) => out.push({ kind, dir, gap: Math.round(gap * 10) / 10, a: sig(a), b: b ? sig(b) : '', in: place(box), text: `${words(a)} | ${b ? words(b) : ''}` });
      const all = [root, ...root.querySelectorAll('*')].filter((el) => el instanceof HTMLElement && !el.closest(SKIP) && shown(el));
      for (const el of all) {
        if (el.matches(PICTURE) || (isControl(el) && !el.children.length)) continue;
        if (el.closest('button, select, textarea, [role="tab"], [role="button"], [role="menuitem"], [role="option"]')) continue;
        // (a) neighbours: the drawn things of one child against those of the next.
        const kids = [];
        const flat = plainText(el);
        if (!flat) for (const k of el.childNodes) {
          if (k.nodeType === 3) { if (/\S/.test(k.data)) kids.push(atom(k, 'text', inkOf(k))); }
          else if (k.nodeType === 1 && !floats(k)) { const f = frontier(k); if (f.length) kids.push(f); }
        }
        const box = !joined(el);
        const seen = kids.filter((k) => k.length);
        if (box) for (let i = 0; i < seen.length; i++) for (let j = i + 1; j < Math.min(seen.length, i + 9); j++) for (const a of seen[i]) for (const b of seen[j]) {
          const dx = Math.max(b.left - a.right, a.left - b.right), dy = Math.max(b.top - a.bottom, a.top - b.bottom);
          if (Math.max(dx, dy) >= S1 - EPS) continue;
          if (oneSentence(a.el, b.el) && dx > -EPS) continue;
          if (oneSentence(a.el, b.el) && dy > -EPS) continue;
          if (!linesNear(a, b)) continue;
          const tall = Math.min(a.bottom - a.top, b.bottom - b.top), wide = Math.min(a.right - a.left, b.right - b.left);
          if (dy > -0.3 * tall && dx < 0) {
            if (-dx < Math.min(2, 0.3 * wide)) continue;
            if (b.top >= a.top ? a.cuts.b || b.cuts.t : b.cuts.b || a.cuts.t) continue;
            if (rowOf(a.el) >= 0 && rowOf(a.el) === rowOf(b.el)) continue;
            if (stuck(a.el, el) !== stuck(b.el, el)) continue;
            //: Two runs of one paragraph with a link between them: each run's box spans the lines it wraps over.
            if (a.kind === 'text' && b.kind === 'text' && a.el.parentNode === b.el.parentNode && /^(block|list-item|inline)$/.test(cssOf(a.el.parentNode).display)) continue;
            add('touching', 'v', dy, a.el, b.el, el);
          } else if (dx > -0.3 * wide && dy < 0) {
            if (-dy < 0.3 * tall) continue;
            if (stuck(a.el, el) !== stuck(b.el, el)) continue;
            if (b.left >= a.left ? a.cuts.r || b.cuts.l : b.cuts.r || a.cuts.l) continue;
            //: A splitter's box fills the gap up to what it resizes; lying over it still counts.
            if (dx > -EPS && [a.el, b.el].some((e) => e.nodeType === 1 && e.matches('[role="separator"]'))) continue;
            if (inSentence(a.el, b.el) || closesUp(b.el) || (a.kind === 'text' && b.kind === 'text' && a.el.parentNode === b.el.parentNode && [a.el, b.el].every((e) => e.nodeType === 3 || inline(e)))) continue;
            add('touching', 'h', dx, a.el, b.el, el);
          }
        }
        // (b) the edge: what a drawn box holds, against its own padding.
        const d = sidesOf(el);
        if (!inline(el) && box && (d.box || d.Top || d.Bottom)) {
          const cs = cssOf(el), r = el.getBoundingClientRect();
          const inner = flat ? atom(el, 'text', inkOf(el)) : seen.flat();
          const sx = el.scrollWidth > el.clientWidth + 1 && /auto|scroll/.test(cs.overflowX), sy = el.scrollHeight > el.clientHeight + 1 && /auto|scroll/.test(cs.overflowY);
          for (const a of inner) for (const [side, gap, scrolls, wasCut] of [
            ['Top', a.top - r.top - px(cs.borderTopWidth), sy && el.scrollTop > 0, a.cuts.t], ['Bottom', r.bottom - px(cs.borderBottomWidth) - a.bottom, sy, a.cuts.b],
            ['Left', a.left - r.left - px(cs.borderLeftWidth), sx && el.scrollLeft > 0, a.cuts.l], ['Right', r.right - px(cs.borderRightWidth) - a.right, sx, a.cuts.r]]) {
            if (!d[side] || scrolls || wasCut) continue;
            const pad = px(cs[`padding${side}`]);
            // A head or a bar flush with its box's edge is a bleed: it covers the hairline or stops at it, no nearer.
            // So is a control that fills an unpadded shell (a search field's input, a stepper's cells).
            if (pad >= S1 - EPS ? gap >= Math.min(pad, S1) - EPS : gap >= S1 - EPS) continue;
            if (gap > -1.5 && gap < 1 && (a.kind === 'box' || (a.kind === 'control' && pad < S1 - EPS))) continue;
            if (passing(a.el, el, side)) continue;
            // The last tab of a strip as wide as its box ends where the words end, near the edge by chance.
            if (pad < S1 - EPS && a.kind === 'control' && a.el.closest('[role="tablist"], .tabs-line')) continue;
            add('edge', side[0].toLowerCase(), gap, a.el, null, el);
          }
        }
      }
      return out;
    },
    // (c) each control in its focus state: the ring and the fill against whatever clips it.
    rings(root) {
      styles.clear(); drawn.clear();
      const out = [], back = document.activeElement;
      const quiet = (e) => e.stopImmediatePropagation();
      for (const t of ['focus', 'focusin', 'blur', 'focusout', 'scroll']) window.addEventListener(t, quiet, true);
      try {
        for (const el of [root, ...root.querySelectorAll(`${CONTROL}, a[href], [tabindex="0"]`)]) {
          if (!(el instanceof HTMLElement) || el.closest(SKIP) || !shown(el) || el.disabled) continue;
          const r = el.getBoundingClientRect();
          if (r.width < 4 || r.height < 4) continue;
          el.focus({ preventScroll: true, focusVisible: true });
          if (document.activeElement !== el) continue;
          const cs = getComputedStyle(el);
          const reach = cs.outlineStyle === 'none' ? 0 : Math.max(0, px(cs.outlineWidth) + px(cs.outlineOffset));
          const done = {}; // the first element that clips an axis is the one that cuts it
          for (let a = el.parentElement; a && a !== document.body && !(done.x && done.y); a = a.parentElement) {
            const as = cssOf(a);
            const clips = (v) => v !== 'visible';
            if (clips(as.overflowX) || clips(as.overflowY)) {
              const b = a.getBoundingClientRect();
              const l = b.left + px(as.borderLeftWidth), t = b.top + px(as.borderTopWidth);
              const slack = as.overflowX === 'clip' || as.overflowY === 'clip' ? px(as.overflowClipMargin) : 0;
              const x0 = r.left - l + a.scrollLeft, y0 = r.top - t + a.scrollTop;
              const gaps = { l: x0, r: Math.max(a.scrollWidth, a.clientWidth) - x0 - r.width, t: y0, b: Math.max(a.scrollHeight, a.clientHeight) - y0 - r.height };
              for (const [side, gap] of Object.entries(gaps)) {
                if ('lr'.includes(side) ? done.x || !clips(as.overflowX) : done.y || !clips(as.overflowY)) continue;
                if (gap + slack >= reach - EPS) continue;
                // Cut on purpose further along: an ellipsis or a carousel, not a ring.
                if (gap < -r.width || gap < -r.height) continue;
                out.push({ kind: 'cut', dir: side, gap: Math.round((gap + slack - reach) * 10) / 10, a: sig(el), b: '', in: place(a), text: `${words(el)} | ring ${reach}` });
              }
              done.x ||= clips(as.overflowX);
              done.y ||= clips(as.overflowY);
            }
            if (as.position === 'fixed') break;
          }
        }
      } finally {
        document.activeElement?.blur?.();
        back?.focus?.({ preventScroll: true });
        for (const t of ['focus', 'focusin', 'blur', 'focusout', 'scroll']) window.removeEventListener(t, quiet, true);
      }
      return out;
    },
    //: What is on top: each layer on screen.
    layers() {
      const sel = 'dialog[open], [role="dialog"], [role="menu"], [role="listbox"], .help-popover, .action-menu, .modal-overlay, .sheet-card, .date-pop, .toast, .agent-monitor, .command-palette, .lan-panel, .notif-panel';
      const found = [...document.querySelectorAll(sel)].filter((e) => shown(e) && e.getBoundingClientRect().height > 4);
      return found;
    },
  };
};

const CSS_ID = (id) => id.replace(/([^\w-])/g, '\\$1');
const TABS = ['dashboard', 'notes', 'chat', 'graph', 'timeline', 'reminders', 'documents', 'library'];
const LIBRARY = ['documents', 'docs', 'whiteboard', 'media', 'recordings', 'skills', 'links', 'contents'];

const t0 = Date.now();
const found = new Map();
let measured = 0, pressed = 0;

async function sweep(W) {
  const PHONE = W < 600;
  const { browser, ctx, page } = await boot({
    viewport: { width: W, height: PHONE ? 844 : 900 }, buddy: 'off', reducedMotion: 'reduce', serviceWorkers: 'block',
    ...(PHONE ? { hasTouch: true, isMobile: true } : {}),
  });
  page.setDefaultTimeout(8000);
  page.on('dialog', (d) => d.dismiss().catch(() => {}));
  const wait = (ms) => page.waitForTimeout(ms);
  let state = 'rest';
  const ready = async () => {
    await page.evaluate(INSTALL, [Object.keys(JOINED), Object.keys(ROWS)]);
  };
  const setText = () => TEXT !== 100 && page.evaluate((t) => { document.documentElement.style.fontSize = `${t}%`; }, TEXT);
  //: A code block and a table in the notes, whatever the server already holds: the bar over each is only measured
  //: when there is one, so a shard's result must not depend on what an earlier sweep left behind (L-general-11801).
  await page.evaluate(async () => {
    const have = await apiJson('/entries?limit=50');
    if (!(have.items || have).some((e) => String(e.content || '').startsWith('Gaps code'))) {
      await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: 'Gaps code\n\n```python\nprint(1)\n```\n\n| a | b |\n| --- | --- |\n| 1 | 2 |', defer_filing: true }) });
      await refreshEntries();
    }
  });
  await setText();
  await page.keyboard.press('Shift');
  await ready();

  const record = (list, at) => {
    measured += 1;
    for (const f of list) {
      const key = `${W} ${f.kind} ${f.dir} ${f.a} | ${f.b || 'edge of'} ${f.b ? '' : f.in}`;
      const row = found.get(key) || { ...f, key, places: new Set(), n: 0 };
      row.n += 1; row.places.add(`${W} ${at}`);
      if (f.gap < row.gap) Object.assign(row, { gap: f.gap, text: f.text });
      found.set(key, row);
    }
  };
  //: A fault still there after a settle: a page mid-arrival is measured again.
  const measure = async (at, handle = null, rings = state === 'rest') => {
    if (PROBE) { measured += 1; return PROBE.measure(page, `${W} ${state}/${at}`); }
    const t = Date.now();
    const run = () => page.evaluate(([root, too]) => { const r = root || document.body; return [...window.__gaps.audit(r), ...(too ? window.__gaps.rings(r) : [])]; }, [handle, rings]);
    let list = await run();
    //: The second look is late enough for a stylesheet of its own to have come (the Notes folds).
    for (const ms of [250, 1500]) {
      if (!list.length) break;
      await wait(ms);
      const k = (f) => `${f.kind}${f.dir}${f.a}${f.b}${f.in}`;
      const again = new Set((await run()).map(k));
      list = list.filter((f) => again.has(k(f)));
    }
    record(list, `${state}/${at}`);
    if (TRACE) console.log(`  ${Math.round((t - t0) / 1000)}s ${at}: measured in ${Date.now() - t}ms`);
  };
  const top = () => page.evaluateHandle(() => { const l = window.__gaps.layers(); window.__were = window.__were || new Set(); return l.filter((e) => !window.__were.has(e)); });
  const mark = () => page.evaluate(() => { window.__were = new Set(window.__gaps.layers()); });
  const closeNew = async () => {
    for (let i = 0; i < 4; i++) {
      const left = await page.evaluate(() => window.__gaps.layers().filter((e) => !window.__were.has(e)).length);
      if (!left) return true;
      if (i < 2) await page.keyboard.press('Escape');
      else await page.evaluate(() => { const l = window.__gaps.layers().filter((e) => !window.__were.has(e)); for (const e of l) (e.querySelector('[aria-label^="Close"], .sheet-close, .dialog-close') || document.body).click(); });
      await wait(120);
    }
    // Last resort: hidden by hand, so the next opener is reached.
    await page.evaluate(() => { for (const e of window.__gaps.layers()) if (!window.__were.has(e)) { if (e.close) e.close(); (e.closest('.modal-overlay, .sheet-overlay') || e).classList.add('hidden'); } });
    return false;
  };

  const save = () => process.env.JSON && fs.writeFileSync(process.env.JSON, JSON.stringify([...found.values()].map((r) => ({ ...r, places: [...r.places] })), null, 1));

  const pressedSigs = new Set();
  //: Every opener on screen (menus, popovers, help, and a word ending in "…"), one of each recipe.
  const openers = (rootHandle) => page.evaluateHandle(([root, sigs]) => {
    const seen = new Set(sigs);
    const nodes = [...(root || document.body).querySelectorAll('[aria-haspopup], [aria-expanded="false"], [data-help-for], button, [role="menuitem"]')].filter((el) => {
      if (el.matches('.hidden *, [inert] *, [role="tab"], #lock-overlay *') || el.disabled || !el.checkVisibility({ checkVisibilityCSS: true })) return false;
      const opens = el.matches('[aria-haspopup], [aria-expanded="false"], [data-help-for]') || /(…|\.\.\.)\s*$/.test(el.textContent);
      return opens && !/sign out|lock now|lock the|quit|restart|shut|uninstall|full screen|record|microphone|dictate/i.test(`${el.textContent} ${el.getAttribute('aria-label') || ''} ${el.title}`);
    });
    const key = (el) => `${el.tagName}#${/\d/.test(el.id) ? '' : el.id}.${[...el.classList].filter((c) => !/^(open|active)/.test(c)).join('.')}|${el.dataset.helpFor || ''}|${(el.getAttribute('aria-label') || el.textContent).replace(/[\d"“”]+/g, '').trim().split(/\s+/).slice(0, 2).join(' ')}|${el.closest('[id]')?.id.replace(/\d+/g, '')}`;
    const out = [];
    for (const el of nodes) { const k = key(el); if (seen.has(k)) continue; seen.add(k); el.__gapKey = k; out.push(el); }
    return out;
  }, [rootHandle, [...pressedSigs]]);

  //: The disclosures in a layer, all opened: they were measured closed the moment before.
  const unfoldIn = async (root) => {
    const n = await root.evaluate((r) => { const l = [...r.querySelectorAll('details:not([open])')].filter((d) => d.checkVisibility()); for (const d of l) d.open = true; return l.length; }).catch(() => 0);
    if (n) await wait(150);
    return n;
  };
  const press = async (el, at, depth) => {
    const info = await el.evaluate((e) => ({ key: e.__gapKey, name: (e.getAttribute('aria-label') || e.title || e.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 40), ok: e.isConnected && e.checkVisibility() })).catch(() => null);
    if (!info || pressedSigs.has(info.key)) return;
    pressedSigs.add(info.key);
    if (!info.ok) return;
    pressed += 1;
    if (TRACE) console.log('  press', at, '>', info.name);
    await mark();
    const tab = await page.evaluate(() => document.querySelector('.tab-page.active, .tab-page:not(.hidden)')?.id);
    await el.evaluate((e) => e.click()).catch(() => {});
    await wait(230);
    const fresh = await top();
    const n = await fresh.evaluate((l) => l.length);
    const where = `${at} > ${info.name}`;
    if (n) {
      const outer = await fresh.evaluateHandle((l) => l.find((e) => !l.some((o) => o !== e && o.contains(e))) || l[0]);
      await measure(where, outer).catch(() => {});
      if (await unfoldIn(outer)) await measure(`${where} (unfolded)`, outer, false).catch(() => {});
      if (depth > 0) {
        const inner = await openers(outer);
        for (const h of (await inner.getProperties()).values()) { const e = h.asElement(); if (e) await press(e, where, depth - 1); }
      }
      await page.evaluate(() => { window.__were = window.__base || new Set(); }).catch(() => {});
      if (depth === DEPTH) await closeNew();
      else await page.keyboard.press('Escape');
    } else await measure(where, null, false).catch(() => {});
    if (!n) await el.evaluate((e) => { if (e.isConnected && e.getAttribute('aria-expanded') === 'true') e.click(); }).catch(() => {});
    const now = await page.evaluate(() => document.querySelector('.tab-page.active, .tab-page:not(.hidden)')?.id).catch(() => tab);
    return now !== tab;
  };
  const DEPTH = 1;

  const views = [];
  const view = (name, open, opts = {}) => views.push({ name, open, ...opts });
  for (const t of TABS) view(`tab/${t}`, () => page.evaluate((x) => void switchTab(x), t));
  for (const s of LIBRARY) view(`library/${s}`, async () => {
    await page.evaluate(() => void switchTab('library'));
    await wait(300);
    await page.evaluate((x) => document.querySelector(`#library-subtabs [data-target="library-view-${x}"]`)?.click(), s);
  });
  const sections = await page.evaluate(() => SETTINGS_SECTIONS.slice());
  for (const s of sections) view(`settings/${s}`, () => page.evaluate((x) => void openSettingsModal(x), s), { root: '#settings-modal' });
  // The things no tab shows by itself, each through the app's own opener.
  const firstOf = (path) => page.evaluate(async (p) => { const r = await apiJson(p).catch(() => []); return (r.items || r.documents || r.boards || r)[0]?.id ?? null; }, path);
  const calls = {
    'panel/capture': "switchTab('notes'); ensureModule('captureCard').then(() => setTimeout(() => openCaptureCard(document.getElementById('capture-bar-input'), 'note'), 400))",
    'panel/quicknote': 'openQuickNote()', 'panel/finder': "openFinder('launch')", 'panel/palette': 'openPalette()', 'panel/shortcuts': 'openShortcuts()',
    'panel/appearance': 'openAppearancePanel()', 'panel/guide': 'openHelpChat()', 'panel/activity': "openActivity('running')",
    'panel/confirm': "confirmDialog('Delete this note? This cannot be undone.')", 'panel/prompt': "promptDialog('Name this search', '', {})",
    'panel/choice': "editorChoiceDialog('Paste a table?', [{ value: 'a', label: 'As a table' }, { value: 'b', label: 'As words' }])",
    'panel/graphlink': "ensureModule('graph').then(() => openGraphLinkPanel({ source: 1, target: 2, reason: 'Both about rent' }, [{ id: 1, title: 'One' }, { id: 2, title: 'Two' }]))",
    'panel/linkdetails': "ensureModule('graph').then(() => askLinkDetails({ preview: 'One note' }, { preview: 'Another note' }))",
    'panel/folders': "ensureModule('library').then(() => manageBookmarkGroups())",
    'panel/lightbox': "openLightbox([{ filename: 'a.gif', getUrl: async () => 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7' }])",
    'panel/toasts': "toast('Saved.'); toast('This could not be saved. Check the disk, then try again.', true); toast('Moved to the bin.', false, { action: 'Undo', onAction() {} })",
  };
  for (const [name, call] of Object.entries(calls)) view(name, () => page.evaluate(`void (() => { ${call}; })()`), { layer: name !== 'panel/capture' });
  view('open/document', async () => {
    const id = await firstOf('/documents?limit=1');
    await page.evaluate(async (i) => { switchTab('documents'); setTimeout(() => openDocument(i), 300); }, id);
  }, { wait: 1500 });
  view('open/chat', async () => {
    await page.evaluate(() => void switchTab('chat'));
    await wait(500);
    await page.evaluate(() => document.querySelector('.chat-session-row button, .chat-list button, #chat-list button, .chat-row button')?.click());
  });
  view('open/board', () => newBoard(page, 'Gaps board'), { wait: 1200 });
  view('open/map', () => newBoard(page, 'Gaps map', 'map'), { wait: 1200 });
  // Every dialog and every '?' text in the page, shown by hand once all the bundles are in: what a crawl can miss.
  view('all/dialogs', () => page.evaluate(async () => { void switchTab('dashboard'); await Promise.race([Promise.all(Object.keys(LAZY_MODULES).map((k) => ensureModule(k).catch(() => 0))), new Promise((r) => setTimeout(r, 15000))]); }), {
    each: () => page.evaluate(() => [...document.querySelectorAll('.help-body, .modal-overlay, .lock-overlay, dialog, [role="dialog"], [id$="-overlay"]')].filter((e) => e.id && !/^(settings-modal|onboarding|lock-|graph-)/.test(e.id) && !e.parentElement.closest('.modal-overlay')).map((e) => e.id)),
  });

  const opened = async (v) => {
    await page.evaluate(() => { window.closeSettingsModal && !document.getElementById('settings-modal').classList.contains('hidden') && closeSettingsModal(); }).catch(() => {});
    await v.open();
    //: A panel in a script of its own opens when that has loaded, however long the machine takes.
    if (v.layer) await page.waitForFunction(() => window.__gaps.layers().length, null, { timeout: 8000, polling: 100 }).catch(() => {});
    await wait(v.wait || 700);
  };
  const unfold = (root) => page.evaluate((sel) => { for (const d of (document.querySelector(sel) || document.body).querySelectorAll('details:not([open])')) if (d.checkVisibility()) d.open = true; }, root || '.tab-page.active, .tab-page:not(.hidden)');

  const mine = () => views.filter((v, i) => i % SHARDS === SHARD - 1 && (!ONLY.length || ONLY.some((o) => v.name.startsWith(o))));
  for (const v of mine()) {
    save();
    if (!STATES.includes('rest')) break;
    try {
      if (v.layer) await page.evaluate(() => { window.__were = window.__base = new Set(); });
      await opened(v);
      if (v.each) {
        for (const id of await v.each()) {
          const h = await page.$(`#${CSS_ID(id)}`);
          if (!h) continue;
          await h.evaluate((e) => { e.__home = [e.parentNode, e.nextSibling]; if (e.matches('.help-body')) { document.body.append(e); e.classList.add('help-popover'); } e.classList.remove('hidden'); if (e.showModal && !e.open) e.showModal(); });
          await measure(`${v.name}/${id}`, h).catch(() => {});
          if (await unfoldIn(h)) await measure(`${v.name}/${id} (unfolded)`, h, false).catch(() => {});
          await h.evaluate((e) => { if (e.close && e.open) e.close(); e.classList.add('hidden'); if (e.matches('.help-body')) { e.classList.remove('help-popover'); e.__home[0].insertBefore(e, e.__home[1]); } });
        }
        continue;
      }
      const root = v.root ? await page.$(v.root) : v.layer ? await page.evaluateHandle(() => { const l = window.__gaps.layers(); return l.find((e) => !l.some((o) => o !== e && o.contains(e))) || null; }).then((h) => h.asElement()) : null;
      if (v.layer && !root) { console.log(`?? ${v.name}: nothing opened`); continue; }
      await measure(v.name, root);
      if (v.layer) { if (await unfoldIn(root)) await measure(`${v.name} (unfolded)`, root, false); } else {
        await unfold(v.root);
        await wait(200);
        await measure(`${v.name} (unfolded)`, root);
      }
      if (!DEEP) continue;
      await page.evaluate(() => { window.__base = new Set(window.__gaps.layers()); });
      const list = await openers(root);
      for (const h of (await list.getProperties()).values()) {
        const e = h.asElement();
        if (e && await press(e, v.name, DEPTH) && !v.layer) { await opened(v); await page.evaluate(() => { window.__base = new Set(window.__gaps.layers()); }); }
      }
      if (v.layer) { await page.evaluate(() => { window.__were = new Set(); }); await closeNew(); }
    } catch (e) {
      console.log(`?? ${v.name}: ${String(e.message).split('\n')[0].slice(0, 140)}`);
      if (/closed|navigation|__gaps/.test(e.message)) { await wait(1500); await ready().catch(() => {}); await setText(); }
    }
  }

  // The other states: the same pages with every list empty, every answer failed, every answer still on its way.
  const emptied = (v) => Array.isArray(v) ? [] : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, typeof x === 'number' && /count|total/.test(k) ? 0 : Array.isArray(x) ? [] : x])) : v;
  const KEEP = /\/(bundle\.|auth|preferences|static|js|css|vendor|fonts|icons|sw|health|settings|templates|surfaces|manifest|favicon)/;
  for (const s of STATES.filter((x) => x !== 'rest')) {
    state = s;
    const p = page;
    const handler = async (route) => {
      const req = route.request();
      if (!/^(fetch|xhr)$/.test(req.resourceType()) || req.method() !== 'GET' || KEEP.test(new URL(req.url()).pathname)) return route.continue().catch(() => {});
      if (s === 'busy') return undefined;
      if (s === 'error') return route.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"The disk is full"}' }).catch(() => {});
      try { const r = await route.fetch(); const json = await r.json(); return await route.fulfill({ response: r, json: emptied(json) }); } catch (e) { return route.continue().catch(() => {}); }
    };
    await p.goto('about:blank');
    await p.goto(process.env.BASE || 'http://127.0.0.1:8781', { waitUntil: 'domcontentloaded' });
    await p.waitForFunction(() => typeof prefsCache !== 'undefined' && !!prefsCache && document.getElementById('lock-overlay')?.classList.contains('hidden'), null, { timeout: 20000, polling: 100 }).catch(() => {});
    await setText();
    await ctx.route('**/*', handler);
    await ready();
    for (const v of mine().filter((x) => !x.layer && !x.each && !x.name.startsWith('open/'))) {
      save();
      try { await opened(v); await measure(v.name, v.root ? await page.$(v.root) : null); } catch (e) { console.log(`?? ${s}/${v.name}: ${String(e.message).split('\n')[0].slice(0, 140)}`); }
    }
    await ctx.unrouteAll({ behavior: 'ignoreErrors' });
  }
  await browser.close();
  save();
}

(async () => {
  for (const w of WIDTHS) await sweep(w);
  const rows = [...found.values()].sort((a, b) => a.kind.localeCompare(b.kind) || b.places.size - a.places.size);
  for (const kind of ['touching', 'edge', 'cut']) {
    const list = rows.filter((r) => r.kind === kind);
    console.log(`${kind}: ${list.length}`);
    for (const r of list) console.log(`  ${r.gap}px ${r.dir} | ${r.a}${r.b ? ` | ${r.b}` : ''} | in ${r.in} | "${r.text}" | ${[...r.places][0]}${r.places.size > 1 ? ` +${r.places.size - 1}` : ''}`);
  }
  console.log(`total: ${rows.length} (${measured} measured, ${pressed} pressed, ${Math.round((Date.now() - t0) / 1000)}s)`);
  process.exit(rows.length ? 1 : 0);
})();
