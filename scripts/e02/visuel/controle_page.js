// E02 partie 02 — contrôle d'une ou plusieurs pages : axe-core (WCAG 2.0 à 2.2 A/AA), débordement, cibles, focus,
// espacement de texte 1.4.12. Usage : node scripts/e02/visuel/controle_page.js <sortie.json> [ID|url …]
// Un ID vient de ecrans.json (session et ouverture comprises) ; une URL est visitée sans session sur BEAUTY, ou
// avec la session d'un profil : client@/compte/commandes/.
// Variables : WIDTHS=320,1280 ; AXE=<chemin d'axe.min.js> ; ESPACEMENT=0 pour ne pas rejouer 1.4.12.
// HAUTEUR=390 : orientation paysage (900 par défaut).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');

const AXE = fs.readFileSync(process.env.AXE || require.resolve('axe-core/axe.min.js'), 'utf8');
const ECRANS = JSON.parse(fs.readFileSync(path.join(__dirname, 'ecrans.json'), 'utf8'));
const LARGEURS = (process.env.WIDTHS || '320,390,768,1024,1280,1440').split(',').map(Number);
const CIBLE = { recherche: '[data-nb=recherche]', filtres: '[data-nb=filtres]', apercu: '[data-nb=apercu]', sac: 'a[data-nb=sac]' };
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const ESPACES = '*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}';

// « profil@/chemin/ » : page visitée avec cette session ; « ws » vise WORKSHOP.
const ecran = (c) => { if (ECRANS[c]) return ECRANS[c]; const [, profil, url] = /^(?:(\w+)@)?(.*)$/.exec(c); return { url, profil, hote: profil === 'ws' ? 'workshop' : 'beauty' }; };

const deborde = () => document.documentElement.scrollWidth - document.documentElement.clientWidth;
const cibles = () => {
  const vus = [...document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button]')].filter((e) => {
    const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && !e.closest('[inert]');
  });
  const taille = (e) => {
    let n = e; const l = e.closest('label') || (e.id && document.querySelector(`label[for="${CSS.escape(e.id)}"]`));
    if (/^(checkbox|radio)$/.test(e.type) && l) n = l;
    const r = n.getBoundingClientRect(); return [r.width, r.height];
  };
  // Un lien au fil d'un texte est dispensé de taille minimale (WCAG 2.5.8, exception « en ligne »).
  const enligne = (e) => e.tagName === 'A' && getComputedStyle(e).display === 'inline' && e.parentElement.textContent.trim() !== e.textContent.trim();
  const nom = (e) => `${e.tagName.toLowerCase()}.${String(e.className.baseVal ?? e.className).split(' ')[0]} « ${(e.innerText || e.ariaLabel || e.name || '').trim().slice(0, 24)} » ${taille(e).map(Math.round).join('×')}`;
  const libres = vus.filter((e) => !enligne(e));
  return { total: vus.length, sous24: libres.filter((e) => Math.min(...taille(e)) < 23.5).map(nom), sous44: libres.filter((e) => Math.min(...taille(e)) < 43.5).map(nom) };
};

// Focus visible : l'aspect (contour, ombre, bord, fond) de l'élément, de son libellé ou de son cadre doit changer.
const visible = () => {
  const x = document.activeElement; if (!x || x === document.body) return null;
  const zone = [x, x.labels?.[0], x.parentElement, x.parentElement?.parentElement].filter(Boolean);
  const aspect = () => zone.map((z) => { const s = getComputedStyle(z); return [s.outlineStyle, s.outlineWidth, s.boxShadow, s.borderColor, s.backgroundColor, s.backgroundImage].join(); }).join('|');
  const s = getComputedStyle(x); const net = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2;
  let ok = net; if (!ok) { const avec = aspect(); x.blur(); ok = aspect() !== avec; x.focus({ preventScroll: true }); }
  return { n: `${x.tagName} ${x.className} ${(x.innerText || x.name || '').trim().slice(0, 20)}`, ok };
};

