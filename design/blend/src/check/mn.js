// one row of each menu kind, measured and shot: node mn.js w h
const H=require('./h.js');
(async()=>{const w=+process.argv[2]||1366,h=+process.argv[3]||768;
const {p:page,b}=await H.open({vp:{width:w,height:h},phone:w<600});
const errs=page.errs;
const kinds=[
 ['chat','plus',`$('chat-form')?0:0;document.querySelector('.chat-dock [title="Add to the message"],.chat-dock [aria-label="Add to the message"]').click()`],
 ['chat','kebab',`document.querySelector('#chat-sidebar-view button,#chat-sidebar .kebab-opener').click()`],
 ['notes','note',`document.querySelector('.beside-note .kebab-opener,#tab-notes .entry-actions .kebab-opener')?.click()`],
 ['notes','docked',`document.querySelector('#notes-more-menu summary')?.click()`],
 ['chat','who',`document.querySelector('.chat-dock-bar .blend-who,.chat-dock-bar [aria-label^="Who"]')?.click()`],

 ['graph','more',`document.querySelector('#graph-more-menu summary')?.click()`],
];
for(const [tab,name,js] of kinds){await page.evaluate(t=>switchTab(t),tab);await page.waitForTimeout(1800);await page.evaluate(js);await page.waitForTimeout(600);
 const m=await page.evaluate(()=>{const o=[...document.querySelectorAll('#blend-more-menu,.action-menu,.select-menu,.dock-menu-list,.doc-dock-menu-list')].filter(e=>e.offsetWidth&&e.getClientRects().length);return o.map(e=>{const c=getComputedStyle(e),r=e.getBoundingClientRect(),b=[...e.querySelectorAll('button,[role=option]')].find(x=>x.offsetWidth&&!x.closest('.seg')),bc=b&&getComputedStyle(b),br=b?.getBoundingClientRect(),i=b?.querySelector('i'),ic=i&&getComputedStyle(i);return {cls:e.className.slice(0,40),x:r.x|0,y:r.y|0,w:r.width|0,h:r.height|0,rad:c.borderRadius,bd:c.border.slice(0,30),bg:c.backgroundColor,sh:c.boxShadow.slice(0,60),pad:c.padding,row:br&&(br.height*10|0)/10,rpad:bc?.padding,rrad:bc?.borderRadius,f:bc?.fontSize+'/'+bc?.fontWeight,gap:bc?.gap,ic:ic?.fontSize+' '+ic?.color}})});
 console.log(tab,name,JSON.stringify(m));await page.screenshot({path:`${process.env.SCRATCH}/shots/mn-${name}-${w}.png`});await page.keyboard.press('Escape');await page.keyboard.press('Escape');await page.waitForTimeout(200)}
console.log('errs',errs);await b.close();process.exit(0)})();
