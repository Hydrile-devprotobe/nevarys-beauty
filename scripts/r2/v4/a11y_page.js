// LOT R2 V04 — page : axe-core (WCAG 2.0–2.2 A/AA), états ouverts (B07, B10), cibles tactiles, focus visible, reflow.
// Usage : URL=/boutique/ node scripts/r2/v4/a11y_page.js <sortie.json>
const { chromium } = require('playwright');
const fs = require('fs');
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const B = 'http://beauty.localhost:8000'; const URLP = process.env.URL || '/';
(async () => {
  const nav = await chromium.launch(); const out = { axe: [], cibles: [], focus: [], reflow: [] };
  const axe = async (p, etat, w) => {
    await p.evaluate(AXE);
    const v = await p.evaluate(async () => (await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } })).violations.map((x) => ({ regle: x.id, impact: x.impact, noeuds: x.nodes.length, cible: x.nodes.slice(0, 3).map((n) => n.target.join(' ')) })));
    out.axe.push({ etat, largeur: w, violations: v });
  };
  for (const w of [320, 390, 768, 1024, 1224, 1440, 1920]) {
    const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, reducedMotion: 'reduce', locale: 'fr-FR', bypassCSP: true });
    const p = await ctx.newPage(); await p.goto(B + URLP, { waitUntil: 'load' }); await p.waitForTimeout(400);
    await axe(p, 'page', w);
    out.reflow.push({ largeur: w, debordement: await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) });
    if (w === 1440 || w === 390) {
      out.cibles.push({ largeur: w, ...(await p.evaluate(() => {
        const l = [...document.querySelectorAll('a[href], button, input:not([type=hidden]), select')].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; });
        const dim = (e) => { const r = e.getBoundingClientRect(); const a = getComputedStyle(e, '::after'); let w = r.width, h = r.height; if (a.content !== 'none' && a.position === 'absolute' && a.backgroundImage === 'none' && a.backgroundColor === 'rgba(0, 0, 0, 0)') { const t = (v) => parseFloat(v) || 0; w = r.width - t(a.left) - t(a.right); h = r.height - t(a.top) - t(a.bottom); } return [Math.round(w), Math.round(h)]; };
        const pet = l.filter((e) => { const [a, b] = dim(e); return a < 44 || b < 44; });
        return { total: l.length, sous44: pet.length, sous24: l.filter((e) => { const [a, b] = dim(e); return a < 24 || b < 24; }).length, liste: pet.slice(0, 12).map((e) => (e.dataset.obj || e.className || e.tagName) + ' ' + dim(e).join('×')) };
      })) });
      // focus visible : chaque élément atteint au clavier a un contour (outline) non nul
      await p.goto(B + URLP, { waitUntil: 'load' }); const sans = [];
      for (let i = 0; i < 40; i++) { await p.keyboard.press('Tab'); const r = await p.evaluate(() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e); return { id: e.dataset.obj || e.tagName, o: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2, ombre: s.boxShadow !== 'none' }; }); if (r && !r.o && !r.ombre) sans.push(r.id); }
      out.focus.push({ largeur: w, sans_indicateur: sans });
    }
    if (w === 1224 || w === 1440) {
      await p.goto(B + URLP, { waitUntil: 'load' }); await p.click('[data-nv3=recherche]'); await p.waitForTimeout(400); await axe(p, 'B07 ouvert', w); await p.keyboard.press('Escape');
      await p.click('a[data-nv3=sac]'); await p.waitForTimeout(900); await axe(p, 'B10 ouvert', w); await p.keyboard.press('Escape');
      if (await p.locator('a[data-nv3=filtres]').count()) { await p.click('a[data-nv3=filtres]'); await p.waitForTimeout(500); await axe(p, 'B08 ouvert', w); }
    }
    await ctx.close();
  }
  fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
  const tot = out.axe.reduce((n, x) => n + x.violations.length, 0);
  console.log(`axe : ${out.axe.length} analyses, ${tot} violations ; débordement max ${Math.max(...out.reflow.map((r) => r.debordement))} px`);
  out.axe.forEach((x) => x.violations.forEach((v) => console.log('  ', x.etat, x.largeur, v.regle, v.impact, v.noeuds, v.cible.join(' | '))));
  out.cibles.forEach((c) => console.log('cibles', c.largeur, JSON.stringify(c)));
  out.focus.forEach((f) => console.log('focus sans indicateur', f.largeur, JSON.stringify(f.sans_indicateur)));
  await nav.close();
})();
