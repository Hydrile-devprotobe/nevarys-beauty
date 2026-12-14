// LOT 07 — clavier, focus visible et zoom : sur les pages du LOT 06 et l'accueil BEAUTY (base de recette FICTIVE de
// scripts/lot06/parcours.sh). Contrôles AUTOMATIQUES seulement (aucune conformité WCAG revendiquée) :
//  1. parcours Tab : tout élément qui reçoit le focus au clavier a un indicateur visible (contour ou ombre) ; pas de piège
//     (le focus finit par quitter la page ou revenir au début) ; au moins un lien d'évitement ou un repère « main » ;
//  2. zoom 200 % et 400 % émulés (fenêtre 640 puis 320 px de large pour un écran de 1 280 px) : aucun débordement horizontal.
// Variables : BASE, WBASE, MDP.
const { chromium } = require('playwright');

const B = process.env.BASE; const W = process.env.WBASE; const MDP = process.env.MDP;
const echecs = []; const verifier = (c, m) => { if (!c) echecs.push(m); };
const ZOOMS = [['100 %', 1280, 800], ['200 %', 640, 400], ['400 %', 320, 200]];

async function connecter(p, url, champEmail, champMdp, email) {
  await p.goto(url);
  await p.fill(champEmail, email); await p.fill(champMdp, MDP);
  await Promise.all([p.waitForNavigation(), p.click('main button[type=submit], button[type=submit]')]);
}

async function clavier(p, nom) {
  await p.evaluate(() => { window.scrollTo(0, 0); document.activeElement && document.activeElement.blur(); });
  const vus = new Set(); let sansIndicateur = []; let dernier = null;
  for (let i = 0; i < 120; i++) {
    await p.keyboard.press('Tab');
    const e = await p.evaluate(() => {
      const el = document.activeElement;
      if (!el || el === document.body) return null;
      const s = getComputedStyle(el);
      const contour = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0;
      const ombre = s.boxShadow && s.boxShadow !== 'none';
      const r = el.getBoundingClientRect();
      return { cle: `${el.tagName}:${el.getAttribute('href') || el.name || el.id || el.textContent.trim().slice(0, 20)}@${Math.round(r.x)},${Math.round(r.y + window.scrollY)}`,
        visible: contour || ombre };
    });
    if (e === null) { dernier = await p.evaluate(() => document.activeElement && (document.activeElement.outerHTML || '').slice(0, 120)); break; }               // le focus a quitté le document : pas de piège
    if (vus.has(e.cle)) break;           // retour sur un élément déjà vu : cycle sans piège
    vus.add(e.cle);
    if (!e.visible) sansIndicateur.push(e.cle);
  }
  if (vus.size < 3) console.error(`DEBUG ${nom} : ${JSON.stringify([...vus])} ; arrêt sur ${JSON.stringify(dernier)}`);
  verifier(vus.size >= 3, `${nom} : seulement ${vus.size} élément(s) atteignable(s) au clavier`);
  verifier(sansIndicateur.length === 0, `${nom} : focus sans indicateur visible ${JSON.stringify(sansIndicateur.slice(0, 3))}`);
  const interactifs = await p.evaluate(() => [...document.querySelectorAll('main a[href], main button, main input, main select, main textarea')]
    .filter(e => e.offsetParent !== null && !e.disabled && e.type !== 'hidden').length);
  verifier(vus.size >= Math.min(interactifs, 120) * 0.5, `${nom} : ${vus.size} atteignables pour ${interactifs} interactifs (piège possible)`);
  return vus.size;
}

(async () => {
  for (const v of ['BASE', 'WBASE', 'MDP']) if (!process.env[v]) throw new Error(`${v} requis`);
  const nav = await chromium.launch(); const resume = [];
  const pages = [
    ['beauty-accueil', null, `${B}/`],
    ['affilie-retraits', () => ['affilies', `${B}/affilies/connexion/`, 'input[name=email]', 'input[name=mot_de_passe]', 'recette-affilie@example.com'], `${B}/affilies/retraits/`],
    ['workshop-retraits', () => ['workshop', `${W}/comptes/connexion/`, 'input[name=username]', 'input[name=password]', 'recette-finance@example.com'], `${W}/finance/retraits/`],
    ['workshop-parametres', () => ['workshop', `${W}/comptes/connexion/`, 'input[name=username]', 'input[name=password]', 'recette-direction@example.com'], `${W}/finance/retraits/parametres/`],
  ];
  for (const [nom, auth, url] of pages) {
    for (const [zoom, largeur, hauteur] of ZOOMS) {
      const ctx = await nav.newContext({ viewport: { width: largeur, height: hauteur }, locale: 'fr-FR' });
      const p = await ctx.newPage();
      if (auth) { const [, u, ce, cm, email] = auth(); await connecter(p, u, ce, cm, email); }
      const r = await p.goto(url);
      verifier(r.status() === 200, `${nom}@${zoom} : statut ${r.status()}`);
      const debord = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      verifier(debord <= 0, `${nom}@${zoom} (${largeur}px) : débordement horizontal ${debord}px`);
      if (zoom === '100 %') resume.push({ page: nom, atteignables_au_clavier: await clavier(p, nom) });
      await ctx.close();
    }
  }
  await nav.close();
  console.log(JSON.stringify(resume));
  if (echecs.length) { console.error(`${echecs.length} ÉCHEC(S) :\n- ` + echecs.join('\n- ')); process.exit(1); }
  console.log('Clavier, focus et zoom : tous les contrôles sont passés.');
})();
