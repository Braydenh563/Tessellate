const {open}=require('./h.js');const fs=require('fs');
// node doc.js w h tag "Doc title" [edit|read|-] [js file or expr] : opens a document, optional js, shot sd-<tag>-<w>.png
(async()=>{const [w,h,tag,name,mode,js]=process.argv.slice(2);const phone=+w<600;
const {b,p}=await open({vp:{width:+w,height:+h},phone});
await p.evaluate(async n=>{const all=await apiJson('/documents');const list=all.documents||all;const d=list.find(x=>x.title===n)||list[0];await openDocumentFromNote(d.id);},name).catch(async e=>{console.log(e.message.slice(0,200))});
await p.waitForTimeout(3000);
if(mode==='read')await p.evaluate(()=>document.querySelector('[data-doc-view=rendered]').click());
if(mode==='edit')await p.evaluate(()=>setDocView('live'));
await p.waitForTimeout(900);
if(js){const v=await p.evaluate(fs.existsSync(js)?fs.readFileSync(js,'utf8'):js);if(v!==undefined)console.log(typeof v==='string'?v:JSON.stringify(v,null,1));await p.waitForTimeout(1200);}
await p.screenshot({path:process.env.SCRATCH+'/shots/sd-'+tag+'-'+w+'.png'});
console.log('sw',await p.evaluate(()=>document.documentElement.scrollWidth),'errs',p.errs);await b.close();})().catch(e=>{console.log(e.message.slice(0,600));process.exit(1)});
