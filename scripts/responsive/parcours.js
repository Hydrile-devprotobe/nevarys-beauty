// Parcours fonctionnels responsive (base locale jetable, prestataire SIMULÉ, aucun paiement réel).
const { chromium } = require('playwright');
const B = 'http://beauty.localhost:8000';
const W = 'http://workshop.localhost:8000';
const resultats = [];
const ok = (nom, cond, detail = '') => { resultats.push({ nom, ok: !!cond, detail }); console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); };
const debordement = (p) => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

// E02 V02 : le fichier de résultats est toujours écrit, même si un contrôle interrompt le parcours, et par défaut
// dans var/ (non versionné). ATTENTION : ces contrôles visent l'interface V7 ; la refonte ultérieure les périme en partie.
// Les parcours entretenus sont ceux de la CI (job « Parcours navigateur »).
const SORTIE = process.argv[2] || require('path').resolve(__dirname, '../../var/responsive/parcours.json');

(async () => {
  const browser = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  try {

  // 1. Menu mobile BEAUTY : bouton, liens, Échap, focus
  for (const w of [320, 768]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: 700 }, hasTouch: true });
    const p = await ctx.newPage();
    await p.goto(B + '/');
    const bouton = p.locator('.bouton-menu');
    ok(`BEAUTY ${w}px : bouton menu visible`, await bouton.isVisible());
    ok(`BEAUTY ${w}px : menu replié au chargement`, !(await p.locator('#menu-mobile').isVisible()));
    await bouton.click();
    ok(`BEAUTY ${w}px : aria-expanded=true après clic`, (await bouton.getAttribute('aria-expanded')) === 'true');
    const liens = await p.locator('#menu-mobile a').evaluateAll(as => as.map(a => [a.textContent.trim(), a.getBoundingClientRect().height]));
    ok(`BEAUTY ${w}px : collection et catégories accessibles`, liens.some(l => /Orient/.test(l[0])) && liens.length >= 6, liens.map(l => l[0]).join(', '));
    ok(`BEAUTY ${w}px : liens du menu ≥ 44 px`, liens.every(l => l[1] >= 44));
    await p.keyboard.press('Escape');
    ok(`BEAUTY ${w}px : Échap referme et rend le focus`, !(await p.locator('#menu-mobile').isVisible()) && (await p.evaluate(() => document.activeElement.classList.contains('bouton-menu'))));
    ok(`BEAUTY ${w}px : aucun débordement menu ouvert`, (await debordement(p)) <= 1);
    await ctx.close();
  }
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const p = await ctx.newPage(); await p.goto(B + '/');
    ok('BEAUTY 1280px : navigation complète visible, bouton menu masqué', (await p.locator('.b-nav').isVisible()) && !(await p.locator('.bouton-menu').isVisible()));
    await ctx.close();
  }

  // 2. Sans JavaScript : menus dépliés, ajout au panier fonctionnel
  {
    const ctx = await browser.newContext({ viewport: { width: 360, height: 740 }, javaScriptEnabled: false });
    const p = await ctx.newPage();
    await p.goto(B + '/');
    ok('Sans JS 360px : menu BEAUTY affiché', await p.locator('#menu-mobile').isVisible());
    ok('Sans JS 360px : bouton de bascule masqué', !(await p.locator('.bouton-menu').isVisible()));
    await p.goto(B + '/produit/lattafa-hayaati/');
    await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]);
    await p.goto(B + '/panier/');
    ok('Sans JS 360px : ajout au panier fonctionnel', /Lattafa Hayaati/.test(await p.textContent('main')));
    await ctx.close();
  }

  // 3. Achat complet à 360 px avec le prestataire simulé
  {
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
  }

  // 4. WORKSHOP mobile : connexion, menu, navigation
  {
    const ctx = await browser.newContext({ viewport: { width: 360, height: 740 }, hasTouch: true });
    const p = await ctx.newPage();
    await p.goto(W + '/comptes/connexion/');
    await p.fill('input[name=username]', 'direction@nevarys.test');
    await p.fill('input[name=password]', 'Prune-et-Or-2026!');
    await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
    ok('WORKSHOP 360px : connexion', /Bonjour/.test(await p.textContent('main')));
    const hauteur = await p.locator('.w-lateral').evaluate(el => el.getBoundingClientRect().height);
    ok('WORKSHOP 360px : barre supérieure compacte (≤ 72 px)', hauteur <= 72, `${Math.round(hauteur)} px`);
    const bouton = p.locator('.w-bouton-menu');
    await bouton.click();
    const entrees = await p.locator('#w-menu a').evaluateAll(as => as.filter(a => a.getBoundingClientRect().height > 0).map(a => a.textContent.trim()));
    ok('WORKSHOP 360px : toutes les sections visibles dans le menu', entrees.length >= 10, entrees.length + ' entrées');
    await Promise.all([p.waitForLoadState('load'), p.locator('#w-menu a', { hasText: 'Commandes' }).click()]);
    ok('WORKSHOP 360px : navigation par le menu (Commandes)', /\/commandes\//.test(p.url()));
    ok('WORKSHOP 360px : menu replié sur la nouvelle page', !(await p.locator('#w-menu').isVisible()));
    await p.goto(W + '/catalogue/' );
    ok('WORKSHOP 360px : catalogue sans débordement', (await debordement(p)) <= 1);
    await ctx.close();
  }
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const p = await ctx.newPage();
    await p.goto(W + '/comptes/connexion/');
    await p.fill('input[name=username]', 'direction@nevarys.test');
    await p.fill('input[name=password]', 'Prune-et-Or-2026!');
    await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
    ok('WORKSHOP 1280px : barre latérale complète, bouton Menu masqué', (await p.locator('#w-menu').isVisible()) && !(await p.locator('.w-bouton-menu').isVisible()));
    await ctx.close();
  }

  // 5. Espacement du texte WCAG 1.4.12 et agrandissement du texte (200 %) à 320 px
  {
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
  }

  // 6. Clavier : lien d'évitement en premier
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const p = await ctx.newPage(); await p.goto(B + '/boutique/');
    await p.keyboard.press('Tab');
    ok('Clavier : premier arrêt = « Aller au contenu »', await p.evaluate(() => document.activeElement.classList.contains('lien-evitement')));
    await ctx.close();
  }
  } catch (erreur) {
    ok('Parcours interrompu', false, String(erreur).split('\n')[0]);
  }

  await browser.close();
  const n = resultats.filter(r => !r.ok).length;
  require('fs').mkdirSync(require('path').dirname(SORTIE), { recursive: true });
  require('fs').writeFileSync(SORTIE, JSON.stringify(resultats, null, 1));
  console.log(`Résultats écrits : ${SORTIE}`);
  console.log(`\n${resultats.length - n}/${resultats.length} réussis`);
})();
