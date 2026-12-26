// node shoot.js <dir> [screen ...]   writes ../pics/<dir>-<screen>.webp at 2x, and reports low contrast and clipped text
const {chromium}=require('playwright');const {execFileSync}=require('child_process');const fs=require('fs');
const LIST={};fs.readdirSync(__dirname).filter(f=>/\.html$/.test(f)).forEach(f=>{const m=fs.readFileSync(__dirname+'/'+f,'utf8').match(/<!-- shots: (.*?) -->/);if(m)LIST[f.replace('.html','')]=m[1].split(' ')});
(async()=>{const dir=process.argv[2];const want=process.argv.slice(3);const b=await chromium.launch();
await Promise.all(LIST[dir].filter(s=>!want.length||want.includes(s)).map(async s=>{const ph=s.startsWith('phone');
const p=await b.newPage({viewport:ph?{width:390,height:844}:{width:1366,height:800},deviceScaleFactor:2});
p.on('pageerror',e=>console.log(s,'ERR',e.message));p.on('requestfailed',r=>console.log(s,'404',r.url()));
await p.goto('file://'+__dirname+'/'+dir+'.html#'+s);await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(400);
const f=`/tmp/claude-0/s/257847792258/scratchpad/${dir}-${s}.png`;await p.screenshot({path:f});
const rep=await p.evaluate(()=>{const P=c=>{const m=c.match(/[\d.]+/g)||[0,0,0,0];return[+m[0],+m[1],+m[2],m[3]===undefined?1:+m[3]]};
const lum=c=>{const f=c.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*f[0]+.7152*f[1]+.0722*f[2]};
const bad={};const w=document.createTreeWalker(document.body,4);let n;while(n=w.nextNode()){if(!n.data.trim())continue;const e=n.parentElement;if(['SCRIPT','STYLE'].includes(e.tagName))continue;const cs=getComputedStyle(e);const r=e.getBoundingClientRect();if(!r.width||r.right<0||r.bottom<0||r.top>innerHeight||r.left>innerWidth)continue;
let c=P(e.closest('svg')&&e.tagName!='svg'?cs.fill:cs.color),bg=null,stack=[],op=1;for(let a=e;a;a=a.parentElement){const s=getComputedStyle(a);op*=+s.opacity;const g=P(s.backgroundColor);if(g[3]>0)stack.push(g);if(g[3]==1)break}
bg=[255,255,255];stack.reverse().forEach(g=>{bg=bg.map((v,i)=>v*(1-g[3])+g[i]*g[3])});const al=c[3]*op;const fc=bg.map((v,i)=>v*(1-al)+c[i]*al);const a=lum(fc),d=lum(bg);const k=(Math.max(a,d)+.05)/(Math.min(a,d)+.05);if(k<4.5)bad[(e.className.baseVal??e.className)+'|'+e.tagName+' '+k.toFixed(2)]=n.data.trim().slice(0,24);
const fs=parseFloat(cs.fontSize);if(fs<11)bad['small '+fs+' '+e.className]=n.data.trim().slice(0,20)}
if(document.documentElement.scrollWidth>innerWidth)bad.overflowX=document.documentElement.scrollWidth;return bad});
if(Object.keys(rep).length)console.log(s,JSON.stringify(rep));
let q=86;const o=`${__dirname}/../pics/${dir}-${s}.webp`;do{execFileSync(__dirname+'/../../.venv/bin/python',['-c',`from PIL import Image;Image.open('${f}').convert('RGB').save('${o}',quality=${q},method=5)`]);q-=12}while(fs.statSync(o).size>395000&&q>30);console.log(s,(fs.statSync(o).size/1024|0)+'KB');}));
await b.close()})();