(async () => {
  const nav = await chromium.launch(); const sessions = {}; const res = [];
  const liste = process.argv.slice(3).length ? process.argv.slice(3) : Object.keys(ECRANS);
  const taches = liste.flatMap((c) => LARGEURS.map((w) => [c, w]));
  for (const c of liste) { const pr = ecran(c).profil; if (pr && !(pr in sessions)) sessions[pr] = await etat(nav, pr); }
  const un = async ([cle, w]) => {
    const e = ecran(cle);
    const ctx = await nav.newContext({ viewport: { width: w, height: +(process.env.HAUTEUR || 900) }, storageState: sessions[e.profil], reducedMotion: 'reduce', bypassCSP: true });
    const p = await ctx.newPage(); const r = { page: cle, largeur: w };
    try {
      const rep = await p.goto((e.hote === 'workshop' ? WORKSHOP : BEAUTY) + e.url, { waitUntil: 'load' }); r.statut = rep.status();
      if (e.action) {
        const b = p.locator(CIBLE[e.action]).first();
        if (await b.isVisible()) { await b.click(); await p.waitForSelector('dialog[open]', { timeout: 5000 }); } else r.action = 'commande masquée à cette largeur';
      }
      await p.waitForTimeout(350);
      r.debordement = await p.evaluate(deborde); Object.assign(r, await p.evaluate(cibles));
      await p.evaluate(AXE);
      const a = await p.evaluate(async (tags) => { const x = await axe.run(document, { runOnly: { type: 'tag', values: tags } }); const f = (l) => l.map((v) => ({ regle: v.id, impact: v.impact, noeuds: v.nodes.length, cible: v.nodes.slice(0, 4).map((n) => n.target.join(' ')), detail: (v.nodes[0].any[0] || {}).message })); return { v: f(x.violations), i: f(x.incomplete), cibles: x.violations.filter((v) => v.id === 'target-size').flatMap((v) => v.nodes.map((n) => n.target.join(' '))) }; }, TAGS);
      // « target-size » : une barre fixe ou une fenêtre modale recouvre ce qui défile dessous. Chaque cible signalée est
      // revue seule, amenée au centre de l'écran ; derrière une fenêtre modale elle est inerte, donc hors de portée.
      const t = a.v.find((v) => v.regle === 'target-size');
      if (t) {
        t.cible = await p.evaluate(async (sel) => {
          const modale = document.querySelector('dialog:modal'); const reste = [];
          for (const s of sel) {
            const e = document.querySelector(s); if (modale && !modale.contains(e)) continue;
            e.scrollIntoView({ block: 'center' });
            const x = await axe.run(e, { runOnly: ['target-size'] }); if (x.violations.length) reste.push(s);
          }
          scrollTo(0, 0); return reste;
        }, a.cibles);
        t.noeuds = t.cible.length; if (!t.noeuds) a.v.splice(a.v.indexOf(t), 1);
      }
      r.axe = a.v; r.a_verifier = a.i;
      r.sans_focus = []; const vus = new Set();
      for (let i = 0; i < 60; i++) {
        await p.keyboard.press('Tab');
        const f = await p.evaluate(visible);
        if (!f) break; if (!f.ok && !vus.has(f.n)) { vus.add(f.n); r.sans_focus.push(f.n); }
      }
      if (process.env.ESPACEMENT !== '0') { await p.addStyleTag({ content: ESPACES }); await p.waitForTimeout(80); r.debordement_1412 = await p.evaluate(deborde); }
    } catch (x) { r.erreur = String(x).slice(0, 240); }
    await ctx.close(); res.push(r);
  };
  // Une page qui ne répond plus est signalée en erreur au bout de 60 s, jamais ignorée.
  const borne = (t) => { let m; return Promise.race([un(t), new Promise((f) => { m = setTimeout(() => { res.push({ page: t[0], largeur: t[1], erreur: 'délai de 60 s dépassé' }); f(); }, 60000); })]).finally(() => clearTimeout(m)); };
  await Promise.all([0, 1, 2, 3].map(async () => { while (taches.length) await borne(taches.shift()); }));
  await nav.close();
  res.sort((a, b) => a.page.localeCompare(b.page) || a.largeur - b.largeur);
  fs.writeFileSync(process.argv[2], JSON.stringify(res, null, 1));
  for (const r of res) {
    const ko = r.erreur || r.statut >= 400 || r.axe?.length || r.debordement > 0 || r.debordement_1412 > 0 || r.sous24?.length || r.sans_focus?.length;
    console.log(`${ko ? 'KO' : 'ok'} ${r.page} ${r.largeur} http=${r.statut} axe=${r.axe?.length} déb=${r.debordement} déb1412=${r.debordement_1412} <24=${r.sous24?.length} <44=${r.sous44?.length}/${r.total} focus=${r.sans_focus?.length} ${r.erreur || ''}`);
    (r.axe || []).forEach((v) => console.log('    axe', v.regle, v.noeuds, v.cible.join(' | '), v.detail || ''));
    (r.sous24 || []).slice(0, 5).forEach((x) => console.log('    <24', x)); (r.sans_focus || []).slice(0, 5).forEach((x) => console.log('    focus', x));
  }
})();
