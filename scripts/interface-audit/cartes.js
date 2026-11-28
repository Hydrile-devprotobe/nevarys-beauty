// D09 — cartes cadeaux : achat (paiement simulé), activation, ajout au compte, utilisation partielle, WORKSHOP (base jetable).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const t = Date.now();
const email = `carte-${t}@example.com`;
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const codeOtp = () => { const o = execSync('uv run python manage.py nevarys_taches --une-fois 2>&1', { env, encoding: 'utf8' }); const m = [...o.matchAll(/Votre code NÉVARYS : (\d{6})/g)]; return m[m.length - 1][1]; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
async function workshop(b, largeur = 1440, mail = 'direction@nevarys.test') {
  const c = await b.newContext({ viewport: { width: largeur, height: 900 } }); const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', mail); await p.fill('input[name=password]', MDP);
  await nav(p, p.click('button[type=submit]')); return [c, p];
}
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  const cb = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await cb.newPage(); p.on('pageerror', e => erreurs.push(String(e)));
  // 1. Catalogue, personnalisation, achat et paiement simulé
  await p.goto(B + '/cartes-cadeaux/');
  ok('catalogue : six montants de recette', (await p.locator('.grille-recompenses li').count()) === 6);
  ok('catalogue : réserve juridique visible', /sous réserve de validation juridique/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d09-catalogue-390.png`, fullPage: true });
  await p.goto(B + '/cartes-cadeaux/25000/');
  await p.fill('#id_destinataire_nom', 'Binta'); await p.fill('#id_message', 'Joyeux anniversaire !');
  await p.fill('#id_nom', 'Aïcha Ngono'); await p.fill('#id_email', email); await p.fill('#id_telephone', '699000000'); await p.locator('label', { hasText: 'MTN' }).first().click().catch(() => {});
  await p.screenshot({ path: `${CAPT}/d09-personnaliser-390.png`, fullPage: true });
  await p.check('#id_cgv');
  await nav(p, p.getByRole('button', { name: 'Payer par Mobile Money' }).click());
  ok('achat : redirigé vers le paiement hébergé (simulé en recette)', /paiement-simule/.test(p.url()));
  await nav(p, p.click('button[value=autoriser]'));
  await p.waitForLoadState('load');
  const lien = p.url();
  const suiviTexte = async () => (await p.textContent('main')).replace(/\s+/g, ' ');
  if (!/\/suivi\//.test(lien)) await p.goBack().catch(() => {});
  ok('suivi : carte active, code affiché une fois', /Votre carte cadeau/.test(await suiviTexte()) && /[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}/.test(await suiviTexte()));
  const code = (await suiviTexte()).match(/[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}/)[0];
  await p.screenshot({ path: `${CAPT}/d09-suivi-carte-390.png`, fullPage: true });
  // 2. Compte, ajout par code, historique
  await p.goto(B + '/compte/inscription/');
  await p.fill('#id_email', email); await p.fill('#id_mot_de_passe', MDP); await p.check('#id_cgv');
  await nav(p, p.click('main form button[type=submit]')); await p.fill('#id_code', codeOtp()); await nav(p, p.click('main form button[type=submit]'));
  await p.goto(B + '/compte/cartes-cadeaux/'); await p.fill('#code', code); await nav(p, p.getByRole('button', { name: 'Ajouter à mon compte' }).click());
  ok('mes cartes : carte ajoutée avec solde', /25\s?000/.test(await suiviTexte()));
  await p.screenshot({ path: `${CAPT}/d09-mes-cartes-390.png`, fullPage: true });
  await p.getByRole('link', { name: /^CC-/ }).first().click(); await p.waitForLoadState('load');
  ok('fiche carte : historique et code masqué ou à noter', /Historique/.test(await suiviTexte()));
  await p.screenshot({ path: `${CAPT}/d09-carte-390.png`, fullPage: true });
  // 3. Utilisation partielle au panier
  await p.goto(B + '/boutique/'); await p.locator('main a[href^="/produit/"]').first().click(); await p.waitForLoadState('load');
  await nav(p, p.locator('.form-achat button[type=submit]').first().click()).catch(() => {});
  await p.goto(B + '/panier/'); await p.fill('#code-carte', code.toLowerCase()); await nav(p, p.getByRole('button', { name: 'Utiliser la carte' }).click());
  ok('panier : carte appliquée, montant déduit', /appliquée/.test(await suiviTexte()) && /jusqu’à/.test(await suiviTexte()));
  await p.screenshot({ path: `${CAPT}/d09-panier-carte-390.png`, fullPage: true });
  await p.goto(B + '/commande/');
  ok('commande : ligne carte cadeau et total net', /Carte cadeau/.test(await suiviTexte()));
  await p.screenshot({ path: `${CAPT}/d09-commande-carte-390.png`, fullPage: true });
  // 4. WORKSHOP
  const [cd, d] = await workshop(b); d.on('pageerror', e => erreurs.push(String(e)));
  await d.goto(W + '/cartes-cadeaux/'); ok('WORKSHOP : liste, code jamais affiché', /CC-/.test(await d.textContent('main')) && !(await d.textContent('main')).includes(code));
  await d.screenshot({ path: `${CAPT}/d09-workshop-liste-1440.png`, fullPage: true });
  await d.goto(W + '/cartes-cadeaux/nouvelle/'); await d.fill('#id_montant', '10000'); await d.fill('#id_motif', 'Geste de recette'); await d.fill('#id_destinataire_nom', 'Invité');
  await d.getByRole('button', { name: 'Créer la carte' }).click(); await nav(d, d.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('création : code affiché une seule fois', /ne sera plus jamais affiché/.test(await d.textContent('main')) && /[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}/.test(await d.textContent('main')));
  await d.screenshot({ path: `${CAPT}/d09-workshop-code-1440.png`, fullPage: true });
  await d.getByRole('link', { name: /voir la fiche/ }).click(); await d.waitForLoadState('load');
  ok('fiche : code absent après la création', !/[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}/.test(await d.textContent('main')));
  await d.screenshot({ path: `${CAPT}/d09-workshop-fiche-1440.png`, fullPage: true });
  await d.goto(W + '/cartes-cadeaux/utilisations/'); await d.screenshot({ path: `${CAPT}/d09-workshop-utilisations-1440.png`, fullPage: true });
  const [cc, ca] = await workshop(b, 1440, 'catalogue@nevarys.test');
  ok('Catalogue : cartes cadeaux refusées (403)', (await ca.goto(W + '/cartes-cadeaux/')).status() === 403);
  // 5. Largeurs
  for (const l of [320, 360, 375, 390, 412, 430, 600, 768, 820, 1024, 1180, 1280, 1366, 1440, 1536, 1920]) {
    const c = await b.newContext({ viewport: { width: l, height: 900 } }); const r = await c.newPage();
    await r.goto(B + '/compte/connexion/'); await r.fill('#id_email', email); await r.fill('#id_mot_de_passe', MDP); await nav(r, r.click('main form button[type=submit]'));
    for (const chemin of ['/cartes-cadeaux/', '/cartes-cadeaux/25000/', '/compte/cartes-cadeaux/', '/panier/']) { await r.goto(B + chemin); await r.waitForLoadState('networkidle'); const x = await debordement(r); if (x > 1) ok(`BEAUTY ${chemin} ${l}px`, false, String(x)); }
    await c.close();
    const [cw, w] = await workshop(b, l);
    for (const chemin of ['/cartes-cadeaux/', '/cartes-cadeaux/nouvelle/', '/cartes-cadeaux/utilisations/']) { await w.goto(W + chemin); await w.waitForLoadState('networkidle'); const x = await debordement(w); if (x > 1) ok(`WORKSHOP ${chemin} ${l}px`, false, String(x)); }
    await cw.close();
  }
  ok('16 largeurs : aucun défilement horizontal signalé ci-dessus', process.exitCode !== 1);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
