// L-graph-2138: style recalculation and layout events over 30 ms in the graph's first 10 s (4x CPU): element counts and the invalidation that caused them.
const {boot}=require('./lib.js');
(async()=>{
  const {browser,page}=await boot({viewport:{width:1440,height:900}});
  await page.evaluate(()=>{prefs.set('graph-layout','force')});
  await page.evaluate(async()=>{await whenScriptsLoaded();await ensureModule('graph')});
  await page.waitForTimeout(1500);
  const c=await page.context().newCDPSession(page);
  await c.send('Emulation.setCPUThrottlingRate',{rate:4});
  const evs=[];c.on('Tracing.dataCollected',d=>evs.push(...d.value));
  await c.send('Tracing.start',{categories:'devtools.timeline,disabled-by-default-devtools.timeline.invalidationTracking',transferMode:'ReportEvents'});
  await page.evaluate(()=>switchTab('graph'));
  await page.waitForTimeout(8000);
  const done=new Promise(r=>c.once('Tracing.tracingComplete',r));await c.send('Tracing.end');await done;
  const t0=Math.min(...evs.filter(e=>e.ts).map(e=>e.ts));
  const big=evs.filter(e=>(e.name==='UpdateLayoutTree'||e.name==='Layout')&&e.dur>30000).sort((a,b)=>b.dur-a.dur).slice(0,10);
  for(const e of big){const inv=evs.filter(x=>x.name==='StyleRecalcInvalidationTracking'&&x.ts<e.ts&&x.ts>e.ts-300000).slice(-60).map(x=>x.args?.data?.reason+':'+(x.args?.data?.nodeName||'')+(x.args?.data?.extraData?'/'+String(x.args.data.extraData).slice(0,30):'')).reduce((m,k)=>(m[k]=(m[k]||0)+1,m),{});
   console.log(e.name,Math.round(e.dur/1000)+'ms','at',Math.round((e.ts-t0)/1000),'elems',e.args?.elementCount,JSON.stringify(inv).slice(0,300));}
  await browser.close();
})();
