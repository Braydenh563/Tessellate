// node a/dom.js "<selector>" depth tab w
const {open}=require('./h.js');
(async()=>{const [,,sel,d='4',tab='notes',w='1366',h='768',pre='']=process.argv;
const {b,p}=await open({vp:{width:+w,height:+h}});
await p.evaluate(t=>switchTab(t),tab);await p.waitForTimeout(1800);if(pre){await p.evaluate(pre);await p.waitForTimeout(1200);}
console.log(await p.evaluate(([sel,d])=>{const f=(n,k)=>{if(k<0||!n)return'';const r=n.getBoundingClientRect();const t=[...n.childNodes].filter(c=>c.nodeType===3).map(c=>c.data.trim()).join(' ').slice(0,40);
let s='  '.repeat(d-k)+n.tagName.toLowerCase()+(n.id?'#'+n.id:'')+(n.classList.length?'.'+[...n.classList].join('.'):'')+` [${r.x|0},${r.y|0} ${r.width|0}x${r.height|0}]`+(t?` "${t}"`:'')+'\n';for(const c of [...n.children].slice(0,24))s+=f(c,k-1);return s};
return [...document.querySelectorAll(sel)].slice(0,3).map(n=>f(n,+d)).join('--\n')},[sel,+d]));await b.close()})()
