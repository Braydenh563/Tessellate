// computed styles of every element, with two versions of blend.css, on each page
const fs=require('fs');const {open}=require('./h.js');
(async()=>{const [old]=process.argv.slice(2);const A=fs.readFileSync(old,'utf8'),B=fs.readFileSync('/home/user/tessellate/frontend/css/blend.css','utf8');
for(const vp of [[1366,768],[700,900],[390,844]]){const {b,p}=await open({vp:{width:vp[0],height:vp[1]},phone:vp[0]<600});
 for(const tab of ['dash','notes','library','timeline','graph','chat','reminders','ask']){
  await p.evaluate(t=>{const n=[...document.querySelectorAll('#tab-bar button,[data-tab]')].find(e=>e.id==='tab-btn-'+t||e.dataset.tab===t);window.showTab?showTab(t):n?.click()},tab==='dash'?'dashboard':tab).catch(e=>console.log(tab,e.message.slice(0,90)));
  await p.waitForTimeout(1500);
  const r=await p.evaluate(([A,B])=>{const link=[...document.querySelectorAll('link')].find(l=>/blend\.css/.test(l.href));if(!link)return 'no link';
   document.head.insertAdjacentHTML('beforeend','<style>*,*::before,*::after{transition:none!important;animation:none!important}</style>');
   const st=document.createElement('style');link.after(st);link.disabled=true;
   const els0=[...document.body.querySelectorAll('*')].filter(e=>e.checkVisibility?.()).slice(0,2500);const snap=()=>els0.map(e=>{const c=getComputedStyle(e);let s='';for(const k of c)if(!k.startsWith('--')&&!/inline-size|block-size|perspective-origin|transform-origin/.test(k))s+=k+':'+c.getPropertyValue(k)+';';return s});
   st.textContent=A;const a=snap();const els=els0;st.textContent=B;const b=snap();const out=[];
   a.forEach((x,i)=>{if(x!==b[i]){const X=x.split(';'),Y=b[i].split(';');out.push(els[i].tagName+'#'+els[i].id+'.'+(els[i].getAttribute('class')||'')+' '+X.filter((v,j)=>v!==Y[j]).slice(0,3)+' => '+Y.filter((v,j)=>v!==X[j]).slice(0,3))}});
   st.remove();link.disabled=false;return a.length+' els, '+out.length+' differ\n'+out.slice(0,6).join('\n')},[A,B]).catch(e=>e.message.slice(0,200));
  console.log(vp[0],tab,r);}
 await b.close();}})();
