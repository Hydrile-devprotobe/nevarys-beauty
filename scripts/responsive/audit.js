// Audit responsive NÉVARYS : pages × viewports. Usage : node audit.js fixtures.json sortie.json [captures_dir]
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const F = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const SORTIE = process.argv[3];
const CAPTURES = process.argv[4] || '';
const SEULES = (process.env.PAGES || '').split(',').filter(Boolean);
const B = 'http://beauty.localhost:8000';
const W = 'http://workshop.localhost:8000';
const W2 = 'http://workshop.localhost:8001';
const STATIQUE = 'file://' + path.resolve(process.env.DEPOT || '.', 'deploy'); // pages statiques servies par Caddy

const VIEWPORTS = [
  [320, 568], [360, 640], [375, 667], [390, 844], [393, 852], [412, 915], [430, 932],
  [600, 960], [768, 1024], [820, 1180], [1024, 768], [1280, 720], [1366, 768], [1440, 900],
  [1920, 1080], [2560, 1440], [3440, 1440], [3840, 2160],
  // paysage smartphone
  [568, 320], [844, 390], [915, 412],
];
const CAPTURE_VP = new Set((process.env.CAPTURE || '360x640,768x1024,1440x900').split(','));

const F7 = fs.existsSync(path.join(path.dirname(process.argv[2]), 'fixtures_v7.json')) ? JSON.parse(fs.readFileSync(path.join(path.dirname(process.argv[2]), 'fixtures_v7.json'), 'utf8')) : null;
const PAGES = [
  // BEAUTY
  ['beauty-accueil', B + '/', 'beauty'],
  ['beauty-boutique', B + '/boutique/', 'beauty'],
  ['beauty-boutique-filtre', B + '/boutique/?categorie=brumes&q=co', 'beauty'],
  ['beauty-boutique-vide', B + '/boutique/?q=zzzzz', 'beauty'],
  ['beauty-collection', B + '/collection/parfums-d-orient/', 'beauty'],
  ['beauty-produit', B + '/produit/lattafa-hayaati/', 'beauty'],
  ['beauty-produit-variantes', B + '/produit/riggs-london-deodorant/', 'beauty'],
  ['beauty-panier', B + '/panier/', 'beauty-panier'],
  ['beauty-panier-vide', B + '/panier/', 'beauty'],
  ['beauty-commande', B + '/commande/', 'beauty-panier'],
  ['beauty-retrouver', B + '/suivi/', 'beauty'],
  ['beauty-suivi-payee', B + '/suivi/' + F.payee.jeton + '/', 'beauty'],
  ['beauty-suivi-attente', B + '/suivi/' + F.attente.jeton + '/', 'beauty'],
  ['beauty-suivi-echouee', B + '/suivi/' + F.echouee.jeton + '/', 'beauty'],
  ['beauty-sav', B + '/suivi/' + F.payee.jeton + '/sav/', 'beauty'],
  ['beauty-aide', B + '/aide/', 'beauty'],
  ['beauty-paiement-simule', B + '/paiement-simule/' + F.attente.fournisseur + '/', 'beauty'],
  ['beauty-retour', B + '/commande/retour/?reference=' + F.attente.tentative, 'beauty'],
  ['beauty-404', B + '/page-introuvable/', 'beauty'],
  ['statique-application', STATIQUE + '/application/index.html', 'beauty'],
  ['statique-maintenance', STATIQUE + '/caddy/maintenance.html', 'beauty'],
  ['statique-indisponible', STATIQUE + '/caddy/indisponible.html', 'beauty'],
  // WORKSHOP
  ['ws-connexion', W + '/comptes/connexion/', 'anonyme'],
  ['ws-enrolement', W2 + '/comptes/enrolement/', 'enrole'],
  ['ws-verification', W2 + '/comptes/verification/', 'verif'],
  ['ws-tableau', W + '/', 'ws'],
  ['ws-catalogue', W + '/catalogue/', 'ws'],
  ['ws-catalogue-incomplet', W + '/catalogue/?alerte=incomplet', 'ws'],
  ['ws-produit-nouveau', W + '/catalogue/nouveau/', 'ws'],
  ['ws-produit', W + '/catalogue/' + F.produit_pk + '/', 'ws'],
  ['ws-produit-brouillon', W + '/catalogue/' + F.produit_brouillon_pk + '/', 'ws'],
  ['ws-produit-apercu', W + '/catalogue/' + F.produit_pk + '/apercu/', 'ws'],
  ['ws-collections', W + '/collections/', 'ws'],
  ['ws-collection-nouvelle', W + '/collections/nouvelle/', 'ws'],
  ['ws-collection', W + '/collections/' + F.collection_pk + '/', 'ws'],
  ['ws-medias', W + '/medias/', 'ws'],
  ['ws-media', W + '/medias/' + F.media_cle + '/', 'ws'],
  ['ws-campagnes', W + '/campagnes/', 'ws'],
  ['ws-campagne-nouvelle', W + '/campagnes/nouvelle/', 'ws'],
  ['ws-campagne', W + '/campagnes/' + F.campagne_pk + '/', 'ws'],
  ['ws-campagne-apercu', W + '/campagnes/' + F.campagne_pk + '/apercu/', 'ws'],
  ['ws-stock', W + '/stock/', 'ws'],
  ['ws-stock-mouvements', W + '/stock/mouvements/', 'ws'],
  ['ws-stock-reservations', W + '/stock/reservations/', 'ws'],
  ['ws-stock-lots', W + '/stock/lots/', 'ws'],
  ['ws-stock-variante', W + '/stock/' + F.sku + '/', 'ws'],
  ['ws-commandes', W + '/commandes/', 'ws'],
  ['ws-commande', W + '/commandes/' + F.payee.ref + '/', 'ws'],
  ['ws-commande-attente', W + '/commandes/' + F.attente.ref + '/', 'ws'],
  ['ws-rapprochement', W + '/rapprochement/', 'ws'],
  ['ws-sav', W + '/sav/', 'ws'],
  ['ws-sav-detail', W + '/sav/' + F.sav + '/', 'ws'],
  ['ws-reglages', W + '/reglages/', 'ws'],
  ['ws-mfa', W + '/comptes/mfa/', 'ws'],
  ['ws-admin', W + '/admin/', 'ws'],
  ['ws-admin-comptes', W + '/admin/accounts/user/', 'ws'],
  ['ws-admin-journal', W + '/admin/operations/auditevent/', 'ws'],
  ['ws-404', W + '/inexistant/xx/', 'ws'],
].concat(F7 ? require('./pages_v7.js')(F7, B, W) : []).filter(p => !SEULES.length || SEULES.includes(p[0]) || (process.env.V7 && p[0].startsWith('v7-')));

