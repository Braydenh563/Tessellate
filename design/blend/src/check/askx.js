const {open}=require('./h.js');const [w,h]=process.argv.slice(2).map(Number);
(async()=>{const S=process.env.SCRATCH+'/shots/';const {b,p}=await open({vp:{width:w,height:h},phone:w<600});const shot=(n)=>p.screenshot({path:S+`askx-${n}-${w}.png`});
await p.evaluate(()=>{switchTab('notes');showNotesSection('ask')});await p.waitForTimeout(2200);
await p.evaluate(()=>document.querySelector('.blend-ask-who').click());await p.waitForTimeout(500);await shot('who');
await p.keyboard.press('Escape');await p.waitForTimeout(300);
await p.evaluate(()=>document.getElementById('ask-time-travel').click());await p.waitForTimeout(700);
await p.evaluate(()=>{const s=document.getElementById('ask-as-of-slider');s.value=Math.round((+s.min+ +s.max)/2);s.dispatchEvent(new Event('input',{bubbles:true}));s.dispatchEvent(new Event('change',{bubbles:true}))});
await p.waitForTimeout(700);await shot('asof');
await p.evaluate(()=>document.getElementById('ask-as-of-clear').click());await p.waitForTimeout(400);
await p.evaluate(()=>document.querySelector('.blend-ask-all').click());await p.waitForTimeout(900);await shot('past');
await p.evaluate(()=>document.getElementById('ask-history-toggle').click());await p.waitForTimeout(400);
for(const [n,q] of [['two','Compare Lisbon and Porto'],['none','What do I know about submarines?'],['due',"What's due this week?"]]){await p.fill('#question',q);await p.evaluate(()=>document.getElementById('ask-btn').click());await p.waitForTimeout(90);if(n=='two')await shot('wait');await p.waitForTimeout(5000);await shot(n);}
await p.evaluate(()=>document.querySelector('.blend-answer-acts .icon-only').click());await p.waitForTimeout(500);await shot('more');
console.log('errs',p.errs);await b.close()})()
