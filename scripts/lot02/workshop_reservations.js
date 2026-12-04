// LOT 02 — WORKSHOP des réservations dans un vrai navigateur : connexion (compte de recette fictif, MFA
// désactivée pour ce serveur local uniquement), file, fiche, rappel, confirmation, nouveau lien de suivi,
// saisie assistée, réglages ; débordement horizontal et axe-core (WCAG 2.2 A/AA) à 375 et 1440 px.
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
  // Une demande active, envoyée par le formulaire public.
  const client = await navigateur.newContext({ viewport: { width: 1440, height: 900 } });
  const c = await client.newPage();
  await c.goto(`${B}/reserver/${SKU}/`);
  await c.getByLabel('Prénom').fill('Ines'); await c.getByLabel('Nom', { exact: true }).fill('Fictive');
  await c.getByLabel('Téléphone').fill('699009999'); await c.getByLabel('Ville').fill('Douala');
  await c.getByLabel('Quartier').fill('Akwa');
  await c.getByRole('button', { name: 'Envoyer ma demande' }).click();
  await c.waitForURL('**/reservation/confirmee/');
  await client.close();

  for (const largeur of [1440, 375]) {
    const ctx = await navigateur.newContext({ viewport: { width: largeur, height: 900 }, locale: 'fr-FR' });
    const p = await ctx.newPage();
    const erreurs = [];
    p.on('console', m => { if (m.type() === 'error' && !TRANSITION_INTERROMPUE.test(m.text())) erreurs.push(m.text()); });
    p.on('pageerror', e => { if (!TRANSITION_INTERROMPUE.test(String(e))) erreurs.push(String(e)); });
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
    }
    await p.goto(`${W}/reservations/nouvelle/`);
    await controler(p, 'saisie', largeur);
    await p.goto(`${W}/reservations/reglages/`);
    await controler(p, 'reglages', largeur);
    verifier(erreurs.length === 0, `console WORKSHOP@${largeur} : ${erreurs.join(' | ')}`);
    await ctx.close();
  }
  await navigateur.close();
  if (echecs.length) { console.error('ÉCHECS :\n' + echecs.join('\n')); process.exit(1); }
  console.log('WORKSHOP réservations : OK à 1440 et 375 px');
})().catch(e => { console.error(e); process.exit(1); });
