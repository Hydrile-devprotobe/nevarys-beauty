// Agrandissement du texte à 200 % (WCAG 1.4.4) et reflow à 400 % de zoom (≈ 320 px CSS) : aucune perte de contenu ni
// défilement horizontal. Usage : node agrandissement.js fixtures_v7.json
const { chromium } = require('playwright');
const fs = require('fs');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const F7 = JSON.parse(fs.readFileSync(process.argv[2] || 'var/responsive/fixtures_v7.json', 'utf8'));
const PAGES = [
  ['beauty', B + '/'], ['beauty', B + '/boutique/'], ['beauty', B + '/panier/'], ['beauty', B + '/commande/'], ['beauty', B + '/promotions/'],
  ['beauty', B + '/cartes-cadeaux/25000/'], ['beauty', B + '/conseils/' + F7.article + '/'], ['beauty', B + '/faq/'], ['beauty', B + '/legal/cookies/'], ['beauty', B + '/contact/'],
  ['client', B + '/compte/fidelite/'], ['client', B + '/compte/parrainage/'], ['client', B + '/compte/messagerie/' + F7.conversation + '/'], ['client', B + '/compte/notifications/'],
  ['ws', W + '/analytics/'], ['ws', W + '/supervision/'], ['ws', W + '/inventaire/'], ['ws', W + '/contenus/nouveau/'], ['ws', W + '/fidelite/regles/'], ['ws', W + '/cartes-cadeaux/'],
];
const VUES = [[390, 844, 2.0, 'texte 200 % smartphone'], [1280, 720, 2.0, 'texte 200 % ordinateur'], [320, 568, 2.0, 'texte 200 % + 320 px (reflow 400 %)'], [1280, 720, 0, 'zoom 400 % (320 px CSS)']];
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const etats = {};
  for (const [nom, base, champs] of [['ws', W, null], ['client', B, 'client']]) {
    const c = await b.newContext(); const p = await c.newPage();
    if (nom === 'ws') { await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', 'Prune-et-Or-2026!'); await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]); }
    else { await p.goto(B + '/compte/connexion/'); await p.fill('#id_email', 'audit-client@example.com'); await p.fill('#id_mot_de_passe', 'Prune-et-Or-2026!'); await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]); }
    etats[nom] = await c.storageState(); await c.close();
  }
  let echecs = 0, mesures = 0;
  for (const [ctxNom, url] of PAGES) for (const [w, h, echelle, libelle] of VUES) {
    const largeur = echelle === 0 ? 320 : w;
    const c = await b.newContext({ viewport: { width: largeur, height: h }, storageState: etats[ctxNom] }); const p = await c.newPage();
    await p.goto(url, { waitUntil: 'load' });
    if (echelle) await p.evaluate(e => { document.documentElement.style.fontSize = (e * 100) + '%'; }, echelle);
    await p.waitForTimeout(100);
    const m = await p.evaluate(() => ({ doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, h1: !!document.querySelector('h1') }));
    mesures++;
    if (m.doc > 1) { echecs++; console.log(`ÉCHEC ${libelle} ${url.replace(/^https?:\/\/[^/]+/, '')} : défilement horizontal ${m.doc}px`); }
    await c.close();
  }
  console.log(`${mesures} mesures, ${echecs} échec(s)`);
  await b.close();
  process.exitCode = echecs ? 1 : 0;
})();
