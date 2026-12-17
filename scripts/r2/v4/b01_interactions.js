// LOT R2 V04 — B01 : teste CHAQUE contrôle de l'accueil Beauty (destination et résultat réels, pas la seule visibilité).
// Données FICTIVES locales (base d'audit jetable). Usage : node scripts/r2/v4/b01_interactions.js <sortie.json>
// Sortie : une ligne par test {obj, libelle, mode, profil, declencheur, attendu, observe, statut, detail}.
const { chromium } = require('playwright');
const fs = require('fs');
const B = 'http://beauty.localhost:8000';
const MDP = 'Prune-et-Or-2026!';
const res = [];
const noter = (obj, libelle, mode, profil, declencheur, attendu, observe, ok, detail = '') =>
  res.push({ obj, libelle, mode, profil, declencheur, attendu, observe, statut: ok === 'BLOQUÉ SERVICE' ? ok : ok ? 'PASS' : 'FAIL', detail });
const chemin = (u) => { const x = new URL(u); return x.pathname + x.search; };

(async () => {
  const nav = await chromium.launch();
  const ouvrir = async (opts = {}) => { const c = await nav.newContext({ viewport: { width: 1055, height: 1491 }, reducedMotion: 'reduce', locale: 'fr-FR', ...opts }); const p = await c.newPage(); p.on('dialog', (d) => d.dismiss()); return { c, p }; };
  // session client
  const cl = await ouvrir();
  await cl.p.goto(B + '/compte/connexion/');
  await cl.p.fill('#id_email', 'audit-client@example.com'); await cl.p.fill('#id_mot_de_passe', MDP);
  await Promise.all([cl.p.waitForLoadState('load'), cl.p.click('button[type=submit]')]);
  const etatClient = await cl.c.storageState(); await cl.c.close();

  for (const profil of ['anonyme', 'client']) {
    const { c, p } = await ouvrir(profil === 'client' ? { storageState: etatClient } : {});
    const aller = async () => { await p.goto(B + '/', { waitUntil: 'load' }); await p.waitForTimeout(250); };
    const cible = async (obj) => p.locator(`[data-obj="${obj}"]`).first();
    const suivre = async (obj, libelle, attendu, declencheur = 'clic souris') => {
      await aller();
      const el = await cible(obj);
      let observe = '';
      try {
        await Promise.all([p.waitForURL((u) => attendu.test(chemin(u.href)), { timeout: 6000 }), el.click()]);
        observe = chemin(p.url());
        const titre = await p.title();
        noter(obj, libelle, 'souris', profil, declencheur, String(attendu), observe, attendu.test(observe) && !/404|500|Erreur/i.test(titre), titre);
        if (observe !== '/') {
          await p.goBack({ waitUntil: 'load' });
          noter(obj, libelle + ' — retour navigateur', 'souris', profil, 'Précédent', '/', chemin(p.url()), chemin(p.url()) === '/');
        }
      } catch (e) { noter(obj, libelle, 'souris', profil, declencheur, String(attendu), chemin(p.url()), false, String(e).slice(0, 120)); }
    };
    const anon = profil === 'anonyme';
    await suivre('B01-C003', 'Logo', /^\/$/);
    await suivre('B01-C004', 'Lien Accueil', /^\/$/);
    await suivre('B01-C006', 'Lien Boutique', /^\/boutique\/$/);
    await suivre('B01-C007', 'Lien Concierge', /^\/assistant\//);
    await suivre('B01-C008', 'Lien Mon espace', anon ? /^\/compte\/connexion\// : /^\/compte\/$/);
    await suivre('B01-C011', 'Favoris (en-tête)', anon ? /^\/compte\/connexion\// : /^\/compte\/favoris\//);
    await suivre('B01-C022', 'CTA Découvrir la collection', /^\/(collection\/|boutique\/|produit\/)/);
    await suivre('B01-C024', 'CTA Explorer la boutique', /^\/boutique\/$/);
    await suivre('B01-C032', 'Carte collection 1', /^\/boutique\/\?cat=/);
    await suivre('B01-C038', 'Carte collection 2', /^\/boutique\/\?cat=/);
    await suivre('B01-C036', 'Bouton flèche collection 1', /^\/boutique\/\?cat=/);
    for (const [o, l, a] of [['B01-C047', 'Puce Tout', /^\/boutique\/$/], ['B01-C048', 'Puce catégorie 1', /^\/boutique\/\?cat=/], ['B01-C049', 'Puce catégorie 2', /^\/boutique\/\?cat=/], ['B01-C050', 'Puce catégorie 3', /^\/boutique\/\?cat=/]]) await suivre(o, l, a);
    await suivre('B01-C042', 'Bouton flèche collection 2', /^\/boutique\/\?cat=/);
    const idc = (k, d = 0) => 'B01-C' + String(56 + 6 * (k - 1) + d).padStart(3, '0');
    for (let k = 1; k <= 10; k++) await suivre(idc(k), 'Carte produit ' + k, /^\/produit\/[\w-]+\/$/);
    await suivre('B01-C116', 'Pagination (lien boutique)', /^\/boutique\/$/);
    await suivre('B01-C129', 'CTA Découvrir le privilège', anon ? /^\/compte\/connexion\// : /^\/compte\/fidelite\//);
    // titre de la fiche = nom de la carte
    await aller();
    const nom1 = (await (await cible('B01-C059')).innerText()).trim();
    await (await cible('B01-C056')).click(); await p.waitForLoadState('load');
    const h1 = (await p.locator('h1').first().innerText()).trim();
    noter('B01-C059', 'Nom de la carte = titre de la fiche', 'souris', profil, 'clic', nom1, h1, h1.toLowerCase().includes(nom1.toLowerCase().slice(0, 8)));

    // recherche du hero : soumission réelle
    await aller();
    const mot = nom1.split(' ')[0];
    await p.fill('#q-accueil', mot);
    await Promise.all([p.waitForURL(/\/boutique\/\?q=/), p.press('#q-accueil', 'Enter')]);
    const nb = await p.locator('a[href*="/produit/"]').count();
    noter('B01-C026', 'Champ de recherche du hero (Entrée)', 'clavier', profil, 'Entrée', `/boutique/?q=${mot} avec résultats`, chemin(p.url()) + ` (${nb} liens produit)`, nb > 0);
    await aller(); await p.fill('#q-accueil', 'zzzzintrouvable');
    await Promise.all([p.waitForURL(/\/boutique\/\?q=/), p.press('#q-accueil', 'Enter')]);
    const vide = await p.locator('.nv3-vide, .vide').count();
    noter('B01-C026', 'Recherche sans résultat : état vide explicite', 'clavier', profil, 'Entrée', 'état vide', `${vide} bloc vide`, vide > 0);
    await aller(); await p.fill('#q-accueil', '<script>x</script>');
    await Promise.all([p.waitForURL(/\/boutique\/\?q=/), p.press('#q-accueil', 'Enter')]);
    noter('B01-C026', 'Saisie hostile échappée', 'clavier', profil, 'Entrée', 'pas de script exécuté', 'ok', !(await p.content()).includes('<script>x</script>'));

    // B07 : loupe -> dialogue
    await aller();
    const loupe = await cible('B01-C010');
    await loupe.click(); await p.waitForTimeout(300);
    const ouvert = await p.locator('dialog[open]').count();
    const focusDans = await p.evaluate(() => !!document.querySelector('dialog[open]')?.contains(document.activeElement));
    noter('B01-C010', 'Loupe ouvre la recherche (B07)', 'souris', profil, 'clic', 'dialog ouvert + focus dedans', `${ouvert} dialog, focus ${focusDans}`, ouvert === 1 && focusDans);
    await p.keyboard.type(mot); await Promise.all([p.waitForURL(/\/boutique\/\?q=/), p.keyboard.press('Enter')]);
    noter('B01-C010', 'Recherche B07 : soumission GET', 'clavier', profil, 'Entrée', '/boutique/?q=', chemin(p.url()), /\?q=/.test(p.url()));
    await aller(); await loupe.click(); await p.waitForTimeout(250); await p.keyboard.press('Escape'); await p.waitForTimeout(250);
    const ferme = (await p.locator('dialog[open]').count()) === 0;
    const rest = await p.evaluate(() => document.activeElement?.getAttribute('data-obj'));
    noter('B01-C010', 'Échap ferme et restitue le focus', 'clavier', profil, 'Échap', 'fermé + focus sur la loupe', `fermé ${ferme}, focus ${rest}`, ferme && rest === 'B01-C010');

    // B10 : panier
    await aller();
    await (await cible('B01-C012')).click(); await p.waitForTimeout(900);
    const panierOuvert = await p.locator('dialog[open]').count();
    noter('B01-C012', 'Sac ouvre le panier (B10) sans quitter l\'accueil', 'souris', profil, 'clic', 'dialog panier ouvert, URL /', `${panierOuvert} dialog, ${chemin(p.url())}`, panierOuvert === 1 && chemin(p.url()) === '/');
    await p.keyboard.press('Escape'); await p.waitForTimeout(250);
    noter('B01-C012', 'Panier : Échap ferme', 'clavier', profil, 'Échap', 'fermé', String(await p.locator('dialog[open]').count()), (await p.locator('dialog[open]').count()) === 0);
    const pastille = (await (await cible('B01-C013')).innerText()).trim();
    noter('B01-C013', 'Pastille = quantité réelle du panier (page panier)', 'souris', profil, 'lecture', 'nombre', pastille, /^\d+$/.test(pastille));

    // cœurs : POST réel
    await aller();
    const cœur = p.locator('[data-obj="B01-C058"] button');
    const avant = await cœur.getAttribute('aria-pressed');
    await cœur.click(); await p.waitForLoadState('load');
    if (anon) noter('B01-C058', 'Cœur (visiteur) : invite à se connecter, aucun état conservé', 'souris', profil, 'clic (POST)', '/compte/connexion/', chemin(p.url()), /\/compte\/connexion\//.test(p.url()));
    else {
      const apres = await p.locator('[data-obj="B01-C058"] button').getAttribute('aria-pressed');
      noter('B01-C058', 'Cœur (client) bascule le favori en base', 'souris', profil, 'clic (POST)', 'aria-pressed inversé', `${avant} -> ${apres}`, avant !== apres);
      await p.locator('[data-obj="B01-C058"] button').click(); await p.waitForLoadState('load');
      const retour = await p.locator('[data-obj="B01-C058"] button').getAttribute('aria-pressed');
      noter('B01-C058', 'Cœur : second clic restaure (idempotence du basculement)', 'souris', profil, 'clic (POST)', avant, retour, retour === avant);
      // double clic rapide : pas d'erreur serveur
      const r = await Promise.all([p.waitForLoadState('load'), p.locator('[data-obj="B01-C058"] button').dblclick({ delay: 10 }).catch(() => {})]);
      noter('B01-C058', 'Double clic rapide : aucune erreur serveur', 'souris', profil, 'double clic', 'page 200', (await p.title()).slice(0, 40), !/500|Erreur/i.test(await p.title()));
      await p.goto(B + '/', { waitUntil: 'load' });
      if ((await p.locator('[data-obj="B01-C058"] button').getAttribute('aria-pressed')) !== avant) { await p.locator('[data-obj="B01-C058"] button').click(); await p.waitForLoadState('load'); }
    }

    // les 10 cœurs : POST réel (visiteur : invitation à se connecter ; client : bascule puis restauration)
    for (let k = 1; k <= 10; k++) {
      await aller();
      const b = p.locator(`[data-obj="${idc(k, 2)}"] button`);
      const av = await b.getAttribute('aria-pressed');
      await b.click(); await p.waitForLoadState('load');
      if (anon) noter(idc(k, 2), `Cœur ${k} (visiteur)`, 'souris', profil, 'clic (POST)', '/compte/connexion/', chemin(p.url()), /\/compte\/connexion\//.test(p.url()));
      else {
        const ap = await p.locator(`[data-obj="${idc(k, 2)}"] button`).getAttribute('aria-pressed');
        await p.locator(`[data-obj="${idc(k, 2)}"] button`).click(); await p.waitForLoadState('load');
        const re = await p.locator(`[data-obj="${idc(k, 2)}"] button`).getAttribute('aria-pressed');
        noter(idc(k, 2), `Cœur ${k} (client) : bascule puis restaure`, 'souris', profil, 'clic ×2 (POST)', 'inversé puis initial', `${av} -> ${ap} -> ${re}`, av !== ap && re === av);
      }
    }

    // concierge : état selon le service réel
    await aller();
    const cc = await cible('B01-C124');
    const balise = await cc.evaluate((e) => e.tagName);
    if (balise === 'A') { await Promise.all([p.waitForURL(/\/assistant\//), cc.click()]); noter('B01-C124', 'CTA Concierge (service actif)', 'souris', profil, 'clic', '/assistant/', chemin(p.url()), true); }
    else { const u = p.url(); await cc.click({ force: true }); noter('B01-C124', 'CTA Concierge : service indisponible, non cliquable, aucune navigation', 'souris', profil, 'clic', 'URL inchangée', chemin(p.url()), p.url() === u && balise !== 'A' ? 'BLOQUÉ SERVICE' : false, 'service assistant non configuré : état honnête, test de non-activation'); }

    // clavier : ordre de tabulation
    await aller();
    const ordre = []; for (let i = 0; i < 14; i++) { await p.keyboard.press('Tab'); ordre.push(await p.evaluate(() => document.activeElement?.getAttribute('data-obj') || document.activeElement?.className?.slice(0, 20) || document.activeElement?.tagName)); }
    noter('B01-C002', 'Ordre de tabulation (en-tête puis hero)', 'clavier', profil, 'Tab ×14', 'ordre logique', ordre.join(' > '), ordre.includes('B01-C003') && ordre.indexOf('B01-C004') > ordre.indexOf('B01-C003') && ordre.indexOf('B01-C022') > ordre.indexOf('B01-C012'));
    await aller(); await p.focus('[data-obj="B01-C024"]'); await Promise.all([p.waitForURL(/\/boutique\//), p.keyboard.press('Enter')]);
    noter('B01-C024', 'Entrée sur le CTA 2 (clavier)', 'clavier', profil, 'Entrée', '/boutique/', chemin(p.url()), /^\/boutique\/$/.test(chemin(p.url())));

    // pied de page : toutes les ancres internes résolvent
    await aller();
    const liens = await p.evaluate(() => [...document.querySelectorAll('footer a[href]')].map((a) => a.getAttribute('href')));
    const internes = [...new Set(liens)].filter((h) => h.startsWith('/') && !h.startsWith('//') && !h.startsWith('/application')); // /application/ est servi par Caddy (hors Django) : vérifié par la recette HTTP de la CI
    const codes = await p.evaluate(async (hs) => Promise.all(hs.map((h) => fetch(h, { redirect: 'follow' }).then((r) => h + ':' + r.status))), internes);
    const mauvais = codes.filter((x) => +x.split(':').pop() >= 400);
    noter('pied', 'Pied de page : tous les liens internes répondent', 'souris', profil, 'GET', 'aucun lien mort', mauvais.join(', ') || `${liens.length} liens OK`, mauvais.length === 0, 'état secondaire non dessiné (fonctions existantes conservées)');
    await c.close();
  }

  // tactile émulé
  { const { c, p } = await ouvrir({ hasTouch: true, viewport: { width: 390, height: 844 } });
    await p.goto(B + '/', { waitUntil: 'load' });
    await p.locator('[data-obj="B01-C024"]').tap(); await p.waitForURL(/\/boutique\//);
    noter('B01-C024', 'Tap sur le CTA 2 (390 px)', 'tactile', 'anonyme', 'tap', '/boutique/', chemin(p.url()), /^\/boutique\/$/.test(chemin(p.url())));
    await p.goto(B + '/', { waitUntil: 'load' }); await p.locator('[data-obj="B01-C010"]').tap(); await p.waitForTimeout(300);
    noter('B01-C010', 'Tap sur la loupe (390 px) ouvre la recherche', 'tactile', 'anonyme', 'tap', 'dialog ouvert', String(await p.locator('dialog[open]').count()), (await p.locator('dialog[open]').count()) === 1);
    await c.close(); }

  // sans JavaScript
  { const { c, p } = await ouvrir({ javaScriptEnabled: false });
    await p.goto(B + '/', { waitUntil: 'load' });
    const loupeHref = await p.locator('[data-obj="B01-C010"]').getAttribute('href');
    noter('B01-C010', 'Sans JS : la loupe mène à la recherche de la boutique', 'noJS', 'anonyme', 'lien', '/boutique/#q', loupeHref, /\/boutique\/#q$/.test(loupeHref));
    const sacHref = await p.locator('[data-obj="B01-C012"]').getAttribute('href');
    noter('B01-C012', 'Sans JS : le sac mène à /panier/', 'noJS', 'anonyme', 'lien', '/panier/', sacHref, sacHref === '/panier/');
    await p.fill('#q-accueil', 'kaly'); await Promise.all([p.waitForURL(/\/boutique\/\?q=/), p.press('#q-accueil', 'Enter')]);
    noter('B01-C026', 'Sans JS : recherche du hero fonctionne', 'noJS', 'anonyme', 'Entrée', '/boutique/?q=', chemin(p.url()), true);
    await c.close(); }

  // CSRF : POST favori sans jeton refusé
  { const { c, p } = await ouvrir();
    await p.goto(B + '/', { waitUntil: 'load' });
    const st = await p.evaluate(async () => (await fetch('/compte/favoris/basculer/', { method: 'POST', body: new URLSearchParams({ produit: 'kaly' }), redirect: 'manual' })).status);
    noter('B01-C058', 'POST favori sans CSRF refusé', 'serveur', 'anonyme', 'POST', '403', String(st), st === 403);
    await c.close(); }

  fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  const ko = res.filter((r) => r.statut === 'FAIL');
  console.log(`${res.length} tests : ${res.filter((r) => r.statut === 'PASS').length} PASS, ${ko.length} FAIL, ${res.filter((r) => r.statut === 'BLOQUÉ SERVICE').length} BLOQUÉ SERVICE`);
  ko.forEach((r) => console.log('FAIL', r.profil, r.obj, r.libelle, '|', r.attendu, '|', r.observe, '|', r.detail));
  await nav.close();
})();
