// node a/setall.js w h tag [sections,comma]: a picture of every pane, and what it measures
const {open}=require('./h.js');
(async()=>{const [,,w='1366',h='768',tag='x',only='']=process.argv;const {b,p}=await open({vp:{width:+w,height:+h},phone:+w<600});
await p.evaluate(()=>document.getElementById('settings-btn').click());await p.waitForTimeout(2500);
const secs=only?only.split(','):await p.evaluate(()=>[...document.querySelectorAll('#settings-nav [data-section]')].map(e=>e.dataset.section));
for(const s of secs){await p.evaluate(s=>{typeof showSettingsSection==='function'?showSettingsSection(s):document.querySelector(`#settings-nav [data-section="${s}"]`).click()},s);await p.waitForTimeout(1300);
 console.log(s,await p.evaluate(s=>{const e=document.getElementById('settings-'+s);const c=document.querySelector('#settings-modal .modal-content');return JSON.stringify({h:e?.scrollHeight,sw:c.scrollWidth-c.clientWidth,groups:e?.querySelectorAll(':scope .settings-group').length,tabs:[...e?.querySelectorAll('.pane-tabs > button:not([hidden])')||[]].length,jump:!!e?.querySelector('#settings-jump')})},s));
 await p.screenshot({path:`${process.env.SHOTS}/st-${tag}-${s}-${w}.png`});}
console.log('errs',p.errs);await b.close()})()
