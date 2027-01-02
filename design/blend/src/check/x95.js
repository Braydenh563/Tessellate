const {open}=require('./h');const {w}=require('./screens');(async()=>{const {b,p}=await open({vp:{width:+(process.argv[2]||390),height:+(process.argv[3]||844)},phone:true});const O=process.env.SHOTS+'/';p.on('pageerror',e=>console.log('ERR',e.message));
const st=async(n,f)=>{try{await f()}catch(e){console.log(n,e.message.slice(0,200))}await w(p,700);await p.screenshot({path:O+'q-'+n+'.png'});};
const m='.blend-tools > .is-here :is(summary,.kebab-opener)';
for(const t of ['notes','library','reminders','timeline','graph']){await p.evaluate(t=>switchTab(t),t);await w(p,1200);await st(t,()=>{});await st(t+'menu',()=>p.click(m));await p.keyboard.press('Escape');await w(p,300)}
await b.close()})()
