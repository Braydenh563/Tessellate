const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const pg=await b.newPage();
await pg.goto('http://127.0.0.1:8781/',{waitUntil:'domcontentloaded'});await pg.waitForTimeout(1500);
await pg.fill('#lock-password','testpassword123');await pg.click('#lock-submit');await pg.waitForTimeout(2500);
for(const w of [390,768,819,820,1099,1100,1280,1439,1440,1499,1500,1700]){
await pg.setViewportSize({width:w,height:800});await pg.waitForTimeout(500);
console.log(w,await pg.evaluate(()=>{const h=document.querySelector('header#top-bar');const t=h.querySelector('h1');const bt=h.querySelector('#tab-bar button')||document.querySelector('#tab-bar button');const tb=document.querySelector('#tab-bar');
return JSON.stringify({hH:Math.round(h.getBoundingClientRect().height),hw:getComputedStyle(h).paddingInlineStart+'/'+getComputedStyle(h).paddingInlineEnd,iw:innerWidth,h1:Math.round(t.getBoundingClientRect().width),pad:getComputedStyle(bt).paddingInlineStart,tabpos:getComputedStyle(tb).position,ct:getComputedStyle(h).containerType})}));}
await b.close();})();
