// Contrôles techniques du prototype : largeurs, cibles, axe-core, dialogue, zoom, noms accessibles. node technique.js
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const BASE = 'file://' + path.resolve(__dirname, '../prototype') + '/';
const AXE = fs.readFileSync(process.env.AXE_JS || require.resolve('axe-core/axe.min.js'), 'utf8');
const W = [320, 360, 390, 430, 768, 820, 1024, 1280, 1440, 1920];
const R = []; const ok = (c, l, d) => { R.push({ test: l, ok: !!c, detail: d || '' }); if (!c) console.log('  ✗', l, d || ''); };
const SEED = () => { NX.reinit(); NX.db.params.numeroAppel = '+237 6 00 00 00 00'; NX.reserver({ produitId: 'kaly', varianteId: '50', qte: 1, prenom: 'Awa', nom: 'Fictive', tel: '6 70 00 00 09', ville: 'Douala', quartier: 'Akwa', ref: 'AMINATA', origine: 'WhatsApp' }); const r = NX.db.reservations[0]; NX.confirmer(r.id, 'u-kevin', 1000); const c = NX.db.commandes[0]; NX.metEnPreparation(c.id, 'u-kevin'); NX.livrer(c.id, 'u-kevin', 'remise au livreur'); NX.livrer(c.id, 'u-kevin', 'livrée'); NX.encaisser(c.id, 'u-samuel'); NX.valideCommission(NX.db.commissions[0].id, 'u-samuel'); NX.demanderRetrait('A-017', 500, 'seed'); NX.reserver({ produitId: 'nuit', varianteId: '100', qte: 1, prenom: 'Bob', nom: 'Test', tel: '6 70 00 00 10', ville: 'Douala', quartier: 'Bali' }); NX.sauver(); };
const VUES = [
  ['beauty.html?acc=c1&form=a#/', 'BEAUTY accueil C1'], ['beauty.html?acc=c2&form=b#/', 'BEAUTY accueil C2'], ['beauty.html?acc=c3#/', 'BEAUTY accueil C3'], ['beauty.html?acc=c4#/', 'BEAUTY accueil C4'],
  ['beauty.html?form=a#/produit/kaly', 'BEAUTY fiche + formulaire A'], ['beauty.html?form=b#/produit/kaly', 'BEAUTY fiche + barre B'], ['beauty.html?form=c#/produit/kaly', 'BEAUTY fiche C'], ['beauty.html?form=c#/reserver/kaly', 'BEAUTY écran dédié C'],
  ['beauty.html#/confirmation/@R0', 'BEAUTY confirmation'], ['beauty.html#/suivi/@J0', 'BEAUTY suivi'], ['beauty.html#/retrouver', 'BEAUTY retrouver'], ['beauty.html#/aide', 'BEAUTY aide'],
  ['equipe.html#/accueil', 'ÉQUIPE accueil'], ['equipe.html#/commandes', 'ÉQUIPE liste'], ['equipe.html#/resa/@R0', 'ÉQUIPE fiche'], ['equipe.html#/assistee', 'ÉQUIPE commande assistée'],
  ['workshop.html#/accueil', 'WORKSHOP accueil'], ['workshop.html#/produits', 'WORKSHOP produits'], ['workshop.html#/finance', 'WORKSHOP finance'], ['workshop.html#/affilies', 'WORKSHOP affiliés'], ['workshop.html#/equipe', 'WORKSHOP équipe'], ['workshop.html#/parametres', 'WORKSHOP paramètres'], ['workshop.html#/avance', 'WORKSHOP avancé'],
  ['affilies.html#/accueil', 'AFFILIÉS accueil'], ['affilies.html#/ventes', 'AFFILIÉS ventes'], ['affilies.html#/retrait', 'AFFILIÉS retrait'], ['affilies.html#/profil', 'AFFILIÉS profil'], ['index.html', 'Index']
];
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(String(e)));
  await p.goto(BASE + 'beauty.html'); await p.evaluate(SEED); const R0 = await p.evaluate(() => NX.db.reservations[0].id), J0 = await p.evaluate(() => NX.db.reservations[0].lien.jeton);
  const url = u => BASE + u.replace('@R0', R0).replace('@J0', J0);
  const surfaces = { debord: [], cibles: [], axe: {}, sansNom: [] };
  for (const w of W) {
    await p.setViewportSize({ width: w, height: w < 768 ? 800 : 900 });
    for (const [u, nom] of VUES) {
      await p.goto(url(u)); await p.reload(); await p.evaluate(() => document.fonts.ready);
      const m = await p.evaluate(() => {
        const sw = document.documentElement.scrollWidth, iw = innerWidth; const petits = [];
        document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary').forEach(e => { const r = e.getBoundingClientRect(); if (!r.width || !r.height || r.left < -100 || getComputedStyle(e).visibility === 'hidden') return; let c = e; if (e.type === 'radio' || e.type === 'checkbox') { c = e.closest('label') || e; } const rr = c.getBoundingClientRect(); if (rr.height < 44 - 0.5 || rr.width < 24) petits.push((e.tagName + ' ' + (e.textContent || e.name || '').trim().slice(0, 30)) + ' ' + Math.round(rr.width) + 'x' + Math.round(rr.height)); });
        const sansNom = []; document.querySelectorAll('a[href],button').forEach(e => { const n = (e.getAttribute('aria-label') || e.textContent || e.querySelector('img')?.alt || '').trim(); if (!n) sansNom.push(e.outerHTML.slice(0, 60)); });
        return { deborde: sw > iw + 1, sw, iw, petits, sansNom };
      });
      if (m.deborde) surfaces.debord.push(nom + '@' + w + ' (' + m.sw + '>' + m.iw + ')');
      if (m.petits.length) surfaces.cibles.push(nom + '@' + w + ': ' + m.petits.slice(0, 3).join('; '));
      if (m.sansNom.length) surfaces.sansNom.push(nom + '@' + w);
      if (w === 390 || w === 1280) { await p.evaluate(AXE); const a = await p.evaluate(async () => (await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } })).violations.map(v => v.id + ':' + v.nodes.length)); if (a.length) surfaces.axe[nom + '@' + w] = a; }
    }
  }
  ok(surfaces.debord.length === 0, '0 débordement horizontal (' + VUES.length + ' vues × 10 largeurs = ' + VUES.length * 10 + ' passes)', surfaces.debord.slice(0, 5).join(' | '));
  ok(surfaces.cibles.length === 0, 'cibles ≥ 44 px (hauteur) sur toutes les vues et largeurs', surfaces.cibles.slice(0, 6).join(' | '));
  ok(surfaces.sansNom.length === 0, 'tous les liens et boutons ont un nom accessible', surfaces.sansNom.slice(0, 4).join(' | '));
  ok(Object.keys(surfaces.axe).length === 0, 'axe-core (WCAG 2.2 AA) : 0 violation à 390 et 1280 px', JSON.stringify(surfaces.axe).slice(0, 400));
  // Dialogue de la variante B : Échap, focus, inertie, défilement du fond, piège
  await p.setViewportSize({ width: 360, height: 640 }); await p.goto(BASE + 'beauty.html?form=b#/produit/kaly'); await p.reload();
  const bouton = p.locator('[data-action="ouvrir-feuille"]'); await bouton.focus(); await bouton.press('Enter');
  ok(await p.locator('[role=dialog][aria-modal=true]').count() === 1, 'B : feuille ouverte avec role=dialog, aria-modal');
  ok(await p.evaluate(() => document.querySelector('#app').hasAttribute('inert')), 'B : fond inerte (attribut inert)');
  ok(await p.evaluate(() => document.activeElement.closest('[role=dialog]') !== null), 'B : focus placé dans la feuille');
  ok(await p.evaluate(() => getComputedStyle(document.documentElement).overflow === 'hidden'), 'B : défilement du fond verrouillé');
  const nom = await p.evaluate(() => { const d = document.querySelector('[role=dialog]'); const t = document.getElementById(d.getAttribute('aria-labelledby')); return t && t.textContent; }); ok(/Réserver/.test(nom || ''), 'B : nom accessible du dialogue', nom);
  let sorti = false; for (let i = 0; i < 40; i++) { await p.keyboard.press('Tab'); if (!await p.evaluate(() => document.activeElement.closest('[role=dialog]'))) { sorti = true; break; } } ok(!sorti, 'B : le focus clavier reste piégé dans la feuille (40 Tab)');
  for (let i = 0; i < 40; i++) { await p.keyboard.press('Shift+Tab'); if (!await p.evaluate(() => document.activeElement.closest('[role=dialog]'))) { sorti = true; break; } } ok(!sorti, 'B : piège aussi vers l’arrière');
  const sc = await p.evaluate(() => { const c = document.querySelector('.dlg-corps'); return { sh: c.scrollHeight, ch: c.clientHeight }; }); ok(sc.sh > sc.ch, 'B : la feuille défile en interne à 360×640', JSON.stringify(sc));
  const btnV = p.locator('.dlg button[type=submit]'); await btnV.scrollIntoViewIfNeeded(); ok(await btnV.isVisible(), 'B : le bouton « Réserver » reste atteignable par défilement interne');
  await p.keyboard.press('Escape'); ok(await p.locator('[role=dialog]').count() === 0, 'B : Échap ferme la feuille');
  ok(await p.evaluate(() => document.activeElement.getAttribute('data-action') === 'ouvrir-feuille'), 'B : le focus revient au bouton d’ouverture');
  ok(await p.evaluate(() => !document.querySelector('#app').hasAttribute('inert') && !document.documentElement.classList.contains('fige')), 'B : inertie et verrou retirés à la fermeture');
  await bouton.click(); await p.fill('.dlg [name=prenom]', 'Garde'); await p.keyboard.press('Escape'); await bouton.click(); ok(await p.inputValue('.dlg [name=prenom]') === 'Garde', 'B : saisies conservées après fermeture/réouverture');
  await p.keyboard.press('Escape');
  // clic sur le voile ferme aussi
  await bouton.click(); await p.mouse.click(5, 5); ok(await p.locator('[role=dialog]').count() === 0, 'B : clic sur le fond ferme la feuille');
  // barre persistante
  await p.goto(BASE + 'beauty.html?form=b#/produit/kaly'); await p.reload(); const pos = async () => p.evaluate(() => { const r = document.querySelector('#barre-reserver').getBoundingClientRect(); return { bas: Math.round(innerHeight - r.bottom), h: Math.round(r.height) }; });
  const p0 = await pos(); await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); const p1 = await pos(); ok(p0.bas === 0 && p1.bas === 0, 'B : barre réellement persistante (collée au bas avant et après défilement)', JSON.stringify([p0, p1])); ok(p0.h <= 120, 'B : hauteur de la barre à 360 px', p0.h + ' px');
  // focus non masqué par la barre : tab jusqu'aux liens du pied
  await p.evaluate(() => window.scrollTo(0, 0)); let masque = 0; for (let i = 0; i < 30; i++) { await p.keyboard.press('Tab'); masque += await p.evaluate(() => { const e = document.activeElement; if (!e || e === document.body) return 0; const r = e.getBoundingClientRect(), br = document.querySelector('#barre-reserver').getBoundingClientRect(); return (r.bottom > br.top && r.top < br.bottom && e.id !== '' && !e.closest('#barre-reserver')) ? 1 : 0; }); }
  ok(masque === 0, 'B : aucun élément focalisé masqué par la barre persistante (30 Tab)', masque + ' masqués');
  // zoom 200 % et espacement du texte à 320 px
  for (const [u, nom] of [['beauty.html?form=a#/produit/kaly', 'BEAUTY fiche A'], ['beauty.html?acc=c2#/', 'BEAUTY C2'], ['beauty.html#/confirmation/' + R0, 'BEAUTY confirmation'], ['equipe.html#/resa/' + R0, 'ÉQUIPE fiche'], ['workshop.html#/finance', 'WORKSHOP finance'], ['affilies.html#/ventes', 'AFFILIÉS ventes']]) {
    await p.setViewportSize({ width: 320, height: 640 }); await p.goto(BASE + u); await p.reload();
    await p.addStyleTag({ content: 'html{font-size:200% !important} *{line-height:1.5 !important;letter-spacing:.12em !important;word-spacing:.16em !important} p{margin-bottom:2em !important}' });
    const o = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); const cul = o > 1 ? await p.evaluate(() => [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1 && !e.closest('.scroll-x')).slice(0, 4).map(e => e.tagName + '.' + e.className + ':' + (e.textContent || '').trim().slice(0, 25))) : []; ok(o <= 1, 'zoom 200 % + espacement du texte (320 px) : pas de défilement horizontal — ' + nom, o + ' px ' + cul.join(' | '));
  }
  // noms accessibles distincts pour les actions répétées
  const dup = []; for (const [u, nom] of [['beauty.html?acc=c2#/', 'C2'], ['equipe.html#/commandes', 'équipe liste'], ['workshop.html#/produits', 'produits'], ['workshop.html#/finance', 'finance'], ['workshop.html#/affilies', 'affiliés']]) {
    await p.setViewportSize({ width: 390, height: 800 }); await p.goto(BASE + u); await p.reload(); const d = await p.evaluate(() => { const c = {}; document.querySelectorAll('main a[href], main button, main [role=button]').forEach(e => { const n = (e.getAttribute('aria-label') || e.textContent).trim().replace(/\s+/g, ' '); if (n) c[n] = (c[n] || 0) + 1; }); return Object.entries(c).filter(([n, k]) => k > 1 && !/^(Réserver à nouveau|Fermer)$/.test(n)).map(([n, k]) => n + ' ×' + k); }); if (d.length) dup.push(nom + ': ' + d.join(', '));
  }
  ok(dup.length === 0, 'actions répétées : noms accessibles distincts', dup.join(' | '));
  // erreurs de formulaire accessibles
  await p.setViewportSize({ width: 390, height: 800 }); await p.goto(BASE + 'beauty.html?form=a#/produit/kaly'); await p.reload(); await p.click('form[data-submit=reserver] button[type=submit]');
  const e1 = await p.evaluate(() => ({ role: document.querySelector('#resume-erreurs').getAttribute('role'), foc: document.activeElement.id, inv: document.querySelectorAll('[aria-invalid=true]').length, desc: [...document.querySelectorAll('[aria-invalid=true]')].every(i => i.getAttribute('aria-describedby') && document.getElementById(i.getAttribute('aria-describedby').split(' ').pop()))}));
  ok(e1.role === 'alert' && e1.foc === 'resume-erreurs' && e1.inv >= 3 && e1.desc, 'erreurs accessibles : résumé alerte, focus, aria-invalid + aria-describedby liés', JSON.stringify(e1));
  // clavier seul : réservation complète formulaire A
  await p.evaluate(() => { sessionStorage.clear(); NX.reinit(); }); await p.goto(BASE + 'beauty.html?form=a#/produit/kaly'); await p.reload(); await p.locator('[name=prenom]').focus(); await p.keyboard.type('Clavier'); await p.keyboard.press('Tab'); await p.keyboard.type('Seul'); await p.keyboard.press('Tab'); await p.keyboard.type('6 80 00 00 00'); await p.keyboard.press('Tab'); await p.keyboard.press('Tab'); await p.keyboard.type('Bonapriso'); await p.keyboard.press('Enter'); await p.waitForTimeout(200);
  ok(await p.locator('#ref-resa').count() === 1, 'clavier seul : réservation terminée (formulaire A, validation par Entrée)');
  // réduction de mouvement
  await p.emulateMedia({ reducedMotion: 'reduce' }); ok(await p.evaluate(() => getComputedStyle(document.body).scrollBehavior !== 'smooth'), 'prefers-reduced-motion respecté');
  ok(errs.length === 0, 'aucune erreur JavaScript pendant les contrôles', errs.slice(0, 2).join('|'));
  await b.close();
  console.log('TOTAL', R.length, 'ÉCHECS', R.filter(r => !r.ok).length); fs.writeFileSync(process.env.SORTIE || '/tmp/technique.json', JSON.stringify(R, null, 1)); process.exit(R.some(r => !r.ok) ? 1 : 0);
})();
