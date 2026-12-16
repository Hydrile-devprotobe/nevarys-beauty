// LOT R2 — contrastes MESURÉS sur les couleurs RENDUES : le texte est rendu transparent, la page capturée, puis chaque zone de
// texte est comparée (pixels de fond les plus défavorables, 5e centile) à la couleur calculée du texte.
// Usage : node scripts/r2/contrastes.js <dossier sortie> ; ensuite : python3 scripts/r2/contrastes.py <dossier sortie>
const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
const F = JSON.parse(fs.readFileSync('var/responsive/fixtures.json', 'utf8'));
const B = 'http://beauty.localhost:8000', W = 'http://workshop.localhost:8000', MDP = 'Prune-et-Or-2026!';
const OUT = process.argv[2]; fs.mkdirSync(OUT, { recursive: true });
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);
const PAGES = [
  ['B01', B + '/', 'anonyme'], ['B02', B + '/boutique/', 'anonyme'], ['B03', B + '/produit/lattafa-hayaati/', 'anonyme'],
  ['B04', B + '/commande/', 'panier'], ['B05', B + '/compte/', 'client'], ['B06', B + '/assistant/', 'anonyme'], ['B10', B + '/panier/', 'panier'],
  ['A01', B + '/affilies/', 'anonyme'], ['A02', B + '/affilies/espace/', 'affilie'], ['A03', B + '/affilies/liens/', 'affilie'],
  ['A04', B + '/affilies/commissions/', 'affilie'], ['A05', B + '/affilies/securite/', 'affilie'], ['A06', W + '/affilies/', 'ws'],
  ['W01', W + '/comptes/connexion/', 'anonyme'], ['W02', W + '/', 'ws'], ['W03', W + '/catalogue/', 'ws'], ['W04', W + '/stock/', 'ws'],
  ['W05', W + '/commandes/', 'ws'], ['W06', W + '/campagnes/', 'ws'], ['W07', W + '/finance/', 'ws'], ['W08', W + '/securite/', 'ws'],
].filter((p) => !ONLY.length || ONLY.includes(p[0]));
const ETAT = async (br, fn) => { const c = await br.newContext(); const p = await c.newPage(); await fn(p); const s = await c.storageState(); await c.close(); return s; };
(async () => {
  const br = await chromium.launch();
  const st = { anonyme: undefined };
  st.ws = await ETAT(br, async (p) => { await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', MDP); await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]); });
  st.client = await ETAT(br, async (p) => { await p.goto(B + '/compte/connexion/'); await p.fill('#id_email', 'audit-client@example.com'); await p.fill('#id_mot_de_passe', MDP); await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]); });
  st.affilie = await ETAT(br, async (p) => { await p.goto(B + '/affilies/connexion/'); await p.fill('input[name=email]', F.affilie_email); await p.fill('input[name=mot_de_passe]', F.affilie_mdp); await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]); });
  st.panier = await ETAT(br, async (p) => { for (const s of ['lattafa-hayaati', 'kaly']) { await p.goto(B + '/produit/' + s + '/'); await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]); } });
  for (const w of [1440, 390]) for (const [id, url, profil] of PAGES) {
    const ctx = await br.newContext({ viewport: { width: w, height: 900 }, storageState: st[profil], reducedMotion: 'reduce', bypassCSP: true });
    const p = await ctx.newPage();
    await p.goto(url, { waitUntil: 'load' }); await p.waitForTimeout(300);
    const haut = await p.evaluate(() => Math.min(12000, document.documentElement.scrollHeight));
    await p.setViewportSize({ width: w, height: haut }); await p.waitForTimeout(300); // la capture pleine page et le test de recouvrement partagent la même mise en page
    const els = await p.evaluate(() => {
      const out = [];
      const op = (e) => { let o = 1; for (let n = e; n && n.nodeType === 1; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity); return o; };
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      const vus = new Set();
      for (let t; (t = w.nextNode());) {
        if (!t.nodeValue.trim()) continue; const e = t.parentElement; if (!e || vus.has(e) || e.closest('script,style,noscript,svg,dialog:not([open])')) continue; vus.add(e);
        const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.display === 'none') continue;
        const r = document.createRange(); r.selectNodeContents(t); const b = r.getBoundingClientRect(); if (b.width < 2 || b.height < 2) continue;
        const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
        const haut = document.elementFromPoint(Math.min(cx, innerWidth - 1), Math.min(cy, innerHeight - 1));
        if (haut && !(e === haut || e.contains(haut) || haut.contains(e))) continue; // recouvert par un autre élément (mesuré par ailleurs)
        out.push({ t: t.nodeValue.trim().slice(0, 40), x: b.x + scrollX, y: b.y + scrollY, w: b.width, h: b.height, c: cs.color, fs: parseFloat(cs.fontSize), fw: parseInt(cs.fontWeight, 10), o: op(e), cls: (e.className || '').toString().slice(0, 40), tag: e.tagName });
      }
      return out;
    });
    await p.addStyleTag({ content: '*,*::before,*::after{color:transparent!important;text-shadow:none!important;-webkit-text-fill-color:transparent!important;caret-color:transparent!important} ::placeholder{color:transparent!important} svg{visibility:hidden!important}' });
    await p.waitForTimeout(150);
    await p.screenshot({ path: path.join(OUT, `${id}_${w}.png`), fullPage: true });
    fs.writeFileSync(path.join(OUT, `${id}_${w}.json`), JSON.stringify(els));
    await ctx.close();
  }
  await br.close();
})();
