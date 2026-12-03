// Non-régression des constats de la revue D2 (accessibilité et interactions).
const { chromium } = require('playwright');
const path = require('path');
const BASE = 'file://' + path.resolve(__dirname, '../prototype') + '/';
const R = []; const ok = (c, l) => { R.push({ test: l, ok: !!c }); if (!c) console.log('  ✗', l); };
(async () => {
  const b = await chromium.launch();
  const page = async (w = 360, h = 740) => { const p = await (await b.newContext({ viewport: { width: w, height: h } })).newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(String(e))); return p; };
  let p = await page();
  // B1 : Retour ferme la feuille
  await p.goto(BASE + 'beauty.html'); await p.evaluate(() => NX.reinit());
  await p.goto(BASE + 'beauty.html?form=b#/'); await p.click('a[href="#/produit/kaly"] >> nth=0'); await p.waitForTimeout(100);
  await p.click('[data-action="ouvrir-feuille"]'); ok(await p.locator('[role=dialog]').count() === 1, 'B : feuille ouverte');
  await p.goBack(); await p.waitForTimeout(150);
  ok(await p.locator('[role=dialog]').count() === 0, 'B1 : Retour ferme la feuille');
  ok(await p.evaluate(() => !document.getElementById('app').hasAttribute('inert')), 'B1 : fond non inerte après Retour');
  // B2 : barre persistante lisible
  await p.goto(BASE + 'beauty.html?form=b#/produit/kaly'); await p.reload();
  for (const w of [320, 390, 768]) { await p.setViewportSize({ width: w, height: 740 }); ok(await p.evaluate(() => document.querySelector('.barre-fixe .info-barre').getBoundingClientRect().width) >= 80, 'B2 : nom/prix visibles dans la barre à ' + w + ' px'); }
  // I1 : lien d'évitement conserve la route
  await p.setViewportSize({ width: 390, height: 844 }); await p.goto(BASE + 'beauty.html?form=a#/produit/kaly'); await p.reload();
  await p.focus('a.evitement'); await p.keyboard.press('Enter'); await p.waitForTimeout(100);
  ok((await p.evaluate(() => location.hash)).includes('produit/kaly'), 'I1 : le lien d’évitement garde la route');
  ok(await p.evaluate(() => document.activeElement.id) === 'vue', 'I1 : focus placé sur le contenu');
  await p.goto(BASE + 'beauty.html'); await p.reload(); ok(await p.evaluate(() => document.activeElement.tagName) !== 'H1', 'I1 : le premier Tab n’est pas déjà passé le lien d’évitement');
  // I4 : radios, focus sur la radio cochée
  await p.goto(BASE + 'beauty.html?form=a#/produit/kaly'); await p.reload();
  await p.focus('input[name=ville][value=Douala]'); await p.keyboard.press('ArrowDown'); await p.waitForTimeout(100);
  ok(await p.evaluate(() => document.activeElement.name === 'ville' && document.activeElement.checked), 'I4 : le focus suit la radio cochée');
  // I7 : erreur retirée à la saisie
  await p.click('form[data-submit="reserver"] button[type=submit]'); await p.fill('[name=prenom]', 'Awa');
  ok(await p.evaluate(() => !document.querySelector('[name=prenom]').hasAttribute('aria-invalid')), 'I7 : l’erreur du champ corrigé disparaît');
  // M9 : produit inconnu
  await p.goto(BASE + 'beauty.html#/reserver/inconnu'); await p.reload(); ok((await p.textContent('#vue')).includes('Produit introuvable') && p.errs.length === 0, 'M9 : produit inconnu sans plantage');
  // I2 : focus conservé après action du simulateur ; saisie conservée
  p = await page(1280, 900); await p.goto(BASE + 'workshop.html'); await p.evaluate(() => NX.reinit()); await p.reload();
  await p.click('#sim summary'); await p.focus('select[data-cle="sim.reseau"]'); await p.selectOption('select[data-cle="sim.reseau"]', 'coupe'); await p.waitForTimeout(100);
  ok(await p.evaluate(() => document.activeElement.getAttribute('data-cle')) === 'sim.reseau', 'I2 : le focus reste sur le sélecteur du simulateur');
  await p.click('[data-action="sim-avance"][data-min="30"]'); await p.waitForTimeout(100);
  ok(await p.evaluate(() => document.activeElement.getAttribute('data-min')) === '30', 'I2 : le focus reste sur le bouton de temps');
  // I5 : Refuser sans motif : erreur dans la feuille
  await p.evaluate(() => { NX.db.retraits.unshift({ id: 'RET-T', affilieId: 'A-017', montant: 500, devise: 'XAF', etat: 'demandé', histoire: [{ t: 0, e: 'Demandé' }], numero: 'x' }); NX.sauver(); sessionStorage.setItem('nx-user-workshop', 'u-samuel'); });
  await p.goto(BASE + 'workshop.html#/finance'); await p.reload(); await p.click('[data-action="refuser"]'); await p.click('form[data-submit="refuser-ok"] button[type=submit]');
  ok((await p.textContent('#rf-err')).includes('Erreur') && await p.evaluate(() => document.activeElement.id) === 'rf-err', 'I5 : erreur visible et focalisée dans la feuille');
  ok(p.errs.length === 0, 'aucune erreur JavaScript');
  await b.close(); const ko = R.filter(r => !r.ok); console.log('INTERACTIONS', R.length, 'ÉCHECS', ko.length); process.exit(ko.length ? 1 : 0);
})();
