// D01 — parcours des comptes clients dans Chromium (base d'audit jetable uniquement).
// Usage : node scripts/interface-audit/comptes.js [dossier-captures]
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const B = 'http://beauty.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const email = `client-${Date.now()}@example.com`;
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const dernierCode = () => {
  const sortie = execSync('uv run python manage.py nevarys_taches --une-fois 2>&1', { env, encoding: 'utf8' });
  const codes = [...sortie.matchAll(/Votre code NÉVARYS : (\d{6})/g)].map(m => m[1]);
  if (!codes.length) throw new Error('aucun code reçu');
  return codes[codes.length - 1];
};
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const nav = (p, action) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), action]);
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage();
  const erreursJs = []; p.on('pageerror', e => erreursJs.push(String(e)));

  // 1. Inscription : validation, e-mail, code OTP
  await p.goto(B + '/compte/inscription/');
  ok('inscription : champ mot de passe et cases', await p.locator('#id_mot_de_passe[autocomplete=new-password]').count() === 1 && await p.locator('#id_actualites').count() === 1);
  ok('actualités décochées par défaut', !(await p.locator('#id_actualites').isChecked()));
  await p.fill('#id_prenom', 'Aïcha'); await p.fill('#id_nom', 'Ngono');
  await p.fill('#id_email', email); await p.fill('#id_mot_de_passe', 'court');
  await p.check('#id_cgv');
  await nav(p, p.click('button[type=submit]'));
  ok('mot de passe trop court refusé, e-mail conservé', /trop court/.test(await p.textContent('main')) && (await p.inputValue('#id_email')) === email);
  await p.fill('#id_mot_de_passe', MDP); await p.check('#id_cgv');
  await nav(p, p.click('button[type=submit]'));
  ok('redirection vers la vérification', /\/compte\/verification\//.test(p.url()));
  ok('champ code : one-time-code, numérique', await p.locator('#id_code[autocomplete=one-time-code][inputmode=numeric]').count() === 1);
  await p.fill('#id_code', '000000');
  await nav(p, p.click('main form button[type=submit]'));
  ok('code erroné : message, aucune session', /Code incorrect|expiré|Trop d/.test(await p.textContent('main')));
  await p.goto(B + '/compte/');
  ok('espace client inaccessible sans code valide', /\/compte\/connexion\//.test(p.url()));
  await p.goto(B + '/compte/verification/');
  await p.fill('#id_code', dernierCode());
  await nav(p, p.click('main form button[type=submit]'));
  ok('code valide : bienvenue, connecté', /\/compte\/bienvenue\//.test(p.url()) && /Bienvenue, Aïcha Ngono/.test(await p.textContent('main')));
  ok('entête : lien « Mon compte »', await p.locator('.b-entete a.btn-icone .sr-only', { hasText: 'Mon compte' }).count() === 1);

  // 2. Adresses
  await p.goto(B + '/compte/adresses/nouvelle/');
  await p.fill('#id_libelle', 'Domicile'); await p.fill('#id_nom_complet', 'Aïcha Ngono'); await p.fill('#id_telephone', '699000000');
  await p.fill('#id_quartier', 'Akwa'); await p.fill('#id_repere', 'Face pharmacie');
  await nav(p, p.click('main form button[type=submit]'));
  ok('adresse créée par défaut', /Domicile/.test(await p.textContent('main')) && /Par défaut/.test(await p.textContent('main')));
  await p.goto(B + '/compte/adresses/nouvelle/');
  await p.fill('#id_libelle', 'Bureau'); await p.fill('#id_nom_complet', 'Aïcha Ngono'); await p.fill('#id_telephone', '699000000');
  await p.fill('#id_quartier', 'Inconnuville');
  await nav(p, p.click('main form button[type=submit]'));
  ok('quartier non desservi : erreur sur le champ', /ne livrons pas encore/.test(await p.textContent('main')));
  await p.fill('#id_quartier', 'Bonanjo');
  await nav(p, p.click('main form button[type=submit]'));
  ok('seconde adresse enregistrée', (await p.locator('article.carte').count()) === 2);
  let posts = 0; p.on('request', r => { if (r.method() === 'POST') posts++; });
  await p.locator('article', { hasText: 'Bureau' }).locator('button[data-confirmer]').click();
  ok('suppression : dialogue de confirmation, aucun POST', await p.locator('dialog.dialogue-confirmation[open]').count() === 1 && posts === 0);
  await p.keyboard.press('Escape'); await p.waitForTimeout(150);
  ok('Échap : adresse conservée', (await p.locator('article.carte').count()) === 2 && posts === 0);
  await p.locator('article', { hasText: 'Bureau' }).locator('button[data-confirmer]').click();
  await nav(p, p.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('confirmation : adresse supprimée', (await p.locator('article.carte').count()) === 1);

  // 3. Commande d'un client connecté : formulaire prérempli, rattachement
  await p.goto(B + '/produit/lattafa-hayaati/');
  await nav(p, p.click('form.form-achat button[type=submit]'));
  await p.goto(B + '/commande/');
  ok('commande : formulaire prérempli depuis l’adresse par défaut', (await p.inputValue('#id_nom')) === 'Aïcha Ngono' && (await p.inputValue('#id_repere')) === 'Face pharmacie' && (await p.inputValue('#id_email')) === email);
  ok('commande : zone et quartier préselectionnés', await p.locator('input[name=zone]:checked').count() === 1 && (await p.inputValue('#id_quartier')) === 'Akwa');
  await p.locator('label.option', { hasText: 'MTN' }).click(); await p.check('#id_cgv');
  await nav(p, p.locator('.barre-achat button[type=submit]').click());
  await nav(p, p.click('button[value=autoriser]'));
  await p.goto(B + '/compte/commandes/');
  ok('historique : la commande figure dans « Mes commandes »', (await p.locator('a.lien-carte').count()) === 1);
  await p.locator('a.lien-carte').first().click(); await p.waitForLoadState('load');
  ok('lien vers le suivi de la commande', /\/suivi\//.test(p.url()) && /Paiement confirmé/.test(await p.textContent('main')));

  // 4. Captures et débordements sur trois largeurs
  const pages = { 'inscription': '/compte/inscription/', 'connexion': '/compte/connexion/', 'tableau': '/compte/', 'adresses': '/compte/adresses/', 'commandes': '/compte/commandes/', 'securite': '/compte/securite/', 'confidentialite': '/compte/confidentialite/' };
  for (const largeur of [320, 768, 1440]) {
    const c = await b.newContext({ viewport: { width: largeur, height: 900 }, storageState: await ctx.storageState() });
    const q = await c.newPage();
    for (const [nom, chemin] of Object.entries(pages)) {
      // invité pour inscription / connexion
      const cible = ['inscription', 'connexion'].includes(nom) ? await b.newContext({ viewport: { width: largeur, height: 900 } }) : null;
      const page = cible ? await cible.newPage() : q;
      await page.goto(B + chemin);
      await page.waitForLoadState('networkidle');
      ok(`${nom} ${largeur}px : aucun défilement horizontal`, (await debordement(page)) <= 1, String(await debordement(page)));
      await page.screenshot({ path: `${CAPT}/d01-${nom}-${largeur}.png`, fullPage: true });
      if (cible) await cible.close();
    }
    await c.close();
  }

  // 5. Sécurité : mot de passe, autre appareil, déconnexion en deux temps
  const autre = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const a = await autre.newPage();
  await a.goto(B + '/compte/connexion/');
  await a.fill('#id_email', email); await a.fill('#id_mot_de_passe', MDP);
  await nav(a, a.click('main form button[type=submit]'));
  ok('seconde session : connexion réussie', /\/compte\/$/.test(a.url()));
  await p.goto(B + '/compte/securite/mot-de-passe/');
  await p.fill('#id_actuel', MDP); await p.fill('#id_mot_de_passe', 'Nouveau-Prune-2026!'); await p.fill('#id_confirmation', 'Nouveau-Prune-2026!');
  await nav(p, p.click('main form button[type=submit]'));
  ok('mot de passe modifié, appareil courant conservé', /\/compte\/securite\//.test(p.url()) && /modifié/.test(await p.textContent('main')));
  await a.goto(B + '/compte/');
  ok('autre appareil déconnecté après changement', /\/compte\/connexion\//.test(a.url()));
  await p.goto(B + '/compte/deconnexion/');
  ok('GET déconnexion : page de confirmation, toujours connecté', /Se déconnecter \?/.test(await p.textContent('main')));
  await nav(p, p.locator('main form button[type=submit]').click());
  ok('POST déconnexion : retour à l’accueil, session fermée', (await p.goto(B + '/compte/'), /\/compte\/connexion\//.test(p.url())));

  // 6. Mot de passe oublié
  await p.goto(B + '/compte/mot-de-passe-oublie/');
  await p.fill('#id_email', email);
  await nav(p, p.click('main form button[type=submit]'));
  await p.fill('#id_code', dernierCode());
  await nav(p, p.click('main form button[type=submit]'));
  await p.fill('#id_mot_de_passe', 'Reinit-Prune-2026!'); await p.fill('#id_confirmation', 'Reinit-Prune-2026!');
  await nav(p, p.click('main form button[type=submit]'));
  await p.fill('#id_email', email); await p.fill('#id_mot_de_passe', 'Reinit-Prune-2026!');
  await nav(p, p.click('main form button[type=submit]'));
  ok('réinitialisation puis connexion', /\/compte\/$/.test(p.url()));

  // 7. Export et suppression
  await p.goto(B + '/compte/confidentialite/');
  const [telechargement] = await Promise.all([p.waitForEvent('download'), p.click('form[action$="/export/"] button')]);
  ok('export JSON téléchargé', /nevarys-mes-donnees\.json/.test(telechargement.suggestedFilename()));
  await p.goto(B + '/compte/confidentialite/suppression/');
  await p.fill('#id_mot_de_passe', 'Reinit-Prune-2026!');
  await nav(p, p.click('main form button[type=submit]'));
  await p.fill('#id_code', dernierCode());
  await p.click('button[data-confirmer]');
  ok('suppression : dialogue de confirmation final', await p.locator('dialog.dialogue-confirmation[open]').count() === 1);
  await nav(p, p.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('compte supprimé, retour à l’accueil', /Votre compte a été supprimé/.test(await p.textContent('body')));
  await p.goto(B + '/compte/connexion/');
  await p.fill('#id_email', email); await p.fill('#id_mot_de_passe', 'Reinit-Prune-2026!');
  await nav(p, p.click('main form button[type=submit]'));
  ok('connexion impossible après suppression', /incorrect/.test(await p.textContent('main')));
  ok('aucune erreur JavaScript', erreursJs.length === 0, erreursJs.join(' | '));

  // 8. Sans JavaScript : inscription et connexion utilisables
  const nojs = await b.newContext({ javaScriptEnabled: false, viewport: { width: 360, height: 740 } });
  const n = await nojs.newPage();
  await n.goto(B + '/compte/connexion/');
  ok('sans JavaScript : formulaire de connexion complet', await n.locator('#id_email').count() === 1 && await n.locator('#id_mot_de_passe').count() === 1);
  await n.goto(B + '/compte/inscription/');
  ok('sans JavaScript : formulaire d’inscription complet', await n.locator('#id_cgv').count() === 1);
  await b.close();
})();
