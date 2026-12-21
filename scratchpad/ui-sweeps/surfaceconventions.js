// The Escape and conventions checklist per surface (L-ui-modernisation-513):
// Notes, Library, Documents and Chat, each with the same three checks the
// board's canvasconventions.js runs: a menu opened by keyboard closes on
// Escape with the focus back on its opener; a triple-click selects one
// paragraph, not the surface; Ctrl+D is the app's own "Open today's note"
// (settings-wiring.js todaysNote) on every surface, never the browser's bookmark. Seed first (seed.js,
// seed-libtext.js). One PASS or FAIL line per check, with the numbers.
//
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/surfaceconventions.js
const { boot } = require('./lib.js');

(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  let failed = 0;
  const check = (name, ok, detail) => {
    if (!ok) failed++;
    console.log(`${ok ? 'PASS' : 'FAIL'} ${name} ${JSON.stringify(detail)}`);
  };
  await page.evaluate(() => window.addEventListener('keydown', (e) => {
    if (e.key === 'd' && e.ctrlKey) window.__ctrlD = e.defaultPrevented;
  }));
  const menuOpen = () => page.evaluate(() => [...document.querySelectorAll('.action-menu, [role=menu]')]
    .some((m) => m.checkVisibility() && m.getBoundingClientRect().height > 0));
  const surfaces = [
    ['notes', async () => { await page.evaluate(() => switchTab('notes')); await page.click('#tab-notes [data-section="browse"]'); }, '#tab-notes', '#tab-notes .entry-text, #tab-notes .entry-body, #tab-notes li p'],
    ['library', async () => { await page.evaluate(() => switchTab('library')); }, '#tab-library', '#tab-library .lib-card p, #tab-library .library-card p, #tab-library p'],
    ['documents', async () => { await page.evaluate(() => switchTab('library')); await page.waitForTimeout(800);
      await page.evaluate(() => [...document.querySelectorAll('#library-subtabs [role=tab]')].find((t) => /Documents/.test(t.textContent))?.click()); }, '#tab-library', '#tab-library p'],
    ['chat', async () => { await page.evaluate(() => switchTab('chat')); }, '#tab-chat', '#tab-chat .chat-message p, #tab-chat .message p, #tab-chat p'],
  ];
  for (const [name, open, root, paraSel] of surfaces) {
    await open(); await page.waitForTimeout(1800);
    //: 1. A kebab menu by keyboard, then Escape.
    const opener = await page.evaluate((root) => {
      for (const old of document.querySelectorAll('[data-sc513]')) delete old.dataset.sc513;
      const b = [...document.querySelectorAll(`${root} button[aria-haspopup="menu"], ${root} button[aria-label^="More actions"]`)].find((x) => x.checkVisibility());
      if (!b) return null; b.focus(); b.dataset.sc513 = '1'; window.__sc513 = b.getAttribute('aria-label'); return b.getAttribute('aria-label') || b.title;
    }, root);
    if (!opener) check(`${name}: a menu opener is drawn`, false, null);
    else {
      await page.keyboard.press('Enter'); await page.waitForTimeout(500);
      const opened = await menuOpen();
      await page.keyboard.press('Escape'); await page.waitForTimeout(400);
      const closed = !(await menuOpen());
      //: The Library once swapped its opener for a new node on the first press (fixed, L-ui-modernisation-1367): redrawn must be false.
      const back = await page.evaluate(() => document.activeElement?.dataset?.sc513 === '1' || (!document.querySelector('[data-sc513]') && document.activeElement?.getAttribute('aria-label') === window.__sc513));
      const redrawn = await page.evaluate(() => !document.querySelector('[data-sc513]'));
      check(`${name}: Enter opens a menu, Escape closes it, focus back on the opener`, opened && closed && back, { opener: opener.slice(0, 40), opened, closed, back, redrawn });
    }
    //: 2. Triple-click a paragraph.
    const para = await page.evaluate((sel) => {
      const p = [...document.querySelectorAll(sel)].find((x) => x.checkVisibility() && x.textContent.trim().length > 20);
      if (!p) return null; const r = p.getBoundingClientRect(); return { x: r.x + 8, y: r.y + r.height / 2, len: p.textContent.trim().length };
    }, paraSel);
    if (!para) check(`${name}: a paragraph is drawn`, false, null);
    else {
      await page.mouse.click(para.x, para.y, { clickCount: 3 }); await page.waitForTimeout(300);
      const sel = await page.evaluate(() => String(getSelection()).trim().length);
      check(`${name}: triple-click selects one paragraph`, sel > 0 && sel <= para.len + 2, { selected: sel, paragraph: para.len });
      await page.evaluate(() => getSelection().removeAllRanges());
    }
    //: 3. Ctrl+D outside an editor.
    await page.evaluate(() => { document.activeElement?.blur(); window.__ctrlD = undefined; });
    await page.keyboard.press('Control+d'); await page.waitForTimeout(200);
    const prevented = await page.evaluate(() => window.__ctrlD);
    check(`${name}: Ctrl+D is the app's today's note, not the bookmark`, prevented === true, { prevented });
  }
  console.log(failed ? `${failed} failed` : 'all passed');
  await browser.close();
})();
