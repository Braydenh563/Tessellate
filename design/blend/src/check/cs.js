// states of chat: node cs.js w h
const {open}=require('./h.js');(async()=>{const w=+process.argv[2]||1366,h=+process.argv[3]||768;const {b,p}=await open({vp:{width:w,height:h},phone:w<600});
const S=async n=>{await p.waitForTimeout(700);await p.screenshot({path:`${process.env.SCRATCH}/shots/cs-${n}-${w}.png`})};
await p.evaluate(()=>switchTab('chat'));await p.waitForTimeout(2500);
await p.evaluate(()=>document.getElementById('chat-private-toggle').click());await S('private');
await p.evaluate(()=>document.getElementById('chat-private-toggle').click());await p.waitForTimeout(500);
// open the Travel chat, last answer's menu
await p.evaluate(()=>[...document.querySelectorAll('#conversation-list li')].find(l=>/Travel|know about/.test(l.textContent))?.querySelector('button,a')?.click());await p.waitForTimeout(2500);
await p.evaluate(()=>{const k=[...document.querySelectorAll('#chat-messages .kebab-opener')].at(-1);k?.click()});await S('ans');await p.keyboard.press('Escape');
await p.evaluate(()=>{const k=document.querySelector('#conversation-list .kebab-opener');k?.click()});await S('row');await p.keyboard.press('Escape');
await p.evaluate(()=>document.getElementById('web-panel')?.classList.contains('hidden')?.toString());
await p.evaluate(()=>{const i=document.getElementById('chat-input');i.value='';i.focus()});await p.keyboard.type('Remind me to call Ines tomorrow at 9am');await S('typed');await p.keyboard.press('Enter');await p.waitForTimeout(250);await p.screenshot({path:`${process.env.SCRATCH}/shots/cs-stream-${w}.png`});await p.waitForTimeout(5000);await S('act');
console.log('errs',p.errs);await b.close()})()
