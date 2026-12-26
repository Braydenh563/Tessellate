// The chat composer's tool row fits at every width (lane CB, the owner's
// split-screen report: "Agent" cut off past the composer's right edge and the
// model picker read "Def..."). For each width: the strip's inner right edge,
// every visible control's right edge, and the model picker's clipped text.
// BUDDY=atlas H=1000: also how deep the companion sits over the composer below
// its top edge (the owner at 1960: on the bottom bar, its body over the strip).
//   BASE=http://127.0.0.1:8781 THEME=dark node scratchpad/ui-sweeps/chattoolrow.js
const { boot } = require('./lib.js');
const WIDTHS = (process.env.WIDTHS || '2560,1440,1280,1100,1024,900,768,600,390,360').split(',').map(Number);
(async () => {
  let worst = 0;
  for (const W of WIDTHS) {
    const { browser, page } = await boot({ viewport: { width: W, height: Number(process.env.H) || 900 }, scale: Number(process.env.SCALE) || 1, buddy: process.env.BUDDY });
    await page.evaluate(() => switchTab('chat'));
    await page.waitForTimeout(process.env.BUDDY ? 4000 : 1500);
    // DOCKS=700,480: the dock itself narrowed at this width (a side panel open, a split window).
    if (process.env.DOCK) { await page.evaluate((w) => { document.querySelector('.chat-dock').style.maxWidth = w + 'px'; }, process.env.DOCK); await page.waitForTimeout(400); }
    // LONG=1: the longest label the picker shows (an override id, cut at its 12rem cap by design).
    if (process.env.LONG) await page.evaluate(() => {
      const o = document.querySelector('#chat-feature-model option');
      o.textContent = 'Inherited: gemma-3-12b-it-qat';
      document.querySelector('#chat-feature-model').dispatchEvent(new Event('change'));
    });
    // PERSONA="Tired Wizard": a long persona name on the pill (the owner's 1960 screenshot).
    if (process.env.PERSONA) await page.evaluate((name) => {
      const sel = document.querySelector('#persona-select');
      sel.add(new Option(name, name));
      sel.value = name;
      personaOptions.pill();
    }, process.env.PERSONA);
    const r = await page.evaluate(() => {
      const strip = document.querySelector('.chat-dock-controls');
      const sr = strip.getBoundingClientRect();
      const cs = getComputedStyle(strip);
      const inner = sr.right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth);
      const seen = (el) => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
      const ctl = [...strip.querySelectorAll('button, select, .select-opener')].filter(seen)
        .filter((el) => !el.closest('[hidden], .menu-pop, .kebab-pop, [role="menu"]'));
      let over = 0, who = '';
      for (const el of ctl) {
        const d = el.getBoundingClientRect().right - inner;
        if (d > over) { over = d; who = el.id || el.className || el.textContent.trim().slice(0, 20); }
      }
      // Clipped words: any control, or ellipsised text in one, that runs past its box.
      const ellipsised = [...strip.querySelectorAll('*')].filter(seen)
        .filter((el) => getComputedStyle(el).textOverflow === 'ellipsis' && el.closest('button, .select-opener'));
      const clipped = [...new Set([...ctl, ...ellipsised])].filter((el) => el.scrollWidth > el.clientWidth + 1)
        .map((el) => (el.id || el.className).toString().slice(0, 30) + ':' + el.textContent.trim().slice(0, 24));
      const opener = document.querySelector('.select-shell:has(> #chat-feature-model) .select-opener')
        || document.querySelector('#chat-feature-model');
      const pill = document.querySelector('#chat-voice-pill');
      const b = document.getElementById('nm-buddy')?.getBoundingClientRect(), dr = strip.closest('.chat-dock').getBoundingClientRect();
      const buddyDeep = b && b.left < dr.right && b.right > dr.left ? Math.max(0, Math.min(b.bottom, dr.bottom) - Math.max(b.top, dr.top + 24)) : null;
      return { buddyDeep, pill: pill && seen(pill) ? `${pill.textContent.trim()} [${Math.round(pill.getBoundingClientRect().width)}]` : 'moved', stripW: Math.round(sr.width), rows: Math.round(sr.height), over: Math.round(over * 10) / 10, who,
        model: opener && seen(opener) ? opener.textContent.trim() + ` [${opener.clientWidth}/${opener.scrollWidth}]` : 'moved',
        clipped };
    });
    worst = Math.max(worst, r.over);
    console.log(W, JSON.stringify(r));
    await browser.close();
  }
  console.log('worst overflow px', worst);
})();
