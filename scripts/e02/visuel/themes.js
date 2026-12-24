// E02 partie 02, C03 — comparaison Imperial Nocturne / thème cible sur les 24 écrans : mêmes données, même gabarit.
// Usage : AXE=<axe.min.js> node scripts/e02/visuel/themes.js <dossier de sortie>   (PORT_AUDIT pour le serveur)
// Écrit <id>_imperial.png, <id>_quiet.png et themes.json (contrastes relevés par axe, erreurs de page, hauteur).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');

const ECRANS = JSON.parse(fs.readFileSync(path.join(__dirname, 'ecrans.json'), 'utf8'));
const sortie = process.argv[2];
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);

(async () => {
  fs.mkdirSync(sortie, { recursive: true });
  const nav = await chromium.launch(); const sess = {}; const res = {};
  for (const [id, e] of Object.entries(ECRANS)) {
    if (ONLY.length && !ONLY.includes(id)) continue;
    sess[e.profil] ||= await etat(nav, e.profil);
    for (const theme of ['imperial', 'quiet']) {
      const ctx = await nav.newContext({ viewport: { width: e.taille[0], height: e.taille[1] }, storageState: sess[e.profil], reducedMotion: 'reduce' });
      const url = (e.hote === 'workshop' ? WORKSHOP : BEAUTY) + e.url;
      await ctx.addCookies([{ name: 'nv_theme', value: theme, url }]);
      const p = await ctx.newPage(); const erreurs = []; p.on('pageerror', (x) => erreurs.push(String(x)));
      const r = await p.goto(url, { waitUntil: 'networkidle' });
      if (!r || r.status() !== 200) throw new Error(`${id} ${theme} : réponse ${r && r.status()}`);
      const applique = await p.evaluate(() => document.body.dataset.nvTheme || 'imperial');
      if (applique !== theme) throw new Error(`${id} : thème ${applique} au lieu de ${theme}`);
      await p.evaluate(() => document.fonts.ready);
      await p.screenshot({ path: path.join(sortie, `${id}_${theme}.png`), fullPage: true });
      let contrastes = null;
      if (process.env.AXE) {
        await p.evaluate(fs.readFileSync(process.env.AXE, 'utf8')); // par le protocole : la CSP du site reste intacte
        contrastes = await p.evaluate(async () => (await window.axe.run(document, { runOnly: ['color-contrast'] })).violations
          .flatMap((v) => v.nodes.map((n) => `${n.target.join(' ')} ${(n.any[0]?.data || {}).contrastRatio}`)));
      }
      (res[id] ||= {})[theme] = { contrastes, erreurs, hauteur: await p.evaluate(() => document.documentElement.scrollHeight) };
      await ctx.close();
    }
    const [a, b] = [res[id].imperial, res[id].quiet];
    console.log(`${id} contrastes ${a.contrastes?.length ?? '-'} -> ${b.contrastes?.length ?? '-'} | hauteur ${a.hauteur} -> ${b.hauteur} | erreurs ${a.erreurs.length + b.erreurs.length}`);
  }
  await nav.close();
  fs.writeFileSync(path.join(sortie, 'themes.json'), JSON.stringify(res, null, 1));
})();
