// LOT 02 — parcours client de réservation dans un vrai navigateur (Chromium/Playwright) :
// fiche → formulaire (erreurs puis envoi) → confirmation → suivi → annulation, à 6 largeurs (320 → 1920 px),
// avec contrôle de débordement horizontal et audit axe-core (WCAG 2.2 A/AA) de chaque état.
// Données fictives uniquement. Variables : BASE (URL BEAUTY), SLUG, SKU, SORTIE (captures, facultatif).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const BASE = process.env.BASE || 'http://beauty.localhost:8000';
const SLUG = process.env.SLUG; const SKU = process.env.SKU;
const SORTIE = process.env.SORTIE || '';
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const LARGEURS = [320, 375, 768, 1024, 1440, 1920];
const echecs = [];
// Seule erreur tolérée : Chromium signale une transition de page CSS (@view-transition, amélioration progressive,
// aucun script du site) interrompue par une navigation rapide. Sans effet pour l'utilisateur ; toute autre erreur
// de console ou de page fait échouer le parcours.
const TRANSITION_INTERROMPUE = /^InvalidStateError: Transition was aborted because of invalid state/;

function verifier(cond, message) { if (!cond) echecs.push(message); }

async function controler(page, etat, largeur) {
  // Mesure après les animations d'entrée (sinon le contraste est mesuré à mi-fondu).
  await page.evaluate(() => Promise.all(document.getAnimations().map(a => a.finished.catch(() => null))));
  const debord = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  verifier(debord <= 0, `${etat}@${largeur} : débordement horizontal de ${debord}px`);
  await page.evaluate(AXE);
  const r = await page.evaluate(async () => {
    const res = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } });
    return res.violations.map(v => `${v.id}(${v.impact})×${v.nodes.length}: ${v.nodes[0].target.join(' ')}`);
  });
  verifier(r.length === 0, `${etat}@${largeur} : axe ${r.join(' | ')}`);
  if (SORTIE && (largeur === 320 || largeur === 1440)) {
    await page.waitForTimeout(600);  // fin des transitions de page (capture seulement)
    await page.screenshot({ path: path.join(SORTIE, `${etat}-${largeur}.png`), fullPage: true });
  }
  console.log(`${etat}@${largeur} : débordement ${debord}px, violations axe ${r.length}`);
}

(async () => {
  if (!SLUG || !SKU) throw new Error('SLUG et SKU requis');
  if (SORTIE) fs.mkdirSync(SORTIE, { recursive: true });
  const navigateur = await chromium.launch();
  for (const [i, largeur] of LARGEURS.entries()) {
    const contexte = await navigateur.newContext({ viewport: { width: largeur, height: 900 }, locale: 'fr-FR' });
    const page = await contexte.newPage();
    const erreursConsole = [];
    page.on('console', m => { if (m.type() === 'error' && !TRANSITION_INTERROMPUE.test(m.text())) erreursConsole.push(m.text()); });
    page.on('pageerror', e => { if (!TRANSITION_INTERROMPUE.test(String(e))) erreursConsole.push(String(e)); });

    await page.goto(`${BASE}/produit/${SLUG}/`);
    const bouton = page.getByRole('link', { name: 'Réserver sans payer maintenant' });
    verifier(await bouton.isVisible(), `fiche@${largeur} : bouton de réservation absent`);
    await bouton.click();
    await page.waitForURL(`**/reserver/${SKU}/`);
    await controler(page, 'formulaire', largeur);

    if (i === 0) {  // état d'erreur, une fois : envoi vide
      const avant = erreursConsole.length;
      await page.getByRole('button', { name: 'Envoyer ma demande' }).click();
      await page.waitForLoadState();
      // Réponse 400 attendue pour un envoi invalide : seule cette entrée de console est tolérée.
      erreursConsole.splice(avant, erreursConsole.length - avant, ...erreursConsole.slice(avant).filter(t => !t.includes('status of 400')));
      verifier(await page.locator('#resume-erreurs').isVisible(), 'erreurs@320 : résumé des erreurs absent');
      await controler(page, 'erreurs', largeur);
    }
    await page.getByLabel('Prénom').fill('Awa');
    await page.getByLabel('Nom', { exact: true }).fill('Fictive');
    await page.getByLabel('Téléphone').fill(`69900${String(i).padStart(4, '0')}`);
    await page.getByLabel('Ville').fill('Douala');
    await page.getByLabel('Quartier').fill('Akwa');
    await page.getByRole('button', { name: 'Envoyer ma demande' }).click();
    await page.waitForURL('**/reservation/confirmee/');
    verifier(await page.getByRole('heading', { name: 'Demande reçue' }).isVisible(), `confirmee@${largeur} : titre absent`);
    await controler(page, 'confirmation', largeur);

    await page.getByRole('link', { name: 'Suivre ma demande' }).click();
    await page.waitForURL('**/reservation/suivi/');
    await controler(page, 'suivi', largeur);
    await page.getByRole('button', { name: 'Annuler ma demande' }).click();
    await page.waitForURL('**/reservation/suivi/');
    verifier(await page.getByRole('heading', { name: 'Demande annulée' }).isVisible(), `annulation@${largeur} : état non affiché`);
    await controler(page, 'annulee', largeur);
    verifier(erreursConsole.length === 0, `console@${largeur} : ${erreursConsole.join(' | ')}`);
    await contexte.close();
  }
  await navigateur.close();
  if (echecs.length) { console.error('ÉCHECS :\n' + echecs.join('\n')); process.exit(1); }
  console.log('Parcours de réservation : OK à ' + LARGEURS.join(', ') + ' px');
})().catch(e => { console.error(e); process.exit(1); });
