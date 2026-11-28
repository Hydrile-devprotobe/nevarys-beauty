// D08 — parrainage : ouverture, lien, inscription du filleul, conversion, historique masqué, WORKSHOP (base jetable).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const t = Date.now();
const emailA = `parrain-${t}@example.com`, emailB = `filleul-${t}@example.com`;
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const shell = code => execSync(`uv run python manage.py shell -c "${code.replace(/"/g, '\\"')}" 2>/dev/null`, { env, encoding: 'utf8' }).trim().split('\n').pop();
const codeOtp = () => { const o = execSync('uv run python manage.py nevarys_taches --une-fois 2>&1', { env, encoding: 'utf8' }); const m = [...o.matchAll(/Votre code NÉVARYS : (\d{6})/g)]; return m[m.length - 1][1]; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
async function workshop(b, largeur = 1440) {
  const c = await b.newContext({ viewport: { width: largeur, height: 900 } }); const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', MDP);
  await nav(p, p.click('button[type=submit]')); return [c, p];
}
async function inscrire(p, email) {
  await p.fill('#id_email', email); await p.fill('#id_mot_de_passe', MDP); await p.check('#id_cgv');
  await nav(p, p.click('main form button[type=submit]'));
  await p.fill('#id_code', codeOtp()); await nav(p, p.click('main form button[type=submit]'));
}
(async () => {
  shell("from loyalty.models import *; ParametresFidelite.objects.update_or_create(pk=1, defaults={'actif': False, 'parrainage_actif': False})");
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  const [cd, d] = await workshop(b); d.on('pageerror', e => erreurs.push(String(e)));
  await d.goto(W + '/fidelite/regles/');
  ok('règles de parrainage : 200 / 200 / 10', (await d.inputValue('#id_points_parrain')) === '200' && (await d.inputValue('#id_points_filleul')) === '200' && (await d.inputValue('#id_parrainage_max_an')) === '10');
  await d.getByRole('button', { name: 'Ouvrir le programme' }).click(); await nav(d, d.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  await d.getByRole('button', { name: 'Ouvrir le parrainage' }).click(); await nav(d, d.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('Direction : programme et parrainage ouverts', /Parrainage ouvert/.test(await d.textContent('main')));
  // Parrain
  const ca = await b.newContext({ viewport: { width: 390, height: 844 } }); const a = await ca.newPage(); a.on('pageerror', e => erreurs.push(String(e)));
  await a.goto(B + '/compte/inscription/'); await inscrire(a, emailA);
  await a.goto(B + '/compte/parrainage/');
  const code = (await a.textContent('#code-parrainage')).trim(); const lien = await a.inputValue('#lien-parrainage');
  ok('parrain : code et lien affichés', /^[A-Z0-9]{8}$/.test(code) && lien.endsWith(`/parrainage/${code}/`), code);
  await a.screenshot({ path: `${CAPT}/d08-parrainage-390.png`, fullPage: true });
  // Filleul via le lien
  const cb = await b.newContext({ viewport: { width: 390, height: 844 } }); const f = await cb.newPage(); f.on('pageerror', e => erreurs.push(String(e)));
  await f.goto(B + `/parrainage/${code}/`);
  ok('filleul : redirigé vers l’inscription avec message d’invitation', /\/compte\/inscription\//.test(f.url()) && /Un proche vous invite/.test(await f.textContent('body')));
  await f.screenshot({ path: `${CAPT}/d08-invitation-390.png`, fullPage: true });
  await inscrire(f, emailB);
  ok('filleul : compte créé et rattaché', shell(`from loyalty.models import *; print(Parrainage.objects.filter(filleul__email='${emailB}', statut='en_attente').count())`) === '1');
  // Première commande du filleul, payée et livrée (préparation de données ; la logique est couverte par les tests)
  shell(`from django.utils import timezone; from orders import services as cs; from orders.models import Commande; from catalog.models import *; from loyalty import parrainage, services; m=marche_actif(); z=ZoneLivraison.objects.filter(marche=m).first(); v=Variante.objects.filter(produit__nature='simple', produit__statut='publie', actif=True, stock_physique__gt=3).first(); c=cs.creer_commande(m,[cs.LigneDemandee(v.sku,1)], cs.Coordonnees('Filleul Test','+237677123456','${emailB}',z.slug,z.quartiers[0],''),'mtn','web',fournisseur='simule'); Commande.objects.filter(pk=c.pk).update(statut_paiement='paye', paye_le=timezone.now(), statut_logistique='livree', livree_le=timezone.now()); c.refresh_from_db(); services.crediter_livraison(c); parrainage.convertir(c); print('ok')`);
  await a.goto(B + '/compte/parrainage/');
  ok('parrain : 1 converti, 200 points gagnés', /Convertis\s*1/.test((await a.textContent('main')).replace(/\s+/g, ' ')) && /Points gagnés\s*200/.test((await a.textContent('main')).replace(/\s+/g, ' ')));
  await a.screenshot({ path: `${CAPT}/d08-parrainage-converti-390.png`, fullPage: true });
  await a.goto(B + '/compte/parrainage/historique/');
  ok('historique : filleul masqué, état converti', /f\*\*\*@e\*\*\*\.com/.test(await a.textContent('main')) && !(await a.textContent('main')).includes(emailB) && /Converti/.test(await a.textContent('main')));
  await a.screenshot({ path: `${CAPT}/d08-parrainage-historique-390.png`, fullPage: true });
  await f.goto(B + '/compte/fidelite/'); ok('filleul : points de bienvenue reçus', /\d{3}\s*points/.test((await f.textContent('.carte-fidelite')).replace(/\s+/g, ' ')) && !/\b0\s*points/.test(await f.textContent('.carte-fidelite')));
  await d.goto(W + '/fidelite/parrainage/'); ok('WORKSHOP : parrainage visible avec indicateurs', (await d.textContent('main')).includes(emailB) && /Taux de conversion/.test(await d.textContent('main')));
  await d.screenshot({ path: `${CAPT}/d08-workshop-parrainage-1440.png`, fullPage: true });
  await d.goto(W + '/fidelite/parrainage/conversions/'); await d.screenshot({ path: `${CAPT}/d08-workshop-conversions-1440.png`, fullPage: true });
  ok('WORKSHOP : conversions récentes', /Converti/.test(await d.textContent('main')));
  for (const l of [320, 360, 375, 390, 412, 430, 600, 768, 820, 1024, 1180, 1280, 1366, 1440, 1536, 1920]) {
    const c = await b.newContext({ viewport: { width: l, height: 900 } }); const r = await c.newPage();
    await r.goto(B + '/compte/connexion/'); await r.fill('#id_email', emailA); await r.fill('#id_mot_de_passe', MDP); await nav(r, r.click('main form button[type=submit]'));
    for (const chemin of ['/compte/parrainage/', '/compte/parrainage/historique/']) { await r.goto(B + chemin); await r.waitForLoadState('networkidle'); const x = await debordement(r); if (x > 1) ok(`BEAUTY ${chemin} ${l}px`, false, String(x)); }
    await c.close();
    const [cw, w] = await workshop(b, l);
    for (const chemin of ['/fidelite/parrainage/', '/fidelite/parrainage/conversions/', '/fidelite/regles/']) { await w.goto(W + chemin); await w.waitForLoadState('networkidle'); const x = await debordement(w); if (x > 1) ok(`WORKSHOP ${chemin} ${l}px`, false, String(x)); }
    await cw.close();
  }
  ok('16 largeurs : aucun défilement horizontal signalé ci-dessus', process.exitCode !== 1);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  shell("from loyalty.models import *; ParametresFidelite.objects.update(actif=False, parrainage_actif=False)");
  await b.close();
})();
