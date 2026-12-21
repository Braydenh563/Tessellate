// L-graph-2135: the camera a layout opens at against what the Fit button gives (2,000 notes, scratchpad/graph-fixture.js). LAYOUTS=radial,arc
const {boot}=require('./lib.js');
(async()=>{
  for(const lay of (process.env.LAYOUTS||'radial,arc,tree,force').split(',')){
    const {browser,page}=await boot({viewport:{width:Number(process.env.W||1440),height:Number(process.env.H||900)}});
    await page.evaluate((l)=>{prefs.set('graph-layout',l)},lay);
    await page.evaluate(async()=>{await whenScriptsLoaded();await ensureModule('graph');switchTab('graph')});
    await page.waitForTimeout(Number(process.env.WAIT||22000));
    const cam=()=>page.evaluate(()=>{const t=gcTab.transform;const s=gcTab;const ns=s.nodes.filter(n=>Number.isFinite(n.x));const w=s.dims.w,h=s.dims.h;const inV=ns.filter(n=>{const x=n.x*t.k+t.x,y=n.y*t.k+t.y;return x>=0&&x<=w&&y>=0&&y<=h}).length;return {k:+t.k.toFixed(3),inView:inV,of:ns.length,userZoomed:!!s.userZoomed}});
    const open=await cam();
    await page.click('#graph-zoom-fit');await page.waitForTimeout(3000);
    const fit=await cam();
    console.log(lay,'open',JSON.stringify(open),'fit',JSON.stringify(fit));
    await browser.close();
  }
})();
