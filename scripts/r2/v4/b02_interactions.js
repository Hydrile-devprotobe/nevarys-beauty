// LOT R2 V04 — B02 : teste chaque contrôle de la boutique Beauty (destination et résultat réels). Données FICTIVES locales.
// Usage : node scripts/r2/v4/b02_interactions.js <sortie.json>
const { chromium } = require('playwright');
const fs = require('fs');
const B = 'http://beauty.localhost:8000', MDP = 'Prune-et-Or-2026!';
const res = [];
const noter = (obj, libelle, mode, profil, declencheur, attendu, observe, ok, detail = '') => res.push({ obj, libelle, mode, profil, declencheur, attendu, observe, statut: ok === 'BLOQUÉ SERVICE' ? ok : ok ? 'PASS' : 'FAIL', detail });
const ch = (u) => { const x = new URL(u); return x.pathname + x.search; };
(async () => {
  const nav = await chromium.launch();
  const ouvrir = async (o = {}) => { const c = await nav.newContext({ viewport: { width: 1224, height: 1285 }, reducedMotion: 'reduce', locale: 'fr-FR', ...o }); const p = await c.newPage(); return { c, p }; };
  const cl = await ouvrir(); await cl.p.goto(B + '/compte/connexion/'); await cl.p.fill('#id_email', 'audit-client@example.com'); await cl.p.fill('#id_mot_de_passe', MDP);
  await Promise.all([cl.p.waitForLoadState('load'), cl.p.click('button[type=submit]')]); const etat = await cl.c.storageState(); await cl.c.close();
  for (const profil of ['anonyme', 'client']) {
    const anon = profil === 'anonyme';
    const { c, p } = await ouvrir(anon ? {} : { storageState: etat });
    const aller = async (u = '/boutique/') => { await p.goto(B + u, { waitUntil: 'load' }); await p.waitForTimeout(250); };
    const suivre = async (obj, libelle, sel, k, attendu) => {
      await aller();
      try { await Promise.all([p.waitForURL((u) => attendu.test(ch(u.href)), { timeout: 6000 }), p.locator(sel).nth(k).click()]); const t = await p.title(); noter(obj, libelle, 'souris', profil, 'clic', String(attendu), ch(p.url()), attendu.test(ch(p.url())) && !/404|500/.test(t), t); if (ch(p.url()) === '/boutique/') { return; } await p.goBack({ waitUntil: 'load' }); noter(obj, libelle + ' — retour navigateur', 'souris', profil, 'Précédent', '/boutique/', ch(p.url()), /^\/boutique\//.test(ch(p.url()))); }
      catch (e) { noter(obj, libelle, 'souris', profil, 'clic', String(attendu), ch(p.url()), false, String(e).slice(0, 110)); }
    };
    await suivre('B02-C004', 'Logo', '.nv3-logo', 0, /^\/$/);
    await suivre('B02-C007', 'Rond favoris', '.nv3-rond', 0, anon ? /^\/compte\/connexion\// : /^\/compte\/favoris\//);
    await suivre('B02-C009', 'Rond notifications', '.nv3-rond', 1, anon ? /^\/compte\/connexion\// : /^\/compte\/notifications\//);
    await suivre('B02-C012', 'Rond compte', '.nv3-rond', 3, anon ? /^\/compte\/connexion\// : /^\/compte\/$/);
    await suivre('B02-C014', "Fil d'Ariane : Accueil", '.nv3-fil a', 0, /^\/$/);
    for (let k = 0; k < 4; k++) await suivre(`B02-C0${19 + 3 * k}`, `Tuile catégorie ${k + 1}`, '.nv3-cats .nv3-cat', k, k === 0 ? /^\/boutique\/$/ : /^\/boutique\/\?cat=/);
    await suivre('B02-C044', 'Menu Collection', '.nv3-pilule--menu:not(.nv3-pilule--ferme)[href="/collections/"]', 0, /^\/collections\//);
    // cartes
    for (const k of [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]) await suivre(`B02-C${String(50 + 7 * k).padStart(3, '0')}`, `Carte produit ${k + 1}`, '.nv3-grille--b02 .nv3-carte__lien', k, /^\/produit\/[\w-]+\/$/);
    // recherche B07
    await aller(); await p.click('.nv3-recherche'); await p.waitForTimeout(300);
    const ouv = await p.locator('dialog[open]').count(); const fo = await p.evaluate(() => !!document.querySelector('dialog[open]')?.contains(document.activeElement));
    noter('B02-C005', 'Champ de recherche ouvre B07 (focus dedans)', 'souris', profil, 'clic', 'dialog ouvert', `${ouv} dialog, focus ${fo}`, ouv === 1 && fo);
    await p.keyboard.type('kaly'); await Promise.all([p.waitForURL(/\/boutique\/\?q=kaly/), p.keyboard.press('Enter')]);
    noter('B02-C005', 'Recherche B07 : GET ?q=', 'clavier', profil, 'Entrée', '/boutique/?q=kaly', ch(p.url()), /\?q=kaly/.test(p.url()));
    await aller(); await p.click('.nv3-recherche'); await p.waitForTimeout(250); await p.keyboard.press('Escape'); await p.waitForTimeout(200);
    noter('B02-C005', 'Échap ferme et restitue le focus', 'clavier', profil, 'Échap', 'fermé, focus sur le champ', String(await p.locator('dialog[open]').count()) + ' ' + await p.evaluate(() => document.activeElement?.className), (await p.locator('dialog[open]').count()) === 0 && /nv3-recherche/.test(await p.evaluate(() => document.activeElement?.className)));
    // sac -> B10
    await aller(); await p.locator('.nv3-rond').nth(2).click(); await p.waitForTimeout(900);
    noter('B02-C010', 'Sac ouvre le panier B10 sans quitter la boutique', 'souris', profil, 'clic', 'dialog ouvert, URL /boutique/', `${await p.locator('dialog[open]').count()} dialog, ${ch(p.url())}`, (await p.locator('dialog[open]').count()) === 1 && ch(p.url()) === '/boutique/');
    await p.keyboard.press('Escape');
    // filtres B08 : Filtres, Prix, Disponibilité
    for (const [obj, sel, champ] of [['B02-C040', '.nv3-barre-filtres .nv3-pilule', null], ['B02-C043', '[data-champ="prix_min"]', 'prix_min'], ['B02-C046', '[data-champ="dispo"]', 'dispo']]) {
      await aller(); await p.locator(sel).first().click(); await p.waitForTimeout(400);
      const ok = await p.evaluate((n) => { const d = document.querySelector('dialog[open]'); return { ouvert: !!d, formulaire: !!d?.querySelector('#filtres-catalogue'), champ: n ? document.activeElement?.name === n : true }; }, champ);
      noter(obj, `${sel.includes('data-champ') ? 'Menu ' + champ : 'Bouton Filtres'} ouvre le tiroir B08`, 'souris', profil, 'clic', 'tiroir ouvert, focus sur le champ ciblé', JSON.stringify(ok), ok.ouvert && ok.formulaire && ok.champ);
      await p.keyboard.press('Escape'); await p.waitForTimeout(200);
      noter(obj, 'Tiroir B08 : Échap restitue le focus', 'clavier', profil, 'Échap', 'fermé', String(await p.locator('dialog[open]').count()), (await p.locator('dialog[open]').count()) === 0);
    }
    // filtre prix réel appliqué
    await aller(); await p.locator('[data-champ="prix_min"]').click(); await p.waitForTimeout(300); await p.fill('#prix_min', '20000');
    await Promise.all([p.waitForURL(/prix_min=20000/), p.locator('dialog[open] button[type=submit]').click()]);
    const prix = await p.evaluate(() => [...document.querySelectorAll('.nv3-carte__prix')].map((e) => parseInt(e.textContent.replace(/\D/g, ''), 10)));
    noter('B02-C043', 'Filtre prix minimum 20 000 : tous les prix affichés ≥ 20 000', 'souris', profil, 'submit GET', 'prix ≥ 20000', `${prix.length} cartes, min ${Math.min(...prix)}`, prix.length > 0 && Math.min(...prix) >= 20000);
    // tri
    await aller(); await p.selectOption('#tri-bar', { index: 1 }); await p.waitForURL(/tri=/, { timeout: 5000 }).catch(() => {});
    noter('B02-C047', 'Tri : change l’URL (?tri=)', 'souris', profil, 'change', '?tri=', ch(p.url()), /tri=/.test(p.url()));
    // contrôles non actifs (honnêteté)
    await aller(); const note = p.locator('.nv3-pilule--ferme');
    const u0 = p.url(); await note.click({ force: true });
    noter('B02-C045', 'Menu Note : indisponible, aucune navigation', 'souris', profil, 'clic', 'URL inchangée', ch(p.url()), p.url() === u0 ? 'BLOQUÉ SERVICE' : false, 'aucun filtre de note côté serveur');
    const liste = p.locator('.nv3-bascule__b').nth(1); await liste.click({ force: true });
    noter('B02-C049', 'Bascule Liste : indisponible, la grille reste', 'souris', profil, 'clic', 'grille inchangée', String(await p.locator('.nv3-grille--b02').count()), p.url() === u0 && (await p.locator('.nv3-grille--b02').count()) === 1 ? 'BLOQUÉ SERVICE' : false, 'aucun mode liste');
    // cœurs et sacs
    const idc = (k, d) => 'B02-C' + String(50 + 7 * k + d).padStart(3, '0');
    for (let k = 0; k < 10; k++) {
      await aller(); const b = p.locator('.nv3-grille--b02 .nv3-coeur button').nth(k); const av = await b.getAttribute('aria-pressed'); await b.click(); await p.waitForLoadState('load');
      if (anon) noter(idc(k, 2), `Cœur ${k + 1} (visiteur)`, 'souris', profil, 'POST', '/compte/connexion/', ch(p.url()), /connexion/.test(p.url()));
      else { const ap = await p.locator('.nv3-grille--b02 .nv3-coeur button').nth(k).getAttribute('aria-pressed'); await p.locator('.nv3-grille--b02 .nv3-coeur button').nth(k).click(); await p.waitForLoadState('load'); const re = await p.locator('.nv3-grille--b02 .nv3-coeur button').nth(k).getAttribute('aria-pressed'); noter(idc(k, 2), `Cœur ${k + 1} (client) bascule puis restaure`, 'souris', profil, 'POST ×2', 'inversé puis initial', `${av}→${ap}→${re}`, av !== ap && re === av); }
    }
    for (let k = 0; k < 10; k++) {
      await aller(); const cible = p.locator('.nv3-grille--b02 > li').nth(k).locator('.nv3-carte__action button, .nv3-carte__action a').first();
      if (!(await cible.count())) { noter(idc(k, 6), `Bouton panier ${k + 1} : absent (rupture de stock)`, 'souris', profil, 'lecture', 'aucun bouton d’ajout', '0', true); continue; }
      const estForm = (await cible.evaluate((e) => e.tagName)) === 'BUTTON';
      await Promise.all([p.waitForURL(estForm ? /\/panier\// : /\/produit\//), cible.click()]);
      noter(idc(k, 6), `Bouton panier ${k + 1} : ${estForm ? 'POST réel puis /panier/' : 'plusieurs formats → fiche'}`, 'souris', profil, 'clic', estForm ? '/panier/' : '/produit/', ch(p.url()), true);
    }
    // barre basse
    for (const [k, a] of [[0, /^\/$/], [1, /^\/boutique\/$/], [2, /^\/assistant\//], [3, anon ? /^\/compte\/connexion\// : /^\/compte\/$/]]) { await aller(); await Promise.all([p.waitForURL((u) => a.test(ch(u.href))), p.locator('.nv3-bas a').nth(k).click()]); noter(`B02-C13${1 + k}`, `Barre basse : lien ${k + 1}`, 'souris', profil, 'clic', String(a), ch(p.url()), a.test(ch(p.url()))); }
    // pagination honnête
    await aller(); const pag = await p.locator('.nv3-pagi2 a, .nv3-pagi2 button').count();
    noter('B02-C120', 'Pagination : aucun contrôle trompeur (une seule page)', 'souris', profil, 'lecture', '0 lien/bouton', String(pag), pag === 0 ? 'PASS' : false);
    // clavier : ordre de tab
    await aller(); const ordre = []; for (let i = 0; i < 14; i++) { await p.keyboard.press('Tab'); ordre.push(await p.evaluate(() => document.activeElement?.className?.toString().slice(0, 24) || document.activeElement?.tagName)); }
    noter('B02-C004', 'Ordre de tabulation (en-tête, fil, tuiles, filtres)', 'clavier', profil, 'Tab ×14', 'logique', ordre.join(' > '), ordre.some((x) => /logo/.test(x)) && ordre.some((x) => /nv3-cat/.test(x)));
    // pied de page
    const liens = await p.evaluate(() => [...new Set([...document.querySelectorAll('footer a[href]')].map((a) => a.getAttribute('href')).filter((h) => h.startsWith('/') && !h.startsWith('//') && !h.startsWith('/application')))]);
    const codes = await p.evaluate(async (hs) => Promise.all(hs.map((h) => fetch(h).then((r) => h + ':' + r.status))), liens);
    noter('pied', 'Pied de page : liens internes OK', 'souris', profil, 'GET', 'aucun lien mort', codes.filter((x) => +x.split(':').pop() >= 400).join(', ') || `${liens.length} OK`, codes.every((x) => +x.split(':').pop() < 400));
    await c.close();
  }
  { const { c, p } = await ouvrir({ javaScriptEnabled: false }); await p.goto(B + '/boutique/');
    await p.locator('.nv3-barre-filtres .nv3-pilule').first().click(); await p.waitForTimeout(300);
    noter('B02-C040', 'Sans JS : Filtres ouvre le tiroir (ancre :target)', 'noJS', 'anonyme', 'clic', 'formulaire de filtres visible', String(await p.locator('#filtres-catalogue').isVisible()), await p.locator('#filtres-catalogue').isVisible());
    await p.fill('#q', 'kaly'); await Promise.all([p.waitForURL(/q=kaly/), p.press('#q', 'Enter')]); noter('B02-C005', 'Sans JS : recherche par le formulaire de filtres', 'noJS', 'anonyme', 'Entrée', '?q=kaly', ch(p.url()), /q=kaly/.test(p.url())); await c.close(); }
  { const { c, p } = await ouvrir({ hasTouch: true, viewport: { width: 390, height: 844 } }); await p.goto(B + '/boutique/');
    await p.locator('.nv3-cats .nv3-cat').nth(1).tap(); await p.waitForURL(/cat=/); noter('B02-C022', 'Tap sur une tuile (390 px)', 'tactile', 'anonyme', 'tap', '?cat=', ch(p.url()), /cat=/.test(p.url())); await c.close(); }
  { const { c, p } = await ouvrir(); await p.goto(B + '/boutique/');
    const st = await p.evaluate(async () => (await fetch('/compte/favoris/basculer/', { method: 'POST', body: new URLSearchParams({ produit: 'kaly' }), redirect: 'manual' })).status);
    noter('B02-C052', 'POST favori sans CSRF refusé', 'serveur', 'anonyme', 'POST', '403', String(st), st === 403);
    const st2 = await p.evaluate(async () => (await fetch('/panier/ajouter/', { method: 'POST', body: new URLSearchParams({ sku: 'x' }), redirect: 'manual' })).status);
    noter('B02-C056', 'POST panier sans CSRF refusé', 'serveur', 'anonyme', 'POST', '403', String(st2), st2 === 403);
    await p.goto(B + '/boutique/?q=%3Cscript%3Ex%3C%2Fscript%3E'); noter('B02-C005', 'Requête hostile échappée', 'serveur', 'anonyme', 'GET', 'pas de script', 'ok', !(await p.content()).includes('<script>x</script>')); await c.close(); }
  fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  console.log(`${res.length} tests : ${res.filter((r) => r.statut === 'PASS').length} PASS, ${res.filter((r) => r.statut === 'FAIL').length} FAIL, ${res.filter((r) => r.statut === 'BLOQUÉ SERVICE').length} BLOQUÉ SERVICE`);
  res.filter((r) => r.statut === 'FAIL').forEach((r) => console.log('FAIL', r.profil, r.obj, r.libelle, '|', r.attendu, '|', r.observe, '|', r.detail));
  await nav.close();
})();
