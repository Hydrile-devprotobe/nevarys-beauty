// Recette navigateur À TRAVERS Caddy (HTTPS) : achat invité web complet avec
// le prestataire simulé, accessibilité (axe), clavier, accès WORKSHOP.
// Prérequis : Playwright et axe-core (npm i playwright axe-core), pile de recette.
//   HOTE=boutique.<recette> ATELIER=atelier.<recette> node deploy/recette/navigateur.js [captures]
const { chromium } = require('playwright');
const fs = require('fs');
const axe = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const HOTE = process.env.HOTE || 'boutique.ci.nevarys.cm';
const ATELIER = process.env.ATELIER || 'atelier.ci.nevarys.cm';
const out = process.argv[2] || '.';
const bilan = [];
const note = (ok, texte) => { bilan.push(ok); console.log(`${ok ? 'OK   ' : 'ÉCHEC'} ${texte}`); };

(async () => {
  const b = await chromium.launch({ args: [`--host-resolver-rules=MAP ${HOTE} 127.0.0.1, MAP ${ATELIER} 127.0.0.1`, '--no-proxy-server'] });
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, ignoreHTTPSErrors: true, locale: 'fr-FR', bypassCSP: true }); // injection d'axe seulement
  const p = await ctx.newPage();
  const erreurs = [];
  p.on('pageerror', e => erreurs.push(e.message));
  async function audit(nom) {
    await p.addScriptTag({ content: axe });
    const v = await p.evaluate(async () => (await axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa'] })).violations.map(x => x.id));
    note(v.length === 0, `axe ${nom} : ${v.length ? v.join(', ') : '0 violation'}`);
  }

  // Clavier : lien d'évitement en premier, focus visible, ajout au panier au clavier.
  await p.goto(`https://${HOTE}/`);
  await p.keyboard.press('Tab');
  const premier = await p.evaluate(() => ({ texte: document.activeElement.textContent.trim(), contour: getComputedStyle(document.activeElement).outlineStyle }));
  note(/contenu/i.test(premier.texte), `clavier : premier arrêt « ${premier.texte} »`);
  await audit('accueil');
  await p.goto(`https://${HOTE}/boutique/`); await audit('boutique');
  await p.locator('a[href^="/produit/"]').first().click();
  await p.waitForLoadState();
  await audit('fiche');
  const ajout = p.getByRole('button', { name: /Ajouter au panier/ });
  let essais = 0;
  while (essais++ < 60 && !(await ajout.evaluate(el => el === document.activeElement).catch(() => false))) await p.keyboard.press('Tab');
  note(essais < 60, `clavier : « Ajouter au panier » atteint en ${essais} tabulations`);
  await Promise.all([p.waitForNavigation(), p.keyboard.press('Enter')]); // ajout au panier au clavier

  // Achat invité complet, prestataire simulé.
  await p.goto(`https://${HOTE}/panier/`); await audit('panier');
  await p.getByRole('link', { name: /Continuer vers la livraison/ }).click();
  await p.waitForLoadState();
  await p.locator('input[name="zone"]').first().check();
  const quartier = p.locator('[name="quartier"]');
  if (await quartier.evaluate(el => el.tagName) === 'SELECT') await quartier.selectOption({ index: 1 });
  else await quartier.fill('Akwa');
  await p.getByLabel('Nom complet').fill('Recette Navigateur');
  await p.getByLabel(/Téléphone/).fill('699000000');
  await p.getByLabel(/E-mail/).fill('recette@example.com');
  await p.locator('input[name="operateur"]').first().check();
  await p.locator('input[name="cgv"]').check();
  await audit('livraison et paiement');
  await p.getByRole('button', { name: 'Payer par Mobile Money' }).click();
  await p.waitForLoadState();
  note(/paiement-simule/.test(p.url()), 'redirection vers la page du prestataire (simulé)');
  await p.getByRole('button', { name: 'Autoriser le paiement' }).click();
  await p.waitForLoadState();
  const confirme = await p.getByText('Paiement confirmé').count();
  note(confirme > 0, `suivi après retour : ${confirme ? 'Paiement confirmé' : await p.locator('h1, h2').first().textContent()}`);
  note(!/\?.*(jeton|token)/.test(p.url()), 'aucun jeton en paramètre d’URL');
  await audit('suivi');
  await p.screenshot({ path: `${out}/recette-suivi.png`, fullPage: true });

  // WORKSHOP : accès limité.
  const r1 = await p.goto(`https://${ATELIER}/`);
  note(/\/comptes\/connexion\//.test(p.url()) && r1.status() === 200, 'WORKSHOP anonyme : renvoi vers la connexion');
  const r2 = await p.goto(`https://${ATELIER}/commandes/`);
  note(/\/comptes\/connexion\//.test(p.url()), 'WORKSHOP commandes : connexion exigée');
  const r3 = await p.goto(`https://${HOTE}/admin/`);
  note(r3.status() === 404, 'BEAUTY /admin/ : 404');
  note(erreurs.length === 0, `erreurs JavaScript : ${erreurs.length || 'aucune'}`);
  await b.close();
  process.exit(bilan.every(Boolean) ? 0 : 1);
})().catch(e => { console.error('ÉCHEC', e.message); process.exit(1); });
