// D07 — NÉVARYS PRIVILÈGE : ouverture par la Direction, points, niveaux, récompenses, bon personnel (base d'audit jetable).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const email = `club-${Date.now()}@example.com`;
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const shell = code => execSync(`uv run python manage.py shell -c "${code.replace(/"/g, '\\"')}" 2>/dev/null`, { env, encoding: 'utf8' }).trim().split('\n').pop();
const codeOtp = () => { const o = execSync('uv run python manage.py nevarys_taches --une-fois 2>&1', { env, encoding: 'utf8' }); const m = [...o.matchAll(/Votre code NÉVARYS : (\d{6})/g)]; return m[m.length - 1][1]; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
async function workshop(b, mail, largeur = 1440) {
  const c = await b.newContext({ viewport: { width: largeur, height: 900 } }); const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', mail); await p.fill('input[name=password]', MDP);
  await nav(p, p.click('button[type=submit]')); return [c, p];
}
(async () => {
  shell("from loyalty.models import *; ParametresFidelite.objects.update_or_create(pk=1, defaults={'actif': False}); Recompense.objects.all().delete()");
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  let debord = 0;
  const cb = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await cb.newPage();
  p.on('pageerror', e => erreurs.push(String(e)));
  // 1. Compte client
  await p.goto(B + '/compte/inscription/');
  await p.fill('#id_email', email); await p.fill('#id_mot_de_passe', MDP); await p.check('#id_cgv');
  await nav(p, p.click('main form button[type=submit]'));
  await p.fill('#id_code', codeOtp()); await nav(p, p.click('main form button[type=submit]'));
  await p.goto(B + '/compte/fidelite/');
  ok('programme fermé : annoncé honnêtement, solde 0', /pas encore ouvert/.test(await p.textContent('main')) && /0\s*points/.test(await p.textContent('.carte-fidelite')));
  await p.screenshot({ path: `${CAPT}/d07-club-ferme-390.png`, fullPage: true });
  // 2. La Direction règle, ouvre, crée une récompense, ajuste les points
  const [cd, d] = await workshop(b, 'direction@nevarys.test');
  d.on('pageerror', e => erreurs.push(String(e)));
  await d.goto(W + '/fidelite/regles/');
  ok('règles : valeurs de recette', (await d.inputValue('#id_fcfa_par_point')) === '100' && (await d.inputValue('#id_valeur_point')) === '5' && (await d.inputValue('#id_validite_mois')) === '12' && (await d.inputValue('#id_seuil_platinum')) === '500000');
  await d.getByRole('button', { name: 'Ouvrir le programme' }).click();
  await nav(d, d.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('Direction : programme ouvert (confirmation)', /Programme ouvert/.test(await d.textContent('main')));
  await d.goto(W + '/fidelite/recompenses/nouvelle/');
  await d.fill('#id_nom', 'Bon 2 500 FCFA'); await d.fill('#id_description', 'Un bon de réduction pour votre prochaine commande.'); await d.fill('#id_cout_points', '500'); await d.fill('#id_valeur_fcfa', '2500');
  await nav(d, d.getByRole('button', { name: 'Enregistrer' }).click());
  ok('récompense créée', (await d.textContent('main')).includes('Bon 2 500 FCFA'));
  await d.goto(W + `/fidelite/points/?q=${encodeURIComponent(email)}`);
  await d.fill('#pts', '1200'); await d.fill('#motif', 'Dotation de recette');
  await d.getByRole('button', { name: 'Enregistrer l’ajustement' }).click();
  await nav(d, d.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('ajustement motivé : 1200 points', /1200/.test(await d.textContent('main')));
  await d.screenshot({ path: `${CAPT}/d07-workshop-points-1440.png`, fullPage: true });
  await d.goto(W + '/fidelite/'); await d.screenshot({ path: `${CAPT}/d07-workshop-tableau-1440.png`, fullPage: true });
  await d.goto(W + '/fidelite/regles/'); await d.screenshot({ path: `${CAPT}/d07-workshop-regles-1440.png`, fullPage: true });
  // 3. Le client voit son club, ses niveaux, récompenses, et échange
  await p.goto(B + '/compte/fidelite/');
  ok('club : solde 1 200 points et valeur en FCFA', /1\s?200/.test(await p.textContent('.carte-fidelite')) && /6\s?000/.test(await p.textContent('.carte-fidelite')));
  // <progress> natif (rôle implicite progressbar) ou role=progressbar explicite : exactement une barre, avec nom accessible et valeur.
  const barres = p.getByRole('progressbar');
  const infoBarre = (await barres.count()) === 1 ? await barres.evaluate(e => ({ nom: e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') || '', valeur: e.tagName === 'PROGRESS' ? e.value : (e.hasAttribute('aria-valuenow') ? Number(e.getAttribute('aria-valuenow')) : NaN) })) : null;
  ok('barre de progression accessible', !!infoBarre && infoBarre.nom.length > 0 && Number.isFinite(infoBarre.valeur));
  await p.screenshot({ path: `${CAPT}/d07-club-390.png`, fullPage: true });
  await p.goto(B + '/compte/fidelite/niveaux/'); ok('niveaux : 4 paliers dont le courant', (await p.locator('.liste-niveaux li').count()) === 4 && (await p.locator('.liste-niveaux li.actuel').count()) === 1);
  await p.screenshot({ path: `${CAPT}/d07-niveaux-390.png`, fullPage: true });
  await p.goto(B + '/compte/fidelite/historique/'); ok('historique : ajustement visible', /Dotation de recette/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d07-historique-390.png`, fullPage: true });
  await p.goto(B + '/compte/fidelite/recompenses/'); ok('récompenses : carte visible', /Bon 2 500 FCFA/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d07-recompenses-390.png`, fullPage: true });
  await p.getByRole('link', { name: 'Bon 2 500 FCFA' }).click(); await p.waitForLoadState('load');
  await p.screenshot({ path: `${CAPT}/d07-recompense-390.png`, fullPage: true });
  await p.getByRole('button', { name: 'Échanger mes points' }).click();
  ok('échange : dialogue de confirmation', (await p.locator('dialog.dialogue-confirmation[open]').count()) === 1);
  await nav(p, p.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('échange : bon personnel affiché, solde 700', /Mes bons/.test(await p.textContent('main')) && /700/.test(await p.textContent('.carte-fidelite')));
  await p.goto(B + '/compte/fidelite/utiliser/'); await p.fill('#points', '10'); await nav(p, p.getByRole('button', { name: 'Obtenir mon bon' }).click());
  ok('conversion libre : minimum refusé avec message', /au moins 200/.test(await p.textContent('main')) && (await p.locator('#points[aria-invalid=true]').count()) === 1);
  await p.screenshot({ path: `${CAPT}/d07-utiliser-erreur-390.png`, fullPage: true });
  // 4. Droits
  const [cl, lg] = await workshop(b, 'logistique@nevarys.test');
  ok('Logistique : PRIVILÈGE refusé (403)', (await lg.goto(W + '/fidelite/')).status() === 403);
  const [cc, ca] = await workshop(b, 'catalogue@nevarys.test');
  ok('Catalogue : PRIVILÈGE refusé, offres VIP autorisées', (await ca.goto(W + '/fidelite/regles/')).status() === 403 && (await ca.goto(W + '/fidelite/offres-vip/')).status() === 200);
  // 5. Toutes les largeurs du référentiel
  for (const l of [320, 360, 375, 390, 412, 430, 600, 768, 820, 1024, 1180, 1280, 1366, 1440, 1536, 1920]) {
    const c = await b.newContext({ viewport: { width: l, height: 900 } }); const r = await c.newPage();
    await r.goto(B + '/compte/connexion/'); await r.fill('#id_email', email); await r.fill('#id_mot_de_passe', MDP); await nav(r, r.click('main form button[type=submit]'));
    for (const chemin of ['/compte/fidelite/', '/compte/fidelite/historique/', '/compte/fidelite/niveaux/', '/compte/fidelite/recompenses/', '/compte/fidelite/utiliser/']) { await r.goto(B + chemin); await r.waitForLoadState('networkidle'); const x = await debordement(r); if (x > 1 && ++debord) ok(`BEAUTY ${chemin} ${l}px`, false, String(x)); }
    await c.close();
    const [cw, w] = await workshop(b, 'direction@nevarys.test', l);
    for (const chemin of ['/fidelite/', '/fidelite/regles/', '/fidelite/points/', '/fidelite/niveaux/', '/fidelite/recompenses/', '/fidelite/historique/', '/fidelite/offres-vip/']) { await w.goto(W + chemin); await w.waitForLoadState('networkidle'); const x = await debordement(w); if (x > 1 && ++debord) ok(`WORKSHOP ${chemin} ${l}px`, false, String(x)); }
    await cw.close();
  }
  ok('16 largeurs : aucun défilement horizontal signalé ci-dessus', debord === 0);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  shell("from loyalty.models import *; ParametresFidelite.objects.update(actif=False)");
  await b.close();
})();
