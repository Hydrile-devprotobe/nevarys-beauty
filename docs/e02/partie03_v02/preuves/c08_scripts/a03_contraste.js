// A03 : fond réellement peint derrière les libellés des boutons ronds, texte masqué. node a03_contraste.js <dossier>
const { chromium } = require('playwright'); const fs = require('fs');
const V = '/home/user/nevarys-beauty/scripts/e02/visuel';
const { BEAUTY, etat } = require(`${V}/session.js`); const E = require(`${V}/ecrans.json`);
(async () => {
  const b = await chromium.launch(); const s = await etat(b, E.A03.profil); const sortie = [];
  const CAS = [[390, 844, 2], [1280, 800, 2], [640, 400, 1], [320, 700, 2], [1920, 1080, 2], [1224, 1285, 2], [1440, 900, 2], [390, 844, 1], [1224, 1285, 1], [1920, 1080, 1], [768, 1024, 2], [1024, 768, 2]];
  for (const [w, h, f] of CAS) {
    const c = await b.newContext({ viewport: { width: w, height: h }, storageState: s, reducedMotion: 'reduce', bypassCSP: true }); const p = await c.newPage();
    await p.goto(BEAUTY + E.A03.url, { waitUntil: 'load' });
    if (f > 1) await p.addStyleTag({ content: `html{font-size:${f * 100}%!important}` });
    await p.waitForTimeout(300);
    const sel = '.na-lien .nv-rond>span:not(.sr-only)'; const n = await p.locator(sel).count();
    for (let i = 0; i < n; i += 1) {
      const l = p.locator(sel).nth(i); await l.scrollIntoViewIfNeeded();
      const couleur = await l.evaluate((x) => getComputedStyle(x).color); const texte = (await l.textContent()).trim();
      await l.evaluate((x) => { x.style.color = 'transparent'; });
      const fichier = `${process.argv[2]}/${w}x${f}-${i}.png`; await l.screenshot({ path: fichier });
      await l.evaluate((x) => { x.style.color = ''; });
      sortie.push({ cas: `${w}px texte ${f * 100} %`, texte, couleur, fichier });
    }
    await c.close();
  }
  fs.writeFileSync(`${process.argv[2]}/mesures.json`, JSON.stringify(sortie));
  await b.close();
})();
