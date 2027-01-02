const { boot } = require('/home/user/tessellate/scratchpad/ui-sweeps/lib.js');
(async()=>{const {page,browser}=await boot({viewport:{width:1366,height:768}});
const r=await page.evaluate(async()=>{const P=async(u,b)=>{const x=await api(u,{method:'POST',body:JSON.stringify(b)});return [u,x.status,(await x.text()).slice(0,160)]};const out=[];
out.push(await P('/documents',{title:'bakers_percent.py',file_type:'py',content:'"""Turn a flour weight into a full dough."""\n\nHYDRATION = 0.78\nSALT = 0.02\nSTARTER = 0.20\n\n\ndef dough(flour):\n    """Grams of everything, for a flour weight in grams."""\n    return {\n        "flour": flour,\n        "water": round(flour * HYDRATION),\n        "salt": round(flour * SALT),\n        "starter": round(flour * STARTER),\n    }\n\n\nfor name, grams in dough(500).items():\n    print(f"{name:>8} {grams} g")\n'}));
return out});console.log(r.map(x=>JSON.stringify(x)).join('\n'));await browser.close()})()
