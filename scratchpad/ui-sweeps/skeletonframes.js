// Frame times while the Graph opens (L-graph-8550): BASE=http://127.0.0.1:8844 node scratchpad/ui-sweeps/skeletonframes.js
// NL=1 with "Show new looks" on. Prints the frames in 6 s, the median, the 95th and every frame over 50 ms.
const { boot } = require('./lib.js');
(async()=>{const {browser,page}=await boot({viewport:{width:1920,height:1080}});await page.evaluate(l=>{l?prefs.set('looks-new','on'):prefs.remove('looks-new')},process.env.NL);
const r=await page.evaluate(()=>new Promise(done=>{const f=[];let last=performance.now(),t0=0;switchTab('graph');const tick=(t)=>{f.push([t,t-last]);last=t;if(!t0&&typeof gcTab!=="undefined"&&gcTab.nodes?.length)t0=t;if(t0&&t-t0>6000){const d=f.filter(x=>x[0]>t0).map(x=>x[1]).sort((a,b)=>a-b);const over=f.filter(x=>x[0]>t0&&x[1]>50).map(x=>[Math.round(x[0]-t0),Math.round(x[1])]);done({frames:d.length,p50:Math.round(d[d.length>>1]),p95:Math.round(d[Math.floor(d.length*.95)]),over})}else requestAnimationFrame(tick)};requestAnimationFrame(tick)}));
console.log(process.env.NL?'on ':'off',JSON.stringify(r));await browser.close()})()