async function connexion(browser, base, email) {
  const ctx = await browser.newContext();
  const p = await ctx.newPage();
  await p.goto(base + '/comptes/connexion/');
  await p.fill('input[name=username]', email);
  await p.fill('input[name=password]', 'Prune-et-Or-2026!');
  await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
  const etat = await ctx.storageState();
  await ctx.close();
  return etat;
}

async function etats(browser) {
  const r = { anonyme: undefined, beauty: undefined };
  r.ws = await connexion(browser, W, 'direction@nevarys.test');
  {
    const cc = await browser.newContext(); const pc = await cc.newPage();
    await pc.goto(B + '/compte/connexion/'); await pc.fill('#id_email', 'audit-client@example.com'); await pc.fill('#id_mot_de_passe', 'Prune-et-Or-2026!');
    await Promise.all([pc.waitForLoadState('load'), pc.click('main form button[type=submit]')]);
    r.client = await cc.storageState(); await cc.close();
  }
  r.enrole = await connexion(browser, W2, 'enrole@nevarys.test');
  r.verif = await connexion(browser, W2, 'direction@nevarys.test');
  const ctx = await browser.newContext();
  const p = await ctx.newPage();
  for (const slug of ['lattafa-hayaati', 'kaly']) {
    await p.goto(B + '/produit/' + slug + '/');
    await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]);
  }
  r['beauty-panier'] = await ctx.storageState();
  await ctx.close();
  return r;
}

