// D04 — favoris, recommandations, assistant inactif, dans Chromium (base d'audit jetable uniquement).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const B = 'http://beauty.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const email = `fav-${Date.now()}@example.com`;
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const code = () => { const o = execSync('uv run python manage.py nevarys_taches --une-fois 2>&1', { env, encoding: 'utf8' }); const m = [...o.matchAll(/Votre code NÉVARYS : (\d{6})/g)]; return m[m.length - 1][1]; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage();
  const erreurs = []; p.on('pageerror', e => erreurs.push(String(e)));
  // Visiteur : le cœur invite à se connecter
  await p.goto(B + '/boutique/');
  const coeurs = p.locator('.favori-bouton');
  ok('boutique : un bouton favori par carte', (await coeurs.count()) >= 10);
  ok('bouton favori : cible tactile ≥ 44 px', (await coeurs.first().boundingBox()).width >= 44);
  await nav(p, coeurs.first().click());
  ok('visiteur : invité à se connecter, retour mémorisé', /\/compte\/connexion\//.test(p.url()) && /suivant=/.test(p.url()) && /Connectez-vous ou créez un compte/.test(await p.textContent('main')));
  // Inscription + vérification
  await p.goto(B + '/compte/inscription/');
  await p.fill('#id_email', email); await p.fill('#id_mot_de_passe', MDP); await p.check('#id_cgv');
  await nav(p, p.click('main form button[type=submit]'));
  await p.fill('#id_code', code());
  await nav(p, p.click('main form button[type=submit]'));
  // Favoris depuis la fiche
  await p.goto(B + '/produit/lattafa-hayaati/');
  const coeurFiche = p.locator('.favori-fiche .favori-bouton');
  ok('fiche : cœur non pressé', (await coeurFiche.getAttribute('aria-pressed')) === 'false');
  await nav(p, coeurFiche.click());
  ok('fiche : favori ajouté, message, cœur pressé', /ajouté à vos favoris/.test(await p.textContent('main')) && (await p.locator('.favori-fiche .favori-bouton').getAttribute('aria-pressed')) === 'true');
  ok('fiche : bloc « Complétez votre rituel » avec raisons', await p.locator('#titre-associes').count() === 1 && await p.locator('.raisons').count() >= 1, await p.locator('.raisons').first().textContent().catch(() => ''));
  // Depuis la boutique
  await p.goto(B + '/boutique/');
  await nav(p, p.locator('.favori-bouton[aria-pressed=false]').first().click());
  ok('boutique : retour sur la page de départ, cœur pressé', /\/boutique\//.test(p.url()) && (await p.locator('.favori-bouton[aria-pressed=true]').count()) >= 1);
  // Page favoris
  await p.goto(B + '/compte/favoris/');
  const nb = await p.locator('ul.grille-produits').first().locator('> li').count();
  ok('page favoris : deux produits listés', nb === 2, String(nb));
  ok('page favoris : « Recommandé pour vous » avec règle expliquée', /Recommandé pour vous/.test(await p.textContent('main')) && /Aucune donnée n’est envoyée à un tiers/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d04-favoris-1440.png`, fullPage: true });
  // Retrait depuis la page
  await nav(p, p.locator('.favori-bouton[aria-pressed=true]').first().click());
  ok('retrait depuis la liste', /retiré de vos favoris/.test(await p.textContent('main')));
  await nav(p, p.locator('.favori-bouton[aria-pressed=true]').first().click());
  ok('liste vide : état vide explicite', /Aucun favori pour le moment/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d04-favoris-vide-1440.png`, fullPage: true });
  // Clavier : le cœur est activable
  await p.goto(B + '/produit/lattafa-hayaati/');
  await p.locator('.favori-fiche .favori-bouton').focus();
  await Promise.all([p.waitForNavigation(), p.keyboard.press('Enter')]);
  ok('clavier : Entrée active le favori', (await p.locator('.favori-fiche .favori-bouton').getAttribute('aria-pressed')) === 'true');
  // Assistant honnête
  await p.goto(B + '/assistant/');
  ok('assistant : état « non activé », champs désactivés, aucune réponse simulée', /Fonction non activée/.test(await p.textContent('main')) && await p.locator('#question[disabled]').count() === 1 && await p.locator('main button[type=submit][disabled]').count() === 1);
  // Captures et débordements
  for (const l of [320, 768, 1440]) {
    const c = await b.newContext({ viewport: { width: l, height: 900 }, storageState: await ctx.storageState() });
    const q = await c.newPage();
    for (const [nom, chemin] of [['fiche', '/produit/lattafa-hayaati/'], ['boutique', '/boutique/'], ['favoris', '/compte/favoris/'], ['assistant', '/assistant/']]) {
      await q.goto(B + chemin);
      await q.waitForLoadState('networkidle');
      ok(`${nom} ${l}px : pas de défilement horizontal`, (await debordement(q)) <= 1);
      if (nom !== 'boutique') await q.screenshot({ path: `${CAPT}/d04-${nom}-${l}.png`, fullPage: true });
    }
    await c.close();
  }
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
