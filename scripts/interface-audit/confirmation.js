// Vérifie le composant de confirmation (T007, T011, T012) dans Chromium. Base d'audit jetable uniquement.
const { chromium } = require('playwright');
const F = require(process.argv[2] ? require('path').resolve(process.argv[2]) : '../../var/responsive/fixtures.json'); // chemin donné : relatif au dossier courant
const W = 'http://workshop.localhost:8000';
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 900 } });
  await p.goto(W + '/comptes/connexion/');
  await p.fill('input[name=username]', 'direction@nevarys.test');
  await p.fill('input[name=password]', 'Prune-et-Or-2026!');
  await Promise.all([p.waitForNavigation(), p.click('button[type=submit]')]);
  await p.goto(`${W}/catalogue/${F.produit_pk}/`);
  const publier = async () => { await Promise.all([p.waitForNavigation(), p.locator(`form[action$="/catalogue/${F.produit_pk}/publier/"] button`).click()]); };
  const bouton = p.locator('button[name=statut][value=brouillon]');
  if ((await bouton.count()) === 0) { await publier(); await p.goto(`${W}/catalogue/${F.produit_pk}/`); } // idempotent : fiche remise en ligne
  ok('bouton avec data-confirmer présent', await bouton.count() === 1);
  let posts = 0; p.on('request', r => { if (r.method() === 'POST') posts++; });
  await bouton.click();
  const dialogue = p.locator('dialog.dialogue-confirmation[open]');
  ok('dialogue modal ouvert, aucun POST envoyé', await dialogue.count() === 1 && posts === 0);
  ok('nommé (aria-labelledby) et décrit', !!(await dialogue.getAttribute('aria-labelledby')) && !!(await dialogue.getAttribute('aria-describedby')));
  ok('focus initial sur « Annuler »', (await p.evaluate(() => document.activeElement.textContent.trim())) === 'Annuler');
  await p.keyboard.press('Escape');
  await p.waitForTimeout(150);
  ok('Échap : fermé, aucun POST, focus rendu au bouton', (await dialogue.count()) === 0 && posts === 0 && (await p.evaluate(() => document.activeElement.value)) === 'brouillon');
  await bouton.click();
  await p.locator('dialog.dialogue-confirmation button[value=annuler]').click();
  await p.waitForTimeout(150);
  ok('« Annuler » : aucun POST', posts === 0 && (await p.locator('dialog.dialogue-confirmation').count()) === 0);
  await bouton.click();
  await Promise.all([p.waitForNavigation(), p.locator('dialog.dialogue-confirmation button[value=confirmer]').click()]);
  ok('« Confirmer » : exactement un POST, fiche repassée en brouillon', posts === 1 && /Brouillon|brouillon/.test(await p.textContent('main')));
  await p.goto(`${W}/catalogue/${F.produit_pk}/`);
  await publier(); // remet la fiche de test en ligne
  // Sans JavaScript : le formulaire part directement (le serveur reste la garantie)
  const c = await b.newContext({ javaScriptEnabled: false, storageState: await p.context().storageState() });
  const q = await c.newPage();
  await q.goto(`${W}/catalogue/${F.produit_pk}/`);
  const archiver = q.locator('button[name=statut][value=archive]');
  ok('sans JavaScript : bouton présent, utilisable, sans dialogue', (await archiver.count()) === 1 && (await q.locator('dialog').count()) === 0);
  await b.close();
})();
