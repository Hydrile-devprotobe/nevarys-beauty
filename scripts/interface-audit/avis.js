// D03 — avis clients : dépôt depuis le suivi, modération et réponse WORKSHOP, affichage sur la fiche (base d'audit jetable).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const F = require(process.argv[2] ? require('path').resolve(process.argv[2]) : '../../var/responsive/fixtures.json'); // chemin donné : relatif au dossier courant
const CAPT = process.argv[3] || 'docs/v7/captures';
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const shell = code => execSync(`uv run python manage.py shell -c "${code.replace(/"/g, '\\"')}" 2>/dev/null`, { env, encoding: 'utf8' }).trim();
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
(async () => {
  // Préparation : commande payée de l'audit marquée livrée, aucun avis existant
  const slug = shell(`from orders.models import Commande; from reviews.models import Avis; Avis.objects.all().delete(); c=Commande.objects.get(reference='${F.payee.ref}'); Commande.objects.filter(pk=c.pk).update(statut_logistique='livree'); print(c.lignes.first().variante.produit.slug)`).split('\n').pop();
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage();
  const erreurs = []; p.on('pageerror', e => erreurs.push(String(e)));
  await p.goto(`${B}/suivi/${F.payee.jeton}/`);
  const avant = await p.getByRole('link', { name: 'Donner mon avis' }).count();
  ok('suivi livré : bouton « Donner mon avis » par ligne', avant >= 1, `${avant} ligne(s)`);
  await Promise.all([p.waitForNavigation(), p.getByRole('link', { name: 'Donner mon avis' }).first().click()]);
  ok('formulaire : 5 notes en boutons radio nommés', await p.locator('input[name=note]').count() === 5);
  await nav(p, p.click('main form button[type=submit]'));
  ok('note obligatoire : erreur, aucun avis', /Choisissez une note/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d03-depot-1440.png`, fullPage: true });
  await p.locator('label.option', { hasText: '4 — Très bien' }).click();
  await p.fill('#id_titre', 'Belle tenue'); await p.fill('#id_texte', 'Sillage élégant, livraison rapide. <b>test</b>');
  await nav(p, p.click('main form button[type=submit]'));
  ok('dépôt : retour au suivi avec message de relecture', /\/suivi\//.test(p.url()) && /publié après relecture/.test(await p.textContent('main')));
  ok('suivi : état « en attente de relecture », bouton retiré pour cette ligne', /en attente de relecture/.test(await p.textContent('main')) && await p.getByRole('link', { name: 'Donner mon avis' }).count() === avant - 1);
  await p.goto(`${B}/produit/${slug}/`);
  ok('fiche : avis en attente invisible', !/Sillage élégant/.test(await p.textContent('main')));
  // WORKSHOP
  const w = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const a = await w.newPage();
  await a.goto(W + '/comptes/connexion/');
  await a.fill('input[name=username]', 'catalogue@nevarys.test'); await a.fill('input[name=password]', 'Prune-et-Or-2026!');
  await nav(a, a.click('button[type=submit]'));
  await a.goto(W + '/avis/');
  ok('WORKSHOP : file « En attente » avec l’avis', /\(1\)/.test(await a.textContent('nav.onglets')) && (await a.locator('tbody tr').count()) === 1);
  await a.locator('tbody a').first().click(); await a.waitForLoadState('load');
  ok('détail : contenu et commande livrée visibles', /Sillage élégant/.test(await a.textContent('main')) && /livrée/.test(await a.textContent('main')));
  await a.screenshot({ path: `${CAPT}/d03-moderation-1440.png`, fullPage: true });
  let posts = 0; a.on('request', r => { if (r.method() === 'POST') posts++; });
  await a.fill('#motif-refus', 'Test de refus');
  await a.getByRole('button', { name: 'Refuser' }).click();
  ok('refus : dialogue de confirmation, aucun POST', await a.locator('dialog.dialogue-confirmation[open]').count() === 1 && posts === 0);
  await a.keyboard.press('Escape'); await a.waitForTimeout(150);
  await nav(a, a.getByRole('button', { name: 'Publier', exact: true }).click());
  ok('publication', /Avis publié/.test(await a.textContent('main')));
  await a.fill('#reponse', 'Merci pour votre confiance, à très bientôt chez NÉVARYS.');
  await nav(a, a.getByRole('button', { name: 'Enregistrer la réponse' }).click());
  ok('réponse officielle enregistrée', /Réponse enregistrée/.test(await a.textContent('main')));
  // Fiche publique
  await p.goto(`${B}/produit/${slug}/`);
  const section = p.locator('#avis');
  ok('fiche : avis publié, achat vérifié, réponse NÉVARYS', /Sillage élégant/.test(await section.textContent()) && /Achat vérifié/.test(await section.textContent()) && /Réponse de NÉVARYS/.test(await section.textContent()));
  ok('fiche : contenu HTML échappé', (await section.locator('b').count()) === 0 && /<b>test<\/b>/.test(await section.textContent()));
  ok('fiche : moyenne masquée (moins de 3 avis publiés)', /à partir de 3 avis publiés/.test(await section.textContent()) && await section.locator('.resume-avis').count() === 0);
  ok('fiche : auteur sans nom complet ni téléphone', !/\+237|@/.test(await section.textContent()));
  for (const l of [320, 768, 1440]) {
    const c = await b.newContext({ viewport: { width: l, height: 900 } });
    const q = await c.newPage();
    await q.goto(`${B}/produit/${slug}/#avis`);
    await q.waitForLoadState('networkidle');
    ok(`fiche avec avis ${l}px : pas de défilement horizontal`, (await debordement(q)) <= 1);
    await q.locator('#avis').screenshot({ path: `${CAPT}/d03-fiche-avis-${l}.png` });
    await c.close();
  }
  // Retrait par la modération : disparaît de la fiche
  await a.getByRole('button', { name: 'Retirer de la boutique' }).waitFor({ state: 'attached' }).catch(() => {});
  await a.fill('#motif-retrait', 'Retrait de test');
  await a.getByRole('button', { name: 'Retirer de la boutique' }).click();
  await nav(a, a.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  await p.goto(`${B}/produit/${slug}/`);
  ok('retrait : l’avis disparaît de la fiche', !/Sillage élégant/.test(await p.textContent('main')));
  // Logistique refusé
  const l2 = await b.newContext(); const lg = await l2.newPage();
  await lg.goto(W + '/comptes/connexion/');
  await lg.fill('input[name=username]', 'logistique@nevarys.test'); await lg.fill('input[name=password]', 'Prune-et-Or-2026!');
  await nav(lg, lg.click('button[type=submit]'));
  ok('rôle Logistique : /avis/ refusé (403)', (await lg.goto(W + '/avis/')).status() === 403);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  shell(`from orders.models import Commande; Commande.objects.filter(reference='${F.payee.ref}').update(statut_logistique='a_preparer')`);
  await b.close();
})();
