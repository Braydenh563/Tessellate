const {chromium}=require('playwright');
const BASE='http://127.0.0.1:8871/?design=blend';
async function open(o={}){
  const b=await chromium.launch();
  const phone=o.phone;
  const ctx=await b.newContext({viewport:o.vp||(phone?{width:390,height:844}:{width:1366,height:768}),hasTouch:!!phone,isMobile:!!phone,bypassCSP:true,reducedMotion:o.rm?'reduce':'no-preference'});
  await ctx.addInitScript(()=>{new MutationObserver(()=>{for(const c of document.querySelectorAll('.confirm-overlay'))if(/Check for updates automatically/.test(c.textContent))[...c.querySelectorAll('button')].find(x=>/Don.t check/.test(x.textContent))?.click();const d=document.getElementById('recovery-key-dialog');if(d&&d.open)d.close();}).observe(document,{childList:true,subtree:true,attributes:true,attributeFilter:['open']});});
  const p=await ctx.newPage(); p.errs=[];p.on('pageerror',e=>p.errs.push(e.message+(e.stack||'').split('\n').slice(1,4).join(' < ')));
  await p.goto(BASE,{waitUntil:'domcontentloaded'});await p.waitForTimeout(1000);
  if(await p.locator('#lock-password').isVisible()){await p.fill('#lock-password','testpassword123');await p.click('#lock-submit');}
  await p.waitForTimeout(4000);
  return {b,p};
}
module.exports={open};
