const { boot } = require('/home/user/tessellate/scratchpad/ui-sweeps/lib.js');
(async () => {
  const { browser, page } = await boot();
  await page.evaluate(async () => {
    const iso = (n) => { const d = new Date(); d.setDate(d.getDate() + n); d.setHours(10, 0, 0, 0); return d.toISOString(); };
    for (const [t, n] of [["Reminder in a week", 7], ["Reminder in a month", 31], ["Reminder next week 2", 9]])
      await api("/reminders", { method: "POST", body: JSON.stringify({ text: t, due_at: iso(n) }) });
  });
  await page.evaluate(() => switchTab('timeline')); await page.waitForTimeout(4000);
  for (const sc of ['week','month']) {
    await page.evaluate((v)=>{const s=document.getElementById('timeline-scale'); s.value=v; s.dispatchEvent(new Event('change',{bubbles:true}));}, sc); await page.waitForTimeout(1500);
    console.log(sc, JSON.stringify(await page.evaluate(() => { const feed=document.getElementById('timeline-feed'); const s=document.getElementById('timeline-scroll')||feed.parentElement; return { heads:[...feed.querySelectorAll('.timeline-bucket-head .timeline-bucket-label')].map(e=>e.textContent), futureRows: timelineRows.filter(x=>x.when>new Date()).length, visibleRows: typeof timelineVisibleRows==='function'?timelineVisibleRows().length:null, loaded: timelineRows.length }; })));
  }
  await page.evaluate(()=>{const s=document.getElementById('timeline-scale'); s.value='day'; s.dispatchEvent(new Event('change',{bubbles:true}));}); await page.waitForTimeout(1000);
  const r = await page.evaluate(() => {
    const box = document.getElementById('timeline-feed').closest('.timeline-scroll, .card, #tab-timeline') ;
    const feed = document.getElementById('timeline-feed');
    const sc = (() => { let e = feed; while (e && e !== document.body) { const o = getComputedStyle(e).overflowY; if ((o === 'auto' || o === 'scroll') && e.scrollHeight > e.clientHeight) return e; e = e.parentElement; } return document.scrollingElement; })();
    const heads = [...feed.querySelectorAll('.timeline-bucket-head .timeline-bucket-label')].map(e => e.textContent);
    return { scale: feed.dataset.scale, scroller: sc.id || sc.className, scrollTop: sc.scrollTop, max: sc.scrollHeight - sc.clientHeight, first: heads.slice(0, 6), n: heads.length, rowsLoaded: typeof timelineRows !== 'undefined' ? timelineRows.length : null, future: typeof timelineRows !== 'undefined' ? timelineRows.filter(x => x.when > new Date()).length : null };
  });
  console.log(JSON.stringify(r));
  await page.evaluate(() => { const feed=document.getElementById('timeline-feed'); let e=feed; while(e&&e!==document.body){ if(e.scrollHeight>e.clientHeight+5 && /auto|scroll/.test(getComputedStyle(e).overflowY)){e.scrollTop=0;break;} e=e.parentElement; } });
  await page.waitForTimeout(800);
  console.log(JSON.stringify(await page.evaluate(() => [...document.querySelectorAll('#timeline-feed .timeline-bucket-head .timeline-bucket-label')].slice(0,4).map(e=>e.textContent))));
  await browser.close();
})();
