// D05 — coffrets, Box, configurateur, abonnement à renouvellement manuel, WORKSHOP (base d'audit jetable uniquement).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000';
const CAPT = process.argv[2] || 'docs/v7/captures';
const MDP = 'Prune-et-Or-2026!';
const email = `abo-${Date.now()}@example.com`;
const env = { ...process.env, PYTHONPATH: 'scripts/responsive', DJANGO_SETTINGS_MODULE: 'audit_settings' };
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
const shell = code => execSync(`uv run python manage.py shell -c "${code.replace(/"/g, '\\"')}" 2>/dev/null`, { env, encoding: 'utf8' }).trim().split('\n').pop();
const codeOtp = () => { const o = execSync('uv run python manage.py nevarys_taches --une-fois 2>&1', { env, encoding: 'utf8' }); const m = [...o.matchAll(/Votre code NÉVARYS : (\d{6})/g)]; return m[m.length - 1][1]; };
const nav = (p, a) => Promise.all([p.waitForNavigation({ waitUntil: 'load' }), a]);
const debordement = p => p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
async function connecter(b, mail) {
  const c = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await c.newPage();
  await p.goto(W + '/comptes/connexion/');
  await p.fill('input[name=username]', mail); await p.fill('input[name=password]', MDP);
  await nav(p, p.click('button[type=submit]'));
  return [c, p];
}
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const erreurs = [];
  const [cw, w] = await connecter(b, 'direction@nevarys.test');
  w.on('pageerror', e => erreurs.push(String(e)));
  const suffixe = String(Date.now() % 100000);
  // 1. WORKSHOP : création d'un coffret et d'une Box, composition, formules, publication
  const skuA = shell("from catalog.models import *; print(Variante.objects.filter(produit__nature='simple', produit__statut='publie', actif=True).order_by('pk').first().sku)");
  const skuB = shell("from catalog.models import *; print(Variante.objects.filter(produit__nature='simple', produit__statut='publie', actif=True).order_by('pk')[1].sku)");
  const skuC = shell("from catalog.models import *; print(Variante.objects.filter(produit__nature='simple', produit__statut='publie', actif=True).order_by('pk')[2].sku)");
  console.log('SKU de recette :', skuA, skuB, skuC);
  await w.goto(W + '/box/nouvelle/');
  await w.locator('label.option', { hasText: 'Coffret' }).click();
  await w.fill('#id_nom', `Coffret Recette ${suffixe}`); await w.fill('#id_accroche', 'Sélection de recette (données fictives)'); await w.fill('#id_prix', '15000');
  await nav(w, w.click('main form button[type=submit]'));
  ok('coffret créé en brouillon, page de composition', /Composition/.test(await w.textContent('main')) && /brouillon/i.test(await w.textContent('.w-titre')));
  const idCoffret = w.url().match(/\/box\/(\d+)\//)[1];
  const choisir = async (rang, sku, qte, optionnel) => {
    const valeur = await w.locator(`#id_compo-${rang}-composant option`).evaluateAll((opts, s) => (opts.find(o => o.textContent.includes(`(${s})`)) || {}).value, sku);
    if (!valeur) console.log('DEBUG option introuvable', rang, sku, await w.locator(`#id_compo-${rang}-composant option`).count(), w.url());
    await w.selectOption(`#id_compo-${rang}-composant`, valeur);
    await w.fill(`#id_compo-${rang}-quantite`, String(qte));
    if (optionnel) await w.check(`#id_compo-${rang}-optionnel`);
  };
  await choisir(0, skuA, 1, false); await choisir(1, skuB, 2, false);
  await nav(w, w.getByRole('button', { name: 'Enregistrer' }).last().click());
  ok('composition enregistrée, stock calculé affiché', /Enregistré/.test(await w.textContent('main')) && /disponible\(s\) \(calculé/.test(await w.textContent('.w-titre')));
  ok('contrôles de publication : visuel manquant signalé', /Manque/.test(await w.textContent('aside')));
  await w.screenshot({ path: `${CAPT}/d05-workshop-coffret-1440.png`, fullPage: true });
  await w.goto(W + '/box/nouvelle/');
  await w.locator('label.option', { hasText: 'Box' }).first().click();
  await w.fill('#id_nom', `Box Recette ${suffixe}`); await w.fill('#id_accroche', 'Box mensuelle de recette (données fictives)'); await w.fill('#id_prix', '25000'); await w.fill('#id_nb_choix', '1');
  await nav(w, w.click('main form button[type=submit]'));
  const idBox = w.url().match(/\/box\/(\d+)\//)[1];
  await choisir(0, skuA, 1, false); await choisir(1, skuB, 1, true); await choisir(2, skuC, 1, true);
  await nav(w, w.getByRole('button', { name: 'Enregistrer' }).last().click());
  ok('Box configurable créée : composition fixe + 2 articles au choix', /Enregistré/.test(await w.textContent('main')));
  await w.goto(W + '/box/formules/');
  await w.selectOption('#id_box', { label: `Box Recette ${suffixe}` });
  await w.fill('#id_libelle', 'Mensuelle'); await w.selectOption('#id_periodicite', 'mensuelle'); await w.fill('#id_rappel_jours', '5');
  await nav(w, w.getByRole('button', { name: 'Créer la formule' }).click());
  await w.selectOption('#id_box', { label: `Box Recette ${suffixe}` });
  await w.fill('#id_libelle', 'Trimestrielle'); await w.selectOption('#id_periodicite', 'trimestrielle');
  await nav(w, w.getByRole('button', { name: 'Créer la formule' }).click());
  ok('deux formules créées (mensuelle, trimestrielle)', (await w.locator('tbody tr').count()) >= 2);
  // visuels + publication via la base (le téléversement d'image est couvert par les parcours catalogue)
  shell(`from catalog.models import *; from catalog.tests.fabriques import visuel; from catalog import publication
for pk in (${idCoffret}, ${idBox}):
    p = Produit.objects.get(pk=pk)
    ImageProduit.objects.get_or_create(produit=p, media=visuel())
    publication.publier(p, None)
print('ok')`);
  await w.goto(`${W}/box/${idBox}/`);
  ok('contrôles de publication tous conformes après composition et visuel', (await w.locator('aside .statut--erreur').count()) === 0);

  // 2. BEAUTY : coffret, cadeau, panier
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage();
  p.on('pageerror', e => erreurs.push(String(e)));
  await p.goto(B + '/coffrets/');
  ok('catalogue des coffrets : le coffret figure', (await p.textContent('main')).includes(`Coffret Recette ${suffixe}`));
  await p.screenshot({ path: `${CAPT}/d05-coffrets-1440.png`, fullPage: true });
  await p.getByRole('link', { name: new RegExp(`Coffret Recette ${suffixe}`) }).first().click(); await p.waitForLoadState('load');
  ok('détail coffret : composition et personnalisation cadeau', /Composition/.test(await p.textContent('main')) && await p.locator('summary', { hasText: 'Personnaliser comme cadeau' }).count() === 1);
  await p.locator('summary', { hasText: 'Personnaliser comme cadeau' }).click();
  await p.fill('#destinataire', 'Awa'); await p.fill('#message_cadeau', 'Joyeux anniversaire !');
  await p.screenshot({ path: `${CAPT}/d05-coffret-1440.png`, fullPage: true });
  await nav(p, p.locator('form.form-achat button[type=submit]').click());
  ok('coffret au panier avec la carte cadeau', /Joyeux anniversaire/.test(await p.textContent('main')));
  // 3. Configurateur (JS : compteur et blocage au-delà du maximum)
  await p.goto(B + `/box/`);
  await p.getByRole('link', { name: new RegExp(`Box Recette ${suffixe}`) }).first().click(); await p.waitForLoadState('load');
  ok('détail Box : formules et mention « aucun prélèvement automatique »', /aucun prélèvement automatique/.test(await p.textContent('main')) && /mensuelle/.test(await p.textContent('main')));
  await p.getByRole('link', { name: 'Composer ma Box' }).click(); await p.waitForLoadState('load');
  const cases = p.locator('input[name=selection]');
  ok('configurateur : 2 articles proposés pour 1 à choisir', (await cases.count()) === 2);
  await cases.nth(0).check();
  ok('configurateur : au maximum, l’autre article est bloqué et le compteur l’annonce', await cases.nth(1).isDisabled() && /sélection complète/.test(await p.textContent('[data-compteur]')));
  await cases.nth(0).uncheck();
  ok('configurateur : décocher libère le choix', !(await cases.nth(1).isDisabled()));
  await p.screenshot({ path: `${CAPT}/d05-configurateur-1440.png`, fullPage: true });
  await nav(p, p.getByRole('button', { name: 'M’abonner' }).click());
  ok('sans sélection : refus serveur explicite', /Choisissez exactement 1/.test(await p.textContent('main')));
  await cases.nth(1).check();
  await nav(p, p.getByRole('button', { name: 'M’abonner' }).click());
  ok('visiteur sans compte : redirigé vers la connexion', /\/compte\/connexion\//.test(p.url()));

  // 4. Compte, formule, récapitulatif, confirmation, paiement
  await p.goto(B + '/compte/inscription/');
  await p.fill('#id_email', email); await p.fill('#id_mot_de_passe', MDP); await p.check('#id_cgv');
  await nav(p, p.click('main form button[type=submit]'));
  await p.fill('#id_code', codeOtp());
  await nav(p, p.click('main form button[type=submit]'));
  await p.goto(B + '/box/');
  await p.getByRole('link', { name: new RegExp(`Box Recette ${suffixe}`) }).first().click(); await p.waitForLoadState('load');
  await p.getByRole('link', { name: 'Composer ma Box' }).click(); await p.waitForLoadState('load');
  await p.locator('input[name=selection]').nth(1).check();
  await nav(p, p.getByRole('button', { name: 'M’abonner' }).click());
  ok('formule : 4 étapes, renouvellement manuel annoncé', /\/abonner\//.test(p.url()) && (await p.locator('ol.etapes li').count()) === 4 && /Aucun prélèvement automatique/.test(await p.textContent('main')));
  await p.locator('label.option', { hasText: 'Mensuelle' }).click();
  await p.fill('#id_nom', 'Aïcha Ngono'); await p.fill('#id_telephone', '699000000');
  await p.selectOption('#id_zone', { index: 0 });
  const quartier = await p.locator('#id_quartier').inputValue();
  if (!quartier) await p.fill('#id_quartier', await shell("from catalog.models import *; print(ZoneLivraison.objects.filter(active=True, validee=True).order_by('ordre').first().quartiers[0])"));
  await p.locator('label.option', { hasText: 'MTN' }).click();
  await p.screenshot({ path: `${CAPT}/d05-abonner-1440.png`, fullPage: true });
  await nav(p, p.getByRole('button', { name: 'Voir le récapitulatif' }).click());
  ok('récapitulatif : conditions et première échéance', /Aucun prélèvement automatique/.test(await p.textContent('main')) && /Première échéance/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d05-recapitulatif-1440.png`, fullPage: true });
  await nav(p, p.getByRole('button', { name: 'Confirmer l’abonnement' }).click());
  ok('confirmation : dernière étape, paiement de la première échéance', /Abonnement enregistré/.test(await p.textContent('main')) && /Payer la première échéance/.test(await p.textContent('main')));
  const urlConfirmation = p.url();
  await nav(p, p.getByRole('button', { name: 'Payer la première échéance' }).click());
  ok('redirection vers le paiement hébergé (simulé en recette)', /paiement-simule/.test(p.url()));
  await nav(p, p.click('button[value=autoriser]'));
  await p.goto(urlConfirmation);
  ok('premier paiement confirmé : abonnement actif', /abonnement est actif/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d05-confirmation-1440.png`, fullPage: true });

  // 5. Espace abonnements : détail, modification, suspension, reprise, résiliation
  await p.goto(B + '/compte/abonnements/');
  ok('liste des abonnements', (await p.textContent('main')).includes(`Box Recette ${suffixe}`));
  await p.locator('a.lien-carte').first().click(); await p.waitForLoadState('load');
  ok('détail : échéance payée et à venir, renouvellement manuel', /Payée/.test(await p.textContent('main')) && /À venir/.test(await p.textContent('main')) && /Renouvellement manuel/.test(await p.textContent('main')));
  await p.screenshot({ path: `${CAPT}/d05-compte-abonnement-1440.png`, fullPage: true });
  let posts = 0; p.on('request', r => { if (r.method() === 'POST') posts++; });
  await p.getByRole('button', { name: 'Suspendre' }).click();
  ok('suspension : dialogue de confirmation, aucun POST', await p.locator('dialog.dialogue-confirmation[open]').count() === 1 && posts === 0);
  await nav(p, p.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('abonnement suspendu', /Suspendu/.test(await p.textContent('main')) && await p.getByRole('button', { name: 'Reprendre' }).count() === 1);
  await nav(p, p.getByRole('button', { name: 'Reprendre' }).click());
  ok('abonnement repris : échéance à régler', /Régler l’échéance/.test(await p.textContent('main')));
  await p.getByRole('link', { name: 'Modifier' }).click(); await p.waitForLoadState('load');
  await p.fill('#id_repere', 'Face pharmacie de recette');
  await nav(p, p.getByRole('button', { name: 'Enregistrer' }).click());
  ok('modification enregistrée pour les prochaines échéances', /Abonnement modifié/.test(await p.textContent('main')));

  // 6. WORKSHOP : abonnés, renouvellements, préparation, tableau, statistiques
  await w.goto(W + '/box/abonnes/');
  ok('WORKSHOP : l’abonné figure dans la liste', /Aïcha|abo-/.test(await w.textContent('main')));
  await w.screenshot({ path: `${CAPT}/d05-abonnes-1440.png`, fullPage: true });
  await w.locator('tbody a').first().click(); await w.waitForLoadState('load');
  ok('WORKSHOP : détail abonné avec échéances et actions', /Échéances/.test(await w.textContent('main')) && await w.getByRole('button', { name: 'Résilier' }).count() === 1);
  await w.goto(W + '/box/renouvellements/');
  ok('WORKSHOP : renouvellements, aucun prélèvement automatique annoncé', /Aucun prélèvement automatique/.test(await w.textContent('main')));
  await w.goto(W + '/box/preparation/');
  ok('WORKSHOP : préparation avec liste d’articles et carte cadeau', /Prélever|Composition|×/.test(await w.textContent('main')));
  await w.screenshot({ path: `${CAPT}/d05-preparation-1440.png`, fullPage: true });
  await w.goto(W + '/box/tableau/');
  ok('WORKSHOP : tableau de bord des abonnements', /Actifs/.test(await w.textContent('main')));
  await w.screenshot({ path: `${CAPT}/d05-tableau-1440.png`, fullPage: true });
  await w.goto(W + '/box/statistiques/');
  ok('WORKSHOP : statistiques avec définitions', /Taux de renouvellement/.test(await w.textContent('main')) && /Encaissé/.test(await w.textContent('main')));
  // Résiliation finale par le client
  await p.goto(B + '/compte/abonnements/');
  await p.locator('a.lien-carte').first().click(); await p.waitForLoadState('load');
  await p.getByRole('link', { name: 'Résilier' }).click(); await p.waitForLoadState('load');
  await p.getByRole('button', { name: 'Résilier l’abonnement' }).click();
  await nav(p, p.locator('dialog.dialogue-confirmation button[value=confirmer]').click());
  ok('résiliation définitive : aucun prélèvement annoncé', /résilié/i.test(await p.textContent('main')));

  // 7. Captures responsives et débordements
  for (const l of [320, 768, 1440]) {
    const c = await b.newContext({ viewport: { width: l, height: 900 } });
    const q = await c.newPage();
    for (const [nom, chemin] of [['coffrets', '/coffrets/'], ['box', '/box/']]) {
      await q.goto(B + chemin); await q.waitForLoadState('networkidle');
      ok(`${nom} ${l}px : pas de défilement horizontal`, (await debordement(q)) <= 1, String(await debordement(q)));
      if (l !== 1440) await q.screenshot({ path: `${CAPT}/d05-${nom}-${l}.png`, fullPage: true });
    }
    await q.goto(B + `/box/${shell(`from catalog.models import *; print(Produit.objects.get(pk=${idBox}).slug)`)}/configurer/`); await q.waitForLoadState('networkidle');
    ok(`configurateur ${l}px : pas de défilement horizontal`, (await debordement(q)) <= 1, String(await debordement(q)));
    if (l !== 1440) await q.screenshot({ path: `${CAPT}/d05-configurateur-${l}.png`, fullPage: true });
    await c.close();
    const cw2 = await b.newContext({ viewport: { width: l, height: 900 }, storageState: await cw.storageState() });
    const r = await cw2.newPage();
    for (const [nom, chemin] of [['abonnes', '/box/abonnes/'], ['box-liste', '/box/'], ['tableau', '/box/tableau/'], ['statistiques', '/box/statistiques/'], ['preparation', '/box/preparation/'], ['formules', '/box/formules/'], ['modifier', `/box/${idBox}/`]]) {
      await r.goto(W + chemin); await r.waitForLoadState('networkidle');
      ok(`WORKSHOP ${nom} ${l}px : pas de défilement horizontal`, (await debordement(r)) <= 1, String(await debordement(r)));
    }
    await cw2.close();
  }
  // 8. Droits : Catalogue sans abonnés ; Logistique sans gestion d'offre
  const [cc, k] = await connecter(b, 'catalogue@nevarys.test');
  ok('Catalogue : abonnés refusés (403), tableau accessible', (await k.goto(W + '/box/abonnes/')).status() === 403 && (await k.goto(W + '/box/tableau/')).status() === 200);
  const [cl, l2] = await connecter(b, 'logistique@nevarys.test');
  ok('Logistique : gestion d’offre refusée (403), préparation accessible', (await l2.goto(W + '/box/')).status() === 403 && (await l2.goto(W + '/box/preparation/')).status() === 200);
  ok('aucune erreur JavaScript', erreurs.length === 0, erreurs.join(' | '));
  await b.close();
})();
