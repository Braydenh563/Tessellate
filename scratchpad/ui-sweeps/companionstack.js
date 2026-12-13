// INBOX 431 (5), the owner: "if it is perched on like a chat message bubble
// or a library card, when it scrolls with them it should probably go behind
// the top bar like the thing it is perched on not in front of it. If say it
// is sitting on or perched on an element like the top bar, then it would be
// in front".
//
// Per case, the companion is put on a panel the way a drag puts it there
// (`nameMarkBuddyDrop` then `nameMarkBuddyMoveTo`, as the release does), on
// a chat message, a library card and a note card, each placed twice: low
// (the card well inside its scroll area) and high (the card's top edge just
// under the area's top, so the figure's head is over the gap or the bar).
// The area is then scrolled with the wheel so the perch passes under the top
// bar, and back the other way so it passes under the bottom bar. Every frame
// records which rows of the figure's box are seen, by a hit test of each
// row (the figure made hittable for the sweep): riding in its area's
// content (L-general-173), the area clips it and the bars that stick in the
// area paint over it, which no box sum shows:
//   overTop   rows inside the top bar's rect;
//   overBot   rows inside the bottom bar's rect;
//   pastClip  rows outside the perch's own clip box (its scroll area's
//             visible box under the top bar and any bar sticking in it, over
//             the bottom bar: `nmb.sweep.nameMarkBuddyBand`).
// Each is judged only on the frames its perch (the card's top edge) has
// itself gone under that line: "exactly like its perch". At rest, before the
// scroll, it is drawn whole (L-general-173): `restHidden` is the rows of the
// figure's box between the bars that are not seen (its own empty rows
// included), and `restPastClip` the rows seen past its perch's clip. A third
// placement, deep, puts the card's top edge 18px over the area's bottom, so
// its feet reach past the area into the strip over the bottom bar.
// A last case hangs it under the top bar (a perch on the bar itself) and
// checks it is drawn in front: not riding, band z-index over the bar's.
// Env: BASE, KIND (atlas), CASES (chat,library,notes,dashboard), SCALE (1;
// 1.5 is Large). Exits 1 when any such frame shows a figure row over a bar
// or past its perch's clip, or when the bar perch is not in front.
const { boot } = require('./lib.js');
const KIND = process.env.KIND || 'atlas';
const CASES = (process.env.CASES || 'chat,library,notes,dashboard').split(',');
const SCALE = Number(process.env.SCALE || 1);
const WHERES = (process.env.WHERES || 'low,high,deep').split(',');
const W = Number(process.env.W || 1440);
const H = Number(process.env.H || 900);
const CARD = {
  chat: '#chat-messages > .msg',
  library: '#tab-library article.library-card',
  notes: '#entry-list > li',
  dashboard: '#tab-dashboard .dash-widget',
};

