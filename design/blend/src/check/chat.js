// chat.js w h "message|message" tag [js]  → chat0-tag-w (as opened), chat1-tag-w (after the messages), chat2 (after js)
const {open}=require('./h.js');const S=__dirname+'/../shots/';const [w,h,qs,tag,js]=process.argv.slice(2);
(async()=>{const {b,p}=await open({vp:{width:+w,height:+h},phone:w<600});const errs=[];p.on('pageerror',e=>errs.push(e.message));
await p.evaluate(()=>switchTab('chat'));await p.waitForTimeout(2500);
if(qs[0]==='@'){await p.evaluate(n=>[...document.querySelectorAll('#conversation-list .conv-open, #conversation-list li button')].find(b=>b.textContent.includes(n))?.click(),qs.slice(1));await p.waitForTimeout(2500);}
else if(qs!=='-'){await p.evaluate(()=>$('chat-new').click());await p.waitForTimeout(900);
await p.screenshot({path:S+`chat0-${tag}-${w}.png`});
for(const q of qs.split('|')){await p.evaluate(q=>{$('chat-input').value=q;$('chat-input').dispatchEvent(new Event('input',{bubbles:true}));$('chat-send').click()},q);await p.waitForTimeout(6000)}}
await p.screenshot({path:S+`chat1-${tag}-${w}.png`});
if(js){const r=await p.evaluate(js);await p.waitForTimeout(900);await p.screenshot({path:S+`chat2-${tag}-${w}.png`});if(r!==undefined)console.log(typeof r==='string'?r:JSON.stringify(r))}
console.log('errs',errs);await b.close()})()
