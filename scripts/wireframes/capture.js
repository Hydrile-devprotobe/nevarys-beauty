// Wireframes de NÉVARYS BEAUTY dérivés des pages réelles (V7) : rendu converti en niveaux de gris, images
// remplacées par des cadres barrés, zones de premier niveau numérotées ; mesures structurelles par page.
// Usage : node scripts/wireframes/capture.js <dossier_sortie> <fichier_json>
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const B = 'http://beauty.localhost:8000';
const OUT = process.argv[2], JSON_OUT = process.argv[3];
const MDP = 'Prune-et-Or-2026!';

const CSS = `
*,*::before,*::after{color:#333!important;background-color:transparent!important;background-image:none!important;box-shadow:none!important;text-shadow:none!important;border-color:#a8a8a8!important;animation:none!important;transition:none!important;filter:none!important;backdrop-filter:none!important;-webkit-text-fill-color:currentColor!important;outline-color:#555!important}
::view-transition-old(root),::view-transition-new(root){animation:none!important}
html,body{background:#fff!important}
.bandeau-env{display:none!important}
.barre-achat{position:relative!important;inset:auto!important;bottom:auto!important}
body::before,body::after{display:none!important}
h1,h2,h3,.titre-edito{color:#111!important;font-weight:700!important;letter-spacing:0!important}
a{color:#222!important;text-decoration-color:#888!important}
.btn,button.btn,a.btn{background-color:#3a3a3a!important;color:#fff!important;-webkit-text-fill-color:#fff!important;border:1px solid #3a3a3a!important}
.btn--discret,.btn--fantome,a.btn--discret{background-color:#fff!important;color:#222!important;-webkit-text-fill-color:#222!important;border:1px solid #666!important}
input,select,textarea,.saisie{background-color:#fff!important;border:1px solid #777!important}
[class*="carte"],.panneau,.indicateur,.b-annonce,.barre-achat,.avis,.encart,.carte-statut,.recap,.b-section--teinte{background-color:#f3f3f3!important}
header,.b-entete{background-color:#fafafa!important;border-bottom:1px solid #bbb!important}
footer,.b-pied{background-color:#e9e9e9!important}
.statut,.badge,.pastille,.compteur{background-color:#ddd!important;color:#222!important}
svg.ico,svg.ico *{color:#555!important;stroke:#555!important}
.wf-img.wf-img{display:block!important;background-color:#e4e4e4!important;border:1px solid #9a9a9a!important;
 background-image:linear-gradient(to top right,transparent calc(50% - 1px),#a9a9a9 50%,transparent calc(50% + 1px)),linear-gradient(to bottom right,transparent calc(50% - 1px),#a9a9a9 50%,transparent calc(50% + 1px))!important}
.wf-zone{position:absolute!important;z-index:2147483000!important;min-width:22px;height:22px;padding:0 6px;border-radius:11px;background-color:#000!important;color:#fff!important;-webkit-text-fill-color:#fff!important;font:700 12px/22px Arial,sans-serif!important;text-align:center;pointer-events:none}
.wf-cadre{position:absolute!important;z-index:2147482000!important;border:1.5px dashed #444!important;pointer-events:none}
`;