const MESURE = () => {
  const W = document.documentElement.clientWidth;
  const H = window.innerHeight;
  const decrire = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    if (el.classList.length) s += '.' + [...el.classList].slice(0, 3).join('.');
    const t = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 30);
    return t ? `${s} « ${t} »` : s;
  };
  const visible = (el, st) => {
    if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) <= 0.01) return false;
    const d = el.closest('details'); // contenu d'un accordéon fermé : non affiché, donc ni cible ni masquage
    return !(d && !d.open && !(el.tagName === 'SUMMARY' || el.closest('summary')));
  };
  const dansDefileur = (el) => {
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const o = getComputedStyle(p).overflowX;
      if (o === 'auto' || o === 'scroll' || o === 'hidden' || o === 'clip') return p;
    }
    return null;
  };
  const debord = [];
  const defileurs = new Set();
  for (const el of document.body.querySelectorAll('*')) {
    const st = getComputedStyle(el);
    if (!visible(el, st)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (st.position === 'absolute' && st.clip !== 'auto') continue; // sr-only
    if (r.right > W + 1 || r.left < -1) {
      const d = dansDefileur(el);
      if (d) { if (d.scrollWidth > d.clientWidth + 1 && getComputedStyle(d).overflowX !== 'hidden') defileurs.add(decrire(d)); continue; }
      debord.push(`${decrire(el)} [${Math.round(r.left)}→${Math.round(r.right)}]`);
    }
  }
  // Cibles interactives
  const petites24 = [], petites44 = [];
  const sel = 'a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button], [tabindex="0"]';
  for (const el of document.querySelectorAll(sel)) {
    const st = getComputedStyle(el);
    if (!visible(el, st) && !(el.tagName === 'INPUT' && el.closest('.option'))) continue;
    if (el.closest('.sr-only') || el.classList.contains('lien-evitement')) continue;
    let r = el.getBoundingClientRect();
    if (el.tagName === 'INPUT' && (el.type === 'checkbox' || el.type === 'radio')) {
      const lab = el.closest('label'); if (lab) r = lab.getBoundingClientRect();
    }
    if (r.width < 1 || r.height < 1) continue;
    // Exception WCAG : lien en ligne dans une phrase
    if (el.tagName === 'A' && st.display === 'inline') {
      const p = el.parentElement; const txt = (p.innerText || '').trim(); const lt = (el.innerText || '').trim();
      if (txt.length > lt.length + 15) continue;
    }
    const m = Math.min(r.width, r.height);
    // Exception d'espacement WCAG 2.5.8 : un cercle de 24 px centré sur la cible ne touche aucune autre cible
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const espace = m < 24 && ![...document.querySelectorAll(sel)].some(o => {
      if (o === el || o.contains(el) || el.contains(o)) return false;
      const q = o.getBoundingClientRect(); if (q.width < 1 || q.height < 1) return false;
      const dx = Math.max(q.left - cx, 0, cx - q.right), dy = Math.max(q.top - cy, 0, cy - q.bottom);
      return Math.hypot(dx, dy) < 12;
    });
    if (m < 24 && !espace) petites24.push(`${decrire(el)} ${Math.round(r.width)}×${Math.round(r.height)}`);
    else if (m < 44) petites44.push(`${decrire(el)} ${Math.round(r.width)}×${Math.round(r.height)}`);
  }
  // Masquage par un autre élément (hors éléments fixes/collants, normaux au défilement)
  const masques = [];
  for (const el of document.querySelectorAll(sel)) {
    const st = getComputedStyle(el);
    if (!visible(el, st)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4 || r.top < 0 || r.bottom > H || r.left < 0 || r.right > W) continue;
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const h = document.elementFromPoint(x, y);
    if (!h || h === el || el.contains(h) || h.contains(el)) continue;
    if (el.tagName === 'INPUT' && el.closest('label') && el.closest('label').contains(h)) continue;
    let fixe = false;
    for (let p = h; p && p !== document.body; p = p.parentElement) { const ps = getComputedStyle(p).position; if (ps === 'fixed' || ps === 'sticky') { fixe = true; break; } }
    if (!fixe) masques.push(`${decrire(el)} sous ${decrire(h)}`);
  }
  // Texte tronqué sans ellipse (coupé)
  const coupes = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (!el.childNodes.length || ![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const st = getComputedStyle(el);
    if (!visible(el, st)) continue;
    if ((st.overflowX === 'hidden' || st.overflow === 'hidden') && el.scrollWidth > el.clientWidth + 2 && st.textOverflow !== 'ellipsis') {
      if (el.closest('.sr-only')) continue;
      coupes.push(decrire(el));
    }
  }
  return {
    debordementDocument: document.documentElement.scrollWidth - W,
    debord: debord.slice(0, 8), nbDebord: debord.length,
    defileurs: [...defileurs].slice(0, 5),
    petites24: petites24.slice(0, 10), nb24: petites24.length,
    petites44: petites44.slice(0, 6), nb44: petites44.length,
    masques: masques.slice(0, 6), nbMasques: masques.length,
    coupes: coupes.slice(0, 6), nbCoupes: coupes.length,
    titre: document.title,
    h1: !!document.querySelector('h1'),
  };
};

(async () => {
  const browser = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const E = await etats(browser);
  const resultats = [];
  const files = [];
  for (const [nom, url, etat] of PAGES) for (const [w, h] of VIEWPORTS) files.push({ nom, url, etat, w, h });
  let i = 0;
  async function ouvrier() {
    while (i < files.length) {
      const t = files[i++];
      const ctx = await browser.newContext({ viewport: { width: t.w, height: t.h }, storageState: E[t.etat], hasTouch: t.w < 1024, isMobile: false });
      const p = await ctx.newPage();
      const erreursJS = [];
      p.on('pageerror', e => erreursJS.push(String(e).slice(0, 160)));
      p.on('console', m => { if (m.type() === 'error' && !/favicon|404 \(Not Found\)/.test(m.text())) erreursJS.push(m.text().slice(0, 160)); });
      let statut = 0;
      try {
        const rep = await p.goto(t.url, { waitUntil: 'load', timeout: 30000 });
        statut = rep ? rep.status() : 200;
        await p.waitForTimeout(150);
        const m = await p.evaluate(MESURE);
        const vp = `${t.w}x${t.h}`;
        if (CAPTURES && CAPTURE_VP.has(vp)) await p.screenshot({ path: path.join(CAPTURES, `${t.nom}__${vp}.png`), fullPage: false });
        resultats.push({ page: t.nom, vp, statut, url_finale: p.url().replace(/^https?:\/\/[^/]+/, ''), erreursJS, ...m });
      } catch (e) {
        resultats.push({ page: t.nom, vp: `${t.w}x${t.h}`, statut, echec: String(e).slice(0, 200) });
      }
      await ctx.close();
    }
  }
  await Promise.all([ouvrier(), ouvrier(), ouvrier(), ouvrier(), ouvrier(), ouvrier()]);
  await browser.close();
  fs.writeFileSync(SORTIE, JSON.stringify(resultats, null, 1));
  console.log(`${resultats.length} mesures, ${PAGES.length} pages × ${VIEWPORTS.length} viewports`);
})();
