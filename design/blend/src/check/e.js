const {open}=require('./h.js');
(async()=>{const o=JSON.parse(process.argv[2]||'{}');const {b,p}=await open(o);await p.evaluate(t=>switchTab(t),o.tab||'notes');await p.waitForTimeout(2500);
for(const st of o.steps){if(st.js){const v=await p.evaluate(st.js);if(v!==undefined&&v!==null)console.log(typeof v==='string'?v:JSON.stringify(v));}
if(st.click)await p.click(st.click);if(st.key)await p.keyboard.press(st.key);if(st.type)await p.keyboard.type(st.type);if(st.hover)await p.hover(st.hover);
await p.waitForTimeout(st.wait||1200);if(st.out)await p.screenshot({path:process.env.SCRATCH+'/shots/'+st.out+'.png'});}
console.log('errs',p.errs);await b.close();})().catch(e=>{console.log(e.message.slice(0,600));process.exit(1)});
