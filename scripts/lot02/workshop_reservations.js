// LOT 02 — WORKSHOP des réservations dans un vrai navigateur : connexion (compte de recette fictif, MFA
// désactivée pour ce serveur local uniquement), file, fiche, rappel, confirmation, nouveau lien de suivi,
// conversion en commande (accord client, frais de zone), prolongation du réexamen, alertes locales,
// saisie assistée, réglages ; débordement horizontal et axe-core (WCAG 2.2 A/AA) à 320, 1440 et 1920 px.
// Variables : WBASE (URL WORKSHOP), BASE (URL BEAUTY), SKU, COMPTE, MDP, SORTIE (captures, facultatif).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const W = process.env.WBASE; const B = process.env.BASE; const SKU = process.env.SKU;
const SORTIE = process.env.SORTIE || '';
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const echecs = [];
// Seule erreur tolérée : Chromium signale une transition de page CSS (@view-transition, amélioration progressive,
// aucun script du site) interrompue par une navigation rapide. Sans effet pour l'utilisateur ; toute autre erreur
// de console ou de page fait échouer le parcours.
const TRANSITION_INTERROMPUE = /^InvalidStateError: Transition was aborted because of invalid state/;
const verifier = (cond, message) => { if (!cond) echecs.push(message); };
let toleres = 0; // occurrences de l'exception tolérée, publiées en fin de parcours (jamais masquées en silence)
const tolere = t => { const ok = TRANSITION_INTERROMPUE.test(t); if (ok) toleres += 1; return ok; };

async function controler(page, etat, largeur) {
  await page.evaluate(() => Promise.all(document.getAnimations().map(a => a.finished.catch(() => null))));
  const debord = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  verifier(debord <= 0, `${etat}@${largeur} : débordement horizontal de ${debord}px`);
  await page.evaluate(AXE);
  const r = await page.evaluate(async () => {
    const res = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } });
    return res.violations.map(v => `${v.id}(${v.impact})×${v.nodes.length}: ${v.nodes[0].target.join(' ')}`);
  });
  verifier(r.length === 0, `${etat}@${largeur} : axe ${r.join(' | ')}`);
  if (SORTIE) { await page.waitForTimeout(600); await page.screenshot({ path: path.join(SORTIE, `w-${etat}-${largeur}.png`), fullPage: true }); }
  console.log(`WORKSHOP ${etat}@${largeur} : débordement ${debord}px, violations axe ${r.length}`);
}

