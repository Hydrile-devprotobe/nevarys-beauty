// LOT R2 — captures reproductibles des 24 interfaces (données FICTIVES, base locale jetable, serveurs d'audit).
// Usage : node scripts/r2/capture.js <dossier sortie> [fixtures.json] ; variables : ONLY=B01,W03 ; WIDTHS=1440,390
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const OUT = process.argv[2];
const F = JSON.parse(fs.readFileSync(process.argv[3] || 'var/responsive/fixtures.json', 'utf8'));
const B = 'http://beauty.localhost:8000';
const W = 'http://workshop.localhost:8000';
const W2 = 'http://workshop.localhost:8001'; // second facteur OBLIGATOIRE
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);
const WIDTHS = (process.env.WIDTHS || '1440,390').split(',').map(Number);
const HAUT = { 1440: 900, 1920: 1080, 1024: 768, 768: 1024, 390: 844, 320: 568 };
const MDP = 'Prune-et-Or-2026!';

// id, hôte, URL, profil, action facultative (overlay)
const PAGES = [
  ['B01', B + '/', 'anonyme'], ['B02', B + '/boutique/', 'anonyme'],
  ['B03', B + '/produit/lattafa-hayaati/', 'anonyme'], ['B04', B + '/commande/', 'panier'],
  ['B05', B + '/compte/', 'client'], ['B06', B + '/assistant/', 'anonyme'],
  ['B07', B + '/boutique/', 'anonyme', 'recherche'], ['B08', B + '/boutique/', 'anonyme', 'filtres'],
  ['B09', B + '/boutique/', 'anonyme', 'apercu'], ['B10', B + '/boutique/', 'panier', 'sac'],
  ['A01', B + '/affilies/', 'anonyme'], ['A02', B + '/affilies/espace/', 'affilie'],
  ['A03', B + '/affilies/liens/', 'affilie'], ['A04', B + '/affilies/commissions/', 'affilie'],
  ['A05', B + '/affilies/securite/', 'affilie'], ['A06', W + '/affilies/', 'ws'],
  ['W01', W + '/comptes/connexion/', 'anonyme'], ['W02', W + '/', 'ws'], ['W03', W + '/catalogue/', 'ws'],
  ['W04', W + '/stock/', 'ws'], ['W05', W + '/commandes/', 'ws'], ['W06', W + '/campagnes/', 'ws'],
  ['W07', W + '/finance/', 'ws'], ['W08', W + '/securite/', 'ws'],
].filter((p) => !ONLY.length || ONLY.includes(p[0]));

async function etat(browser, fn) { const c = await browser.newContext(); const p = await c.newPage(); await fn(p); const s = await c.storageState(); await c.close(); return s; }

async function profils(browser) {
  const r = { anonyme: undefined };
  r.ws = await etat(browser, async (p) => {
    await p.goto(W + '/comptes/connexion/'); await p.fill('input[name=username]', 'direction@nevarys.test'); await p.fill('input[name=password]', MDP);
    await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
  });
  r.client = await etat(browser, async (p) => {
    await p.goto(B + '/compte/connexion/'); await p.fill('#id_email', 'audit-client@example.com'); await p.fill('#id_mot_de_passe', MDP);
    await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]);
  });
  r.affilie = await etat(browser, async (p) => {
    await p.goto(B + '/affilies/connexion/'); await p.fill('input[name=email]', F.affilie_email); await p.fill('input[name=mot_de_passe]', F.affilie_mdp);
    await Promise.all([p.waitForLoadState('load'), p.click('main form button[type=submit]')]);
  });
  r.panier = await etat(browser, async (p) => {
    for (const slug of ['lattafa-hayaati', 'kaly']) {
      await p.goto(B + '/produit/' + slug + '/');
      await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]);
    }
  });
  return r;
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const st = await profils(browser);
  const res = [];
  for (const [id, url, profil, action] of PAGES) {
    for (const w of WIDTHS) {
      const ctx = await browser.newContext({ viewport: { width: w, height: HAUT[w] || 900 }, storageState: st[profil], deviceScaleFactor: 1 });
      const p = await ctx.newPage();
      const erreurs = [];
      p.on('console', (m) => { if (m.type() === 'error') erreurs.push(m.text().slice(0, 160)); });
      p.on('pageerror', (e) => erreurs.push('pageerror ' + String(e).slice(0, 160)));
      let statut = 0;
      try {
        const r = await p.goto(url, { waitUntil: 'load' }); statut = r ? r.status() : 0;
        await p.waitForTimeout(250);
        if (action) {
          const cible = { recherche: '.b-entete form.b-recherche input', filtres: w >= 900 ? '[data-r2-ouvrir=filtres]' : '[data-panneau=filtres-catalogue]', apercu: '.nv-apercu-bouton', sac: '.b-entete a.btn-icone[href$="/panier/"]' }[action];
          if (action === 'recherche' && w >= 900 && w < 1360) { await p.locator('.b-entete [data-r2-ouvrir=recherche]').click(); }
          else if (action === 'recherche' && w < 900) { await p.click('[data-menu-bascule]'); await p.waitForTimeout(150); await p.evaluate(() => document.querySelector('#q-menu').focus()); }
          else { const c = p.locator(cible).first(); if (action === 'apercu') await c.focus(); await c.click({ force: true }); }
          await p.waitForTimeout(700);
        }
        const m = await p.evaluate(() => ({ debordement: document.documentElement.scrollWidth - document.documentElement.clientWidth, titre: document.title, theme: document.body.dataset.nvTheme || '', h: document.documentElement.scrollHeight }));
        await p.screenshot({ path: path.join(OUT, `${id}_${w}.png`), fullPage: false });
        res.push({ id, w, url, profil, statut, ...m, erreurs });
      } catch (e) { res.push({ id, w, url, profil, statut, erreur: String(e).slice(0, 200) }); }
      await ctx.close();
    }
  }
  fs.writeFileSync(path.join(OUT, 'resultats.json'), JSON.stringify(res, null, 1));
  console.log(res.map((r) => `${r.id}@${r.w} ${r.statut} th=${r.theme} deb=${r.debordement} err=${(r.erreurs || []).length}${r.erreur ? ' ' + r.erreur : ''}`).join('\n'));
  await browser.close();
})();
