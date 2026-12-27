const click=async(p,sel)=>p.evaluate(s=>{const e=[...document.querySelectorAll(s)].find(x=>x.checkVisibility());e&&e.click();return !!e},sel);
const w=(p,n=1500)=>p.waitForTimeout(n);
const sw=async(p,t)=>{await p.evaluate(t=>switchTab(t),t);await w(p,600)};
const lib=async(p,id)=>{await sw(p,'library');await p.evaluate(id=>document.getElementById(id).click(),id);await w(p)};
const S={
 dash:async p=>{await sw(p,'dashboard');await w(p)},
 note:async p=>{await sw(p,'notes');await p.evaluate(()=>showNotesSection('browse'));await w(p,800);await click(p,'#tab-notes li.is-favourite-row, #tab-notes li[data-id]');await w(p)},
 capture:async p=>{await sw(p,'notes');await p.evaluate(()=>showNotesSection('capture'));await w(p)},
 chat:async p=>{await sw(p,'chat');await w(p,500);if(p.viewportSize().width<600){await click(p,'#tab-chat .phone-sidebar-opener');await w(p,700)}await p.evaluate(()=>{const li=[...document.querySelectorAll('#tab-chat li')].find(l=>/half marathon/.test(l.textContent));(li.querySelector('.conv-title,.conv-open,button:not(.kebab-opener),span')||li).click()});await w(p,2000)},
 tlfeed:async p=>{await sw(p,'timeline');await click(p,'#timeline-view-feed');await w(p)},
 tltable:async p=>{await sw(p,'timeline');await click(p,'#timeline-view-table');await w(p)},
 tlcal:async p=>{await sw(p,'timeline');await click(p,'#timeline-view-calendar');await w(p)},
 liball:async p=>lib(p,'library-subtab-all'),
 libdocs:async p=>lib(p,'library-subtab-docs'),
 libskills:async p=>lib(p,'library-subtab-skills'),
 contact:async p=>{await lib(p,'library-subtab-contacts');await click(p,'.contacts-row-open');await w(p)},
 graph:async p=>{await sw(p,'graph');await w(p,2000)},
 rem:async p=>{await sw(p,'reminders');await w(p)},
 settings:async p=>{await p.evaluate(()=>{$('settings-btn').click()});await w(p,800);await p.evaluate(()=>$('settings-nav-appearance').click());await w(p)},
 more:async p=>{await p.evaluate(()=>{if(document.body.classList.contains('settings-open'))$('settings-close').click()});await sw(p,'dashboard');await w(p,500);const ok=await p.evaluate(()=>{const e=[...document.querySelectorAll('button')].find(x=>x.checkVisibility()&&/^More$/.test(x.textContent.trim()||x.getAttribute('aria-label')||''));e&&e.click();return e&&(e.id+' '+e.className)});p.more=ok;await w(p,700)},
 subject:async p=>{await p.keyboard.press('Escape');await sw(p,'dashboard');await p.evaluate(()=>blend.subject('Travel'));await w(p)},
};
module.exports={S,w,click};
