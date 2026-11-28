// WORKSHOP : un tableau plus large que l'écran devient une zone défilable
// atteignable au clavier et nommée pour les lecteurs d'écran.
const rendreDefilablesAccessibles = () => {
  document.querySelectorAll(".tableau-cadre").forEach((zone) => {
    if (zone.scrollWidth > zone.clientWidth + 1) {
      const titre = zone.closest("section, .panneau")?.querySelector("h2")?.textContent?.trim() || "Tableau";
      zone.setAttribute("tabindex", "0");
      zone.setAttribute("role", "region");
      zone.setAttribute("aria-label", `${titre} (défilement horizontal)`);
    } else if (zone.getAttribute("role") === "region") {
      zone.removeAttribute("tabindex");
      zone.removeAttribute("role");
      zone.removeAttribute("aria-label");
    }
  });
};
document.addEventListener("DOMContentLoaded", rendreDefilablesAccessibles);
window.addEventListener("resize", rendreDefilablesAccessibles);

// Frise des campagnes : positions calculées côté serveur (CSP sans style en ligne).
const placerFrise = () => {
  document.querySelectorAll(".frise [data-gauche]").forEach((el) => {
    el.style.left = `${el.dataset.gauche}%`;
    if (el.dataset.largeur) el.style.width = `${el.dataset.largeur}%`;
  });
};
document.addEventListener("DOMContentLoaded", placerFrise);

// Copie du lien UTM, avec annonce du résultat.
document.addEventListener("click", async (evenement) => {
  const bouton = evenement.target.closest("[data-copier]");
  if (!bouton) return;
  const champ = document.querySelector(bouton.dataset.copier);
  const statut = bouton.parentElement.querySelector("[data-copier-statut]");
  try {
    await navigator.clipboard.writeText(champ.value);
    if (statut) statut.textContent = "Lien copié.";
  } catch {
    champ.select();
    if (statut) statut.textContent = "Sélectionné : copiez avec Ctrl+C.";
  }
});

// Tableaux empilés en cartes sous 720 px : rôles ARIA explicites, car certains
// lecteurs d'écran (Safari/VoiceOver) perdent la sémantique de tableau quand les
// cellules changent d'affichage CSS. Sans effet visuel.
const conserverSemantiqueTableaux = () => {
  document.querySelectorAll("table.empilable").forEach((table) => {
    table.setAttribute("role", "table");
    table.querySelectorAll("thead, tbody, tfoot").forEach((g) => g.setAttribute("role", "rowgroup"));
    table.querySelectorAll("tr").forEach((tr) => tr.setAttribute("role", "row"));
    table.querySelectorAll("thead th").forEach((th) => th.setAttribute("role", "columnheader"));
    table.querySelectorAll("tbody th").forEach((th) => th.setAttribute("role", "rowheader"));
    table.querySelectorAll("td").forEach((td) => td.setAttribute("role", "cell"));
  });
};
document.addEventListener("DOMContentLoaded", conserverSemantiqueTableaux);

// Graphiques accessibles (T023) : lecture de la valeur au survol, au focus clavier et au toucher.
document.addEventListener("focusin", (e) => lireBarre(e.target));
document.addEventListener("mouseover", (e) => lireBarre(e.target));
document.addEventListener("click", (e) => lireBarre(e.target));
function lireBarre(cible) {
  const barre = cible.closest && cible.closest(".barre");
  if (!barre) return;
  const lecture = barre.closest("[data-graphique]").querySelector("[data-lecture]");
  lecture.textContent = `${barre.dataset.etiquette} : ${Number(barre.dataset.valeur).toLocaleString("fr-FR")}`;
}
