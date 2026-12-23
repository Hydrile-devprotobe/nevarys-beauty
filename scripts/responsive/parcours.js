// Parcours fonctionnels responsive (base locale jetable, prestataire SIMULÉ, aucun paiement réel).
const { chromium } = require('playwright');
const B = 'http://beauty.localhost:8000';
const W = 'http://workshop.localhost:8000';
const resultats = [];
const ok = (nom, cond, detail = '') => { resultats.push({ nom, ok: !!cond, detail }); console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); };
const debordement = (p) => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

// E02 V02 (parcours.json retiré du dépôt) : chaque section est isolée, le fichier de résultats est toujours écrit, par défaut dans var/ (non versionné).
// Navigation mise à jour sur l'interface actuelle (barre principale, puces de catégories, barre basse).
const SORTIE = process.argv[2] || require('path').resolve(__dirname, '../../var/responsive/parcours.json');
const section = async (nom, corps) => {
  try { await corps(); } catch (erreur) { ok(`${nom} : interrompu`, false, String(erreur).split('\n')[0]); }
};

(async () => {
  const browser = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });

  // 1. Navigation BEAUTY selon la largeur
  await section('Navigation', async () => {
    for (const w of [320, 768, 1280]) {
      const ctx = await browser.newContext({ viewport: { width: w, height: 700 }, hasTouch: w < 1000 });
      const p = await ctx.newPage();
      await p.goto(B + '/');
      const hauteurs = (sel) => p.locator(sel).evaluateAll(as => as.map(a => a.getBoundingClientRect().height));
      const principale = await hauteurs('.nv4-nav a');
      ok(`BEAUTY ${w}px : barre principale, 4 liens ≥ 44 px`, principale.length >= 4 && principale.every(h => h >= 44), principale.join(','));
      ok(`BEAUTY ${w}px : catégories affichées`, (await hauteurs('.nv4-puces a')).filter(h => h > 0).length >= 3);
      const basse = await hauteurs('.nv3-bas a');
      if (w < 1000) ok(`BEAUTY ${w}px : barre basse, liens ≥ 44 px`, basse.length >= 4 && basse.every(h => h >= 44), basse.join(','));
      else ok(`BEAUTY ${w}px : barre basse masquée`, basse.every(h => h === 0));
      ok(`BEAUTY ${w}px : accueil sans débordement`, (await debordement(p)) <= 1);
      await Promise.all([p.waitForURL(/\/boutique\//), p.locator(w < 1000 ? '.nv3-bas a' : '.nv4-nav a', { hasText: 'Boutique' }).click()]);
      ok(`BEAUTY ${w}px : navigation vers la boutique`, /\/boutique\//.test(p.url()));
      await ctx.close();
    }
  });

  // 2. Sans JavaScript : menus dépliés, ajout au panier fonctionnel
  await section('Sans JavaScript', async () => {
    const ctx = await browser.newContext({ viewport: { width: 360, height: 740 }, javaScriptEnabled: false });
    const p = await ctx.newPage();
    await p.goto(B + '/');
    ok('Sans JS 360px : navigation BEAUTY affichée', (await p.locator('.nv3-bas a').count()) >= 4 && await p.locator('.nv3-bas a').first().isVisible());
    await p.goto(B + '/produit/lattafa-hayaati/');
    await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]);
    await p.goto(B + '/panier/');
    ok('Sans JS 360px : ajout au panier fonctionnel', /Lattafa Hayaati/.test(await p.textContent('main')));
    await ctx.close();
  });

  // 3. Achat complet à 360 px avec le prestataire simulé
  await section('Achat', async () => {
    const ctx = await browser.newContext({ viewport: { width: 360, height: 740 }, hasTouch: true });
    const p = await ctx.newPage();
    const erreurs = []; p.on('pageerror', e => erreurs.push(String(e)));
    await p.goto(B + '/produit/kaly/');
    await p.locator('label.option', { hasText: 'Glory Days' }).click();
    await p.waitForLoadState('load');
    ok('Achat 360px : changement de variante (Glory Days)', /variante=KALY-03/.test(p.url()), p.url().split('?')[1] || '');
    await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]);
    await p.goto(B + '/panier/');
    const barre = await p.locator('.barre-achat .resume strong').evaluate(el => ({ t: el.textContent.trim(), coupe: el.scrollWidth > el.clientWidth }));
    ok('Achat 360px : total du panier lisible en entier', !barre.coupe && /FCFA/.test(barre.t), barre.t);
    await p.locator('.barre-achat').getByRole('link').or(p.locator('.barre-achat button')).first().click();
    await p.waitForURL(/\/commande\//);
    await p.locator('label.option', { hasText: 'Douala' }).click();
    await p.selectOption('#id_quartier', { index: 1 });
    await p.fill('#id_nom', 'Client Recette');
    await p.fill('#id_telephone', '699000000');
    await p.fill('#id_email', 'client@example.com');
    await p.locator('label.option', { hasText: 'MTN' }).click();
    await p.check('#id_cgv');
    ok('Achat 360px : formulaire sans débordement', (await debordement(p)) <= 1);
    await Promise.all([p.waitForLoadState('load'), p.locator('.barre-achat button[type=submit]').click()]);
    ok('Achat 360px : redirection vers la page du prestataire (simulé)', /paiement-simule/.test(p.url()), p.url().replace(/^https?:\/\/[^/]+/, ''));
    await Promise.all([p.waitForLoadState('load'), p.click('button[value=autoriser]')]);
    await p.waitForTimeout(300);
    const texte = await p.textContent('main');
    ok('Achat 360px : retour et suivi « Paiement confirmé »', /Paiement confirmé/.test(texte), p.url().replace(/^https?:\/\/[^/]+/, '').slice(0, 30));
    ok('Achat 360px : aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
    await ctx.close();
  });

  // 4. WORKSHOP mobile : connexion, menu, navigation
  await section('WORKSHOP mobile', async () => {
    const ctx = await browser.newContext({ viewport: { width: 360, height: 740 }, hasTouch: true });
    const p = await ctx.newPage();
    await p.goto(W + '/comptes/connexion/');
    await p.fill('input[name=username]', 'direction@nevarys.test');
    await p.fill('input[name=password]', 'Prune-et-Or-2026!');
    await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
    ok('WORKSHOP 360px : connexion', /Bonjour/.test(await p.textContent('main')));
    const hauteur = await p.locator('.nw-lateral').evaluate(el => el.getBoundingClientRect().height);
    ok('WORKSHOP 360px : barre supérieure compacte (≤ 104 px)', hauteur <= 104, `${Math.round(hauteur)} px`);
    await p.locator('.nw-bascule').click();
    const rubriques = await p.locator('summary.nw-item').evaluateAll(ss => ss.filter(s => s.getBoundingClientRect().height > 0).length);
    ok('WORKSHOP 360px : sept rubriques visibles dans le menu', rubriques === 7, `${rubriques} rubriques`);
    await Promise.all([p.waitForURL(/\/commandes\//), p.locator('.nw-lateral a[href="/commandes/"]').first().click()]);
    ok('WORKSHOP 360px : navigation par le menu (Commandes)', /\/commandes\//.test(p.url()));
    ok('WORKSHOP 360px : menu replié sur la nouvelle page', !(await p.locator('summary.nw-item').first().isVisible()));
    await p.goto(W + '/catalogue/' );
    ok('WORKSHOP 360px : catalogue sans débordement', (await debordement(p)) <= 1);
    await ctx.close();
  });
  await section('WORKSHOP bureau', async () => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const p = await ctx.newPage();
    await p.goto(W + '/comptes/connexion/');
    await p.fill('input[name=username]', 'direction@nevarys.test');
    await p.fill('input[name=password]', 'Prune-et-Or-2026!');
    await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
    ok('WORKSHOP 1280px : barre latérale complète, bouton Menu masqué', (await p.locator('summary.nw-item').first().isVisible()) && !(await p.locator('.nw-bascule').isVisible()));
    await ctx.close();
  });

  // 5. Espacement du texte WCAG 1.4.12 et agrandissement du texte (200 %) à 320 px
  await section('Lisibilité', async () => {
    const ctx = await browser.newContext({ viewport: { width: 320, height: 640 }, bypassCSP: true }); // test seulement
    const p = await ctx.newPage();
    for (const url of [B + '/', B + '/boutique/', B + '/produit/riggs-london-deodorant/', B + '/aide/', B + '/suivi/']) {
      await p.goto(url);
      await p.addStyleTag({ content: '* { line-height: 1.5 !important; letter-spacing: .12em !important; word-spacing: .16em !important; } p { margin-bottom: 2em !important; }' });
      ok(`Espacement WCAG 1.4.12 à 320px : ${url.replace(B, '')}`, (await debordement(p)) <= 1);
    }
    for (const url of [B + '/', B + '/boutique/', B + '/produit/lattafa-hayaati/', B + '/panier/', B + '/suivi/', B + '/aide/']) {
      await p.goto(url);
      await p.addStyleTag({ content: 'html { font-size: 200% !important; }' }); // taille de caractères préférée × 2
      ok(`Texte agrandi 200 % à 320px : ${url.replace(B, '')}`, (await debordement(p)) <= 1);
    }
    await ctx.close();
  });

  // 6. Clavier : lien d'évitement en premier
  await section('Clavier', async () => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const p = await ctx.newPage(); await p.goto(B + '/boutique/');
    await p.keyboard.press('Tab');
    ok('Clavier : premier arrêt = « Aller au contenu »', await p.evaluate(() => document.activeElement.classList.contains('lien-evitement')));
    await ctx.close();
  });

  await browser.close();
  const n = resultats.filter(r => !r.ok).length;
  require('fs').mkdirSync(require('path').dirname(SORTIE), { recursive: true });
  require('fs').writeFileSync(SORTIE, JSON.stringify(resultats, null, 1));
  console.log(`Résultats écrits : ${SORTIE}`);
  console.log(`\n${resultats.length - n}/${resultats.length} réussis`);
})();
