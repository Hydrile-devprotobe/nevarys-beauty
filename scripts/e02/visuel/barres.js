// E02 P02 V02 C07 — sur les pages à barre d'achat fixe, le bouton principal n'est jamais recouvert et le pied de page
// reste lisible. Usage : node scripts/e02/visuel/barres.js [chemin…] ; sortie 1 au premier recouvrement.
const { chromium } = require('playwright');
const { BEAUTY } = require('./session.js');
const chemins = process.argv.slice(2).length ? process.argv.slice(2) : ['/cartes-cadeaux/5000/'];

(async () => {
  const nav = await chromium.launch(); let masques = 0;
  for (const [largeur, hauteur] of [[320, 900], [390, 844], [768, 1024], [1023, 900], [1280, 900]]) {
    const c = await nav.newContext({ viewport: { width: largeur, height: hauteur } }); const p = await c.newPage();
    for (const chemin of chemins) {
      await p.goto(BEAUTY + chemin); await p.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => null))));
      const r = await p.evaluate(async () => {
        const barre = document.querySelector('.barre-achat'); if (!barre) return { absente: true };
        const bouton = barre.querySelector('button'); const fixe = getComputedStyle(barre).position === 'fixed';
        const image = () => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
        const couvert = [];
        for (let y = 0; fixe && y <= document.documentElement.scrollHeight - innerHeight + 99; y += 100) {
          scrollTo(0, y); await image();
          const b = bouton.getBoundingClientRect(); const t = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
          if (t !== bouton && !bouton.contains(t)) couvert.push(Math.round(scrollY));
        }
        scrollTo(0, document.documentElement.scrollHeight); await image();
        const pied = [...document.querySelectorAll('.nb-pied *')].filter((e) => !e.children.length && e.textContent.trim() && e.getClientRects().length);
        const bas = Math.max(...pied.map((e) => e.getBoundingClientRect().bottom));
        return { fixe, couvert: [...new Set(couvert)], pied_masque: fixe && bas > barre.getBoundingClientRect().top + 1 };
      });
      const ok = !r.absente && !r.couvert.length && !r.pied_masque;
      console.log(`${ok ? 'ok' : 'KO'}  ${largeur} ${chemin} ${r.absente ? 'barre absente' : `fixe=${r.fixe} bouton recouvert à ${r.couvert.slice(0, 6).join(',') || 'aucune position'} ; pied masqué=${r.pied_masque}`}`);
      if (!ok) masques += 1;
    }
    await c.close();
  }
  await nav.close(); console.log(`${masques} page(s) avec recouvrement`); process.exit(masques ? 1 : 0);
})();
