// Fenêtres et tiroirs (élément dialog natif) : [data-nv-ouvre="id"] ouvre, [data-nv-ferme] ferme. Le navigateur retient
// le focus, ferme avec Échap et le rend au bouton d'origine ; un clic sur le fond ferme aussi.
(() => {
  document.addEventListener("click", (e) => {
    const ouvre = e.target.closest("[data-nv-ouvre]");
    if (ouvre) {
      const d = document.getElementById(ouvre.dataset.nvOuvre);
      if (d && !d.open) { e.preventDefault(); d.showModal(); }
      return;
    }
    const ferme = e.target.closest("[data-nv-ferme]");
    const d = (ferme || e.target).closest("dialog.nv-dialogue");
    if (d && (ferme || e.target === d)) d.close();
  });
})();
