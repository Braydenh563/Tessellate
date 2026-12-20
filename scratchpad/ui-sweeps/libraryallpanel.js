// L-ui-modernisation-543: the Library's All view holds its dock and its items in one card, as Documents does.
// Run: BASE=http://127.0.0.1:8781 THEME=light WIDTH=1440 HEIGHT=900 node libraryallpanel.js
const { boot } = require('./lib.js');
(async () => {
  const W = +process.env.WIDTH || 1440, H = +process.env.HEIGHT || 900;
  const { browser, page } = await boot({ viewport: { width: W, height: H } });
  let bad = 0;
  const say = (ok, name, got) => { if (!ok) bad++; console.log((ok ? 'PASS ' : 'FAIL ') + name + ' ' + JSON.stringify(got)); };
  //: Its own long list, once per data dir: the sticky check needs a section that scrolls.
  await page.evaluate(async () => {
    const have = await apiJson('/documents');
    const rows = Array.isArray(have) ? have : have.items || have.documents || [];
    if (rows.filter(d => /^Panel sweep /.test(d.title || '')).length >= 24) return;
    for (let i = 1; i <= 24; i++) await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'Panel sweep ' + i, content: 'A page for the All panel sweep, number ' + i + '.' }) });
  });
  await page.evaluate(() => document.querySelector('[data-tab="library"]').click());
  await page.waitForTimeout(1500);
  const read = () => page.evaluate(() => {
    const sec = [...document.querySelectorAll('.library-view-section')].find(s => !s.classList.contains('hidden'));
    const dock = [...sec.querySelectorAll('.dock')].find(d => d.offsetParent);
    const card = dock.closest('.card');
    const cs = getComputedStyle(card), r = card.getBoundingClientRect(), d = dock.getBoundingClientRect();
    const list = sec.querySelector('#library-grid, #library-docs-list');
    const l = list.getBoundingClientRect();
    const cards = [...list.querySelectorAll('.library-card, .doc-row, li')].map(c => c.getBoundingClientRect()).filter(c => c.height > 0);
    const first = cards[0];
    const box = cards.length ? { left: Math.min(...cards.map(c => c.left)), top: Math.min(...cards.map(c => c.top)), right: Math.max(...cards.map(c => c.right)), bottom: Math.max(...cards.map(c => c.bottom)) } : l;
    return { id: sec.id, display: cs.display, pad: cs.paddingLeft, border: cs.borderTopWidth, bg: cs.backgroundColor, radius: cs.borderTopLeftRadius,
      card: [r.left, r.top, r.right, r.bottom].map(Math.round), dock: [d.left, d.top, d.right, d.bottom].map(Math.round), pos: getComputedStyle(dock).position,
      list: [box.left, box.top, box.right, box.bottom].map(Math.round), items: cards.length, inCard: card.contains(list),
      gap: first ? Math.round(first.top - d.bottom) : null, over: document.documentElement.scrollWidth - innerWidth, scrolled: dock.dataset.scrolled || '', sectionScroll: sec.scrollHeight - sec.clientHeight };
  });
  const tab = i => page.evaluate(i => document.querySelectorAll('#library-subtabs [role=tab]')[i].click(), i);
  await tab(1); await page.waitForTimeout(700);
  const docs = await read();
  await tab(0); await page.waitForTimeout(700);
  const all = await read();
  console.log('docs', JSON.stringify(docs)); console.log('all ', JSON.stringify(all));
  say(all.display !== 'contents' && all.inCard, 'All: one card holds the dock and the items', { display: all.display, inCard: all.inCard, items: all.items });
  say(all.pad === docs.pad && all.border === docs.border && all.bg === docs.bg && all.radius === docs.radius, 'All card looks as the Documents card', { all: [all.pad, all.border, all.bg, all.radius], docs: [docs.pad, docs.border, docs.bg, docs.radius] });
  say(all.card[0] === docs.card[0] && all.card[2] === docs.card[2] && all.card[1] === docs.card[1], 'same card edges', { all: all.card, docs: docs.card });
  say(all.dock[0] === docs.dock[0] && all.dock[2] === docs.dock[2] && all.dock[1] === docs.dock[1], 'same dock place', { all: all.dock, docs: docs.dock });
  say(all.items > 0 && all.list[0] >= all.card[0] && all.list[2] <= all.card[2] && all.list[3] <= all.card[3], 'items inside the card', { list: all.list, card: all.card });
  say(all.over <= 0, 'no sideways overflow', all.over);
  if (W >= 600 && H >= 480 && all.sectionScroll > 200 && docs.sectionScroll > 200) {
    //: The same 200px on both: the All dock must stick where the Documents dock sticks.
    const scrolled = async (i, id) => { await tab(i); await page.waitForTimeout(500); await page.evaluate(id => { document.getElementById(id).scrollTop = 200; }, id); await page.waitForTimeout(400); return read(); };
    const d2 = await scrolled(1, 'library-view-docs');
    const a2 = await scrolled(0, 'library-view-documents');
    say(a2.pos === 'sticky' && a2.dock[1] === d2.dock[1] && a2.scrolled === '1' && a2.dock[1] > all.dock[1] - 200, 'dock sticks where the Documents dock sticks after a 200px scroll', { all: [all.dock[1], a2.dock[1]], docs: [docs.dock[1], d2.dock[1]], scrolled: a2.scrolled });
  } else console.log('NOTE no sticky check', { W, H, scroll: all.sectionScroll });
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
