// The constellation at 1440 and 390, both themes, 2x: the card, the larger view, a star picked, its note open.
// BASE=http://127.0.0.1:8801 LIB=$PWD/scratchpad/ui-sweeps OUTD=/tmp/sky TAG=after node scratchpad/ui-sweeps/constellation-shots.js
// Seed first: scratchpad/ui-sweeps/seed-showcase.py PORT DATADIR (invented notes).
const { boot } = require(process.env.LIB + '/lib.js');
(async () => {
 for (const [theme,w,h] of [['dark',1440,900],['light',1440,900],['dark',390,844]]) {
  process.env.THEME=theme;
  const { browser, page } = await boot({ theme, viewport:{width:w,height:h}, width:w, height:h, deviceScaleFactor:2, scale:2 });
  const errs=[]; page.on('pageerror',e=>errs.push(String(e).slice(0,150)));
  await page.setViewportSize({width:w,height:h});
  await page.evaluate(async (t)=>{ document.documentElement.dataset.theme=t; await switchTab('dashboard'); const l=dashLayout(); if(!l.order.includes('art')) l.order.unshift('art'); l.hidden=l.hidden.filter(x=>x!=='art'); await saveDashLayout(l); },theme);
  await page.waitForFunction(()=>document.querySelector('.art-holder canvas'),null,{timeout:20000,polling:200});
  await page.waitForTimeout(1500);
  await page.evaluate(()=>document.querySelector('[data-widget="art"]').scrollIntoView({block:'center'}));
  await page.waitForTimeout(800);
  const n=`${process.env.OUTD}/${process.env.TAG}-${theme}-${w}`;
  await page.screenshot({path:n+'-card.png'});
  await page.evaluate(()=>{ const b=[...document.querySelectorAll('[data-widget="art"] button')].find(b=>/Larger view/.test(b.textContent+b.title)); if(b) b.click(); });
  await page.waitForTimeout(2500);
  await page.screenshot({path:n+'-large.png'});
  for(let i=0;i<3;i++){ await page.keyboard.press('ArrowRight'); await page.waitForTimeout(500);} await page.waitForTimeout(1200);
  await page.screenshot({path:n+'-picked.png'}); await page.keyboard.press('Enter'); await page.waitForTimeout(2500); await page.screenshot({path:n+'-open.png'});
  console.log(n, page.viewportSize().width, await page.evaluate(()=>[devicePixelRatio, document.activeElement.tagName, document.documentElement.dataset.theme]), errs);
  await browser.close();
 }
})().catch(e=>{console.error(e);process.exit(1)});