(async () => {
  for (const v of ['WBASE', 'BASE', 'SKU', 'COMPTE', 'MDP']) if (!process.env[v]) throw new Error(`${v} requis`);
  if (SORTIE) fs.mkdirSync(SORTIE, { recursive: true });
  const navigateur = await chromium.launch();
  // Deux demandes actives, envoyées par le formulaire public : la première est convertie à 1440 px et quitte la
  // file active ; la seconde reste à traiter pour les autres largeurs.
  for (const tel of ['699009999', '699009998']) {
    const client = await navigateur.newContext({ viewport: { width: 1440, height: 900 } });
    const c = await client.newPage();
    await c.goto(`${B}/reserver/${SKU}/`);
    await c.getByLabel('Prénom').fill('Ines'); await c.getByLabel('Nom', { exact: true }).fill('Fictive');
    await c.getByLabel('Téléphone').fill(tel); await c.getByLabel('Ville').fill('Douala');
    await c.getByLabel('Quartier').fill('Akwa');
    await c.getByRole('button', { name: 'Envoyer ma demande' }).click();
    await c.waitForURL('**/reservation/confirmee/');
    await client.close();
  }

  for (const largeur of [1440, 320, 1920]) {
    const ctx = await navigateur.newContext({ viewport: { width: largeur, height: 900 }, locale: 'fr-FR' });
    const p = await ctx.newPage();
    const erreurs = [];
    p.on('console', m => { if (m.type() === 'error' && !tolere(m.text())) erreurs.push(m.text()); });
    p.on('pageerror', e => { if (!tolere(String(e))) erreurs.push(String(e)); });
    await p.goto(`${W}/comptes/connexion/`);
    await p.fill('input[name=username]', process.env.COMPTE); await p.fill('input[name=password]', process.env.MDP);
    await Promise.all([p.waitForNavigation(), p.click('button[type=submit]')]);
    await p.goto(`${W}/reservations/`);
    verifier(await p.locator('tbody a').count() >= 1, `file@${largeur} : aucune demande listée`);
    await controler(p, 'file', largeur);
    await Promise.all([p.waitForNavigation(), p.locator('tbody a').first().click()]);
    await controler(p, 'fiche', largeur);
    if (largeur === 1440) {
      await p.getByLabel('Client joint').check();
      await p.fill('#note', 'rappel de recette');
      await Promise.all([p.waitForNavigation(), p.getByRole('button', { name: 'Noter l’appel' }).click()]);
      verifier(/Rappel noté/.test(await p.textContent('main')), 'rappel : message absent');
      await Promise.all([p.waitForNavigation(), p.getByRole('button', { name: 'Confirmer la demande' }).click()]);
      verifier(/Demande confirmée/.test(await p.textContent('main')), 'confirmation : message absent');
      await Promise.all([p.waitForNavigation(), p.getByRole('button', { name: 'Générer un nouveau lien de suivi' }).click()]);
      const lien = await p.getByLabel('Lien de suivi à transmettre au client').inputValue();
      verifier(/\/reservation\/suivi\/[A-Za-z0-9_-]{40,}\/$/.test(lien), `lien : format inattendu ${lien.slice(0, 40)}`);
      await controler(p, 'fiche-lien', largeur);
      const suivi = await navigateur.newContext();
      const s = await suivi.newPage();
      await s.goto(lien);
      verifier(/\/reservation\/suivi\/$/.test(s.url()) && /Demande confirmée/.test(await s.textContent('main')), 'lien : suivi client inaccessible');
      verifier(!(await s.content()).includes('rappel de recette'), 'lien : note interne visible du client');
      await suivi.close();
      // Finalisation : conversion réelle de la demande confirmée en commande (canal « resa »), puis prolongation.
      const fiche = p.url().replace(/action\/$/, ''); // la génération de lien répond sur l'URL d'action (POST)
      const zone = await p.locator('#zone option:not([value=""])').first().getAttribute('value');
      await p.selectOption('#zone', zone);
      await p.getByLabel('Le client a accepté au téléphone le total affiché, frais de livraison compris.').check();
      await Promise.all([p.waitForNavigation(), p.getByRole('button', { name: 'Créer la commande' }).click()]);
      verifier(/\/commandes\//.test(p.url()) && /NV-[A-Z0-9]{6}/.test(await p.textContent('main')), `conversion : commande absente (${p.url()})`);
      await controler(p, 'commande-resa', largeur);
      await p.goto(fiche);
      verifier(/Convertie/i.test(await p.textContent('main')), 'conversion : état de la demande non mis à jour');
      verifier(await p.getByRole('button', { name: 'Créer la commande' }).count() === 0, 'conversion : bouton toujours proposé');
      await p.fill('#motif-prol', 'client en déplacement (recette)');
      await Promise.all([p.waitForNavigation(), p.getByRole('button', { name: 'Prolonger le réexamen' }).click()]);
      verifier(/1 \/ \d/.test(await p.textContent('main')), 'prolongation : compteur non incrémenté');
      await controler(p, 'fiche-convertie', largeur);
    }
    await p.goto(`${W}/reservations/alertes/`);
    await controler(p, 'alertes', largeur);
    await p.goto(`${W}/reservations/nouvelle/`);
    await controler(p, 'saisie', largeur);
    await p.goto(`${W}/reservations/reglages/`);
    await controler(p, 'reglages', largeur);
    verifier(erreurs.length === 0, `console WORKSHOP@${largeur} : ${erreurs.join(' | ')}`);
    await ctx.close();
  }
  // Contrôle ciblé de l'exception tolérée : mêmes navigations rapides avec @view-transition neutralisé dans la
  // feuille de style servie. Aucune erreur, même tolérée, ne doit alors apparaître : l'exception vient bien de la
  // transition CSS de navigation et non d'une erreur fonctionnelle.
  const temoin = await navigateur.newContext({ viewport: { width: 1440, height: 900 } });
  // Feuille servie depuis le dépôt (serveur local de recette) ; *.localhost n'est résolu que par Chromium.
  const source = fs.readFileSync(path.join(__dirname, '../../static/css/nevarys.css'), 'utf8');
  const neutralisee = source.replace(/@view-transition\s*\{[^}]*\}/g, '@view-transition { navigation: none; }');
  verifier(neutralisee !== source, 'témoin : règle @view-transition introuvable dans la feuille de style');
  await temoin.route(/\/static\/css\/nevarys[^/]*\.css/, route => route.fulfill({ contentType: 'text/css', body: neutralisee }));
  const t = await temoin.newPage();
  const erreursTemoin = [];
  t.on('console', m => { if (m.type() === 'error') erreursTemoin.push(m.text()); });
  t.on('pageerror', e => erreursTemoin.push(String(e)));
  await t.goto(`${W}/comptes/connexion/`);
  await t.fill('input[name=username]', process.env.COMPTE); await t.fill('input[name=password]', process.env.MDP);
  await Promise.all([t.waitForNavigation(), t.click('button[type=submit]')]);
  for (const chemin of ['/reservations/', '/reservations/nouvelle/', '/reservations/reglages/', '/reservations/alertes/', '/reservations/']) {
    await t.goto(`${W}${chemin}`);
  }
  verifier(erreursTemoin.length === 0, `témoin sans transition : ${erreursTemoin.join(' | ')}`);
  await temoin.close();
  console.log(`Exception de transition tolérée : ${toleres} occurrence(s) ; témoin sans transition : ${erreursTemoin.length} erreur(s)`);
  await navigateur.close();
  if (echecs.length) { console.error('ÉCHECS :\n' + echecs.join('\n')); process.exit(1); }
  console.log('WORKSHOP réservations : OK à 1440, 320 et 1920 px');
})().catch(e => { console.error(e); process.exit(1); });
