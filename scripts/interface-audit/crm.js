// D02 — CRM WORKSHOP dans Chromium : Direction (fiches, notes), Catalogue (agrégats seulement), Logistique (refusé).
const { chromium } = require('playwright');
const W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
async function connecter(b, email) {
  const c = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/');
  await p.fill('input[name=username]', email); await p.fill('input[name=password]', 'Prune-et-Or-2026!');
  await nav(p, p.click('button[type=submit]'));
  return [c, p];
}
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const [ctx, p] = await connecter(b, 'direction@nevarys.test');
  const erreurs = []; p.on('pageerror', e => erreurs.push(String(e)));
  ok('menu Direction : entrée Clients, onglet Segments', await p.locator('.w-menu a', { hasText: 'Clients' }).count() >= 1 && await (async () => { await p.goto(W + '/clients/'); return (await p.locator('nav.w-sections a[href="/clients/segments/"]').count()) === 1; })());
  await p.goto(W + '/clients/');
  const nb = await p.locator('tbody tr').count();
  ok('liste clients : lignes issues des commandes payées', nb >= 1, `${nb} ligne(s)`);
  ok('liste : segment, zone, commandes, payé 12 mois', /Segment/.test(await p.textContent('thead')) && /Payé \(12 mois\)/.test(await p.textContent('thead')));
  await p.fill('#q', 'zzz-introuvable');
  await nav(p, p.getByRole('button', { name: 'Filtrer' }).click());
  ok('recherche sans résultat : message', /Aucun client ne correspond/.test(await p.textContent('main')));
  await p.goto(W + '/clients/');
  await p.screenshot({ path: `${CAPT}/d02-clients-1440.png`, fullPage: true });
  await p.locator('tbody a').first().click(); await p.waitForLoadState('load');
  const texte = await p.textContent('main');
  ok('fiche : sections présentes', /Identité et chiffres/.test(texte) && /Préférences déduites/.test(texte) && /Historique des interactions/.test(texte) && /Notes internes/.test(texte));
  ok('fiche : consultation journalisée annoncée', /journalisée/.test(texte));
  const note = `Note de recette ${Date.now()}`;
  await p.fill('#texte', note);
  await nav(p, p.getByRole('button', { name: 'Ajouter la note' }).click());
  ok('note ajoutée', (await p.textContent('main')).includes(note));
  await p.screenshot({ path: `${CAPT}/d02-fiche-1440.png`, fullPage: true });
  let posts = 0; p.on('request', r => { if (r.method() === 'POST') posts++; });
  await p.locator('li', { hasText: note }).getByRole('button', { name: 'Supprimer' }).click();
  ok('suppression de note : dialogue de confirmation, aucun POST', await p.locator('dialog.dialogue-confirmation[open]').count() === 1 && posts === 0);
  await p.keyboard.press('Escape'); await p.waitForTimeout(150);
  await p.locator('li', { hasText: note }).getByRole('button', { name: 'Supprimer' }).click();
  await nav(p, p.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('note supprimée après confirmation', !(await p.textContent('main')).includes(note));
  await p.getByRole('link', { name: 'Historique d’achats' }).click(); await p.waitForLoadState('load');
  ok('historique d’achats : commandes et lignes', /Historique d’achats/.test(await p.textContent('h1')) && await p.locator('section.panneau').count() >= 1);
  await p.goto(W + '/clients/vip/');
  ok('page VIP : définition et mention « aucun avantage commercial »', /aucun avantage commercial/.test(await p.textContent('main')));
  await p.goto(W + '/clients/segments/');
  ok('segments : 6 lignes avec définitions', (await p.locator('tbody tr').count()) === 6);
  await p.screenshot({ path: `${CAPT}/d02-segments-1440.png`, fullPage: true });
  await p.goto(W + '/clients/preferences/');
  ok('préférences agrégées affichées', /Préférences clients \(agrégées\)/.test(await p.textContent('h1')));
  for (const l of [320, 768, 1440]) {
    const c = await b.newContext({ viewport: { width: l, height: 900 }, storageState: await ctx.storageState() });
    const q = await c.newPage();
    for (const [nom, chemin] of [['clients', '/clients/'], ['segments', '/clients/segments/'], ['preferences', '/clients/preferences/']]) {
      await q.goto(W + chemin); await q.waitForLoadState('networkidle');
      ok(`${nom} ${l}px : pas de défilement horizontal de page`, (await debordement(q)) <= 1, String(await debordement(q)));
      if (l !== 1440) await q.screenshot({ path: `${CAPT}/d02-${nom}-${l}.png`, fullPage: true });
    }
    await c.close();
  }
  // Catalogue : agrégats seulement
  const [c2, k] = await connecter(b, 'catalogue@nevarys.test');
  ok('Catalogue : segments accessibles', (await k.goto(W + '/clients/segments/')).status() === 200);
  ok('Catalogue : aucun lien vers le détail nominatif', await k.locator('a[href^="/clients/?segment="]').count() === 0);
  ok('Catalogue : liste nominative refusée (403)', (await k.goto(W + '/clients/')).status() === 403);
  ok('Catalogue : menu sans « Clients » nominatif', await (async () => { await k.goto(W + '/clients/segments/'); return (await k.locator('.w-menu a[href="/clients/"]').count()) === 0; })());
  const [c3, l] = await connecter(b, 'logistique@nevarys.test');
  ok('Logistique : CRM refusé (403)', (await l.goto(W + '/clients/segments/')).status() === 403 && (await l.goto(W + '/clients/')).status() === 403);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
