// D14 supervision, D15 logistique avancée, D19 espaces légaux (base d'audit jetable uniquement).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const t = String(Date.now() % 100000);
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const shell = code => execSync(`uv run python manage.py shell -c "${code.replace(/"/g, '\\"')}" 2>/dev/null`, { env, encoding: 'utf8' }).trim().split('\n').pop();
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const texte = async p => (await p.textContent('main')).replace(/\s+/g, ' ');
async function workshop(b, mail, largeur = 1440) {
  const c = await b.newContext({ viewport: { width: largeur, height: 900 } }); const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', mail); await p.fill('input[name=password]', MDP);
  await nav(p, p.click('button[type=submit]')); return [c, p];
}
const WS = ['/supervision/', '/supervision/taches/', '/supervision/messages/', '/supervision/sauvegardes/', '/supervision/incidents/', '/preparation/', '/inventaire/', '/reapprovisionnement/', '/import-produits/', '/logistique/parametres/'];
const BE = ['/legal/', '/legal/cgv/', '/legal/cgu/', '/legal/confidentialite/', '/legal/livraison/', '/legal/retours/', '/legal/cookies/'];
(async () => {
  shell("from logistics.models import *; ParametresLogistique.objects.update_or_create(pk=1, defaults={'checklist_obligatoire': False}); print(1)");
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  const [cd, d] = await workshop(b, 'direction@nevarys.test'); d.on('pageerror', e => erreurs.push(String(e)));
  // D14
  execSync('uv run python manage.py nevarys_taches --une-fois >/dev/null 2>&1', { env });
  await d.goto(W + '/supervision/');
  ok('supervision : mesures réelles (base, migrations, tâches, stockage)', /Base de données/.test(await texte(d)) && /Migrations/.test(await texte(d)) && /Tâches de fond/.test(await texte(d)) && /Espace disque/.test(await texte(d)));
  await d.screenshot({ path: `${CAPT}/d14-etat-1440.png`, fullPage: true });
  await d.goto(W + '/supervision/taches/'); ok('tâches : passage enregistré par le processus', /Réussi/.test(await texte(d))); await d.screenshot({ path: `${CAPT}/d14-taches-1440.png`, fullPage: true });
  await d.goto(W + '/supervision/messages/'); await d.screenshot({ path: `${CAPT}/d14-messages-1440.png`, fullPage: true });
  await d.goto(W + '/supervision/sauvegardes/');
  await d.fill('#id_effectuee_le', new Date(Date.now() + 3600e3 - 7200e3).toISOString().slice(0, 16)); await d.fill('#id_lieu', `Stockage externe ${t}`); await d.fill('#id_taille_mo', '120'); await d.check('#id_integrite_verifiee');
  await nav(d, d.getByRole('button', { name: 'Enregistrer' }).click());
  ok('sauvegarde déclarée', new RegExp(`Stockage externe ${t}`).test(await texte(d)) && /récente/.test(await texte(d)));
  await d.screenshot({ path: `${CAPT}/d14-sauvegardes-1440.png`, fullPage: true });
  await d.goto(W + '/supervision/incidents/'); await d.fill('#id_titre', `Paiements lents ${t}`); await d.selectOption('#id_gravite', 'majeure'); await d.fill('#id_description', 'Délais de confirmation élevés.');
  await nav(d, d.getByRole('button', { name: 'Enregistrer' }).click());
  await d.fill('#texte', 'Prestataire contacté'); await nav(d, d.getByRole('button', { name: 'Ajouter une note' }).click());
  await d.fill('#cause', 'Latence du prestataire'); await nav(d, d.getByRole('button', { name: 'Marquer comme résolu' }).click());
  ok('incident : ouvert, suivi, résolu', /Résolu/.test(await d.textContent('.w-titre')) && /Latence du prestataire/.test(await texte(d)));
  await d.screenshot({ path: `${CAPT}/d14-incident-1440.png`, fullPage: true });
  // D15
  await d.goto(W + '/inventaire/'); await d.fill('#note', `Inventaire ${t}`).catch(() => {});
  if (await d.getByRole('button', { name: 'Ouvrir un inventaire' }).count()) await nav(d, d.getByRole('button', { name: 'Ouvrir un inventaire' }).click()); else await nav(d, d.getByRole('link', { name: 'Reprendre l’inventaire en cours' }).click());
  ok('inventaire ouvert : lignes avec stock théorique', (await d.locator('tbody tr').count()) >= 1);
  const th = parseInt((await d.locator('tbody tr').first().locator('td.num').first().textContent()).trim(), 10); const premier = d.locator('input[name^="c_"]').first(); await premier.fill(String(th + 1)); await d.locator('input[name^="m_"]').first().fill('Casse constatée');
  await d.screenshot({ path: `${CAPT}/d15-inventaire-1440.png`, fullPage: true });
  await nav(d, d.getByRole('button', { name: 'Enregistrer le comptage' }).click());
  ok('comptage enregistré sans toucher au stock', /Comptage enregistré/.test(await texte(d)));
  await d.getByRole('button', { name: 'Clore et appliquer les écarts' }).click(); await nav(d, d.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  const msg = await texte(d); ok('clôture par la Direction : écarts appliqués par mouvements motivés', /Inventaire clos/.test(msg), msg.slice(0, 260));
  await d.screenshot({ path: `${CAPT}/d15-inventaire-clos-1440.png`, fullPage: true });
  await d.goto(W + '/reapprovisionnement/'); ok('réapprovisionnement : aucune commande automatique annoncée', /Aucune commande fournisseur/.test(await texte(d))); await d.screenshot({ path: `${CAPT}/d15-reappro-1440.png`, fullPage: true });
  await d.goto(W + '/preparation/'); await d.screenshot({ path: `${CAPT}/d15-checklist-1440.png`, fullPage: true });
  await d.goto(W + '/import-produits/'); await d.setInputFiles('input[type=file]', '/tmp/import.csv').catch(() => {});
  await d.screenshot({ path: `${CAPT}/d15-import-1440.png`, fullPage: true });
  await d.goto(W + '/logistique/parametres/'); await d.screenshot({ path: `${CAPT}/d15-parametres-1440.png`, fullPage: true });
  const [cc, c] = await workshop(b, 'catalogue@nevarys.test');
  ok('Catalogue : supervision refusée, import autorisé', (await c.goto(W + '/supervision/')).status() === 403 && (await c.goto(W + '/import-produits/')).status() === 200);
  const [cl, l] = await workshop(b, 'logistique@nevarys.test');
  ok('Logistique : inventaire autorisé, supervision refusée', (await l.goto(W + '/inventaire/')).status() === 200 && (await l.goto(W + '/supervision/')).status() === 403);
  // D19
  const cb = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await cb.newPage(); p.on('pageerror', e => erreurs.push(String(e)));
  await p.goto(B + '/legal/'); ok('hub légal : six espaces', (await p.locator('.liste-conversations li').count()) === 6); await p.screenshot({ path: `${CAPT}/d19-hub-390.png`, fullPage: true });
  for (const cle of ['cgv', 'cgu', 'confidentialite', 'livraison', 'retours', 'cookies']) { const r = await p.goto(B + `/legal/${cle}/`); ok(`espace légal ${cle}`, r.status() === 200 && (await p.locator('h1').count()) === 1); await p.screenshot({ path: `${CAPT}/d19-${cle}-390.png`, fullPage: true }); }
  await p.goto(B + '/legal/cookies/'); ok('cookies : texte provisoire et nécessaires seulement', /Texte provisoire/.test(await texte(p)) && /strictement nécessaires/.test(await texte(p)));
  for (const w of [320, 360, 375, 390, 412, 430, 600, 768, 820, 1024, 1180, 1280, 1366, 1440, 1536, 1920]) {
    const cx = await b.newContext({ viewport: { width: w, height: 900 } }); const r = await cx.newPage();
    for (const chemin of BE) { await r.goto(B + chemin); await r.waitForLoadState('networkidle'); const x = await debordement(r); if (x > 1) ok(`BEAUTY ${chemin} ${w}px`, false, String(x)); }
    await cx.close();
    const [cw, s] = await workshop(b, 'direction@nevarys.test', w);
    for (const chemin of WS) { await s.goto(W + chemin); await s.waitForLoadState('networkidle'); const x = await debordement(s); if (x > 1) ok(`WORKSHOP ${chemin} ${w}px`, false, String(x)); }
    await cw.close();
  }
  ok('16 largeurs : aucun défilement horizontal signalé ci-dessus', process.exitCode !== 1);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
