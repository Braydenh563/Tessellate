// The README presentation frame: every capture sits in one window on one
// backdrop built from the app's own dark tokens (L-general-172). Rendered by
// Playwright from a small HTML page, then quantised by shotquant.py.
//
// Output page is 850 CSS px wide at deviceScaleFactor 2 = 1700 px, the README
// shows it at 850. The window is 770 wide (padding 40 each side), 1440x900
// captures scale to 770x481, so every framed shot has the same size.
const fs = require('fs');

const PAGE_W = 850;
const PAD = 40;
const WIN_W = PAGE_W - 2 * PAD;
const WIN_H = Math.round(WIN_W * 900 / 1440);
const PAGE_H = WIN_H + 2 * PAD;

//: The tokens, read from :root in the dark theme (never invented).
async function readTokens(page) {
  return page.evaluate(() => {
    const cs = getComputedStyle(document.documentElement);
    const g = (n) => cs.getPropertyValue(n).trim();
    return { page: g('--page'), accent: g('--accent'), soft: g('--accent-soft'), s2: g('--surface-2'), s3: g('--surface-3') };
  });
}

function backdrop(t) {
  //: The app's page gradient, with the accent glowing from two corners, and
  //: a faint hexagon tile (the app's name) at low opacity.
  const hex = encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="56" height="97"><path d="M28 2 54 17v30L28 62 2 47V17zM28 62v30M2 47 28 62M54 47 28 62" fill="none" stroke="white" stroke-width="1"/></svg>`);
  return `
  background:
    radial-gradient(60% 70% at 0% 0%, ${t.soft}, transparent 70%),
    radial-gradient(60% 70% at 100% 100%, ${t.soft}, transparent 70%),
    ${t.page};`
    + `--tile:url("data:image/svg+xml,${hex}");`;
}

function html(t, img, kind) {
  const win = {
    shot: `width:${WIN_W}px;height:${WIN_H}px;border-radius:12px;`,
    phone: `height:${WIN_H}px;width:${Math.round(WIN_H * 390 / 844)}px;border-radius:30px;`,
    square: `height:${WIN_H}px;width:${WIN_H}px;border-radius:12px;`,
  }[kind];
  const phoneBezel = kind === 'phone' ? 'border:5px solid #05060a;' : '';
  return `<!doctype html><meta charset="utf-8"><style>
html,body{margin:0}
body{width:${PAGE_W}px;height:${PAGE_H}px;position:relative;overflow:hidden;${backdrop(t)}}
body::before{content:"";position:absolute;inset:0;background-image:var(--tile);opacity:.05}
.win{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);overflow:hidden;box-sizing:border-box;${win}${phoneBezel}
 border:1px solid rgba(255,255,255,.14);
 box-shadow:0 1px 2px rgba(0,0,0,.35),0 8px 16px rgba(0,0,0,.30),0 24px 48px rgba(0,0,0,.35);background:#000}
.win img{display:block;width:100%;height:100%;object-fit:cover;object-position:top}
</style><div class="win"><img src="data:image/png;base64,${img.toString('base64')}"></div>`;
}

//: capture: Buffer of a 2x PNG. Writes the raw framed PNG to `out`.
async function frame(browser, tokens, capture, out, kind = 'shot') {
  const ctx = await browser.newContext({ viewport: { width: PAGE_W, height: PAGE_H }, deviceScaleFactor: 2 });
  const p = await ctx.newPage();
  await p.setContent(html(tokens, capture, kind));
  await p.waitForTimeout(250);
  await p.screenshot({ path: out });
  await ctx.close();
}

module.exports = { frame, readTokens, PAGE_W, PAGE_H, WIN_W, WIN_H };
