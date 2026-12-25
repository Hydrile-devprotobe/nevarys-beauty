// E02 partie 02 — états vides, d'erreur, de chargement et de confirmation, dans les deux thèmes, à 390 et 1280 px.
// Aucune écriture durable : adresses inexistantes pour les erreurs de connexion, ajout au sac limité à la session.
// Relève axe-core, débordement et erreurs de page, et enregistre une image par état.
// Usage : AXE=<axe.min.js> node scripts/e02/visuel/etats.js <dossier>
const { chromium } = require('playwright'); const fs = require('fs');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');
const AXE = fs.readFileSync(process.env.AXE || require.resolve('axe-core/axe.min.js'), 'utf8');
const envoyer = async (p, champs) => { for (const [n, v] of champs) await p.fill(`main form input[name=${n}]`, v);
  await Promise.all([p.waitForNavigation(), p.click('main form button[type=submit]')]); };
const ETATS = [
  ['recherche-vide', 'anonyme', BEAUTY + '/recherche/?q=zzqx-introuvable'],
  ['sac-vide', 'anonyme', BEAUTY + '/boutique/', (p) => p.locator('a[data-nb=sac]:visible').first().click()],
  ['commande-vide', 'anonyme', BEAUTY + '/commande/'],
  ['page-absente', 'anonyme', BEAUTY + '/page-qui-n-existe-pas/'],
  ['connexion-client-erreur', 'anonyme', BEAUTY + '/compte/connexion/', (p) => envoyer(p, [['email', 'personne@exemple.invalid'], ['mot_de_passe', 'mauvais-mot-de-passe']])],
  ['connexion-affilie-erreur', 'anonyme', BEAUTY + '/affilies/connexion/', (p) => envoyer(p, [['email', 'personne@exemple.invalid'], ['mot_de_passe', 'mauvais-mot-de-passe']])],
  ['connexion-equipe-erreur', 'anonyme', WORKSHOP + '/comptes/connexion/', (p) => envoyer(p, [['username', 'personne@exemple.invalid'], ['password', 'mauvais-mot-de-passe']])],
  ['ajout-au-sac', 'anonyme', BEAUTY + '/produit/lattafa-hayaati/', async (p) => { await p.click('.nb-achat .nb-fiche__ajouter'); await p.locator('#nb-sac[open] .nb-ligne').first().waitFor(); }],
  ['chargement-boutique', 'anonyme', BEAUTY + '/boutique/', null, /\.(webp|avif|jpe?g)(\?|$)|\/media\//],
  ['catalogue-filtre-vide', 'ws', WORKSHOP + '/catalogue/?q=zzqx-introuvable'],
  ['commandes-filtre-vide', 'ws', WORKSHOP + '/commandes/?q=zzqx-introuvable'],
  ['stock-filtre-vide', 'ws', WORKSHOP + '/stock/?q=zzqx-introuvable'],
];
(async () => { const dos = process.argv[2]; fs.mkdirSync(dos, { recursive: true }); const b = await chromium.launch(); const S = {}; const lignes = []; let ko = 0;
  for (const [nom, profil, url, action, retenir] of ETATS) { if (!(profil in S)) S[profil] = await etat(b, profil);
    for (const theme of ['imperial', 'quiet']) for (const w of [390, 1280]) {
      const c = await b.newContext({ viewport: { width: w, height: 844 }, storageState: S[profil], reducedMotion: 'reduce', bypassCSP: true });
      if (theme === 'quiet') await c.addCookies([{ name: 'nv_theme', value: 'quiet', url: new URL(url).origin }]);
      const p = await c.newPage(); const erreurs = []; p.on('pageerror', (e) => erreurs.push(e.message.slice(0, 80)));
      // État de chargement : les images ne répondent jamais, la page montre ses emplacements d'attente.
      if (retenir) await p.route(retenir, () => {});
      let http = 0, note = '';
      try { const r = await p.goto(url, { waitUntil: retenir ? 'domcontentloaded' : 'load' }); http = r.status(); if (action) await action(p); await p.waitForTimeout(500); }
      catch (e) { note = e.message.split('\n')[0].slice(0, 100); }
      await p.evaluate(AXE);
      const r = await p.evaluate(async () => ({ axe: (await window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] })).violations.map((v) => `${v.id}×${v.nodes.length}`),
        deb: document.documentElement.scrollWidth - document.documentElement.clientWidth, theme: document.querySelector('[data-nv-feuille=quiet]')?.media === 'not all' ? 'imperial' : 'quiet' }));
      await p.screenshot({ path: `${dos}/${nom}_${theme}_${w}.png`, animations: 'disabled' });
      const mauvais = !!note || r.theme !== theme || r.axe.length || r.deb > 1 || erreurs.length; if (mauvais) ko++;
      lignes.push(`${mauvais ? 'KO' : 'ok'} ${nom} ${theme} ${w} http=${http} actif=${r.theme} axe=${r.axe.join(',') || 0} déb=${r.deb} erreurs=${erreurs.length} ${note}`);
      await c.close(); } }
  console.log(lignes.join('\n')); console.log(`${lignes.length} relevés, ${ko} à revoir`); await b.close(); process.exitCode = ko ? 1 : 0; })();
