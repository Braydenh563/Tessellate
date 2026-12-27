const { boot } = require('/home/user/tessellate/scratchpad/ui-sweeps/lib.js');
(async()=>{const {page,browser}=await boot({viewport:{width:1366,height:768}});
const r=await page.evaluate(async()=>{const P=async(u,b)=>{const x=await api(u,{method:'POST',body:JSON.stringify(b)});return [u,x.status,(await x.text()).slice(0,120)]};const out=[];
for (const [t,c,g] of [['Questions for Ines','Ask @Ines Duarte about the room with the balcony, and whether breakfast is before eight.\n\n- [ ] Late arrival on the Friday\n- [ ] A cot for the second room','Travel'],['Porto: where to sleep','Two nights at the guest house @Ines Duarte runs, five minutes from São Bento. Cheaper than the river and quieter.','Travel'],['Francesinha, tested','@Ines Duarte says the good one is on Rua de Passos Manuel, not on the square.','Cooking']]) out.push(await P('/entries',{content:t+'\n\n'+c,category:g}));
return out});console.log(r.map(x=>JSON.stringify(x)).join('\n'));await browser.close()})()