async function wireframe(p, { zones = true } = {}) {
  await p.addStyleTag({ content: CSS });
  return p.evaluate(zones => {
    for (const el of document.querySelectorAll('img, video, picture, iframe, canvas')) {
      const r = el.getBoundingClientRect();
      if (r.width < 4 || r.height < 4) continue;
      const d = document.createElement('div');
      d.className = 'wf-img';
      const cs = getComputedStyle(el);
      d.style.width = r.width + 'px'; d.style.height = r.height + 'px';
      d.style.borderRadius = cs.borderRadius; d.style.margin = cs.margin;
      d.setAttribute('aria-hidden', 'true');
      (el.tagName === 'PICTURE' ? el : el).replaceWith(d);
    }
    // Mesures structurelles
    const titres = [...document.querySelectorAll('h1,h2,h3')].filter(h => h.offsetParent !== null)
      .map(h => ({ n: +h.tagName[1], t: h.textContent.replace(/\s+/g, ' ').trim().slice(0, 80) }));
    const cibles = [...document.querySelectorAll('a,button,input,select,textarea,[role=button]')].filter(e => {
      const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden';
    });
    const petites = cibles.filter(e => { const r = e.getBoundingClientRect(); return (r.height < 24 || r.width < 24) && !(e.tagName === 'A' && e.closest('p,li') && e.closest('p,li').textContent.trim().length > e.textContent.trim().length + 10); }).length;
    const mesure = {
      h1: document.querySelectorAll('h1').length,
      titres,
      reperes: ['header', 'nav', 'main', 'footer'].filter(s => document.querySelector(s)),
      liens: document.querySelectorAll('main a[href]').length,
      formulaires: document.querySelectorAll('main form').length,
      champs: document.querySelectorAll('main input:not([type=hidden]),main select,main textarea').length,
      cibles_petites: petites,
      debordement: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      hauteur: document.documentElement.scrollHeight,
      zones: [],
    };
    if (zones) {
      const main = document.querySelector('main');
      const blocs = main ? [...main.children].filter(e => { const r = e.getBoundingClientRect(); return r.height > 30 && getComputedStyle(e).display !== 'none'; }) : [];
      // Un seul enfant englobant : descendre d'un niveau
      let liste = blocs.length === 1 ? [...blocs[0].children].filter(e => e.getBoundingClientRect().height > 30) : blocs;
      liste = liste.slice(0, 12);
      liste.forEach((el, i) => {
        const r = el.getBoundingClientRect();
        const propre = t => (t || '').replace(/\s+/g, ' ').trim().slice(0, 60);
        let nom;
        if (el.querySelector('.grille-produits') && el.querySelector('#filtres-catalogue, .filtres')) nom = 'Filtres et grille produits';
        else if (el.matches('nav') || el.getAttribute('aria-label')) nom = propre(el.getAttribute('aria-label')) || 'Navigation';
        else { const t = el.querySelector('h1,h2,h3'); nom = t ? propre(t.textContent) : ''; }
        if (!nom) { const t2 = el.querySelector('legend,.surtitre,label,strong,p'); if (t2 && propre(t2.textContent).length > 2) nom = propre(t2.textContent).slice(0, 48); }
        if (!nom) nom = el.querySelector('form') ? 'Formulaire' : el.querySelector('.grille-produits') ? 'Grille produits' : el.querySelector('img,.wf-img') ? 'Visuels' : 'Bloc de contenu';
        const c = document.createElement('div'); c.className = 'wf-cadre';
        Object.assign(c.style, { left: (r.left + scrollX - 3) + 'px', top: (r.top + scrollY - 3) + 'px', width: (r.width + 6) + 'px', height: (r.height + 6) + 'px' });
        const b = document.createElement('div'); b.className = 'wf-zone'; b.textContent = 'Z' + (i + 1);
        Object.assign(b.style, { left: (r.left + scrollX - 8) + 'px', top: (r.top + scrollY - 10) + 'px' });
        document.body.append(c, b);
        mesure.zones.push({ z: 'Z' + (i + 1), nom, h: Math.round(r.height) });
      });
    }
    return mesure;
  }, zones);
}

async function connecterClient(ctx) {
  const p = await ctx.newPage();
  await p.goto(B + '/compte/connexion/');
  await p.fill('input[name=email]', 'audit-client@example.com');
  await p.fill('input[name=mot_de_passe]', MDP);
  await Promise.all([p.waitForLoadState('load'), p.locator('main form button[type=submit]').first().click()]);
  await p.goto(B + '/produit/kaly/');
  const fav = p.locator('[class*="favori-bouton"]').first();
  if (await fav.count() && !(await fav.getAttribute('aria-pressed') === 'true')) { await fav.click(); await p.waitForTimeout(500); }
  await p.close();
}

