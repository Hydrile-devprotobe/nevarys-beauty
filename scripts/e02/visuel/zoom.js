// E02 partie 02 — agrandissement (WCAG 1.4.4) : zoom du navigateur à 200 % (1280 → 640 px), puis texte seul doublé à 390 et
// 1280 px, sur les 24 écrans. Relève le débordement de page et les textes coupés par leur cadre.
// Usage : [K=9] [DETAIL=1] node scripts/e02/visuel/zoom.js [ID …]   (K : nombre de cas affichés par écran)
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const { BEAUTY, WORKSHOP, etat } = require('./session.js'); const E = JSON.parse(fs.readFileSync(path.join(__dirname, 'ecrans.json')));
const CIBLE = { recherche: '[data-nb=recherche]', filtres: '[data-nb=filtres]', apercu: '[data-nb=apercu]', sac: 'a[data-nb=sac]' };
const CAS = [[390,844,2,'texte 200 % 390'],[1280,800,2,'texte 200 % 1280'],[640,400,1,'zoom 200 % 1280']];
(async()=>{ const b=await chromium.launch(); const S={}; const ids=process.argv.slice(2).length?process.argv.slice(2):Object.keys(E); let n=0; const ko=[];
 for(const i of ids){const e=E[i]; if(e.profil&&!(e.profil in S)) S[e.profil]=await etat(b,e.profil);
  for(const [w,h,f,lib] of CAS){ const c=await b.newContext({viewport:{width:w,height:h},storageState:S[e.profil],reducedMotion:'reduce',bypassCSP:true}); const p=await c.newPage();
   await p.goto((e.hote==='workshop'?WORKSHOP:BEAUTY)+e.url,{waitUntil:'load'});
   if(f>1) await p.addStyleTag({content:`html{font-size:${f*100}%!important}`});
   if(e.action){const s=p.locator(CIBLE[e.action]+':visible').first(); await s.click().catch(()=>{}); await p.waitForTimeout(500);}
   await p.waitForTimeout(150);
   const r=await p.evaluate((detail)=>{const d=document.documentElement; const t=parseFloat(getComputedStyle(document.body).fontSize);
     const coupes=[...document.querySelectorAll('h1,h2,h3,p,a,button,label,td,th,dt,dd,li,span')].filter(x=>{const s=getComputedStyle(x); const q=x.getBoundingClientRect(); if(q.width<3||q.height<3||s.visibility==='hidden'||x.closest('[inert],[aria-hidden=true],.nv-hors-ecran')) return false; const cl=/hidden|clip/.test(s.overflowY); return cl&&s.position!=='absolute'&&x.innerText&&x.scrollHeight>x.clientHeight+4&&s.webkitLineClamp==='none';}).map(x=>x.tagName+'.'+String(x.className).split(' ')[0]+' '+x.innerText.slice(0,25).replace(/\n/g,' ')+' '+x.clientHeight+'/'+x.scrollHeight);
     const W=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT); const L=d.clientWidth; const vus=new Set();
     for(let n;n=W.nextNode();){ if(!n.textContent.trim()) continue; const pe=n.parentElement; if(pe.closest('[inert],[aria-hidden=true],.sr-only,.nv-hors-ecran,script,style,noscript,details:not([open])>:not(summary)')||!pe.checkVisibility({visibilityProperty:true,opacityProperty:true,contentVisibilityAuto:true})) continue;
       const g=document.createRange(); g.selectNodeContents(n); const q=g.getBoundingClientRect(); if(q.width<2) continue;
       for(let a=pe;a&&a!==document.documentElement;a=a.parentElement){ const s=getComputedStyle(a); if(/auto|scroll/.test(s.overflowX)||s.textOverflow==='ellipsis'||s.webkitLineClamp!=='none') break; const k=a.getBoundingClientRect(); const pan=/hidden|clip/.test(s.overflowX)||/button|\bA\b/i.test(a.tagName)&&s.borderTopWidth!=='0px'||/nv-panneau|nb-panneau|nb-carte|nw-bloc/.test(a.className);
         if(pan&&k.width>4&&(q.right>k.right+2||q.left<k.left-2)){ const nom=(x)=>x?x.tagName.toLowerCase()+'.'+(x.className.baseVal??x.className).toString().trim().split(/\s+/).slice(0,3).join('.'):''; const m=(detail?nom(a.parentElement?.parentElement)+'>'+nom(a.parentElement)+'>'+nom(a)+' <'+nom(pe)+'> ':(a.className.baseVal??a.className).toString().split(' ').slice(0,2).join('.'))+' « '+n.textContent.trim().slice(0,24)+' » +'+Math.round(Math.max(q.right-k.right,k.left-q.left)); if(!vus.has(m)){vus.add(m); coupes.push(m);} break; } if(s.position==='fixed') break; } }
     return {deb:d.scrollWidth-d.clientWidth,t,coupes};},!!process.env.DETAIL);
   n++; if(r.deb>1||r.coupes.length) ko.push(`${i} ${lib} déb=${r.deb} coupés=${r.coupes.length} ${r.coupes.slice(0,+process.env.K||3).join(' | ')}`); else if(process.env.V) console.log(i,lib,'ok police',r.t);
   await c.close(); } }
 console.log(`${n} mesures, ${ko.length} à revoir`); ko.forEach(x=>console.log(x)); await b.close();})();
