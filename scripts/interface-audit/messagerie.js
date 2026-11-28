// D10 — messagerie, tickets, notifications, satisfaction (base d'audit jetable uniquement).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const t = Date.now();
const email = `msg-${t}@example.com`;
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const shell = code => execSync(`uv run python manage.py shell -c "${code.replace(/"/g, '\\"')}" 2>/dev/null`, { env, encoding: 'utf8' }).trim().split('\n').pop();
const codeOtp = () => { const o = execSync('uv run python manage.py nevarys_taches --une-fois 2>&1', { env, encoding: 'utf8' }); const m = [...o.matchAll(/Votre code NÉVARYS : (\d{6})/g)]; return m[m.length - 1][1]; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const texte = async p => (await p.textContent('main')).replace(/\s+/g, ' ');
async function workshop(b, mail, largeur = 1440) {
  const c = await b.newContext({ viewport: { width: largeur, height: 900 } }); const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', mail); await p.fill('input[name=password]', MDP);
  await nav(p, p.click('button[type=submit]')); return [c, p];
}
(async () => {
  shell("from customers.models import LimiteClient; LimiteClient.objects.all().delete()");
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  // 1. Visiteur : contact avec pièce jointe
  const cv = await b.newContext({ viewport: { width: 390, height: 844 } }); const v = await cv.newPage(); v.on('pageerror', e => erreurs.push(String(e)));
  await v.goto(B + '/contact/');
  ok('contact : délai de 24 h ouvrées annoncé', /24 heures ouvrées/.test(await texte(v)));
  await v.screenshot({ path: `${CAPT}/d10-contact-390.png`, fullPage: true });
  await v.fill('#nom', 'Visiteur Recette'); await v.fill('#email', `visiteur-${t}@example.com`); await v.fill('#sujet', 'Livrez-vous à Kribi ?'); await v.fill('#texte', 'Bonjour, livrez-vous à Kribi ?');
  await v.setInputFiles('#pieces', '/tmp/recette.pdf');
  await nav(v, v.getByRole('button', { name: 'Envoyer' }).click());
  ok('contact : lien privé vers la conversation', /\/contact\/[\w-]{20,}\//.test(v.url()) && /Livrez-vous à Kribi/.test(await texte(v)) && /recette\.pdf/.test(await texte(v)));
  const lienVisiteur = v.url();
  await v.screenshot({ path: `${CAPT}/d10-contact-suivi-390.png`, fullPage: true });
  // fichier refusé
  await v.fill('#texte', 'Voici une photo'); await v.setInputFiles('#pieces', '/tmp/faux.png'); await nav(v, v.getByRole('button', { name: 'Envoyer' }).click());
  ok('pièce jointe invalide refusée avec message', /Format refusé/.test(await texte(v)) && (await v.locator('[aria-invalid=true]').count()) >= 1);
  await v.screenshot({ path: `${CAPT}/d10-piece-refusee-390.png`, fullPage: true });
  // 2. Client : compte, ticket avec photo
  const cc = await b.newContext({ viewport: { width: 390, height: 844 } }); const c = await cc.newPage(); c.on('pageerror', e => erreurs.push(String(e)));
  await c.goto(B + '/compte/inscription/'); await c.fill('#id_email', email); await c.fill('#id_mot_de_passe', MDP); await c.check('#id_cgv');
  await nav(c, c.click('main form button[type=submit]')); await c.fill('#id_code', codeOtp()); await nav(c, c.click('main form button[type=submit]'));
  shell(`from customers.models import Client; from orders.models import Commande; c=Client.objects.get(email='${email}'); Commande.objects.filter(client__isnull=True).order_by('-cree_le')[:0]; print(1)`);
  await c.goto(B + '/compte/messagerie/'); ok('messagerie : état vide', /Aucune conversation/.test(await texte(c)));
  await c.screenshot({ path: `${CAPT}/d10-messagerie-vide-390.png`, fullPage: true });
  await c.goto(B + '/compte/messagerie/nouvelle/');
  await c.fill('#sujet', 'Question sur un produit'); await c.fill('#texte', 'Ce sérum convient-il aux peaux sensibles ?'); await c.setInputFiles('#pieces', '/tmp/recette.png');
  await c.screenshot({ path: `${CAPT}/d10-nouveau-message-390.png`, fullPage: true });
  await nav(c, c.getByRole('button', { name: 'Envoyer' }).click());
  ok('client : conversation créée avec pièce jointe', /Question sur un produit/.test(await texte(c)) && /recette\.png/.test(await texte(c)));
  const lienClient = c.url();
  // 3. WORKSHOP : Logistique répond, note interne, résout
  const [cl, l] = await workshop(b, 'logistique@nevarys.test'); l.on('pageerror', e => erreurs.push(String(e)));
  await l.goto(W + '/messagerie/');
  ok('WORKSHOP : conversation du client listée avec échéance', /Question sur un produit/.test(await texte(l)) && /\d{4}, \d{2}:\d{2}/.test(await texte(l)));
  await l.screenshot({ path: `${CAPT}/d10-workshop-messagerie-1440.png`, fullPage: true });
  await l.getByRole('link', { name: 'Question sur un produit' }).first().click(); await l.waitForLoadState('load');
  await l.fill('#texte', 'Oui, la formule est sans parfum ajouté.'); await nav(l, l.getByRole('button', { name: 'Envoyer au client' }).click());
  ok('WORKSHOP : réponse envoyée', /Oui, la formule/.test(await texte(l)));
  await l.fill('#texte', 'Vérifier le dossier INCI.'); await nav(l, l.getByRole('button', { name: 'Note interne' }).click());
  await nav(l, l.getByRole('button', { name: 'Marquer comme résolue' }).click());
  await l.screenshot({ path: `${CAPT}/d10-workshop-conversation-1440.png`, fullPage: true });
  await l.goto(W + '/tickets/'); await l.screenshot({ path: `${CAPT}/d10-workshop-tickets-1440.png`, fullPage: true });
  // 4. Client : notification, réponse, note interne invisible, satisfaction
  await c.goto(B + '/compte/notifications/');
  ok('client : notification de réponse', /Réponse à votre demande/.test(await texte(c)));
  await c.screenshot({ path: `${CAPT}/d10-notifications-390.png`, fullPage: true });
  await c.getByRole('link', { name: /Réponse à votre demande/ }).first().click(); await c.waitForLoadState('load');
  ok('notification : détail', /Question sur un produit/.test(await texte(c)));
  await c.goto(lienClient);
  ok('client : réponse visible, note interne invisible', /Oui, la formule/.test(await texte(c)) && !/dossier INCI/.test(await texte(c)));
  await c.locator('label.option').nth(4).click(); await c.fill('#commentaire', 'Réponse claire.');
  await c.screenshot({ path: `${CAPT}/d10-conversation-390.png`, fullPage: true });
  await nav(c, c.getByRole('button', { name: 'Envoyer mon avis' }).click());
  ok('satisfaction enregistrée', /vous avez donné 5\/5/.test(await texte(c)));
  const [cd, d] = await workshop(b, 'direction@nevarys.test'); d.on('pageerror', e => erreurs.push(String(e)));
  await d.goto(W + '/satisfaction/'); ok('WORKSHOP : satisfaction visible', /5\/5/.test(await texte(d)));
  await d.screenshot({ path: `${CAPT}/d10-workshop-satisfaction-1440.png`, fullPage: true });
  await d.goto(W + '/notifications/parametres/'); ok('paramètres : e-mail et push non activés annoncés', /non activée/.test(await texte(d)));
  await d.screenshot({ path: `${CAPT}/d10-workshop-parametres-1440.png`, fullPage: true });
  const [cm, m] = await workshop(b, 'catalogue@nevarys.test');
  await m.goto(W + '/notifications/marketing/'); await m.fill('#id_titre', 'Nouveautés'); await m.fill('#id_texte', 'Découvrez la sélection de saison.'); await m.fill('#id_lien', '/boutique/');
  await m.getByRole('button', { name: 'Publier' }).click(); await nav(m, m.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('marketing : publication confirmée', /Notification publiée/.test(await texte(m)));
  await m.screenshot({ path: `${CAPT}/d10-workshop-marketing-1440.png`, fullPage: true });
  ok('Catalogue : tickets refusés (403)', (await m.goto(W + '/tickets/')).status() === 403);
  // 5. Largeurs
  for (const l of [320, 360, 375, 390, 412, 430, 600, 768, 820, 1024, 1180, 1280, 1366, 1440, 1536, 1920]) {
    const cx = await b.newContext({ viewport: { width: l, height: 900 } }); const r = await cx.newPage();
    await r.goto(B + '/compte/connexion/'); await r.fill('#id_email', email); await r.fill('#id_mot_de_passe', MDP); await nav(r, r.click('main form button[type=submit]'));
    for (const chemin of ['/contact/', '/compte/messagerie/', '/compte/messagerie/nouvelle/', lienClient.replace(B, ''), '/compte/notifications/', lienVisiteur.replace(B, '')]) { await r.goto(B + chemin); await r.waitForLoadState('networkidle'); const x = await debordement(r); if (x > 1) ok(`BEAUTY ${chemin} ${l}px`, false, String(x)); }
    await cx.close();
    const [cw, w] = await workshop(b, 'direction@nevarys.test', l);
    for (const chemin of ['/tickets/', '/messagerie/', '/satisfaction/', '/notifications/marketing/', '/notifications/parametres/', '/messagerie/' + lienClient.match(/\/(\d+)\/$/)[1] + '/']) { await w.goto(W + chemin); await w.waitForLoadState('networkidle'); const x = await debordement(w); if (x > 1) ok(`WORKSHOP ${chemin} ${l}px`, false, String(x)); }
    await cw.close();
  }
  ok('16 largeurs : aucun défilement horizontal signalé ci-dessus', process.exitCode !== 1);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
