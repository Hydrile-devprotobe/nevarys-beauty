// D06 — promotions, codes, vente flash, bannière, validation Direction (base d'audit jetable uniquement).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const shell = code => execSync(`uv run python manage.py shell -c "${code.replace(/"/g, '\\"')}" 2>/dev/null`, { env, encoding: 'utf8' }).trim().split('\n').pop();
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const local = ms => new Date(Date.now() + 3600e3 + ms).toISOString().slice(0, 16); // heure de Douala (UTC+1)
const sfx = String(Date.now() % 100000);
async function connecter(b, mail) {
  const c = await b.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/');
  await p.fill('input[name=username]', mail); await p.fill('input[name=password]', MDP);
  await nav(p, p.click('button[type=submit]'));
  return [c, p];
}
async function creer(p, champs, bouton) {
  await p.goto(W + '/promotions/nouvelle/');
  for (const [id, v] of Object.entries(champs)) {
    if (['type', 'type_remise'].includes(id)) await p.selectOption(`#id_${id}`, v); else await p.fill(`#id_${id}`, v);
  }
  await nav(p, p.getByRole('button', { name: 'Enregistrer en brouillon' }).click());
  return p.url().match(/\/promotions\/(\d+)\//)[1];
}
(async () => {
  shell("from promotions.models import *; Promotion.objects.update(statut='suspendue'); Banniere.objects.update(actif=False)");
  const slug = shell("from catalog.models import *; v=Variante.objects.filter(produit__nature='simple', produit__statut='publie', actif=True, stock_physique__gt=3).order_by('pk').first(); print(v.produit.slug)");
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  // 1. Catalogue crée un code 10 % (sous le seuil) et le publie seul ; une vente flash 30 % exige la Direction
  const [cc, k] = await connecter(b, 'catalogue@nevarys.test');
  k.on('pageerror', e => erreurs.push(String(e)));
  const code = `RECETTE${sfx}`;
  const idCode = await creer(k, { nom: `Code recette ${sfx}`, type: 'code', code, type_remise: 'pourcentage', valeur: '10' });
  await nav(k, k.getByRole('button', { name: 'Activer' }).click());
  ok('code 10 % activé par le rôle Catalogue (sous le seuil)', /Active/.test(await k.textContent('.w-titre')));
  const idFlash = await creer(k, { nom: `Flash recette ${sfx}`, type: 'flash', type_remise: 'pourcentage', valeur: '30', debut: local(-3600e3), fin: local(5 * 3600e3) });
  await nav(k, k.getByRole('button', { name: 'Soumettre à la Direction' }).click());
  ok('vente flash 30 % : soumise à la Direction, pas active', /valider/i.test(await k.textContent('.w-titre')) || /Direction/.test(await k.textContent('main')));
  await k.screenshot({ path: `${CAPT}/d06-workshop-flash-a-valider-1440.png`, fullPage: true });
  ok('Catalogue ne peut pas valider (le bouton n’existe pas)', (await k.getByRole('button', { name: 'Valider et activer' }).count()) === 0);
  // 2. BEAUTY avant validation : la vente flash n'est pas visible
  const cb = await b.newContext({ viewport: { width: 390, height: 844 } });
  const p = await cb.newPage();
  p.on('pageerror', e => erreurs.push(String(e)));
  ok('avant validation : /promotions/ sans la vente flash', !(await (await p.goto(B + '/promotions/')).text()).includes(`Flash recette ${sfx}`));
  // 3. La Direction valide
  const [cd, d] = await connecter(b, 'direction@nevarys.test');
  d.on('pageerror', e => erreurs.push(String(e)));
  await d.goto(W + `/promotions/${idFlash}/`);
  await nav(d, d.getByRole('button', { name: 'Valider et activer' }).click());
  ok('Direction : vente flash validée et active, validation tracée', /Active/.test(await d.textContent('.w-titre')) && /Validée par/.test(await d.textContent('main')));
  await d.screenshot({ path: `${CAPT}/d06-workshop-flash-validee-1440.png`, fullPage: true });
  await d.goto(W + '/promotions/bannieres/nouvelle/');
  await d.fill('#id_texte', `Vente flash ${sfx} : -30 %`); await d.fill('#id_lien', '/promotions/'); await d.check('#id_actif');
  await nav(d, d.getByRole('button', { name: 'Enregistrer' }).click());
  ok('bannière créée et active', (await d.textContent('main')).includes(`Vente flash ${sfx}`));
  await d.goto(W + '/promotions/'); await d.screenshot({ path: `${CAPT}/d06-workshop-liste-1440.png`, fullPage: true });
  // 4. BEAUTY : bannière, liste, détail, fiche produit remisée, compte à rebours qui avance
  await p.goto(B + '/');
  ok('bannière visible en haut de BEAUTY', (await p.textContent('.b-banniere')).includes(`Vente flash ${sfx}`));
  await p.goto(B + '/promotions/'); await p.waitForLoadState('networkidle');
  ok('liste publique : vente flash, compte à rebours', (await p.textContent('main')).includes(`Flash recette ${sfx}`) && (await p.locator('[data-compte-a-rebours]').count()) > 0);
  await p.screenshot({ path: `${CAPT}/d06-promotions-390.png`, fullPage: true });
  await p.goto(B + '/promotions/' + (shell(`from promotions.models import *; print(Promotion.objects.get(pk=${idFlash}).slug)`)) + '/');
  ok('détail : produits concernés et compte à rebours', (await p.locator('[data-compte-a-rebours]').count()) > 0);
  await p.screenshot({ path: `${CAPT}/d06-promotion-detail-390.png`, fullPage: true });
  await p.goto(B + `/produit/${slug}/`);
  ok('fiche produit : prix barré et prix remisé', (await p.locator('.prix-barre').count()) > 0);
  const t1 = await p.textContent('[data-compte-a-rebours] time'); await p.waitForTimeout(2200);
  const t2 = await p.textContent('[data-compte-a-rebours] time');
  ok('compte à rebours dynamique', t1 !== t2, `${t1} → ${t2}`);
  await p.screenshot({ path: `${CAPT}/d06-fiche-flash-390.png`, fullPage: true });
  // 5. Panier : le code moins avantageux est expliqué ; la promotion flash s'applique et passe au paiement
  await nav(p, p.locator('.form-achat button[type=submit]').first().click());
  await p.goto(B + '/panier/');
  await p.fill('#code-promo', code); await nav(p, p.getByRole('button', { name: 'Appliquer' }).click());
  const panier = await p.textContent('main');
  ok('panier : remise de la vente flash affichée', /Flash recette/.test(panier) && /−/.test(panier));
  ok('panier : code moins avantageux, non cumulable, expliqué', /cumulable/.test(panier));
  await p.screenshot({ path: `${CAPT}/d06-panier-390.png`, fullPage: true });
  await p.goto(B + '/commande/');
  ok('commande : remise reprise dans le récapitulatif', /Flash recette/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d06-commande-390.png`, fullPage: true });
  // 6. Suspension : l'effet est immédiat
  await d.goto(W + `/promotions/${idFlash}/`);
  await d.getByRole('button', { name: 'Suspendre' }).click();
  ok('suspension : dialogue de confirmation', (await d.locator('dialog.dialogue-confirmation[open]').count()) === 1);
  await nav(d, d.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  await p.goto(B + `/produit/${slug}/`);
  ok('suspendue : prix barré retiré immédiatement', (await p.locator('.prix-barre').count()) === 0);
  // 7. Responsive : toutes les largeurs du référentiel
  await d.goto(W + `/promotions/${idFlash}/`); await nav(d, d.getByRole('button', { name: 'Activer' }).click());
  for (const l of [320, 360, 375, 390, 412, 430, 600, 768, 820, 1024, 1180, 1280, 1366, 1440, 1536, 1920]) {
    const c = await b.newContext({ viewport: { width: l, height: 900 } });
    const r = await c.newPage();
    for (const chemin of ['/promotions/', '/panier/', `/produit/${slug}/`]) { await r.goto(B + chemin); await r.waitForLoadState('networkidle'); const x = await debordement(r); if (x > 1) ok(`BEAUTY ${chemin} ${l}px sans défilement horizontal`, false, String(x)); }
    await c.close();
    const cw = await b.newContext({ viewport: { width: l, height: 900 } }); const w = await cw.newPage();
    await w.goto(W + '/comptes/connexion/'); await w.fill('input[name=username]', 'direction@nevarys.test'); await w.fill('input[name=password]', MDP); await nav(w, w.click('button[type=submit]'));
    for (const chemin of ['/promotions/', `/promotions/${idFlash}/`, '/promotions/bannieres/', '/promotions/nouvelle/']) { await w.goto(W + chemin); await w.waitForLoadState('networkidle'); const x = await debordement(w); if (x > 1) ok(`WORKSHOP ${chemin} ${l}px sans défilement horizontal`, false, String(x)); }
    await cw.close();
  }
  ok('16 largeurs : aucun défilement horizontal signalé ci-dessus', process.exitCode !== 1);
  // 8. Droits
  const [cl, lg] = await connecter(b, 'logistique@nevarys.test');
  ok('Logistique : promotions refusées (403)', (await lg.goto(W + '/promotions/')).status() === 403);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  shell("from promotions.models import *; Promotion.objects.filter(pk__in=[%s,%s]).update(statut='suspendue'); Banniere.objects.update(actif=False)".replace('%s', idCode).replace('%s', idFlash));
  await b.close();
})();
