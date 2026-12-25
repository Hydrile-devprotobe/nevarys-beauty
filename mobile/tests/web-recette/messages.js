// Deux messages rapprochés : le second, envoyé pendant que le premier s'efface, doit rester lisible.
// Appelée depuis une fiche produit ouverte ; renvoie l'opacité relevée 600 ms après le second envoi.
module.exports = p => p.evaluate(() => new Promise((fin, echec) => {
  const bouton = [...document.querySelectorAll('[role=button]')].find(e => /^Ajouter au sac/.test(e.textContent) && e.getClientRects().length);
  const opacite = () => { let e = document.querySelector('[role=alert]'), o = 1; if (!e) return null; for (; e; e = e.parentElement) o *= Number(getComputedStyle(e).opacity); return o; };
  const debut = performance.now(); let plein = false;
  const guetter = () => {
    const o = opacite();
    if (o === 1) plein = true;
    if (plein && o !== null && o < 1) { bouton.click(); setTimeout(() => fin(opacite()), 600); return; }
    if (performance.now() - debut > 8000) echec(new Error('le premier message ne s’efface pas')); else requestAnimationFrame(guetter);
  };
  bouton.click(); guetter();
}));
