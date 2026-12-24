// Coût mesuré de chaque transition de peinture : nombre d'événements Paint pendant 500 ms après le survol ou le focus,
// avec la feuille actuelle puis avec « transition: none » sur les mêmes éléments. Usage : node scripts/e02/visuel/peinture.js sortie.json
const fs = require('fs'); const { chromium } = require('playwright');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');
const CIBLES = ['.nb-carte', '.puce', 'main a', '.btn', '.saisie', '.option > span', '.vedette', '.univers a', '.carte-produit', '.carte-produit .nom', '.indicateur', '.onglets a, .onglets button', '.tableau tbody tr', '.media', '.barre', '.nv4-btn, .nv4-puce, .nv4-pagi, .nv4-carte, .nv4-ccarte, .nv4-nav a, .nv4-outil'];
const PAGES = [['anonyme', BEAUTY, ['/', '/boutique/', '/produit/kaly/', '/affilies/', '/affilies/connexion/', '/composants/', '/coffrets/', '/aide/', '/panier/']], ['client', BEAUTY, ['/compte/']], ['affilie', BEAUTY, ['/affilies/espace/', '/affilies/espace/liens/', '/affilies/espace/commissions/']], ['ws', WORKSHOP, ['/', '/commandes/', '/catalogue/', '/analyses/', '/stock/', '/ventes/', '/clients/']]];
(async () => {
  const nav = await chromium.launch(); const R = {};
  for (const [profil, base, urls] of PAGES) {
    const c = await nav.newContext({ viewport: { width: 1280, height: 900 }, storageState: await etat(nav, profil) }); const p = await c.newPage(); p.setDefaultTimeout(8000);
    for (const u of urls) {
      const rep = await p.goto(base + u); if (!rep || rep.status() !== 200) continue;
      for (const sel of CIBLES) {
        if (R[sel]) continue;
        const n = await p.locator(sel).count(); let i = -1;
        for (let k = 0; k < Math.min(n, 40); k += 1) { if (await p.locator(sel).nth(k).isVisible()) { i = k; break; } }
        if (i < 0) continue;
        const el = p.locator(sel).nth(i);
        try { await el.scrollIntoViewIfNeeded(); } catch (e) { continue; }
        const styles = await el.evaluate((e) => { const s = getComputedStyle(e); return { prop: s.transitionProperty, dur: s.transitionDuration }; });
        const passe = async (coupe) => {
          await p.mouse.move(1279, 899); await el.evaluate((e, x) => { e.style.transition = x ? 'none' : ''; e.blur(); }, coupe); await p.waitForTimeout(900);
          await nav.startTracing(p, { categories: ['devtools.timeline'] });
          if (sel === '.saisie') await el.focus(); else await el.hover({ force: true });
          await p.waitForTimeout(500);
          const t = JSON.parse((await nav.stopTracing()).toString()); return t.traceEvents.filter((x) => x.name === 'Paint').length;
        };
        const avec = []; const sans = [];
        for (let k = 0; k < 3; k += 1) { avec.push(await passe(false)); sans.push(await passe(true)); }
        await el.evaluate((e) => { e.style.transition = ''; });
        R[sel] = { page: `${profil}:${u}`, ...styles, peintures_avec: avec, peintures_sans: sans };
      }
    }
    await c.close();
  }
  for (const s of CIBLES) if (!R[s]) R[s] = { page: null };
  fs.writeFileSync(process.argv[2], JSON.stringify(R, null, 1));
  const med = (a) => [...a].sort((x, y) => x - y)[1];
  for (const [s, v] of Object.entries(R)) console.log(s.slice(0, 40).padEnd(40), v.page ? `${v.page} avec ${med(v.peintures_avec)} sans ${med(v.peintures_sans)} (${v.prop})` : 'absent des pages sondées');
  await nav.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
