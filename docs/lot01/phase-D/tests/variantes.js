// Mesures comparatives des accueils C1–C4 et formulaires A/B/C sur le PROTOTYPE (automatisées : elles ne remplacent pas un test humain).
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
const BASE = 'file://' + path.resolve(__dirname, '../prototype') + '/';
const SIZES = [[320, 640], [360, 740], [390, 844], [430, 932]]; const out = { formulaires: [], accueils: [], parcours: [] };
(async () => {
  const b = await chromium.launch();
  for (const [w, h] of SIZES) {
    const c = await b.newContext({ viewport: { width: w, height: h } }); const p = await c.newPage();
    for (const f of ['a', 'b', 'c']) {
      await p.goto(BASE + 'beauty.html?form=' + f + '#/produit/kaly'); await p.evaluate(() => { NX.reinit(); sessionStorage.clear(); }); await p.reload();
      const r = { w, h, forme: f.toUpperCase() };
      const m = async (sel) => p.evaluate(s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return { y: Math.round(r.top + scrollY), bas: Math.round(r.bottom + scrollY), h: Math.round(r.height) }; }, sel);
      if (f === 'a') { const pf = await m('[name=prenom]'), bt = await m('form[data-submit=reserver] button[type=submit]'); r.premierChampY = pf.y; r.boutonY = bt.y; r.defilements = Math.max(0, Math.ceil((bt.bas - h) / (h * .85))); r.boutonVisibleSansDefiler = bt.bas <= h; r.cibleBouton = bt.h; r.hauteurPage = await p.evaluate(() => document.documentElement.scrollHeight); }
      if (f === 'b') { const bar = await p.evaluate(() => { const e = document.querySelector('#barre-reserver').getBoundingClientRect(); return { h: Math.round(e.height), visible: e.bottom <= innerHeight + 1 && e.top >= 0 }; }); r.barreHauteur = bar.h; r.boutonVisibleSansDefiler = bar.visible; await p.click('[data-action="ouvrir-feuille"]'); const pf = await p.evaluate(() => Math.round(document.querySelector('.dlg [name=prenom]').getBoundingClientRect().top)); const bt = await p.evaluate(() => { const e = document.querySelector('.dlg button[type=submit]'); const c = document.querySelector('.dlg-corps'); return { dansFeuille: Math.round(e.getBoundingClientRect().bottom), corps: c.clientHeight, sh: c.scrollHeight }; }); r.premierChampY = pf; r.feuilleDefilementInterne = bt.sh > bt.corps; r.feuilleHauteurCorps = bt.corps; r.feuilleContenu = bt.sh; }
      if (f === 'c') { const bt = await m('#btn-reserver'); r.boutonFicheY = bt.y; r.boutonVisibleSansDefiler = bt.bas <= h; await p.click('#btn-reserver'); await p.waitForTimeout(100); const pf = await m('[name=prenom]'), sb = await m('form[data-submit=reserver] button[type=submit]'); r.premierChampY = pf.y; r.boutonY = sb.y; r.defilements = Math.max(0, Math.ceil((sb.bas - h) / (h * .85))); r.hauteurPage = await p.evaluate(() => document.documentElement.scrollHeight); }
      out.formulaires.push(r);
    }
    await c.close();
  }
  // Accueils (390×844)
  const c2 = await b.newContext({ viewport: { width: 390, height: 844 } }); const p2 = await c2.newPage();
  for (const a of ['c1', 'c2', 'c3', 'c4']) {
    await p2.goto(BASE + 'beauty.html?acc=' + a + '#/'); await p2.evaluate(() => NX.reinit()); await p2.reload();
    const m = await p2.evaluate(() => { const h1 = document.querySelector('#vue h1'), btn = document.querySelector('#vue .btn'), prod = document.querySelector('#vue .carte-p'); const y = e => e ? Math.round(e.getBoundingClientRect().top + scrollY) : null; return { hauteur: document.querySelector('#vue').scrollHeight, h1Y: y(h1), premierBoutonY: y(btn), premierProduitY: y(prod), produitsVisibles: [...document.querySelectorAll('#vue .carte-p')].filter(e => e.getBoundingClientRect().bottom <= innerHeight).length, interactifs: document.querySelectorAll('#vue a, #vue button').length, mots: document.querySelector('#vue').innerText.split(/\s+/).length }; });
    out.accueils.push({ accueil: a.toUpperCase(), ...m });
  }
  // Parcours scripté minimal : accueil → fiche → formulaire → confirmation (clics, frappes, temps machine : NON humain)
  for (const a of ['c1', 'c2', 'c3', 'c4']) for (const f of ['a', 'b', 'c']) {
    const c = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await c.newPage(); await p.goto(BASE + 'beauty.html?acc=' + a + '&form=' + f + '#/'); await p.evaluate(() => NX.reinit()); await p.reload(); await p.evaluate(() => { NXM.clics = 0; NXM.touches = 0; NXM.defil = 0; NXM.t0 = performance.now(); });
    await p.click('#vue a.btn >> nth=0'); await p.waitForTimeout(80); if (f === 'b') { await p.click('[data-action="ouvrir-feuille"]'); } if (f === 'c') { await p.click('#btn-reserver'); }
    await p.fill('[name=prenom]', 'Ada'); await p.fill('[name=nom]', 'Test'); await p.fill('[name=tel]', '6 00 00 00 00'); await p.fill('[name=quartier]', 'Akwa'); await p.click('form[data-submit=reserver] button[type=submit]'); await p.waitForTimeout(150);
    const d = await p.evaluate(() => NXM.derniere); out.parcours.push({ accueil: a.toUpperCase(), formulaire: f.toUpperCase(), clics: d ? d.clics : null, msMachine: d ? d.ms : null });
    await c.close();
  }
  fs.writeFileSync(process.env.SORTIE || '/tmp/variantes.json', JSON.stringify(out, null, 1)); console.log(JSON.stringify(out.formulaires.filter(x => x.w === 390 || x.w === 320))); console.log(JSON.stringify(out.accueils)); console.log(JSON.stringify(out.parcours));
  await b.close();
})();
