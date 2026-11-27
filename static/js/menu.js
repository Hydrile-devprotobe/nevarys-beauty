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

// Envoi unique des formulaires POST (BEAUTY, WORKSHOP, comptes) : un second clic pendant l'envoi est
// ignoré. Le bouton n'est pas désactivé (sa valeur, ex. « publier », doit partir avec le formulaire) ;
// il est signalé occupé. Le serveur reste la garantie (idempotence, CSRF) ; ceci évite le double envoi.
document.addEventListener("submit", (evenement) => {
  const formulaire = evenement.target;
  if (!(formulaire instanceof HTMLFormElement) || formulaire.method.toLowerCase() !== "post") return;
  if (formulaire.dataset.envoiEnCours === "1") {
    evenement.preventDefault();
    return;
  }
  formulaire.dataset.envoiEnCours = "1";
  const bouton = evenement.submitter;
  if (bouton) bouton.setAttribute("aria-busy", "true");
});
// Retour arrière (cache de page) : le formulaire redevient utilisable.
window.addEventListener("pageshow", () => {
  document.querySelectorAll("form[data-envoi-en-cours]").forEach((f) => delete f.dataset.envoiEnCours);
  document.querySelectorAll('[aria-busy="true"]').forEach((b) => b.removeAttribute("aria-busy"));
});
