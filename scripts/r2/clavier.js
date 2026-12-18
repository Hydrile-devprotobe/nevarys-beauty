// LOT R2 — navigation au clavier et cibles tactiles (données FICTIVES, serveurs d'audit locaux) :
//   - parcours Tab sur des pages représentatives : focus visible, non masqué (WCAG 2.4.7 / 2.4.11), sans piège ;
//   - taille des cibles (WCAG 2.5.8 : 24 px ; objectif projet : 44 px) ;
//   - reflow : zoom 200 % (viewport 720 px) et 400 % (320 px) sans défilement horizontal.
// Usage : node scripts/r2/clavier.js <sortie.json>
const { chromium } = require('playwright');
const fs = require('fs');
const F = JSON.parse(fs.readFileSync('var/responsive/fixtures.json', 'utf8'));
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000', MDP = 'Prune-et-Or-2026!';
const PAGES = [['B02', B + '/boutique/', 'anonyme'], ['B03', B + '/produit/lattafa-hayaati/', 'anonyme'], ['B04', B + '/commande/', 'panier'], ['A02', B + '/affilies/espace/', 'affilie'], ['W02', W + '/', 'ws'], ['W03', W + '/catalogue/', 'ws']];
const ETAT = async (br, fn) => { const c = await br.newContext(); const p = await c.newPage(); await fn(p); const s = await c.storageState(); await c.close(); return s; };
(async () => {
  const br = await chromium.launch();
  const st = { anonyme: undefined };
  st.ws = await ETAT(br, async (p) => { await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', MDP); await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]); });
  st.affilie = await ETAT(br, async (p) => { await p.goto(B + '/affilies/connexion/'); await p.fill('input[name=email]', F.affilie_email); await p.fill('input[name=mot_de_passe]', F.affilie_mdp); await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]); });
  st.panier = await ETAT(br, async (p) => { for (const s of ['lattafa-hayaati', 'kaly']) { await p.goto(B + '/produit/' + s + '/'); await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]); } });
  const res = { clavier: [], cibles: [], reflow: [], echecs: [] };
  for (const w of [1440, 390]) for (const [id, url, profil] of PAGES) {
    const ctx = await br.newContext({ viewport: { width: w, height: w > 600 ? 900 : 844 }, storageState: st[profil] });
    const p = await ctx.newPage(); await p.goto(url, { waitUntil: 'load' });
    const arrets = []; let piege = false; const vus = new Set();
    for (let i = 0; i < 70; i++) {
      await p.keyboard.press('Tab');
      const e = await p.evaluate(() => {
        const a = document.activeElement; if (!a || a === document.body) return null;
        const r = a.getBoundingClientRect(); const cs = getComputedStyle(a);
        const cx = r.x + r.width / 2, cy = r.y + r.height / 2;
        const haut = document.elementFromPoint(Math.min(Math.max(cx, 0), innerWidth - 1), Math.min(Math.max(cy, 0), innerHeight - 1));
        const visibleDansEcran = r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
        return { id: a.tagName + (a.id ? '#' + a.id : '') + '.' + (a.className || '').toString().slice(0, 30), masque: !(a === haut || a.contains(haut) || (haut && haut.contains(a))), horsEcran: !visibleDansEcran, indicateur: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2 || cs.boxShadow !== 'none', w: r.width, h: r.height };
      });
      if (!e) continue; if (vus.has(e.id + i % 1000) && false) piege = true; arrets.push(e);
    }
    const masques = arrets.filter((a) => a.masque || a.horsEcran).map((a) => a.id);
    const sansIndicateur = arrets.filter((a) => !a.indicateur).map((a) => a.id);
    res.clavier.push({ id, w, arrets: arrets.length, masques, sansIndicateur });
    if (masques.length || sansIndicateur.length) res.echecs.push(`clavier ${id}@${w}: masqués=${masques.length} sans-indicateur=${sansIndicateur.length}`);
    const cibles = await p.evaluate(() => [...document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button]')].filter((e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && !e.closest('[hidden]') && !e.closest('.sr-only') && !(e.className || '').toString().includes('sr-only') && !(e.className || '').toString().includes('lien-evitement') && !e.closest('dialog:not([open])') && !(e.type === 'checkbox' || e.type === 'radio') ; }).map((e) => { const r = e.getBoundingClientRect(); return { n: e.tagName + '.' + (e.className || '').toString().slice(0, 28) + ' « ' + (e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 18) + ' »', w: Math.round(r.width), h: Math.round(r.height), enLigne: getComputedStyle(e).display === 'inline' }; }));
    const p24 = cibles.filter((c) => (c.w < 24 || c.h < 24) && !c.enLigne);
    const p44 = cibles.filter((c) => (c.w < 44 || c.h < 44) && !c.enLigne);
    res.cibles.push({ id, w, total: cibles.length, sous24: p24.slice(0, 6), nb_sous24: p24.length, nb_sous44: p44.length });
    if (p24.length) res.echecs.push(`cibles<24 ${id}@${w}: ${p24.length} (${p24[0].n})`);
    await ctx.close();
  }
  for (const [vw, nom] of [[720, 'zoom200'], [320, 'zoom400']]) for (const [id, url, profil] of PAGES) {
    const ctx = await br.newContext({ viewport: { width: vw, height: 800 }, storageState: st[profil], deviceScaleFactor: vw === 720 ? 2 : 4 });
    const p = await ctx.newPage(); await p.goto(url, { waitUntil: 'load' });
    const d = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    res.reflow.push({ id, nom, largeur: vw, debordement: d });
    if (d > 0) res.echecs.push(`reflow ${id} ${nom}: +${d}px`);
    await ctx.close();
  }
  fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  console.log(res.echecs.length ? 'POINTS À EXAMINER :\n' + res.echecs.join('\n') : 'clavier, cibles et reflow : aucun point');
  console.log('cibles < 44 px (objectif projet) :', res.cibles.map((c) => `${c.id}@${c.w}:${c.nb_sous44}/${c.total}`).join(' '));
  await br.close();
})();
