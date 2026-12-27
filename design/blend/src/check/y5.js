//: Ask on a phone: empty, options, an answer. node y5.js [w h]
const {open}=require('./h');const {w}=require('./screens');const O=process.env.SHOTS;(async()=>{const [,,W=390,H=844]=process.argv;const {b,p}=await open({vp:{width:+W,height:+H},phone:+W<600});const t=n=>p.screenshot({path:`${O}/a-${n}.png`});
await p.evaluate(()=>switchTab('notes'));await w(p,700);await p.evaluate(()=>showNotesSection('ask'));await w(p,1300);await t('empty');
console.log(await p.evaluate(()=>[...document.querySelectorAll('#ask > *, #ask .ask-composer > *, #ask .ask-controls > *')].filter(e=>e.offsetWidth).map(e=>{const r=e.getBoundingClientRect();return `${e.tagName}#${e.id}.${e.className} ${r.x|0},${r.y|0} ${r.width|0}x${r.height|0}`}).join('\n')));
await p.evaluate(()=>document.querySelector('.blend-tools > .is-here summary')?.click());await w(p,600);await t('menu');await p.keyboard.press('Escape');await w(p,400);
await p.fill('#ask textarea, #ask input[type=text]','What do I know about Travel?').catch(e=>console.log(e.message.slice(0,100)));await t('typed');await p.evaluate(()=>document.getElementById('ask-btn').click());await w(p,3500);await t('answer');
console.log('---',await p.evaluate(()=>[...document.querySelectorAll('#ask > *')].filter(e=>e.offsetWidth).map(e=>{const r=e.getBoundingClientRect();return `${e.tagName}#${e.id}.${e.className} ${r.x|0},${r.y|0} ${r.width|0}x${r.height|0}`}).join('\n')));
await b.close()})()
