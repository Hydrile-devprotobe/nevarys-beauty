// D17 — annulation, retour guidé, échange, remboursement, justificatif PDF, files WORKSHOP (base d'audit jetable uniquement).
const { chromium } = require('playwright');
const fs = require('fs');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
async function acheter(b, { payer }) {
  const c = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await c.newPage();
  await p.goto(B + '/produit/lattafa-hayaati/');
  await nav(p, p.click('form.form-achat button[type=submit]'));
  await p.goto(B + '/commande/');
  await p.locator('label.option', { hasText: 'Douala' }).click();
  await p.selectOption('#id_quartier', { index: 1 });
  await p.fill('#id_nom', 'Client Après-vente'); await p.fill('#id_telephone', '699000000'); await p.fill('#id_email', 'apres-vente@example.com');
  await p.locator('label.option', { hasText: 'MTN' }).click(); await p.check('#id_cgv');
  await nav(p, p.locator('.barre-achat button[type=submit]').click());
  if (payer) await nav(p, p.click('button[value=autoriser]'));
  else await p.goto(p.url().includes('paiement-simule') ? B + '/suivi/' : p.url());
  await p.waitForTimeout(300);
  return [c, p];
}
async function jetonDepuis(p) {
  if (/\/suivi\/[^/]+\/$/.test(p.url())) return p.url().match(/\/suivi\/([^/]+)\//)[1];
  return null;
}
async function connecter(b, email) {
  const c = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/');
  await p.fill('input[name=username]', email); await p.fill('input[name=password]', 'Prune-et-Or-2026!');
  await nav(p, p.click('button[type=submit]'));
  return [c, p];
}
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  // 1. Annulation d'une commande payée avant préparation
  let [c1, p1] = await acheter(b, { payer: true });
  p1.on('pageerror', e => erreurs.push(String(e)));
  const jeton1 = await jetonDepuis(p1);
  ok('commande payée : page de suivi atteinte', !!jeton1 && /Paiement confirmé/.test(await p1.textContent('main')));
  const ref1 = (await p1.textContent('.surtitre')).match(/NV-[A-Z0-9]+/)[0];
  ok('suivi : actions disponibles avant préparation (annuler, justificatif), pas de retour', await p1.getByRole('link', { name: 'Annuler la commande' }).count() === 1 && await p1.getByRole('link', { name: 'Justificatif (PDF)' }).count() === 1 && await p1.getByRole('link', { name: 'Retourner un article' }).count() === 0);
  const [dl] = await Promise.all([p1.waitForEvent('download'), p1.getByRole('link', { name: 'Justificatif (PDF)' }).click()]);
  const chemin = await dl.path();
  const octets = fs.readFileSync(chemin);
  ok('justificatif PDF téléchargé : en-tête %PDF et mention provisoire', octets.slice(0, 5).toString() === '%PDF-' && octets.includes('NE VAUT PAS FACTURE FISCALE') && octets.length > 1000, `${octets.length} octets`);
  await p1.getByRole('link', { name: 'Annuler la commande' }).click(); await p1.waitForLoadState('load');
  ok('page d’annulation : remboursement manuel annoncé', /manuellement/.test(await p1.textContent('main')));
  await p1.screenshot({ path: `${CAPT}/d17-annuler-1440.png`, fullPage: true });
  let posts = 0; p1.on('request', r => { if (r.method() === 'POST') posts++; });
  await p1.locator('main form button[data-confirmer]').click();
  ok('annulation : dialogue de confirmation, aucun POST', await p1.locator('dialog.dialogue-confirmation[open]').count() === 1 && posts === 0);
  await p1.keyboard.press('Escape'); await p1.waitForTimeout(150);
  await p1.locator('main form button[data-confirmer]').click();
  await nav(p1, p1.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('annulation confirmée : suivi « Commande annulée » + remboursement à effectuer', /Commande annulée/.test(await p1.textContent('main')) && /Remboursement de .* à effectuer/.test(await p1.textContent('main')));
  ok('suivi annulé : plus d’annulation proposée', await p1.getByRole('link', { name: 'Annuler la commande' }).count() === 0);
  await p1.screenshot({ path: `${CAPT}/d17-suivi-annulee-1440.png`, fullPage: true });
  // WORKSHOP : file « Annulées »
  const [cw, w] = await connecter(b, 'direction@nevarys.test');
  await w.goto(W + '/commandes/?file=annulees');
  ok('WORKSHOP : la commande figure dans « Annulées »', (await w.textContent('main')).includes(ref1));
  await w.screenshot({ path: `${CAPT}/d17-annulees-1440.png`, fullPage: true });
  await w.goto(`${W}/commandes/${ref1}/`);
  ok('WORKSHOP : détail annulée avec remboursement à effectuer', /Commande annulée/.test(await w.textContent('main')) && /Remboursement à effectuer/.test(await w.textContent('main')));

  // 2. Annulation d'une commande non payée
  const [c2, p2] = await acheter(b, { payer: false });
  await p2.goto(B + '/suivi/');
  const lien = await p2.locator('a.lien-carte').first().getAttribute('href');
  await p2.goto(B + lien);
  ok('commande impayée : suivi « en attente » avec annulation proposée', /attente/i.test(await p2.textContent('main')) && await p2.getByRole('link', { name: 'Annuler la commande' }).count() === 1);
  await p2.getByRole('link', { name: 'Annuler la commande' }).click(); await p2.waitForLoadState('load');
  ok('annulation impayée : aucun paiement prélevé annoncé', /Aucun paiement n’a été prélevé/.test(await p2.textContent('main')));
  await p2.locator('main form button[data-confirmer]').click();
  await nav(p2, p2.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('commande impayée annulée', /Commande annulée/.test(await p2.textContent('main')));

  // 3. Retour guidé, échange, remboursement après livraison
  const [c3, p3] = await acheter(b, { payer: true });
  const jeton3 = await jetonDepuis(p3);
  const ref3 = (await p3.textContent('.surtitre')).match(/NV-[A-Z0-9]+/)[0];
  const [cl, l] = await connecter(b, 'logistique@nevarys.test');
  await l.goto(`${W}/commandes/${ref3}/`);
  await nav(l, l.locator('button[name=action][value=preparer]').click());
  await l.fill('#id_exp-transporteur', 'Transporteur de recette');
  await nav(l, l.locator('button[name=action][value=expedier]').click());
  await nav(l, l.locator('button[name=action][value=livrer]').click());
  await p3.goto(`${B}/suivi/${jeton3}/`);
  ok('livrée : retour, échange, remboursement proposés, annulation retirée', await p3.getByRole('link', { name: 'Retourner un article' }).count() === 1 && await p3.getByRole('link', { name: 'Échanger un article' }).count() === 1 && await p3.getByRole('link', { name: 'Demander un remboursement' }).count() === 1 && await p3.getByRole('link', { name: 'Annuler la commande' }).count() === 0);
  await p3.getByRole('link', { name: 'Retourner un article' }).click(); await p3.waitForLoadState('load');
  ok('retour guidé : 4 étapes affichées', (await p3.locator('ol.etapes li').count()) === 4);
  await nav(p3, p3.click('main form button[type=submit]'));
  ok('retour sans article ni motif refusé', /Choisissez au moins un article|Indiquez le motif|Quantité invalide/.test(await p3.textContent('main')));
  await p3.screenshot({ path: `${CAPT}/d17-retour-1440.png`, fullPage: true });
  await p3.fill('input[name^="quantite-"]', '1');
  await p3.selectOption('select[name^="motif-"]', 'defaut');
  await p3.fill('#id_message', 'Flacon abîmé à la livraison');
  await nav(p3, p3.click('main form button[type=submit]'));
  ok('retour déposé : numéro SAV et état visibles sur le suivi', /SAV-[A-Z0-9]+/.test(await p3.textContent('main')) && /Retour d’un article|Retour d'un article/.test(await p3.textContent('main')));
  await p3.getByRole('link', { name: 'Échanger un article' }).click(); await p3.waitForLoadState('load');
  ok('échange : explication retour puis nouvelle commande', /retour puis nouvelle commande/.test(await p3.textContent('main')));
  await p3.goto(`${B}/suivi/${jeton3}/remboursement/`);
  await p3.fill('#id_message', 'Je souhaite être remboursé');
  await nav(p3, p3.click('main form button[type=submit]'));
  ok('demande de remboursement déposée', /Demande de remboursement/.test(await p3.textContent('main')));
  // WORKSHOP : files SAV
  await w.goto(W + '/sav/');
  ok('WORKSHOP : onglets Retours / Échanges / Remboursements / Réclamations', await w.locator('nav.onglets[aria-label="File de demandes"] a').count() === 5);
  await w.goto(W + '/sav/?file=retours');
  ok('WORKSHOP : file Retours contient la demande', /SAV-/.test(await w.textContent('tbody')));
  await w.screenshot({ path: `${CAPT}/d17-sav-retours-1440.png`, fullPage: true });
  await w.locator('tbody a').first().click(); await w.waitForLoadState('load');
  ok('WORKSHOP : détail SAV avec motif', /motif : defaut/.test(await w.textContent('main')));
  await w.selectOption('#s-statut', 'en_cours'); await w.fill('#s-res', 'Nous vous contactons demain.');
  await nav(w, w.locator('button[name=action][value=statut]').click());
  await p3.goto(`${B}/suivi/${jeton3}/`);
  ok('client : statut mis à jour et réponse de l’équipe visibles', /En cours de traitement/.test(await p3.textContent('main')));

  // 4. Captures responsives
  for (const l2 of [320, 768, 1440]) {
    const c = await b.newContext({ viewport: { width: l2, height: 900 } });
    const q = await c.newPage();
    for (const [nom, chemin] of [['suivi', `/suivi/${jeton3}/`], ['retour', `/suivi/${jeton3}/retour/echange/`], ['remboursement', `/suivi/${jeton3}/remboursement/`], ['suivi-annulee', `/suivi/${jeton1}/`]]) {
      await q.goto(B + chemin); await q.waitForLoadState('networkidle');
      ok(`${nom} ${l2}px : pas de défilement horizontal`, (await debordement(q)) <= 1, String(await debordement(q)));
      if (l2 !== 1440) await q.screenshot({ path: `${CAPT}/d17-${nom}-${l2}.png`, fullPage: true });
    }
    await c.close();
  }
  // 5. Droits : Catalogue ne peut pas annuler ; jeton invalide
  const [cc, k] = await connecter(b, 'catalogue@nevarys.test');
  ok('Catalogue : détail commande refusé (403)', (await k.goto(`${W}/commandes/${ref3}/`)).status() === 403);
  const anon = await b.newPage();
  ok('jeton invalide : 404 sur annulation et justificatif', (await anon.goto(B + '/suivi/jeton-bidon/annuler/')).status() === 404 && (await anon.goto(B + '/suivi/jeton-bidon/justificatif.pdf')).status() === 404);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
