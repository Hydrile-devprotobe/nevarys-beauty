// Menus repliables (BEAUTY sous 1024 px, WORKSHOP sous 900 px).
// Amélioration progressive : sans JavaScript, css/sans-js.css affiche les menus dépliés.
// Le bouton porte aria-expanded ; Échap referme et rend le focus au bouton.
const basculer = (bouton, ouvrir) => {
  const cible = document.getElementById(bouton.getAttribute("aria-controls"));
  if (!cible) return;
  bouton.setAttribute("aria-expanded", String(ouvrir));
  cible.dataset.replie = String(!ouvrir);
  const libelle = bouton.querySelector("[data-libelle-menu]");
  if (libelle) libelle.textContent = ouvrir ? bouton.dataset.libelleFermer : bouton.dataset.libelleOuvrir;
  const icone = bouton.querySelector("use");
  if (icone) icone.setAttribute("href", ouvrir ? "#i-fermer" : "#i-menu");
};

document.addEventListener("click", (evenement) => {
  const bouton = evenement.target.closest("[data-menu-bascule]");
  if (bouton) basculer(bouton, bouton.getAttribute("aria-expanded") !== "true");
});

document.addEventListener("keydown", (evenement) => {
  if (evenement.key !== "Escape") return;
  document.querySelectorAll('[data-menu-bascule][aria-expanded="true"]').forEach((bouton) => {
    basculer(bouton, false);
    bouton.focus();
  });
});
