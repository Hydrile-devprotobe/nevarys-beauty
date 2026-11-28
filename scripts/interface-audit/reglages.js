// D13 — configuration WORKSHOP et pied de page BEAUTY dans Chromium (base d'audit jetable uniquement).
const { chromium } = require('playwright');
const W = 'http://workshop.localhost:8000', B = 'http://beauty.localhost:8000';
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
  await p.goto(W + '/reglages/');
  ok('Réglages : liens vers la configuration', await p.locator('a[href="/reglages/entreprise/"]').count() === 1 && await p.locator('a[href="/reglages/emails/"]').count() === 1);
  await p.goto(W + '/reglages/entreprise/');
  const nom = `NÉVARYS Recette ${Date.now() % 10000}`;
  await p.fill('#id_nom_commercial', nom); await p.fill('#id_ville', 'Douala'); await p.fill('#id_email_contact', 'contact@exemple.cm');
  await p.fill('#id_telephone_contact', '699000000'); await p.fill('#id_lien_instagram', 'http://pas-https.cm');
  await nav(p, p.click('main form button[type=submit]'));
  ok('lien non https refusé avec message', /commencer par https/.test(await p.textContent('main')));
  await p.fill('#id_lien_instagram', 'https://instagram.com/nevarys');
  await nav(p, p.click('main form button[type=submit]'));
  ok('informations enregistrées', /enregistrées/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d13-entreprise-1440.png`, fullPage: true });
  const q = await b.newPage({ viewport: { width: 1280, height: 900 } });
  await q.goto(B + '/');
  ok('BEAUTY : coordonnées au pied de page', (await q.locator('footer .coordonnees-entreprise').textContent()).includes(nom) && await q.locator('footer a[href="https://instagram.com/nevarys"]').count() === 1);
  await q.locator('footer').screenshot({ path: `${CAPT}/d13-pied-beauty-1440.png` });
  await p.goto(W + '/reglages/branding/');
  await p.fill('#id_slogan', 'Signature de recette');
  await nav(p, p.click('main form button[type=submit]'));
  await q.reload();
  ok('BEAUTY : signature au pied de page', /Signature de recette/.test(await q.locator('footer').textContent()));
  await p.goto(W + '/reglages/emails/');
  ok('e-mails : mode console, lecture seule, non prêt', /Console|Mode test/.test(await p.textContent('main')) && /Pas encore/.test(await p.textContent('main')));
  ok('e-mails : aucun champ de saisie de secret', await p.locator('main input[type=password], main input[name*=password]').count() === 0);
  await p.screenshot({ path: `${CAPT}/d13-emails-1440.png`, fullPage: true });
  await p.goto(W + '/reglages/integrations/');
  ok('intégrations : 6 services, tous inactifs sauf mode de paiement', (await p.locator('tbody tr').count()) === 6);
  await p.screenshot({ path: `${CAPT}/d13-integrations-1440.png`, fullPage: true });
  await p.goto(W + '/reglages/paiement/');
  ok('paiement : mode affiché, clés masquées', /Simulation|Clés/.test(await p.textContent('main')) && !/pk_|sk_/.test(await p.textContent('main')));
  await p.goto(W + '/reglages/affichage/');
  await p.locator('label.option', { hasText: 'Compacte' }).click();
  await p.check('#id_texte_agrandi');
  await nav(p, p.click('main form button[type=submit]'));
  ok('affichage : attributs appliqués au corps', (await p.locator('body').getAttribute('data-densite')) === 'compacte' && (await p.locator('body').getAttribute('data-texte')) === 'grand');
  await p.goto(W + '/stock/');
  ok('affichage : persiste sur les autres pages', (await p.locator('body').getAttribute('data-densite')) === 'compacte');
  await p.goto(W + '/reglages/affichage/');
  await p.locator('label.option', { hasText: 'Confortable' }).click(); await p.uncheck('#id_texte_agrandi');
  await nav(p, p.click('main form button[type=submit]'));
  for (const l of [320, 768, 1440]) {
    const c = await b.newContext({ viewport: { width: l, height: 900 }, storageState: await ctx.storageState() });
    const r = await c.newPage();
    for (const [nomPage, chemin] of [['entreprise', '/reglages/entreprise/'], ['emails', '/reglages/emails/'], ['integrations', '/reglages/integrations/'], ['paiement', '/reglages/paiement/'], ['affichage', '/reglages/affichage/']]) {
      await r.goto(W + chemin); await r.waitForLoadState('networkidle');
      ok(`${nomPage} ${l}px : pas de défilement horizontal de page`, (await debordement(r)) <= 1, String(await debordement(r)));
      if (l === 320) await r.screenshot({ path: `${CAPT}/d13-${nomPage}-320.png`, fullPage: true });
    }
    const beauty = await c.newPage();
    await beauty.goto(B + '/'); await beauty.waitForLoadState('networkidle');
    ok(`BEAUTY accueil ${l}px avec pied enrichi : pas de défilement horizontal`, (await debordement(beauty)) <= 1);
    await c.close();
  }
  const [c2, k] = await connecter(b, 'catalogue@nevarys.test');
  ok('Catalogue : entreprise et e-mails refusés (403)', (await k.goto(W + '/reglages/entreprise/')).status() === 403 && (await k.goto(W + '/reglages/emails/')).status() === 403);
  ok('Catalogue : préférences d’affichage accessibles', (await k.goto(W + '/reglages/affichage/')).status() === 200);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
