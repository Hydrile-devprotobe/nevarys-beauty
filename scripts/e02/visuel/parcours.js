// E02 partie 02 — quatre parcours dans une seule histoire : l'affilié partage son lien, un invité et un client achètent
// (paiement SIMULÉ), l'équipe prépare, le client voit l'avancement, l'équipe retrouve l'attribution. Base locale jetable.
// Avant une nouvelle série : scripts/e02/visuel/reassort.py. Usage : node scripts/e02/visuel/parcours.js <sortie.json>
const { chromium } = require('playwright'); const fs = require('fs');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');
const R = []; const ok = (qui, nom, v, detail = '') => { R.push({ qui, nom, ok: !!v, detail: v ? '' : String(detail).slice(0, 240) }); console.log(`${v ? 'ok ' : 'KO '} ${qui} · ${nom}${v ? '' : ' — ' + String(detail).slice(0, 240)}`); };

async function acheter(p, qui) {
  await p.goto(BEAUTY + '/boutique/?q=kaly'); await p.locator('.nb-carte', { has: p.locator('[href="/produit/kaly/"]') }).getByText('Kaly', { exact: true }).first().click(); await p.waitForURL(/\/produit\/kaly\//);
  await p.locator('.nb-achat .nb-fiche__ajouter').click(); await p.locator('#nb-sac[open]').waitFor(); await p.locator('#nb-sac .nb-sac__valider').click(); await p.waitForURL(/\/commande\//);
  await p.locator('.nb-choix label', { hasText: 'Douala' }).click(); await p.selectOption('#id_quartier', { index: 1 });
  for (const [c, v] of [['#id_nom', 'Client Recette'], ['#id_telephone', '699000000'], ['#id_email', 'client@example.com']]) if (!(await p.inputValue(c))) await p.fill(c, v);
  await p.locator('.nb-choix label', { hasText: 'MTN' }).click(); await p.check('#id_cgv');
  await p.locator('.nb-payer').click(); await p.waitForURL(/paiement-simule/); await p.click('button[value=autoriser]'); await p.waitForLoadState('load');
  const t = await p.locator('main').innerText(); const ref = t.match(/NV-[A-Z0-9]{6}/)?.[0];
  ok(qui, 'achat payé (simulé), référence et suivi affichés', /Paiement confirmé/.test(t) && ref, t.slice(0, 160)); return { ref, suivi: p.url() };
}

(async () => {
  const nav = await chromium.launch(); const erreurs = [];
  const ouvrir = async (profil) => { const c = await nav.newContext({ viewport: { width: 1280, height: 900 }, storageState: await etat(nav, profil) }); const p = await c.newPage(); p.on('pageerror', (e) => erreurs.push(`${profil || 'invité'} : ${e.message}`)); return p; };
  const affilie = await ouvrir('affilie'); await affilie.goto(BEAUTY + '/affilies/liens/');
  const lien = await affilie.locator('#u-dernier').inputValue(); ok('affilié', 'son lien personnel est affiché', lien, 'aucun lien');
  const invite = await ouvrir(); const r = await invite.goto(lien.replace(/^https?:\/\/[^/]+/, BEAUTY)); ok('invité', 'le lien mène à la boutique', r.ok() && new URL(invite.url()).origin === BEAUTY, invite.url());
  const a = await acheter(invite, 'invité'); ok('invité', 'aucun compte demandé', !/connexion|inscription/.test(invite.url()), invite.url());
  const client = await ouvrir('client'); const b = await acheter(client, 'client');
  await client.goto(BEAUTY + '/compte/commandes/'); ok('client', 'la commande figure dans son espace', (await client.locator('main').innerText()).includes(b.ref), b.ref);
  const equipe = await ouvrir('ws'); await equipe.goto(WORKSHOP + '/commandes/'); const liste = await equipe.locator('main').innerText();
  ok('équipe', 'les deux commandes sont arrivées', liste.includes(a.ref) && liste.includes(b.ref), `${a.ref} ${b.ref}`);
  await equipe.goto(`${WORKSHOP}/commandes/${b.ref}/`); await Promise.all([equipe.waitForLoadState('load'), equipe.click('button[name=action][value=preparer]')]);
  await equipe.waitForTimeout(400); ok('équipe', 'la commande passe en préparation', /En préparation/.test(await equipe.locator('main').innerText()), equipe.url());
  await client.goto(b.suivi); const etatClient = await client.locator('main').innerText(); ok('client', 'il voit la préparation dans le suivi', /[Pp]réparation/.test(etatClient), etatClient.slice(0, 200));
  await equipe.goto(WORKSHOP + '/affilies/attributions/'); const att = await equipe.locator('main').innerText(); ok('équipe', 'l’attribution de la commande invitée est enregistrée', att.includes(a.ref), att.slice(0, 200)); ok('équipe', 'la commande sans lien n’est pas attribuée', !att.includes(b.ref));
  for (const [u, texte] of [['/affilies/statistiques/', /Performances/], ['/affilies/commissions/', /[Cc]ommission/], ['/affilies/retraits/', /[Rr]etrait/]]) { const x = await affilie.goto(BEAUTY + u); const t = await affilie.locator('main').innerText(); ok('affilié', `${u} lisible, aucune donnée de l’acheteur`, x.ok() && texte.test(t) && !/Client Recette|699 ?00|client@example/.test(t), t.slice(0, 160)); }
  ok('tous', 'aucune erreur JavaScript', !erreurs.length, erreurs.join(' | ')); await nav.close();
  if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(R, null, 1)); const ko = R.filter((x) => !x.ok).length; console.log(`${R.length - ko}/${R.length}`); process.exitCode = ko ? 1 : 0;
})();
