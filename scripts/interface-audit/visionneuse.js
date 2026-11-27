// Vérifie la visionneuse d'images (B025, T024) dans Chromium. Base d'audit jetable uniquement.
const { chromium } = require('playwright');
const B = 'http://beauty.localhost:8000';
const ok = (nom, cond, detail = '') => { console.log(`${cond ? 'OK  ' : 'ÉCHEC'} ${nom}${detail ? ' — ' + detail : ''}`); if (!cond) process.exitCode = 1; };
(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  for (const [l, h] of [[1280, 800], [320, 568]]) {
    const ctx = await b.newContext({ viewport: { width: l, height: h }, reducedMotion: 'reduce' });
    const p = await ctx.newPage();
    const erreurs = []; p.on('pageerror', e => erreurs.push(e.message));
    await p.goto(B + '/produit/lattafa-hayaati/');
    const boutons = p.locator('.galerie .visuel-bouton');
    const n = await boutons.count();
    ok(`${l}px : images de la galerie devenues des boutons nommés`, n >= 2 && /Agrandir l’image 1 sur/.test(await boutons.first().getAttribute('aria-label')), `${n} images`);
    await boutons.first().focus();
    await p.keyboard.press('Enter');
    const dlg = p.locator('dialog.visionneuse[open]');
    ok(`${l}px : Entrée ouvre la visionneuse modale`, (await dlg.count()) === 1);
    const chargee = await p.waitForFunction(() => { const i = document.querySelector('.visionneuse-scene img'); return i.complete && i.naturalWidth > 0; }, null, { timeout: 5000 }).then(() => true, () => false);
    ok(`${l}px : image agrandie chargée (dérivé le plus large), en moins de 5 s`, chargee);
    ok(`${l}px : compteur annoncé « 1 / ${n} »`, (await p.locator('.visionneuse .num').textContent()).trim() === `1 / ${n}`);
    await p.keyboard.press('ArrowRight');
    ok(`${l}px : flèche droite → image suivante`, (await p.locator('.visionneuse .num').textContent()).trim() === `2 / ${n}`);
    await p.locator('button[aria-label="Image précédente"]').click(); await p.locator('button[aria-label="Image précédente"]').click();
    ok(`${l}px : précédente depuis la première → dernière (boucle)`, (await p.locator('.visionneuse .num').textContent()).trim() === `${n} / ${n}`);
    const zoom = p.locator('.visionneuse button[aria-label="Zoom"]');
    await zoom.click();
    ok(`${l}px : zoom activé (aria-pressed)`, (await zoom.getAttribute('aria-pressed')) === 'true' && (await p.locator('.visionneuse-scene.zoom').count()) === 1);
    await zoom.click();
    const debord = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    ok(`${l}px : aucun débordement horizontal`, debord <= 1);
    if (l === 1280) await p.screenshot({ path: '/home/user/nevarys-beauty/docs/v7/captures/B025-visionneuse-1280.png' });
    await p.keyboard.press('Escape'); await p.waitForTimeout(150);
    ok(`${l}px : Échap ferme, focus rendu à l'image d'origine`, (await dlg.count()) === 0 && (await p.evaluate(() => document.activeElement.classList.contains('visuel-bouton'))));
    ok(`${l}px : aucune erreur JavaScript`, erreurs.length === 0, erreurs.join('|'));
    await ctx.close();
  }
  const sansJs = await b.newContext({ javaScriptEnabled: false });
  const q = await sansJs.newPage();
  await q.goto(B + '/produit/lattafa-hayaati/');
  ok('sans JavaScript : galerie intacte, images visibles, aucun bouton inerte', (await q.locator('.galerie img').count()) >= 2 && (await q.locator('.visuel-bouton').count()) === 0);
  await b.close();
})();
