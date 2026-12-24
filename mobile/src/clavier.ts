// Clavier : place à libérer sous le contenu (calcul pur, testé). Le système réduit parfois la fenêtre lui-même, parfois
// non (affichage bord à bord d'Android) : on mesure donc ce que le clavier recouvre vraiment, sans rien supposer.
export function recouvrement(basVue: number, hautClavier: number) {
  return Number.isFinite(basVue) && Number.isFinite(hautClavier) ? Math.max(0, Math.round(basVue - hautClavier)) : 0;
}
/** Défilement à ajouter pour qu'un champ reste entièrement visible au-dessus de `limite`, sans faire sortir son libellé par le haut. */
export function defilementUtile(champ: { haut: number; bas: number }, zone: { haut: number; limite: number }, marge = 16) {
  if (champ.bas + marge <= zone.limite) return 0;
  return Math.max(0, Math.round(Math.min(champ.bas + marge - zone.limite, champ.haut - marge - zone.haut)));
}
