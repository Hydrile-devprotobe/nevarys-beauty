// V02 : compare la mise en texte et le rendu des 24 écrans entre une CSS de référence et la CSS du dépôt.
//   git archive <ref> static/css | tar -x -C <dossier>
//   node scripts/e02/visuel/avant_apres.js <dossier>/static/css <sortie>   (serveur d'audit sur PORT_AUDIT, 8000)
// Les deux côtés passent par la même interception et « optional » y devient « swap » : on compare les métriques
// finales, pas l'ordre d'arrivée des polices. Écrit <sortie>/<id>.json (écarts > 1 px) et deux captures par écran.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const E = require('./ecrans.json');
const S = require('./session.js');

const [BASE, SORTIE] = process.argv.slice(2);
if (!BASE || !SORTIE) throw new Error('usage : avant_apres.js <css de référence> <sortie>');
const COURANT = path.join(__dirname, '..', '..', '..', 'static', 'css');
const SEULS = (process.env.ONLY || '').split(',').filter(Boolean);

const releve = () => {
  const chemin = (e) => { const t = []; while (e && e !== document.body) { t.unshift(e.tagName + [...e.parentNode.children].indexOf(e)); e = e.parentNode; } return t.join('>'); };
  const out = {}; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); const rang = {}; let n;
  while ((n = w.nextNode())) {
    const texte = n.textContent.trim(); const el = n.parentElement;
    if (!texte || !el.checkVisibility({ visibilityProperty: true })) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    const q = [...r.getClientRects()].filter((x) => x.width > 0);
    if (!q.length) continue;
    const c = chemin(el); rang[c] = (rang[c] || 0) + 1;
    out[c + '#' + rang[c]] = { texte: texte.slice(0, 40), lignes: new Set(q.map((x) => Math.round(x.top))).size, l: +q.reduce((a, x) => a + x.width, 0).toFixed(1), x: Math.round(q[0].left), y: Math.round(q[0].top + scrollY), police: getComputedStyle(el).fontFamily.split(',')[0].replace(/"/g, '') };
  }
  return { out, hauteur: document.documentElement.scrollHeight, largeur: document.documentElement.scrollWidth };
};

(async () => {
  fs.mkdirSync(SORTIE, { recursive: true });
  const navigateur = await chromium.launch(); let total = 0;
  for (const [id, e] of Object.entries(E).filter(([i]) => !SEULS.length || SEULS.includes(i))) {
    const hote = e.hote === 'workshop' ? S.WORKSHOP : S.BEAUTY; const etat = await S.etat(navigateur, e.profil); const v = {};
    for (const mode of ['avant', 'apres']) {
      const c = await navigateur.newContext({ viewport: { width: e.taille[0], height: e.taille[1] }, storageState: etat, reducedMotion: 'reduce' });
      let servies = 0;
      await c.route(/\/static\/css\/[^/]+\.css/, (route) => {
        const nom = new URL(route.request().url()).pathname.split('/').pop();
        const fichier = path.join(mode === 'avant' ? BASE : COURANT, nom);
        if (!fs.existsSync(fichier)) return route.continue();
        servies += 1;
        return route.fulfill({ body: fs.readFileSync(fichier, 'utf8').replace(/font-display:\s*optional/g, 'font-display:swap'), contentType: 'text/css' });
      });
      const p = await c.newPage();
      for (const u of e.avant || []) await p.goto(hote + u);
      const rep = await p.goto(hote + e.url, { waitUntil: 'networkidle' });
      if (rep.status() !== 200) throw new Error(`${id} : réponse ${rep.status()}`);
      if (!servies) throw new Error(`${id} : aucune feuille interceptée, comparaison sans objet`);
      await p.evaluate(async () => { for (const y of [document.body.scrollHeight, 0]) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 150)); } await document.fonts.ready; });
      await p.waitForTimeout(700);
      v[mode] = await p.evaluate(releve);
      await p.screenshot({ path: path.join(SORTIE, `${id}-${mode}.png`), fullPage: true, animations: 'disabled' });
      await c.close();
    }
    const a = v.avant.out; const b = v.apres.out; const ecarts = [];
    for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
      const x = a[k]; const y = b[k];
      if (!x || !y) { ecarts.push({ motif: x ? 'absent après' : 'absent avant', texte: (x || y).texte }); continue; }
      if (x.texte !== y.texte) continue; // contenu dynamique (date, heure)
      if (x.lignes !== y.lignes || Math.abs(x.l - y.l) > 1 || Math.abs(x.y - y.y) > 1 || Math.abs(x.x - y.x) > 1) ecarts.push({ motif: 'géométrie', texte: x.texte, police: y.police, avant: [x.lignes, x.l, x.x, x.y], apres: [y.lignes, y.l, y.x, y.y] });
    }
    total += ecarts.length;
    fs.writeFileSync(path.join(SORTIE, `${id}.json`), JSON.stringify(ecarts, null, 1));
    const lignes = ecarts.filter((q) => q.avant && q.avant[0] !== q.apres[0]).length;
    console.log(id, 'textes', Object.keys(b).length, '| écarts', ecarts.length, '| lignes changées', lignes, '| page', `${v.avant.largeur}x${v.avant.hauteur} -> ${v.apres.largeur}x${v.apres.hauteur}`);
  }
  console.log('total des écarts', total);
  await navigateur.close();
})();
