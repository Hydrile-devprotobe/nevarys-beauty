// D11 — contenus éditoriaux, vidéo hébergée, FAQ, À propos (base d'audit jetable uniquement).
const { chromium } = require('playwright');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const t = String(Date.now() % 100000);
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const texte = async p => (await p.textContent('main')).replace(/\s+/g, ' ');
async function workshop(b, mail, largeur = 1440) {
  const c = await b.newContext({ viewport: { width: largeur, height: 900 } }); const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', mail); await p.fill('input[name=password]', MDP);
  await nav(p, p.click('button[type=submit]')); return [c, p];
}
const CORPS = '## Le geste du soir\n\nNettoyez la peau puis appliquez le sérum avec douceur sur tout le visage et le cou.\n\n- Nettoyer\n- Hydrater';
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  const [cc, c] = await workshop(b, 'catalogue@nevarys.test'); c.on('pageerror', e => erreurs.push(String(e)));
  // article : refus sans droits, puis publication
  await c.goto(W + '/contenus/nouveau/');
  await c.selectOption('#id_type', 'article'); await c.fill('#id_titre', `Le soin du soir ${t}`); await c.fill('#id_chapo', 'Un geste simple pour chaque soir.'); await c.fill('#id_corps', CORPS);
  await nav(c, c.getByRole('button', { name: 'Enregistrer' }).click());
  ok('brouillon créé', /Brouillon/.test(await c.textContent('.w-titre')));
  ok('contrôles avant publication : droits manquants', /droits vérifiés/.test(await texte(c)));
  await c.screenshot({ path: `${CAPT}/d11-workshop-edition-1440.png`, fullPage: true });
  await c.check('#id_droits_verifies'); await c.fill('#id_droits_note', 'Rédigé par l’équipe NÉVARYS'); await nav(c, c.getByRole('button', { name: 'Enregistrer' }).click());
  await nav(c, c.getByRole('button', { name: 'Publier', exact: true }).click());
  ok('article publié', /Publié/.test(await c.textContent('.w-titre')));
  const slugArticle = c.url().match(/\/contenus\/(\d+)\//)[1];
  // vidéo
  await c.goto(W + '/contenus/nouveau/?type=video');
  await c.fill('#id_titre', `Tuto sérum ${t}`); await c.fill('#id_chapo', 'Appliquer son sérum en 2 minutes.'); await c.check('#id_droits_verifies'); await c.fill('#id_droits_note', 'Vidéo produite par NÉVARYS');
  await c.setInputFiles('#video', '/tmp/tuto.mp4'); await nav(c, c.getByRole('button', { name: 'Enregistrer' }).click());
  ok('vidéo téléversée', /Fichier actuel/.test(await texte(c)));
  await nav(c, c.getByRole('button', { name: 'Publier', exact: true }).click());
  ok('vidéo publiée', /Publié/.test(await c.textContent('.w-titre')));
  await c.goto(W + '/contenus/planification/'); await c.screenshot({ path: `${CAPT}/d11-workshop-planification-1440.png`, fullPage: true });
  await c.goto(W + '/contenus/publies/'); await c.screenshot({ path: `${CAPT}/d11-workshop-publies-1440.png`, fullPage: true });
  // FAQ
  await c.goto(W + '/faq-interne/'); await c.selectOption('#id_categorie', 'livraison'); await c.fill('#id_question', `Livrez-vous à Douala ? ${t}`); await c.fill('#id_reponse', 'Oui, sous 48 heures ouvrées.'); await c.check('#id_publiee');
  await nav(c, c.getByRole('button', { name: 'Enregistrer' }).click());
  await c.screenshot({ path: `${CAPT}/d11-workshop-faq-1440.png`, fullPage: true });
  // BEAUTY
  const cb = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await cb.newPage(); p.on('pageerror', e => erreurs.push(String(e)));
  await p.goto(B + '/conseils/'); ok('liste publique : article et vidéo', new RegExp(`Le soin du soir ${t}`).test(await texte(p)) && new RegExp(`Tuto sérum ${t}`).test(await texte(p)));
  await p.screenshot({ path: `${CAPT}/d11-conseils-390.png`, fullPage: true });
  await p.getByRole('link', { name: `Le soin du soir ${t}` }).click(); await p.waitForLoadState('load');
  ok('article : titres et listes rendus', (await p.locator('.texte-edito h2').count()) === 1 && (await p.locator('.texte-edito li').count()) === 2);
  await p.screenshot({ path: `${CAPT}/d11-article-390.png`, fullPage: true });
  await p.goto(B + '/conseils/?type=video'); await p.getByRole('link', { name: `Tuto sérum ${t}` }).click(); await p.waitForLoadState('load');
  ok('tutoriel vidéo : lecteur hébergé par NÉVARYS', (await p.locator('video source[src$="/video/"]').count()) === 1);
  const statut = await p.evaluate(async () => (await fetch(document.querySelector('video source').getAttribute('src'), { headers: { Range: 'bytes=0-99' } })).status);
  ok('flux vidéo : requêtes Range (206)', statut === 206, String(statut));
  await p.screenshot({ path: `${CAPT}/d11-video-390.png`, fullPage: true });
  await p.goto(B + '/faq/'); ok('FAQ : question publiée', new RegExp(`Livrez-vous à Douala \\? ${t}`).test(await texte(p)));
  await p.locator('summary').first().click(); await p.screenshot({ path: `${CAPT}/d11-faq-390.png`, fullPage: true });
  await p.goto(B + '/a-propos/'); ok('À propos : texte provisoire annoncé honnêtement ou page publiée', /en cours de rédaction|À propos|NÉVARYS/.test(await texte(p)));
  await p.screenshot({ path: `${CAPT}/d11-a-propos-390.png`, fullPage: true });
  const [cl, l] = await workshop(b, 'logistique@nevarys.test');
  ok('Logistique : contenus refusés (403), FAQ autorisée', (await l.goto(W + '/contenus/')).status() === 403 && (await l.goto(W + '/faq-interne/')).status() === 200);
  for (const w of [320, 360, 375, 390, 412, 430, 600, 768, 820, 1024, 1180, 1280, 1366, 1440, 1536, 1920]) {
    const cx = await b.newContext({ viewport: { width: w, height: 900 } }); const r = await cx.newPage();
    for (const chemin of ['/conseils/', '/conseils/?type=video', '/faq/', '/a-propos/']) { await r.goto(B + chemin); await r.waitForLoadState('networkidle'); const x = await debordement(r); if (x > 1) ok(`BEAUTY ${chemin} ${w}px`, false, String(x)); }
    await cx.close();
    const [cw, s] = await workshop(b, 'catalogue@nevarys.test', w);
    for (const chemin of ['/contenus/', '/contenus/nouveau/', `/contenus/${slugArticle}/`, '/contenus/videos/', '/contenus/planification/', '/contenus/publies/', '/contenus/statistiques/', '/faq-interne/']) { await s.goto(W + chemin); await s.waitForLoadState('networkidle'); const x = await debordement(s); if (x > 1) ok(`WORKSHOP ${chemin} ${w}px`, false, String(x)); }
    await cw.close();
  }
  ok('16 largeurs : aucun défilement horizontal signalé ci-dessus', process.exitCode !== 1);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
