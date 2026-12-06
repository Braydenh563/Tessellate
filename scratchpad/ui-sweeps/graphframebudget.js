// L-graph-37: frame gaps (rAF) for hover, pan and zoom at 4x CPU on the 2,000-note fixture (scratchpad/graph-fixture.js). Prints p50, p95, max.

const {boot}=require('./lib.js');
(async()=>{
  const {browser,page}=await boot({viewport:{width:1440,height:900},...(process.env.GPU?{args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--enable-gpu-rasterization']}:{})});
  const c=await page.context().newCDPSession(page);
  await c.send('Emulation.setCPUThrottlingRate',{rate:4});
  await page.evaluate(async()=>{await whenScriptsLoaded();await ensureModule('graph');switchTab('graph')});
  await page.waitForTimeout(25000);
  const box=await page.evaluate(()=>{const r=gcTab.canvas.getBoundingClientRect();return {x:r.x,y:r.y}});
  const run=async(name,fn)=>{
    await page.evaluate(()=>{window.__g=[];window.__d=[];let l=performance.now();const f=t=>{__g.push(t-l);l=t;if(window.__g.length<3000)requestAnimationFrame(f)};requestAnimationFrame(f);window.__stop=()=>{window.__g.length=3000}});
    await fn();
    await page.waitForTimeout(300);
    const r=await page.evaluate(()=>{const g=__g.slice(1).filter(x=>x>0).sort((a,b)=>a-b);return {n:g.length,p50:Math.round(g[g.length>>1]),p95:Math.round(g[Math.floor(g.length*.95)]),max:Math.round(g[g.length-1]),draw:window.__graphDebug&&__graphDebug.lastFrameMs}});
    console.log(name,JSON.stringify(r));
  };
  await run('hover',async()=>{for(let i=0;i<80;i++){await page.mouse.move(box.x+200+i*12,box.y+200+(i%7)*50);await page.waitForTimeout(16);}});
  await run('pan',async()=>{await page.mouse.move(box.x+20,box.y+20);await page.mouse.down();for(let i=0;i<60;i++){await page.mouse.move(box.x+20+i*8,box.y+20+i*4);await page.waitForTimeout(16);}await page.mouse.up();});
  await run('zoom',async()=>{await page.mouse.move(box.x+700,box.y+400);for(let i=0;i<20;i++){await page.mouse.wheel(0,-120);await page.waitForTimeout(40);}});
  await browser.close();
})();
