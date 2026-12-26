// The mock kit: tokens, tiles, shell. Pages are strings; shoot.js photographs them.
const V='../../frontend/vendor/';
const CATS={Allotment:['#3E7D2A',0],Letterpress:['#B23A2E',1],Reading:['#1F6F8B',2],Study:['#3457B1',3],Home:['#7A5C3E',4],Recipes:['#A94E12',5],Travel:['#7B3F98',6],Work:['#A12C62',7],Ideas:['#5E6B00',8],Health:['#00736B',9],Money:['#55606B',10]};
const hexPts=(x,y,r)=>[0,1,2,3,4,5].map(i=>{const a=Math.PI/180*(60*i-90);return (x+r*Math.cos(a)).toFixed(1)+','+(y+r*Math.sin(a)).toFixed(1)}).join(' ');
// Eleven cuts, so a category is told by its mark as well as its colour.
function cut(k,x,y,r,c='var(--sheet)'){const s=r*.42,L=(a,b,d,e)=>`<line x1="${x+a*s}" y1="${y+b*s}" x2="${x+d*s}" y2="${y+e*s}" stroke="${c}" stroke-width="${r*.2}" stroke-linecap="round"/>`;
return [()=>`<circle cx="${x}" cy="${y}" r="${s*.75}" fill="${c}"/>`,()=>L(-1,0,1,0),()=>L(-1,-.55,1,-.55)+L(-1,.55,1,.55),()=>L(-1,.5,0,-.6)+L(0,-.6,1,.5),()=>`<rect x="${x-s*.7}" y="${y-s*.7}" width="${s*1.4}" height="${s*1.4}" fill="${c}"/>`,()=>`<path d="M${x-s} ${y-.1*s}a${s} ${s} 0 0 0 ${2*s} 0z" fill="${c}"/>`,()=>L(-.8,.8,.8,-.8),()=>L(0,-1,0,1),()=>`<circle cx="${x}" cy="${y}" r="${s*.8}" fill="none" stroke="${c}" stroke-width="${r*.18}"/>`,()=>L(-1,0,1,0)+L(0,-1,0,1),()=>`<path d="M${x} ${y-s}L${x+s*.9} ${y+s*.7}H${x-s*.9}z" fill="${c}"/>`][k]()}
const col=c=>`var(--c-${c})`;
const tile=(c,s=18)=>`<svg class="tile" width="${s}" height="${s}" viewBox="0 0 24 24" aria-hidden="true"><polygon points="${hexPts(12,12,11.5)}" fill="${col(c)}"/>${cut(CATS[c][1],12,12,11.5)}</svg>`;
const ph=(n,x='')=>`<i class="ph ph-${n} ${x}" aria-hidden="true"></i>`;
const css=`
@font-face{font-family:Lit;src:url(${V}literata/literata-latin-wght-normal.woff2);font-weight:200 900}
@font-face{font-family:Lit;src:url(${V}literata/literata-latin-wght-italic.woff2);font-weight:200 900;font-style:italic}
@font-face{font-family:Atk;src:url(${V}lexend/lexend-latin-wght-normal.woff2);font-weight:100 900}
:root{--ground:#DFE8E4;--sheet:#FBFDFC;--low:#EEF3F1;--ink:#12201B;--soft:#475650;--line:#C3D0CA;--acc:#0A6150;--on:#fff;--tint:#CFE5DD;--now:#B8361E;${Object.entries(CATS).map(([k,v])=>`--c-${k}:${v[0]}`).join(';')}}
[data-theme=dark]{--ground:#0C1311;--sheet:#17211D;--low:#111A17;--ink:#E4EDE9;--soft:#A3B4AD;--line:#2E3D37;--acc:#7AD6BE;--on:#06231C;--tint:#1F3F37;--now:#FF9379;${Object.entries(CATS).map(([k,v])=>`--c-${k}:color-mix(in oklab,${v[0]} 52%,#fff)`).join(';')}}
*{box-sizing:border-box;margin:0}html,body{height:100%}
body{font:400 15.5px/1.45 Atk,sans-serif;letter-spacing:-.012em;color:var(--ink);background:var(--ground);overflow:hidden;-webkit-font-smoothing:antialiased}
.lit{font-family:Lit,serif}.soft{color:var(--soft)}.now{color:var(--now)}.acc{color:var(--acc)}.sm{font-size:14px}b,.b{font-weight:600}
h1{font:600 30px/1.15 Lit,serif;letter-spacing:-.01em}h2{font:600 15.5px/1.3 Atk}h3{font:600 19px/1.3 Lit,serif}
.row{display:flex;align-items:center;gap:10px}.col{display:flex;flex-direction:column}.sp{flex:1}.wrap{flex-wrap:wrap}
.tile{flex:none;vertical-align:-3px}.ph{font-size:20px;line-height:1;flex:none}
.app{display:grid;grid-template-columns:88px 1fr;height:100%}
.rail{display:flex;flex-direction:column;align-items:stretch;padding:12px 8px;gap:2px;background:var(--ground)}
.rail a{display:flex;flex-direction:column;align-items:center;gap:3px;padding:8px 0 7px;font-size:14px;color:var(--soft);border-radius:10px}
.rail a .ph{font-size:24px}.rail a.on{background:var(--acc);color:var(--on);font-weight:600}
.main{background:var(--sheet);border-radius:18px 0 0 0;overflow:hidden;display:flex;flex-direction:column;min-width:0}
.head{height:60px;flex:none;display:flex;align-items:center;gap:14px;padding:0 24px;border-bottom:1px solid var(--line)}.head h2{font-size:20px}
.find{display:flex;align-items:center;gap:10px;height:40px;padding:0 12px;border-radius:10px;background:var(--low);color:var(--soft);min-width:300px}
kbd{font:700 13px Atk;border:1px solid var(--line);border-bottom-width:2px;border-radius:5px;padding:1px 6px;background:var(--sheet);color:var(--soft)}
.btn{display:inline-flex;align-items:center;gap:8px;height:40px;padding:0 16px;border-radius:10px;font-weight:600;background:var(--acc);color:var(--on);white-space:nowrap}.btn.q{background:var(--low);color:var(--ink)}.btn.g{background:none;color:var(--acc);padding:0 6px}
.icb{width:40px;height:40px;display:grid;place-items:center;color:var(--soft);border-radius:10px}
.body{flex:1;min-height:0;display:flex;overflow:hidden}
.pane{border-right:1px solid var(--line);overflow:hidden;flex:none}
.li{display:flex;align-items:center;gap:10px;height:40px;padding:0 12px;border-radius:9px}.li.on{background:var(--tint);font-weight:600}.li .n{margin-left:auto;color:var(--soft);font-weight:400;font-size:14px}
.box{width:20px;height:20px;border:2px solid var(--soft);border-radius:6px;flex:none}.box.d{background:var(--acc);border-color:var(--acc)}
.phone{height:100%;display:flex;flex-direction:column;background:var(--sheet)}.phone .sc{flex:1;overflow:hidden;padding:18px 18px 0;min-height:0}
.nav{height:76px;flex:none;display:grid;grid-template-columns:repeat(5,1fr);align-items:center;background:var(--ground);padding:0 6px 8px}
.nav a{display:flex;flex-direction:column;align-items:center;gap:2px;font-size:14px;color:var(--soft)}.nav a .ph{font-size:25px}.nav a.on{color:var(--acc);font-weight:600}
.nav .w{width:58px;height:58px;margin:0 auto;display:grid;place-items:center;color:var(--on)}.nav .w svg{grid-area:1/1}.nav .w .ph{grid-area:1/1;z-index:1}
`;
const mark=(s=40)=>`<svg width="${s}" height="${s}" viewBox="0 0 40 40" aria-hidden="true"><polygon points="${hexPts(11.5,26,8.6)}" fill="var(--acc)"/><polygon points="${hexPts(28.5,26,8.6)}" fill="var(--acc)" opacity=".55"/><polygon points="${hexPts(20,10,8.6)}" fill="var(--acc)" transform="rotate(10 20 10)"/></svg>`;
const NAV=[['sun-horizon','Today'],['note','Notes'],['books','Library'],['calendar-blank','Days'],['hexagon','Map'],['chat-circle','Ask']];
const shell=(on,inner)=>`<div class="app"><nav class="rail"><div style="display:grid;place-items:center;height:52px;margin-bottom:6px">${mark()}</div>${NAV.map(([i,n])=>`<a class="${n===on?'on':''}">${ph(i)}${n}</a>`).join('')}<span class="sp"></span><a>${ph('gear')}Settings</a><a>${ph('lock')}Lock</a></nav><main class="main">${inner}</main></div>`;
const head=(t,extra='',act='<span class="btn">'+ph('plus')+'Write</span>')=>`<header class="head"><h2>${t}</h2>${extra}<span class="sp"></span><span class="find">${ph('magnifying-glass')}Find or do anything<span class="sp"></span><kbd>Ctrl P</kbd></span>${act}</header>`;
const phone=(on,inner)=>`<div class="phone"><div class="sc">${inner}</div><nav class="nav">${[NAV[0],NAV[1],null,NAV[3],['dots-three','More']].map(a=>a?`<a class="${a[1]===on?'on':''}">${ph(a[0])}${a[1]}</a>`:`<a class="w" aria-label="Write"><svg width="58" height="58" viewBox="0 0 24 24"><polygon points="${hexPts(12,12,11.5)}" fill="var(--acc)"/></svg>${ph('pencil-simple')}</a>`).join('')}</nav></div>`;
// A deterministic mosaic: each category a clump of hexes, one per note.
const COUNT={Allotment:6,Letterpress:5,Reading:4,Study:4,Home:5,Recipes:4,Travel:4,Work:7,Ideas:4,Health:2,Money:2};
// Offset grid, so the floor runs edge to edge. Seeds are [column, row] as fractions of the floor.
const SEEDS={Study:[.12,.1],Reading:[.62,.08],Letterpress:[.88,.28],Allotment:[.42,.3],Travel:[.08,.4],Ideas:[.66,.42],Work:[.86,.62],Recipes:[.4,.56],Home:[.14,.7],Money:[.62,.72],Health:[.4,.84]};
function mosaic(C=8,R=11,counts=COUNT,r0=0,r1=R){const used=new Map(),px=(c,r)=>[Math.sqrt(3)*(c+(r&1)/2),1.5*r],cells=[];for(let r=0;r<R;r++)for(let c=0;c<C;c++)cells.push([c,r]);
const q=Object.keys(counts).map(c=>({c,n:0,left:counts[c],s:px(SEEDS[c][0]*(C-1),r0+SEEDS[c][1]*(r1-r0))}));const out=[];
while(q.some(z=>z.left))for(const z of q){if(!z.left)continue;let best=null,bd=1e9;for(const [c,r] of cells){if(used.has(c+','+r)||r<r0||r>=r1)continue;const [x,y]=px(c,r);const near=out.filter(o=>o.c===z.c).some(o=>Math.hypot(o.x-x,o.y-y)<1.8);const d=Math.hypot(x-z.s[0],y-z.s[1])+(z.n&&!near?50:0);if(d<bd){bd=d;best=[c,r,x,y]}}if(!best){z.left=0;continue}used.set(best[0]+','+best[1],1);out.push({c:z.c,i:z.n++,x:best[2],y:best[3]});z.left--}
for(const [c,r] of cells)if(!used.has(c+','+r)){const [x,y]=px(c,r);out.push({x,y})}return out}
module.exports={CATS,css,tile,ph,shell,head,phone,mark,mosaic,hexPts,cut,col,NAV,COUNT};
