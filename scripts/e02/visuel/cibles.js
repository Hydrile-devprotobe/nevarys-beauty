// E02 partie 02 — actions principales (boutons, boutons-liens, puces et onglets de filtre, champs) : zone touchable d'au moins
// 44 × 44 px sur téléphone tactile (les autres cibles restent au seuil AA de 24 px, vérifié par controle_page.js).
// La sonde cherche un carré libre de 43 px dans la cible (au centre si elle est petite) : un agrandissement invisible de la
// zone compte, une cible recouverte échoue.
// Les poignées de curseur (type=range) sont des réglages secondaires (28 px, seuil AA) et ne sont pas sondées.
// Usage : [WIDTHS=390] [V=1] node scripts/e02/visuel/cibles.js [ID …]
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const { BEAUTY, WORKSHOP, etat } = require('./session.js'); const E = JSON.parse(fs.readFileSync(path.join(__dirname, 'ecrans.json')));
const CIBLE = { recherche: '[data-nb=recherche]', filtres: '[data-nb=filtres]', apercu: '[data-nb=apercu]', sac: 'a[data-nb=sac]' };
const PRINCIPALES = 'button,select,textarea,input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=range]),a[class*=btn],a[class*=puce],summary[class*=btn],:is(.na-filtres,.nv-segments,.nv4-puces,.nw-filtres,.nw-onglets,.nw-puces,.onglets,.nb-onglets__barre) :is(a,button)';
(async()=>{ const b=await chromium.launch(); const S={}; const ids=process.argv.slice(2).length?process.argv.slice(2):Object.keys(E); let total=0; const ko=[];
 for(const w of (process.env.WIDTHS||'390').split(',').map(Number)) for(const i of ids){ const e=E[i]; if(e.profil&&!(e.profil in S)) S[e.profil]=await etat(b,e.profil);
  const c=await b.newContext({viewport:{width:w,height:844},storageState:S[e.profil],reducedMotion:'reduce',hasTouch:true,isMobile:true,bypassCSP:true}); const p=await c.newPage();
  await p.goto((e.hote==='workshop'?WORKSHOP:BEAUTY)+e.url,{waitUntil:'load'});
  if(e.action){ await p.locator(CIBLE[e.action]+':visible').first().click().catch(()=>{}); await p.waitForTimeout(500); }
  const r=await p.evaluate((sel)=>{ const modale=document.querySelector('dialog[open]:modal'); const out=[]; const libres=new Set(); const masquees=[]; let n=0;
    for(const x of document.querySelectorAll(sel)){ if(modale&&!modale.contains(x)) continue; if(x.disabled||x.closest('[inert],[aria-hidden=true],.nv-hors-ecran,.sr-only')||x.matches('.nv-etude,.lien-evitement')||!x.checkVisibility({visibilityProperty:true,opacityProperty:true,contentVisibilityAuto:true})) continue;
      let q=x.getBoundingClientRect(); if(q.width<3||q.height<3) continue; x.scrollIntoView({block:'center',inline:'center',behavior:'instant'}); q=x.getBoundingClientRect(); n++;
      const cx=q.left+q.width/2, cy=q.top+q.height/2; const touche=(dx,dy)=>{ const h=document.elementFromPoint(cx+dx,cy+dy); return !!h&&(x===h||x.contains(h)||[...(x.labels||[])].some((l)=>l===h||l.contains(h))); };
      const jx=Math.max(0,q.width-44)/2, jy=Math.max(0,q.height-44)/2;
      const carre=(ox,oy)=>[[0,-21],[0,21],[-21,0],[21,0]].every(([dx,dy])=>touche(ox+dx,oy+dy));
      const pile=`${x.className}|${Math.round(q.left)}|${Math.round(q.width)}|${Math.round(q.height)}`; if(touche(0,0)) libres.add(pile);
      if(![0,-jx,jx].some((ox)=>[0,-jy,jy].some((oy)=>carre(ox,oy)))) (touche(0,0)?out:masquees).push([pile,`${x.tagName.toLowerCase()}.${String(x.className).split(' ')[0]}${x.className?'':'<'+(x.parentElement.className||x.parentElement.tagName)+'>'} « ${(x.innerText||x.getAttribute('aria-label')||x.name||'').trim().replace(/\s+/g,' ').slice(0,22)} » ${Math.round(q.width)}×${Math.round(q.height)}`]); }
    // Vues empilées (galerie) : masquée par une variante identique au même endroit, elle-même atteignable.
    const tous=[...out,...masquees.filter(([pile])=>!libres.has(pile))].map(([,t])=>t); return {n,out:tous}; },PRINCIPALES);
  total+=r.n; if(r.out.length) ko.push({i,w,out:r.out}); await c.close(); }
 const n=ko.reduce((a,k)=>a+k.out.length,0); console.log(`${total} actions principales sondées, ${n} sous 44 px`);
 for(const k of ko) console.log(`${k.i} ${k.w} : ${k.out.length} | ${[...new Set(k.out)].slice(0,+process.env.K||4).join(' | ')}`); await b.close(); process.exitCode=n?1:0; })();