async function preparerAchat(p, payer) {
  // L'achat payé passe par l'hôte public HTTPS (proxy local de recette) : le serveur y redirige après paiement.
  const base = payer ? 'https://beauty.localhost' : B;
  await p.goto(base + '/produit/kaly/');
  await Promise.all([p.waitForLoadState('load'), p.click('form.form-achat button[type=submit]')]);
  if (!payer) return null;
  await p.goto(base + '/commande/');
  await remplirCommande(p);
  await Promise.all([p.waitForURL(/paiement-simule/), p.locator('.barre-achat button[type=submit]').click()]);
  await Promise.all([p.waitForURL(/suivi\//), p.click('button[value=autoriser]')]);
  await p.waitForLoadState('load');
  return new URL(p.url()).pathname;
}
async function remplirCommande(p) {
  await p.locator('label.option', { hasText: 'Douala' }).first().click();
  await p.selectOption('#id_quartier', { index: 1 });
  await p.fill('#id_nom', 'Client Maquette');
  await p.fill('#id_telephone', '699000000');
  await p.fill('#id_email', 'maquette@example.com');
  await p.locator('label.option', { hasText: 'MTN' }).first().click();
  await p.check('#id_cgv');
}

const FORMATS = {
  desktop: { viewport: { width: 1440, height: 900 } },
  tablet: { viewport: { width: 820, height: 1180 }, hasTouch: true },
  mobile: { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true },
};
const PAGES = {
  desktop: [
    ['01-accueil', 'Accueil', '/'], ['02-catalogue', 'Catalogue', '/boutique/'], ['03-categorie', 'Catégorie', '/boutique/?cat=parfums'],
    ['04-listing', 'Listing (collection)', '/collection/parfums-d-orient/'], ['05-fiche-produit', 'Fiche produit', '/produit/kaly/'],
    ['06-wishlist', 'Wishlist (favoris)', '/compte/favoris/', 'client'], ['07-panier', 'Panier', '/panier/', 'panier'],
    ['08-checkout', 'Checkout', '/commande/', 'checkout'], ['09-confirmation', 'Confirmation', 'CONFIRMATION'],
    ['10-secondaire-box', 'Box et coffrets', '/box/'], ['11-secondaire-compte', 'Espace client', '/compte/', 'client'],
    ['12-secondaire-privilege', 'NÉVARYS PRIVILÈGE', '/compte/fidelite/', 'client'], ['13-secondaire-faq', 'FAQ', '/faq/'],
    ['14-secondaire-contact', 'Contact', '/contact/'], ['15-secondaire-connexion', 'Connexion', '/compte/connexion/'],
    ['16-secondaire-404', 'Page introuvable', '/page-inexistante/'],
  ],
  tablet: [
    ['01-accueil', 'Accueil', '/'], ['02-catalogue', 'Catalogue', '/boutique/'], ['03-fiche-produit', 'Fiche produit', '/produit/kaly/'],
    ['04-panier', 'Panier', '/panier/', 'panier'], ['05-checkout', 'Checkout', '/commande/', 'checkout'],
    ['06-secondaire-compte', 'Espace client', '/compte/', 'client'], ['07-secondaire-faq', 'FAQ', '/faq/'],
  ],
  mobile: [
    ['01-accueil', 'Accueil', '/'], ['02-catalogue', 'Catalogue', '/boutique/'], ['03-categorie', 'Catégorie', '/boutique/?cat=parfums'],
    ['04-listing', 'Listing (collection)', '/collection/parfums-d-orient/'], ['05-recherche', 'Recherche', '/boutique/?q=musc'],
    ['06-filtres', 'Filtres (feuille du bas)', '/boutique/', 'filtres'], ['07-fiche-produit', 'Fiche produit', '/produit/kaly/'],
    ['08-wishlist', 'Wishlist (favoris)', '/compte/favoris/', 'client'], ['09-panier', 'Panier', '/panier/', 'panier'],
    ['10-checkout', 'Checkout', '/commande/', 'checkout'], ['11-confirmation', 'Confirmation', 'CONFIRMATION'],
    ['12-secondaire-menu', 'Menu mobile', '/', 'menu'], ['13-secondaire-compte', 'Espace client', '/compte/', 'client'],
    ['14-secondaire-faq', 'FAQ', '/faq/'], ['15-secondaire-connexion', 'Connexion', '/compte/connexion/'],
  ],
};

(async () => {
  const b = await chromium.launch({ args: ['--host-resolver-rules=MAP *.localhost 127.0.0.1'] });
  const resultats = { genere_le: new Date().toISOString(), pages: [], composants: [] };
  // Une commande payée (page de confirmation réelle)
  let confirmation;
  {
    const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, ignoreHTTPSErrors: true });
    confirmation = (await preparerAchat(await ctx.newPage(), true)).replace(/^https?:\/\/[^/]+/, '');
    await ctx.close();
  }
  for (const [format, opts] of Object.entries(FORMATS)) {
    fs.mkdirSync(path.join(OUT, format), { recursive: true });
    for (const [fichier, titre, url0, etat] of PAGES[format]) {
      const ctx = await b.newContext({ ...opts, bypassCSP: true, reducedMotion: 'reduce' });
      if (etat === 'client') await connecterClient(ctx);
      const p = await ctx.newPage();
      if (etat === 'panier' || etat === 'checkout') await preparerAchat(p, false);
      const url = url0 === 'CONFIRMATION' ? confirmation : url0;
      await p.goto(B + url, { waitUntil: 'load' });
      if (etat === 'checkout') await remplirCommande(p);
      if (etat === 'filtres') { await p.locator('[data-panneau="filtres-catalogue"]').first().click(); await p.waitForTimeout(300); }
      if (etat === 'menu') { await p.locator('[aria-controls="menu-mobile"]').first().click(); await p.waitForTimeout(300); }
      await p.waitForTimeout(300);
      const plein = !['filtres', 'menu'].includes(etat);
      const mesure = await wireframe(p, { zones: plein });
      const f = path.join(OUT, format, fichier + '.png');
      await p.screenshot({ path: f, fullPage: plein });
      resultats.pages.push({ format, fichier: path.relative(OUT, f), titre, url: url.replace(/suivi\/[^/]+/, 'suivi/<jeton>'), ...mesure });
      console.log(format, fichier, `h1=${mesure.h1} zones=${mesure.zones.length} deb=${mesure.debordement}`);
      await ctx.close();
    }
  }
  // Composants
  fs.mkdirSync(path.join(OUT, 'composants'), { recursive: true });
  const composants = [
    ['header-desktop', 'Header (ordinateur)', 'desktop', '/', 'header.b-entete'],
    ['header-mobile', 'Header (mobile)', 'mobile', '/', 'header.b-entete'],
    ['footer', 'Footer', 'desktop', '/', 'footer'],
    ['menu-desktop', 'Menu principal (ordinateur)', 'desktop', '/', 'nav.b-nav'],
    ['menu-mobile', 'Menu (mobile, ouvert)', 'mobile', '/', '#menu-mobile', 'menu'],
    ['boutons', 'Boutons (achat, quantité, favori)', 'desktop', '/produit/kaly/', 'form.form-achat'],
    ['card-produit', 'Card produit', 'desktop', '/boutique/', '.carte-produit'],
    ['formulaire', 'Formulaire (checkout)', 'desktop', '/commande/', 'main form', 'checkout'],
    ['modale-filtres', 'Modale : feuille de filtres (mobile)', 'mobile', '/boutique/', '#filtres-catalogue', 'filtres'],
    ['navigation-barre-achat', 'Navigation : barre d’achat fixe (mobile)', 'mobile', '/panier/', '.barre-achat', 'panier'],
    ['navigation-etapes', 'Navigation : étapes d’achat et fil d’Ariane', 'mobile', '/commande/', 'main', 'etapes'],
  ];
  for (const [fichier, titre, format, url, sel, etat] of composants) {
    const ctx = await b.newContext({ ...FORMATS[format], bypassCSP: true, reducedMotion: 'reduce' });
    const p = await ctx.newPage();
    if (etat === 'panier' || etat === 'checkout' || etat === 'etapes') await preparerAchat(p, false);
    await p.goto(B + url, { waitUntil: 'load' });
    if (etat === 'checkout') await remplirCommande(p);
    if (etat === 'filtres') { await p.locator('[data-panneau="filtres-catalogue"]').first().click(); await p.waitForTimeout(300); }
    if (etat === 'menu') { await p.locator('[aria-controls="menu-mobile"]').first().click(); await p.waitForTimeout(300); }
    await wireframe(p, { zones: false });
    const el = p.locator(sel).first();
    if (!(await el.count())) { console.log('ABSENT', fichier, sel); await ctx.close(); continue; }
    const f = path.join(OUT, 'composants', fichier + '.png');
    if (etat === 'etapes') { const bb = await el.boundingBox(); await p.screenshot({ path: f, clip: { x: 0, y: bb.y - 8, width: bb.width + 32, height: 260 } }); }
    else await el.screenshot({ path: f });
    resultats.composants.push({ fichier: path.relative(OUT, f), titre, format, selecteur: sel });
    console.log('composant', fichier);
    await ctx.close();
  }
  fs.writeFileSync(JSON_OUT, JSON.stringify(resultats, null, 1));
  await b.close();
})();
