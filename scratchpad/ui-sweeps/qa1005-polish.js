// The overnight quality pass (qa-1005): one check per vibe-coded tell it fixed,
// each a number, so a regression reads as a FAIL line rather than a look.
//   BASE=... PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers [W=1440] [THEME=dark] [ONLY=reminders] node qa1005-polish.js
// Needs a notebook with reminders linked to notes (seed-showcase.py makes one).
const { boot } = require('./lib.js');
// The library check holds the boards' bundle and reads the placeholders before it lands; the re-run list's SWEEP_EAGER=1 loads it first.
delete process.env.SWEEP_EAGER;

const W = Number(process.env.W || 1440);
const CHECKS = {
  //: A hovered reminder's action strip lies over its time, whole: a reminder
  //: linked to a note has a second line, and the strip, centred on the whole
  //: row, left the top half of the time showing above it.
  async reminders(page) {
    await page.evaluate(() => switchTab('reminders'));
    await page.waitForSelector('#reminder-groups li[data-id] .entry-date', { state: 'attached', timeout: 15000 });
    await page.waitForTimeout(300);
    const ids = await page.evaluate(() => [...document.querySelectorAll('#reminder-groups li[data-id]')].slice(0, 6).map((li) => li.dataset.id));
    const out = [];
    for (const id of ids) {
      const sel = `#reminder-groups li[data-id="${id}"]`;
      const box = await page.evaluate((s) => { const li = document.querySelector(s); li.scrollIntoView({ block: 'center' }); const b = li.getBoundingClientRect(); return { x: b.left + 200, y: b.top + 12 }; }, sel);
      await page.mouse.move(box.x, box.y);
      await page.waitForTimeout(350);
      const m = await page.evaluate((s) => {
        const li = document.querySelector(s);
        const dateEl = li.querySelector('.entry-meta > .entry-date');
        const date = dateEl?.getBoundingClientRect();
        const acts = li.querySelector('.entry-meta > .entry-actions')?.getBoundingClientRect();
        if (!date || !acts) return null;
        const pos = getComputedStyle(li.querySelector('.entry-meta > .entry-actions')).position;
        //: The owner kept the hover swap (decision 9): the time leaves the row and the strip takes its place
        //: in the flow (08-consistency.css), so nothing of the time can show; only a time still displayed beside an
        //: absolute strip is measured for what pokes out.
        const swapped = getComputedStyle(dateEl).display === 'none' && pos === 'static';
        return { pos, swapped, linked: Boolean(li.querySelector('.entry-links')), showing: swapped ? 0 : Math.max(0, acts.top - date.top) + Math.max(0, date.bottom - acts.bottom) + Math.max(0, date.right - acts.right), date: [date.top, date.bottom, date.right].map(Math.round), acts: [acts.top, acts.bottom, acts.right].map(Math.round) };
      }, sel);
      if (!m || !(m.swapped || m.pos === 'absolute')) { if (process.env.DEBUG) console.log("skip", id, JSON.stringify(m)); continue; }
      out.push(m);
    }
    const bad = out.filter((m) => m.showing > 0.5);
    console.log(`reminders: ${out.length} hovered rows, ${out.filter((m) => m.linked).length} linked, time showing past the strip on ${bad.length}`, bad.length ? JSON.stringify(bad) : '');
    return bad.length;
  },
  //: A note card's task lines draw as boxes, not as the "- [x]" they are
  //: written with (seed-showcase.py's "Harbor launch plan" has four).
  async tasks(page) {
    //: seed-showcase.py's note, made here when the notebook is a fresh one (four task lines, one ticked).
    await page.evaluate(async () => { const r = await (await api('/entries?limit=200')).json(); const list = Array.isArray(r) ? r : (r.entries || []); if (!list.some((e) => /Harbor launch plan/.test(e.content || ''))) await api('/entries', { method: 'POST', body: JSON.stringify({ content: '# Harbor launch plan\n\n- [x] Book the venue\n- [ ] Send the invitations\n- [ ] Print the signs\n- [ ] Confirm the caterer', tags: ['sweep'] }) }); });
    await page.evaluate(() => switchTab('notes'));
    await page.waitForSelector('#entry-list > li .entry-content', { timeout: 15000 });
    await page.waitForFunction(() => [...document.querySelectorAll('#entry-list > li')].some((l) => /Harbor launch plan/.test(l.textContent)), null, { timeout: 15000 });
    await page.evaluate(() => { const li = [...document.querySelectorAll('#entry-list > li')].find((l) => /Harbor launch plan/.test(l.textContent)); li?.querySelector('.entry-more')?.click(); });
    await page.waitForTimeout(400);
    const m = await page.evaluate(() => {
      const cards = [...document.querySelectorAll('#entry-list > li .entry-content')];
      return { raw: cards.filter((c) => /(^|\n)\s*[-*+]\s+\[[ xX]\]/.test(c.innerText)).length, boxes: document.querySelectorAll('#entry-list .entry-task > input[type=checkbox]').length, done: document.querySelectorAll('#entry-list .entry-task > input:checked').length, big: [...document.querySelectorAll('#entry-list .entry-task > input[type=checkbox]')].filter((i) => i.getBoundingClientRect().height > 20).length };
    });
    console.log(`note cards: ${m.raw} showing "- [ ]" as text, ${m.boxes} task boxes (${m.done} ticked), ${m.big} taller than 20px`);
    return m.raw + m.big + (m.boxes ? 0 : 1);
  },
  //: Library with `/library` and the boards' bundle each held 3s (a loaded
  //: machine): the Cards/Rows well shows the stored choice at once, and the
  //: Boards & maps sub-tab shows placeholders before its bundle arrives.
  async library(page) {
    await page.route('**/library?*', async (r) => { await new Promise((x) => setTimeout(x, 3000)); await r.continue().catch(() => {}); });
    await page.route(/\/library$/, async (r) => { await new Promise((x) => setTimeout(x, 3000)); await r.continue().catch(() => {}); });
    //: The boards' bundle is a run of files now (whiteboard-*.js, boards-*.js), not the one `whiteboard.js`.
    await page.route(/\/js\/(whiteboard|boards)[a-z-]*\.js/, async (r) => { await new Promise((x) => setTimeout(x, 3000)); await r.continue().catch(() => {}); });
    await page.evaluate(() => switchTab('library'));
    await page.waitForFunction(() => typeof loadLibrary === 'function' && !String(loadLibrary).includes('ensureModule'), null, { timeout: 15000 });
    await page.waitForTimeout(300);
    const seg = await page.evaluate(() => [...document.querySelectorAll('#library-view button')].filter((b) => b.getAttribute('aria-pressed') === 'true').length);
    await page.evaluate(() => document.querySelector('#library-subtabs [data-target="library-view-whiteboard"]').click());
    await page.waitForTimeout(300);
    const skel = await page.evaluate(() => document.querySelectorAll('#library-boards-grid > .skeleton').length);
    console.log(`library: ${seg} view button pressed before the list answered, ${skel} board placeholders before the bundle`);
    return (seg === 1 ? 0 : 1) + (skel > 0 ? 0 : 1);
  },
  //: No two controls in a dock lie over each other and none is squeezed
  //: narrower than its own words, at any width a desktop window takes (a
  //: notes dock once drew its Filter squeezed to 20px, "FiNewest first",
  //: with the Connections rail open). Each tab's dock at each width.
  async dockoverlap(page) {
    let total = 0;
    const widths = (process.env.DOCK_WIDTHS || '1440,1366,1280,1180,1100,1024,900').split(',').map(Number);
    for (const w of widths) {
      await page.setViewportSize({ width: w, height: 900 });
      for (const tab of ['notes', 'library', 'timeline', 'graph', 'reminders', 'chat', 'dashboard']) {
        await page.evaluate((t) => switchTab(t), tab);
        await page.waitForTimeout(700);
        const hits = await page.evaluate((t) => {
          const out = [];
          for (const dock of document.querySelectorAll(`#tab-${t} .dock`)) {
            if (!dock.getBoundingClientRect().height) continue;
            const ctrls = [...dock.querySelectorAll('button, select, input, summary, .seg, .select-shell, .search-field')].filter((c) => {
              const b = c.getBoundingClientRect();
              if (b.width < 4 || b.height < 4 || c.closest('.action-menu, .dock-menu-list, .doc-dock-menu-list, [role=menu], .visually-hidden, [aria-hidden=true]')) return false;
              const wrap = c.parentElement.closest('.seg, .select-shell, .search-field, button, summary');
              return !(wrap && dock.contains(wrap)) && getComputedStyle(c).visibility !== 'hidden';
            });
            const name = (c) => c.id || c.getAttribute('aria-label') || c.className || c.tagName;
            for (let i = 0; i < ctrls.length; i++) {
              const c = ctrls[i];
              //: A count hung on the corner on purpose (the Tidy broom's `.tab-badge`, 08-consistency.css) is out of the flow, not a squeeze.
              if (c.matches('button, summary') && c.scrollWidth > c.clientWidth + 1 && ![...c.children].some((k) => k.classList.contains('tab-badge') && getComputedStyle(k).position === 'absolute')) out.push(`${name(c)} squeezed: ${c.scrollWidth} in ${c.clientWidth}`);
              for (let j = i + 1; j < ctrls.length; j++) {
                const a = c.getBoundingClientRect(); const b = ctrls[j].getBoundingClientRect();
                const ow = Math.min(a.right, b.right) - Math.max(a.left, b.left); const oh = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                if (ow > 1 && oh > 1) out.push(`${name(c)} x ${name(ctrls[j])}: ${Math.round(ow)}x${Math.round(oh)}`);
              }
            }
          }
          return out;
        }, tab);
        if (hits.length) console.log(`dock at ${w} on ${tab}:`, JSON.stringify(hits.slice(0, 4)));
        total += hits.length;
      }
    }
    await page.setViewportSize({ width: W, height: W < 600 ? 844 : 900 });
    console.log(`docks: ${total} overlapping or squeezed controls over ${widths.length} widths (look ${process.env.LOOK || 'stored'})`);
    return total;
  },
  //: A Settings card's space under its last line matches the space over its
  //: first: an empty status line (`p.status`, filled only when there is
  //: something to say) stood 14px tall at the foot of Models' backend card,
  //: 17px over the content and 31px under it.
  async settingspad(page) {
    const sections = await page.evaluate(() => [...document.querySelectorAll('#settings-modal [data-section]')].map((b) => b.dataset.section).filter((v, i, a) => a.indexOf(v) === i));
    const bad = [];
    let groups = 0;
    for (const s of sections) {
      await page.evaluate((x) => openSettingsModal(x), s);
      await page.waitForTimeout(600);
      const r = await page.evaluate(() => {
        const out = [];
        for (const g of document.querySelectorAll('#settings-modal .settings-section:not(.hidden) .settings-group')) {
          const gb = g.getBoundingClientRect();
          if (!gb.height || g.closest('details:not([open])')) continue;
          const kids = [...g.children].filter((k) => getComputedStyle(k).display !== 'none');
          if (!kids.length) continue;
          const lastKid = kids[kids.length - 1];
          const empty = lastKid.matches('p.status') && !lastKid.textContent.trim();
          out.push({ id: g.id || g.className.slice(0, 40), empty, h: Math.round(lastKid.getBoundingClientRect().height + parseFloat(getComputedStyle(lastKid).marginTop) + parseFloat(getComputedStyle(lastKid).marginBottom)) });
        }
        return out;
      });
      groups += r.length;
      for (const g of r) if (g.empty && g.h > 0) bad.push(`${s}/${g.id} ends in an empty status line ${g.h}px`);
    }
    await page.evaluate(() => closeSettingsModal?.());
    console.log(`settings: ${groups} cards over ${sections.length} sections, ${bad.length} ending in an empty status line`, bad.length ? JSON.stringify(bad.slice(0, 8)) : '');
    return bad.length;
  },
  //: No field's placeholder is cut off by its own box ("Optional, 8 or more
  //: character" in Import & export), in any Settings section or main tab.
  async placeholders(page) {
    const measure = () => {
      const c = document.createElement('canvas').getContext('2d');
      const out = [];
      for (const f of document.querySelectorAll('input[placeholder], textarea[placeholder]')) {
        const b = f.getBoundingClientRect();
        if (!b.width || !f.placeholder || f.value || f.closest('.hidden') || f.type === 'hidden') continue;
        if (getComputedStyle(f).visibility === 'hidden' || !f.checkVisibility?.()) continue;
        if (f.tagName === 'TEXTAREA') continue;
        const s = getComputedStyle(f);
        c.font = `${s.fontStyle} ${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
        const need = c.measureText(f.placeholder).width;
        const room = f.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight);
        if (need > room + 1) out.push(`${f.id || f.name || f.className}: "${f.placeholder}" needs ${Math.round(need)}px, has ${Math.round(room)}`);
      }
      return out;
    };
    const found = new Set();
    for (const tab of ['dashboard', 'notes', 'chat', 'graph', 'library', 'timeline', 'reminders']) {
      await page.evaluate((t) => switchTab(t), tab);
      await page.waitForTimeout(700);
      for (const x of await page.evaluate(measure)) found.add(`${tab}: ${x}`);
    }
    const sections = await page.evaluate(() => [...document.querySelectorAll('#settings-modal [data-section]')].map((b) => b.dataset.section).filter((v, i, a) => a.indexOf(v) === i));
    for (const s of sections) {
      await page.evaluate((x) => openSettingsModal(x), s);
      await page.waitForTimeout(500);
      for (const x of await page.evaluate(measure)) found.add(`settings/${s}: ${x}`);
    }
    await page.evaluate(() => closeSettingsModal?.());
    console.log(`placeholders: ${found.size} cut off`, found.size ? JSON.stringify([...found].slice(0, 12)) : '');
    return found.size;
  },
  //: A note card's connection pills are one line each, their words cut with
  //: an ellipsis (at 390 they wrapped to two 12px lines inside the pill).
  async linkpills(page) {
    //: A fresh notebook has no linked notes, so the sweep links two (long titles, the case that wrapped) and shows the list again.
    await page.evaluate(async () => {
      const make = (content) => apiJson('/entries', { method: 'POST', body: JSON.stringify({ content }) });
      const one = await make('# A long first title that the connection pill must cut with an ellipsis rather than wrap\n\nFirst of two linked notes.');
      const two = await make('# A second long title that also has to stay on one line inside its pill on a phone\n\nSecond of two.');
      await apiJson(`/entries/${one.id}/links`, { method: 'POST', body: JSON.stringify({ target_id: two.id, reason: 'Sweep: two notes about one thing' }) });
    });
    await page.evaluate(() => { switchTab('dashboard'); switchTab('notes'); });
    await page.waitForSelector('#entry-list .link-connection', { timeout: 15000 });
    const m = await page.evaluate(() => {
      const labels = [...document.querySelectorAll('#entry-list .link-connection > .chip.link > .ph-text')].filter((e) => e.getBoundingClientRect().height > 0);
      const lh = (e) => parseFloat(getComputedStyle(e).lineHeight) || parseFloat(getComputedStyle(e).fontSize) * 1.2;
      return { n: labels.length, wrapped: labels.filter((e) => e.getBoundingClientRect().height > lh(e) * 1.5).length };
    });
    console.log(`link pills: ${m.n}, ${m.wrapped} on more than one line`);
    return m.wrapped;
  },
  //: The empty states' "Ask Atlas" chip is set apart by space, not by a
  //: short hairline floating in the middle of a centred welcome.
  async emptyrule(page) {
    await page.evaluate(() => switchTab('chat'));
    await page.waitForSelector('.chat-empty > .help-atlas', { timeout: 15000 });
    const rules = await page.evaluate(() => [...document.querySelectorAll(':is(.chat-empty, #empty-message, #library-empty) > .help-atlas')].map((e) => ({ id: e.parentElement.id || e.parentElement.className, top: parseFloat(getComputedStyle(e).borderTopWidth) })));
    const bad = rules.filter((r) => r.top > 0);
    console.log(`empty states: ${rules.length} Atlas offers, ${bad.length} with a rule over them`, bad.length ? JSON.stringify(bad) : '');
    return bad.length;
  },
};

(async () => {
  const { browser, page } = await boot({ //: `page.route` does not see what the service worker answers (OPEN 1108), so the library check's holds held nothing.
    serviceWorkers: 'block', viewport: { width: W, height: W < 600 ? 844 : 900 }, ...(W < 600 ? { hasTouch: true, isMobile: true } : {}) });
  let findings = 0;
  for (const [name, check] of Object.entries(CHECKS)) {
    if (process.env.ONLY && process.env.ONLY !== name) continue;
    findings += await check(page);
  }
  console.log(findings ? `FAIL: ${findings} findings at ${W}` : `PASS: 0 findings at ${W}`);
  await browser.close();
  process.exit(findings ? 1 : 0);
})();
