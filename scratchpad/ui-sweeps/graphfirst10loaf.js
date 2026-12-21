// L-graph-2138: long animation frames in the graph's first 10 s at 2,000 notes (4x CPU), with what ran in them.
const {boot}=require('./lib.js');
(async()=>{
  const {browser,page}=await boot({viewport:{width:1440,height:900}});
  await page.evaluate(()=>{prefs.set('graph-layout','force')});
  await page.evaluate(async()=>{await whenScriptsLoaded();await ensureModule('graph')});
  await page.waitForTimeout(1500);
  const c=await page.context().newCDPSession(page);
  await c.send('Emulation.setCPUThrottlingRate',{rate:Number(process.env.RATE||4)});
  await page.evaluate(()=>{window.__l=[];window.__t0=performance.now();new PerformanceObserver(l=>__l.push(...l.getEntries().map(e=>({at:Math.round(e.startTime-__t0),d:Math.round(e.duration),block:Math.round(e.blockingDuration),render:Math.round(e.renderStart?e.renderStart-e.startTime:0),style:Math.round(e.styleAndLayoutStart?e.styleAndLayoutStart-e.startTime:0),sc:e.scripts.map(s=>s.sourceFunctionName+'|'+s.invoker+'|'+Math.round(s.duration)).join(' ; ')})))).observe({type:'long-animation-frame',buffered:false});switchTab('graph')});
  await page.waitForTimeout(10000);
  const r=await page.evaluate(()=>__l.filter(x=>x.at<10000));
  console.log(r.length,r.reduce((a,x)=>a+x.d,0));
  for(const x of r.sort((a,b)=>b.d-a.d).slice(0,14))console.log(JSON.stringify(x).slice(0,300));
  await browser.close();
})();
