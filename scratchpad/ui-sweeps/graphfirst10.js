// L-graph-2138: long tasks in the graph's first 10 s at 2,000 notes (scratchpad/graph-fixture.js). RATE=cpu throttle (default 4), LAYOUT (default force)
const {boot}=require('./lib.js');
(async()=>{
  const {browser,page}=await boot({viewport:{width:1440,height:900}});
  await page.evaluate((l)=>{prefs.set('graph-layout',l)},process.env.LAYOUT||'force');
  await page.evaluate(async()=>{await whenScriptsLoaded();await ensureModule('graph')});
  await page.waitForTimeout(1500);
  const c=await page.context().newCDPSession(page);
  await c.send('Emulation.setCPUThrottlingRate',{rate:Number(process.env.RATE||4)});
  await page.evaluate(()=>{window.__lt=[];new PerformanceObserver(l=>__lt.push(...l.getEntries().map(e=>[e.startTime-__t0,e.duration]))).observe({type:'longtask'});window.__t0=performance.now();window.__first=null;
    const iv=setInterval(()=>{if(!__first&&window.gcTab&&gcTab.nodes&&gcTab.nodes.length&&gcTab.canvas&&gcTab.canvas.width&&gcTab.lastDraw){__first=performance.now()-__t0;clearInterval(iv)}},20);
    switchTab('graph');});
  await page.waitForTimeout(10000);
  const r=await page.evaluate(()=>{const a=__lt.filter(x=>x[0]<10000);const d=a.map(x=>Math.round(x[1]));return {n:d.length,sum:d.reduce((x,y)=>x+y,0),max:Math.max(0,...d),first:__first&&Math.round(__first),top:a.sort((x,y)=>y[1]-x[1]).slice(0,5).map(x=>[Math.round(x[0]),Math.round(x[1])])}});
  console.log(JSON.stringify(r));
  await browser.close();
})();