(async () => {
  const { browser, ctx, page } = await boot({ viewport: { width: W, height: H } });
  void ctx;
  const have = await page.evaluate(async () => (await apiJson('/entries?limit=60')).length || 0);
  if (have < 40) {
    await page.evaluate(async (n) => {
      for (let i = 0; i < n; i += 1) {
        await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Stack probe note ${i}. A line of words so the card has a body to it, and a second sentence for height.` }) });
      }
    }, 44 - have);
  }
  const docs = await page.evaluate(async () => (await apiJson('/documents?limit=60')).length || 0);
  if (docs < 30) {
    await page.evaluate(async (n) => {
      for (let i = 0; i < n; i += 1) {
        await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: `Stack probe document ${i}`, content: `A document with a few words in it, number ${i}.`, file_type: 'md' }) });
      }
    }, 32 - docs);
  }
  await page.evaluate((k) => { const b = $('avatar-buddy'); b.value = k; b.dispatchEvent(new Event('change', { bubbles: true })); }, KIND);
  await page.evaluate(() => localStorage.removeItem('nm-buddy-spots'));
  if (SCALE !== 1) await page.evaluate((s) => nameMarkBuddySetSize(s, true), SCALE);
  let bad = 0;
  const results = [];
  for (const tab of CASES) {
    await page.evaluate((t) => revealTab(t), tab);
    await page.waitForTimeout(1200);
    if (tab === 'notes') await page.evaluate(() => typeof loadEntries === 'function' && loadEntries()).catch(() => {});
    if (tab === 'library') await page.evaluate(async () => { await ensureModule('library'); await loadLibrary(); }).catch(() => {});
    if (tab === 'chat') {
      // addBubble is chat-turn.js's, a lazy bundle (lazy-entries.js chatTurn) a send would fetch.
      await page.evaluate(async () => {
        await ensureModule('chatTurn');
        if (document.querySelectorAll('#chat-messages > .msg').length > 20) return;
        for (let i = 0; i < 14; i += 1) {
          addBubble('user', `Question number ${i} about my notes, with a few more words`);
          addBubble('assistant', `Answer ${i}. A longer reply with a couple of sentences so the bubble has some height to it. And another line after that.`);
        }
      });
    }
    await page.waitForTimeout(1500);
    for (const where of WHERES) {
      const setup = await page.evaluate(({ sel, where }) => {
        const cards = [...document.querySelectorAll(sel)].filter((el) => el.getBoundingClientRect().width > 200);
        if (!cards.length) return { error: `no ${sel}` };
        const scroller = nmb.sweep.nameMarkBuddyScroller(cards[0]);
        if (!scroller) return { error: 'no scroller', n: cards.length };
        // The line its perch is cut at: the area's visible box, under the top
        // bar and any bar that sticks in the area, over the bottom bar.
        const { lo: clipTop, hi: clipBot } = nmb.sweep.nameMarkBuddyBand(scroller, cards[0]);
        const buddy = document.getElementById('nm-buddy');
        // A card in a flush stack (the Library list) has no free air above its top edge, so a drop there lands on
        // the card below it (L-general-176: the ride was fine, the sweep judged the wrong card). From the middle
        // of the list on, take the first card that can be landed on: scrolled to where the case wants its top
        // edge (260px under the area's top for low, 20px for high, so its figure's head is over what is above
        // the area), then let go along its top edge as a drag would be.
        const start = Math.min(cards.length - 1, Math.floor(cards.length * 0.5));
        let card = cards[start];
        let landed = null;
        for (let i = start; i < Math.min(cards.length, start + 8) && !landed; i += 1) {
          const sr = scroller ? scroller.getBoundingClientRect() : { top: 0 };
          const goal = where === 'deep' ? sr.top + scroller.clientTop + scroller.clientHeight - 18 : clipTop + (where === 'low' ? 260 : 20);
          scroller.scrollTop += cards[i].getBoundingClientRect().top - goal;
          const top = cards[i].getBoundingClientRect().top;
          nameMarkBuddyIndexReset();
          for (let x = cards[i].getBoundingClientRect().left + 8; x < cards[i].getBoundingClientRect().right - 72; x += 32) {
            const at = nameMarkBuddyDrop(Math.round(x), Math.round(top - 74));
            const on = at.edge?.el && (at.edge.el === cards[i] || cards[i].contains(at.edge.el));
            if (on && (!landed || at.y < landed.y)) landed = at;
            if (on && where === 'low') break;
          }
          if (landed) card = cards[i];
        }
        for (const c of document.querySelectorAll('[data-probe-card]')) delete c.dataset.probeCard;
        card.dataset.probeCard = '1';
        const r = card.getBoundingClientRect();
        if (!landed) landed = nameMarkBuddyDrop(Math.round(r.left + Math.min(360, r.width / 2)), Math.round(r.top - 74));
        //: A change of tab sends it away (`nmb-away`: hidden) until it walks back in on its own time; a drop is
        //: of a companion you can see, so it is back first. Before this, every tab after the first was measured
        //: with the figure hidden (seen none, hidden 92 rows), which read as a pass.
        if (buddy.classList.contains('nmb-away')) { nmb.away = false; nmb.absent = false; buddy.classList.remove('nmb-away'); }
        nameMarkBuddyMoveTo(buddy, landed, true);
        return { cardTop: Math.round(r.top), clipTop, clipBot, landed: { kind: landed.kind, pose: landed.pose, y: landed.y, edge: landed.edge?.kind }, riding: !!nmb.ride, glued: nmb.glue ? nmb.glue.el === card || card.contains(nmb.glue.el) || nmb.glue.el.contains(card) : false, st: scroller.scrollTop, max: scroller.scrollHeight - scroller.clientHeight };
      }, { sel: CARD[tab], where });
      if (setup.error) { console.log(tab, where, JSON.stringify(setup)); bad += 1; continue; }
      await page.waitForTimeout(700);
      await page.evaluate(({ clipTop, clipBot }) => {
        window.__trace = [];
        window.__stop = false;
        const buddy = document.getElementById('nm-buddy');
        const face = buddy.querySelector('.nm-buddy-face');
        const band = document.getElementById('nm-buddy-band');
        //: The figure made hittable through its own style: a `<style>` tag is refused by the page's CSP, and a
        //: sitting or standing face takes no pointer (characters-lazy.css), so the hit test saw nothing there.
        const hittable = () => { for (const el of [buddy, ...buddy.querySelectorAll('*')]) el.style.setProperty('pointer-events', 'auto', 'important'); };
        const card = document.querySelector('[data-probe-card]');
        const scroller = nmb.sweep.nameMarkBuddyScroller(card);
        const tb = document.getElementById('top-bar');
        const bb = document.getElementById('phone-tab-dock')?.getBoundingClientRect().height ? document.getElementById('phone-tab-dock') : document.getElementById('status-bar');
        const area = (r) => Math.max(0, r.right - r.left) * Math.max(0, r.bottom - r.top);
        //: The rows of the figure's box something of it is seen on, every 2px, five points across: what is
        //: on top at a point is the figure, or what covers it there (a bar, the area's clip, a menu).
        const seenRows = (f) => {
          const xs = [0.1, 0.3, 0.5, 0.7, 0.9].map((k) => f.left + k * (f.right - f.left)).filter((x) => x >= 0 && x < innerWidth);
          const ys = [];
          for (let y = Math.floor(f.top) + 0.5; y < f.bottom; y += 2) {
            if (y < 0 || y >= innerHeight) continue;
            if (xs.some((x) => buddy.contains(document.elementFromPoint(x, y)))) ys.push(y);
          }
          return ys;
        };
        const rowsIn = (ys, top, bottom) => 2 * ys.filter((y) => y >= top && y < bottom).length;
        //: Past the area's clip line, a seen row is a fault only where what lies under the figure there is a
        //: bar that sticks in the area or something outside it: where the panel itself shows (the gap between
        //: two sticky strips, beside a narrower dock) the figure shows with it, as it does at rest.
        const overBar = (f, y) => [0.1, 0.3, 0.5, 0.7, 0.9].map((k) => f.left + k * (f.right - f.left)).some((x) => {
          if (x < 0 || x >= innerWidth) return false;
          const stack = document.elementsFromPoint(x, y);
          if (!stack.length || !buddy.contains(stack[0])) return false;
          const under = stack.find((el) => !buddy.contains(el) && !el.contains(buddy));
          if (!under || !scroller?.contains(under)) return true;
          for (let el = under; el && el !== scroller; el = el.parentElement) if (getComputedStyle(el).position === 'sticky') return true;
          return false;
        });
        const record = () => {
          hittable();
          const f = face.getBoundingClientRect();
          const riding = band.classList.contains('nmb-riding') || !!nmb.ride;
          const ys = seenRows(f);
          const pastYs = ys.filter((y) => (y < clipTop || y >= clipBot) && overBar(f, y));
          const seen = ys.length ? { left: f.left, right: f.right, top: ys[0] - 1, bottom: ys[ys.length - 1] + 1 } : { left: 0, right: 0, top: 0, bottom: 0 };
          const t = tb.getBoundingClientRect();
          const b = bb.getBoundingClientRect();
          const c = card.getBoundingClientRect();
          const sr = scroller ? scroller.getBoundingClientRect() : { top: 0 };
          const seenSet = new Set(ys);
          let hidden = 0;
          for (let y = Math.floor(f.top) + 0.5; y < f.bottom; y += 2) if (y >= t.bottom && y < b.top && !seenSet.has(y)) hidden += 2;
          const mid = document.elementFromPoint((f.left + f.right) / 2, (f.top + f.bottom) / 2);
          window.__trace.push({
            hit: mid ? `${mid.tagName.toLowerCase()}.${String(mid.className?.baseVal ?? mid.className).split(' ')[0]}` : null,
            hidden,
            face: [Math.round(f.top), Math.round(f.bottom)],
            seen: ys.length ? [Math.round(ys[0]), Math.round(ys[ys.length - 1])] : null,
            areaBox: scroller ? [Math.round(sr.top + scroller.clientTop), Math.round(sr.top + scroller.clientTop + scroller.clientHeight)] : null,
            bars: [Math.round(t.bottom), Math.round(b.top)],
            riding,
            glued: !!nmb.glue && (nmb.glue.el === card || card.contains(nmb.glue.el)),
            overTop: rowsIn(ys, t.top, t.bottom),
            overBot: rowsIn(ys, b.top, b.bottom),
            pastTop: rowsIn(pastYs, -1e5, clipTop),
            pastBot: rowsIn(pastYs, clipBot, 1e5),
            tbBottom: t.bottom,
            bbTop: b.top,
            cardTopF: c.top,
            seenPx: Math.round(area(seen)),
            figTop: Math.round(f.top),
            cardTop: Math.round(c.top),
            bandTop: riding ? Math.round(band.getBoundingClientRect().top) : null,
            bandIn: band.parentNode?.id || band.parentNode?.className || null,
          });
        };
        const loop = () => { if (!window.__stop) requestAnimationFrame(loop); setTimeout(record, 0); };
        requestAnimationFrame(loop);
      }, setup);
      await page.mouse.move(Math.round(W / 2), Math.round((setup.clipTop + setup.clipBot) / 2));
      // Up under the top bar: the content moves up, so the wheel goes down.
      for (let i = 0; i < 14; i += 1) { await page.mouse.wheel(0, 40); await page.waitForTimeout(50); }
      await page.waitForTimeout(300);
      // And down past the bottom bar.
      for (let i = 0; i < 40; i += 1) { await page.mouse.wheel(0, -40); await page.waitForTimeout(40); }
      await page.waitForTimeout(300);
      const trace = await page.evaluate(() => { window.__stop = true; return window.__trace; });
      const ride = trace.filter((r) => r.riding && r.glued);
      // Judged only where the perch itself has gone under the line.
      const underTop = ride.filter((r) => r.cardTopF < setup.clipTop);
      const underBot = ride.filter((r) => r.cardTopF > setup.clipBot);
      const past = [...underTop.map((r) => r.pastTop), ...underBot.map((r) => r.pastBot)];
      const rest = ride.length ? ride[0] : null;
      const sum = {
        tab, where, landed: setup.landed, ridingFrames: ride.length, frames: trace.length,
        underFrames: underTop.length + underBot.length,
        overTopMax: Math.max(0, ...ride.filter((r) => r.cardTopF < r.tbBottom).map((r) => r.overTop)),
        overBotMax: Math.max(0, ...ride.filter((r) => r.cardTopF > r.bbTop).map((r) => r.overBot)),
        pastClipMax: Math.max(0, ...past),
        pastClipFrames: past.filter((n) => n > 0).length,
        pastAt: [...underTop, ...underBot].filter((r) => r.pastTop + r.pastBot > 0).slice(0, 3).map((r) => ({ i: trace.indexOf(r), card: Math.round(r.cardTopF), face: r.face, seen: r.seen, band: r.bandIn })),
        restPastClip: rest ? rest.pastTop + rest.pastBot : null,
        restHidden: rest ? rest.hidden : null,
        rest: rest ? { face: rest.face, seen: rest.seen, area: rest.areaBox, bars: rest.bars, band: rest.bandIn, hit: rest.hit } : null,
        bandTops: [...new Set(ride.map((r) => r.bandTop))].slice(0, 4),
        clipTop: setup.clipTop,
        notRidingOverTop: Math.max(0, ...trace.filter((r) => !r.riding).map((r) => r.overTop)),
      };
      results.push(sum);
      console.log(JSON.stringify(sum));
      //: Dropped low over a card that ends near the bottom bar, it can perch on the bar (`edge: "bar"`), which
      //: does not scroll: nothing rides, so that drop is reported and the ride is asked of the other.
      const onBar = sum.landed?.edge === 'bar';
      if ((!ride.length && !onBar) || sum.overTopMax > 0 || sum.overBotMax > 0 || sum.pastClipMax > 0) bad += 1;
      await page.evaluate(() => { const s = nmb.sweep.nameMarkBuddyScroller(document.querySelector('[data-probe-card]')); if (s) s.scrollTop = 0; });
      await page.waitForTimeout(400);
    }
  }
  // On the top bar itself: hanging from its underside, it is in front.
  const bar = await page.evaluate(() => {
    const buddy = document.getElementById('nm-buddy');
    const { top } = nameMarkBuddyLedges();
    nameMarkBuddyIndexReset();
    const obstacles = nmb.sweep.nameMarkBuddyObstacles(nameMarkBuddyTab());
    const landed = nmb.sweep.nameMarkBuddyPerches(nameMarkBuddyTab()).find((p) => p.kind === 'hang' && !nmb.sweep.nameMarkBuddyHits(p.x, p.y, p.pose, obstacles, p.legs));
    if (!landed) return { error: 'no hang perch' };
    nameMarkBuddyMoveTo(buddy, landed, true);
    const band = document.getElementById('nm-buddy-band');
    const f = buddy.querySelector('.nm-buddy-face').getBoundingClientRect();
    return {
      landed: { kind: landed.kind, pose: landed.pose, edge: landed.edge?.kind },
      riding: band.classList.contains('nmb-riding'),
      bandZ: Number(getComputedStyle(band).zIndex),
      barZ: Number(getComputedStyle(document.getElementById('top-bar')).zIndex),
      overTop: Math.round(Math.max(0, Math.min(f.bottom, top.bottom) - Math.max(f.top, top.top))),
    };
  });
  console.log('bar', JSON.stringify(bar));
  if (bar.error || bar.riding || bar.bandZ <= bar.barZ) bad += 1;
  await browser.close();
  //: Every tab still has a perch that rides.
  for (const tab of new Set(results.map((r) => r.tab))) if (results.filter((r) => r.tab === tab).every((r) => !r.ridingFrames)) bad += 1;
  console.log(bad ? `FAIL ${bad}` : 'ok');
  process.exit(bad ? 1 : 0);
})();
