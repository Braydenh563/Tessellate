// L-graph-2134: long tasks and busy cue when the layout is switched at 2,000 notes (scratchpad/graph-fixture.js). RATE=cpu throttle (default 1).
const {boot}=require('./lib.js');
(async()=>{
  const {browser,page}=await boot({viewport:{width:1440,height:900}});
  const c=await page.context().newCDPSession(page);
  await c.send('Emulation.setCPUThrottlingRate',{rate:Number(process.env.RATE||1)});
  await page.evaluate(async()=>{await whenScriptsLoaded();await ensureModule('graph');switchTab('graph')});
  await page.waitForTimeout(Number(process.env.WAIT||20000));
  for(const lay of (process.env.LAYOUTS||'radial,tree,arc,force').split(',')){
    await page.evaluate(()=>{window.__lt=[];new PerformanceObserver(l=>__lt.push(...l.getEntries().map(e=>e.duration))).observe({type:'longtask',buffered:false});window.__busy=0;window.__bt=performance.now();new MutationObserver(()=>{if(document.querySelector('#graph-stats[aria-busy=true]')&&!__busy)__busy=performance.now()}).observe(document.getElementById('graph-stats'),{attributes:true})});
    if(!(await page.isVisible('#graph-layout')))await page.click('#graph-options-toggle');await page.selectOption('#graph-layout',lay);
    await page.waitForTimeout(6000);
    const r=await page.evaluate(()=>{const a=__lt.map(Math.round);return {n:a.length,sum:a.reduce((x,y)=>x+y,0),max:Math.max(0,...a),busyAfterMs:__busy?Math.round(__busy-__bt):null}});
    console.log(lay,JSON.stringify(r));
  }
  await browser.close();
})();
