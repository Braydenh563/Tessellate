// L-graph-2138: self time by function in the graph's first 10 s at 2,000 notes, 4x CPU.
const {boot}=require('./lib.js');
(async()=>{
  const {browser,page}=await boot({viewport:{width:1440,height:900}});
  await page.evaluate(()=>{prefs.set('graph-layout','force')});
  await page.evaluate(async()=>{await whenScriptsLoaded();await ensureModule('graph')});
  await page.waitForTimeout(1500);
  const c=await page.context().newCDPSession(page);
  await c.send('Emulation.setCPUThrottlingRate',{rate:Number(process.env.RATE||4)});
  await c.send('Profiler.enable');await c.send('Profiler.setSamplingInterval',{interval:500});await c.send('Profiler.start');
  await page.evaluate(()=>switchTab('graph'));
  await page.waitForTimeout(10000);
  const {profile}=await c.send('Profiler.stop');
  const self=new Map();const byId=new Map(profile.nodes.map(n=>[n.id,n]));
  const dt=profile.timeDeltas;profile.samples.forEach((id,i)=>{const n=byId.get(id);const k=n.callFrame.functionName+' '+n.callFrame.url.split('/').pop()+':'+n.callFrame.lineNumber;self.set(k,(self.get(k)||0)+dt[i]/1000)});
  // busiest 100 ms windows: what ran in them (self time, top 3)
  const t0=profile.startTime;let at=0;const win=new Map();
  profile.samples.forEach((id,i)=>{at+=dt[i];const n=byId.get(id);const fn=n.callFrame.functionName||'(anon)';if(fn==='(idle)')return;const w=Math.floor(at/100000);const m=win.get(w)||new Map();m.set(fn,(m.get(fn)||0)+dt[i]/1000);win.set(w,m)});
  const rows=[...win.entries()].map(([w,m])=>[w,[...m.values()].reduce((a,b)=>a+b,0),[...m.entries()].sort((a,b)=>b[1]-a[1]).slice(0,4).map(([k,v])=>k+' '+Math.round(v)).join(', ')]).filter(r=>r[1]>70).sort((a,b)=>a[0]-b[0]);
  console.log(rows.map(r=>(r[0]/10).toFixed(1)+'s '+Math.round(r[1])+'ms: '+r[2]).join('\n'));
  console.log([...self.entries()].sort((a,b)=>b[1]-a[1]).slice(0,14).map(([k,v])=>Math.round(v)+'ms '+k).join('\n'));
  await browser.close();
})();
