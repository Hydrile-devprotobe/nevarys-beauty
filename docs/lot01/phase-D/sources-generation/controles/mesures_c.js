const { chromium } = require('playwright');
const DIR = require('path').resolve(__dirname,'../../../phase-C/maquettes')+'/';
const VP = [[320,640],[360,740],[390,844],[430,932]];
(async () => {
  const b = await chromium.launch();
  console.log('=== A) VARIANTES DE FORMULAIRE (mesures sur maquette ; y = pixels depuis le haut de l\'écran de maquette) ===');
  for (const [w, h] of VP) {
    const c = await b.newContext({ viewport: { width: w, height: h } }); const p = await c.newPage(); await p.goto('file://' + DIR + '2-reservation.html'); await p.evaluate(() => document.fonts.ready);
    const m = await p.evaluate(() => {
      const f = id => document.getElementById(id); const rel = (el, root) => el ? Math.round(el.getBoundingClientRect().top - root.getBoundingClientRect().top - 0) : null;
      const out = {};
      for (const [k, id, champSel, btnSel] of [['A', 'F-A', '#prenom-f-a', 'form#formulaire-f-a > button.btn, form#formulaire-f-a > .btn'], ['B-ouvert', 'F-B2', '#prenom-f-b2', 'form > button.btn'], ['C', 'F-C2', '#prenom-f-c2', 'form > button.btn']]) {
        const root = f(id); const frame = root.querySelector('.cadre'); const top = frame.getBoundingClientRect().top;
        const champ = root.querySelector(champSel.split(',')[0]); const bt = [...root.querySelectorAll('form > button.btn')].pop() || root.querySelector('button.btn');
        out[k] = { premierChampY: Math.round(champ.getBoundingClientRect().top - top), boutonBasY: Math.round(bt.getBoundingClientRect().bottom - top), hautEcran: Math.round(root.querySelector('.cadre').getBoundingClientRect().height) };
      }
      const rb = f('F-B1'); const barre = rb.querySelector('.barre-persistante'); const topb = rb.querySelector('.cadre').getBoundingClientRect().top;
      out['B-ferme'] = { boutonPersistantY: Math.round(barre.getBoundingClientRect().top - topb), hautEcran: Math.round(rb.querySelector('.cadre').getBoundingClientRect().height) };
      const rc = f('F-C1'); const bt = [...rc.querySelectorAll('.btn')].find(x => x.textContent.trim() === 'Réserver'); out['C-fiche'] = { boutonReserverY: Math.round(bt.getBoundingClientRect().bottom - rc.querySelector('.cadre').getBoundingClientRect().top) };
      return out;
    });
    const sc = y => Math.max(0, Math.ceil((y + 56) / h) - 1);
    console.log(`${w}x${h} :: A: 1er champ y=${m.A.premierChampY}, bouton (bas) y=${m.A.boutonBasY} → défilements d'écran avant le bouton: ${sc(m.A.boutonBasY)} | B fermé: bouton persistant y=${m.B_ferme ? '' : ''}${m['B-ferme'].boutonPersistantY} (collant en bas : visible sans défilement) | B ouvert (feuille): 1er champ y=${m['B-ouvert'].premierChampY}, bouton y=${m['B-ouvert'].boutonBasY}, défilements: ${sc(m['B-ouvert'].boutonBasY)} | C: bouton « Réserver » de la fiche y=${m['C-fiche'].boutonReserverY} ; écran dédié: 1er champ y=${m.C.premierChampY}, bouton y=${m.C.boutonBasY}, défilements: ${sc(m.C.boutonBasY)}`);
    await c.close();
  }
  console.log('=== B) ACCUEILS (mobile 390x844) ===');
  { const c = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await c.newPage(); await p.goto('file://' + DIR + '1-accueils.html'); await p.evaluate(() => document.fonts.ready);
    const r = await p.evaluate(() => { const out = {}; for (const id of ['C1-M', 'C2-M', 'C3-M', 'C4-M']) { const root = document.getElementById(id); const top = root.querySelector('.cadre').getBoundingClientRect().top; const fb = [...root.querySelectorAll('.btn')].find(x => /Réserver|Nous appeler/.test(x.textContent)); const prod = root.querySelector('.carte, .carte-produit'); const reass = root.textContent.includes('sans payer') ; out[id] = { hauteurTotale: Math.round(root.querySelector('.cadre').getBoundingClientRect().height), premierBoutonY: fb ? Math.round(fb.getBoundingClientRect().top - top) : null, premierProduitY: prod ? Math.round(prod.getBoundingClientRect().top - top) : null, interactifs: root.querySelectorAll('a,button,input').length, reassurance: reass }; } return out; });
    for (const [k, v] of Object.entries(r)) console.log(k, JSON.stringify(v)); await c.close(); }
  console.log('=== C) CLAVIER : ordre de tabulation et focus visible (page 2-reservation, 390 px) ===');
  for (const pg of ['2-reservation.html', '7-systeme.html', '3-suivi.html']) {
    const c = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await c.newPage(); await p.goto('file://' + DIR + pg);
    let ko = [], n = 0, masque = 0;
    for (let i = 0; i < 140; i++) { await p.keyboard.press('Tab'); const r = await p.evaluate(() => { const e = document.activeElement; if (!e || e === document.body) return null; const cs = getComputedStyle(e); const rc = e.getBoundingClientRect(); const cx = rc.left + rc.width / 2, cy = Math.min(Math.max(rc.top + rc.height / 2, 1), innerHeight - 1); const top = document.elementFromPoint(cx, cy); const vis = (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2) || cs.boxShadow !== 'none'; return { t: (e.textContent || e.getAttribute('aria-label') || e.tagName).trim().slice(0, 24), vis, cache: !(top === e || e.contains(top) || (top && top.contains(e))) }; }); if (!r) break; n++; if (!r.vis) ko.push(r.t); if (r.cache) masque++; }
    console.log(pg, 'arrêts de tabulation parcourus:', n, '| sans indicateur visible:', ko.length ? ko.slice(0, 6).join(' ; ') : 'AUCUN', '| centre masqué par un autre élément:', masque); await c.close(); }
  console.log('=== D) TEXTE : espacement WCAG 1.4.12 et texte à 200 % (320 et 390 px) ===');
  for (const w of [320, 390]) { const c = await b.newContext({ viewport: { width: w, height: 800 } }); const p = await c.newPage();
    for (const pg of ['2-reservation.html', '4-workshop.html', '6-affilies.html']) { await p.goto('file://' + DIR + pg); await p.addStyleTag({ content: '*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}' }); const d1 = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      await p.goto('file://' + DIR + pg); await p.addStyleTag({ content: 'html{font-size:200%!important}' }); const d2 = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      console.log(`${pg}@${w}: espacement 1.4.12 → débordement ${d1}px ; texte 200 % → débordement ${d2}px`); }
    await c.close(); }
  await b.close();
})();
