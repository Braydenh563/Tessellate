// L-graph-2136: the Matrix layout's frame at 2,000 notes: grid size on screen against the map, and the caption against the column names. W,H,SHOT
const {boot}=require('./lib.js');
(async()=>{
  const {browser,page}=await boot({viewport:{width:Number(process.env.W||1440),height:Number(process.env.H||900)}});
  await page.evaluate(()=>{prefs.set('graph-layout','matrix')});
  await page.evaluate(async()=>{await whenScriptsLoaded();await ensureModule('graph');switchTab('graph')});
  await page.waitForTimeout(Number(process.env.WAIT||15000));
  const r=await page.evaluate(()=>{const s=gcTab,t=s.transform,m=s.tree.matrix,e=m.extent;const cv=s.canvas.getBoundingClientRect();
    return {k:+t.k.toFixed(3),mode:m.mode,mapW:Math.round(s.dims.w),mapH:Math.round(s.dims.h),gridW:Math.round(e*t.k),gridX:Math.round(t.x),gridY:Math.round(t.y),gridBottom:Math.round(t.y+e*t.k),canvas:[Math.round(cv.width),Math.round(cv.height)]}});
  console.log(JSON.stringify(r));
  if(process.env.SHOT) await page.screenshot({path:process.env.SHOT});
  await browser.close();
})();
