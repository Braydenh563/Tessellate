const { boot } = require('/home/user/tessellate/scratchpad/ui-sweeps/lib.js');
(async()=>{process.env.THEME='dark';const d=process.argv[2];const {page,browser}=await boot({viewport:{width:1366,height:768}});
if(d==='blend'){await page.evaluate(()=>localStorage.setItem('design','blend'));await page.reload({waitUntil:'domcontentloaded'});}await page.waitForTimeout(2500);
for(const t of ['dashboard','notes','library','reminders','timeline','graph','chat']){await page.evaluate(t=>switchTab(t),t);await page.waitForTimeout(1800);
console.log(t,JSON.stringify(await page.evaluate(()=>{
 const vis=e=>{const r=e.getBoundingClientRect();return r.width>3&&r.height>3&&r.top<innerHeight&&r.left<innerWidth&&r.bottom>0&&r.right>0&&e.checkVisibility({opacityProperty:true,visibilityProperty:true})};
 const all=[...document.body.querySelectorAll('*')].filter(vis);
 const ctl=all.filter(e=>e.matches('button,a[href],input,select,textarea,[role=button]'));
 const boxes=all.filter(e=>{const s=getComputedStyle(e);const r=e.getBoundingClientRect();return r.width>40&&r.height>18&&(parseFloat(s.borderTopWidth)>0&&parseFloat(s.borderLeftWidth)>0&&!/, 0\)|transparent/.test(s.borderTopColor)||(s.backgroundColor!=='rgba(0, 0, 0, 0)'&&parseFloat(s.borderTopLeftRadius)>0))});
 let chars=0,small=0,tiny=0;for(const e of all){for(const n of e.childNodes)if(n.nodeType===3&&n.data.trim()){const f=parseFloat(getComputedStyle(e).fontSize),l=n.data.trim().length;chars+=l;if(f<14)small+=l;if(f<13)tiny+=l}}
 const names={};ctl.forEach(e=>{const n=(e.getAttribute('aria-label')||e.textContent||e.title).trim().slice(0,24);if(n)names[n]=(names[n]||0)+1});
 return {controls:ctl.length,wordless:ctl.filter(e=>e.matches('button')&&!e.innerText.trim()).length,icons:all.filter(e=>e.matches('i.ph,svg')).length,boxes:boxes.length,under14:Math.round(100*small/chars)+'%',under32px:ctl.filter(e=>e.matches('button')&&e.getBoundingClientRect().height<31.5).length,twice:Object.entries(names).filter(x=>x[1]>1).map(x=>x.join('×')).slice(0,5)}})))}
await browser.close()})()
