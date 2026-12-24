// WORKSHOP : un tableau plus large que l'écran devient une zone défilable
// atteignable au clavier et nommée pour les lecteurs d'écran.
const rendreDefilablesAccessibles = () => {
  document.querySelectorAll(".tableau-cadre, .nw .nv-defile").forEach((zone) => {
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

// Graphiques accessibles (T023) : un seul arrêt de tabulation ; flèches, survol et toucher lisent les valeurs.
(() => {
  const graphiques = document.querySelectorAll("[data-graphique]");
  graphiques.forEach((fig) => {
    const svg = fig.querySelector("[data-barres]");
    const lecture = fig.querySelector("[data-lecture]");
    const barres = [...svg.querySelectorAll(".barre")];
    if (!barres.length) return;
    let courante = -1;
    const montrer = (i) => {
      if (i < 0 || i >= barres.length) return;
      courante = i;
      barres.forEach((b, k) => b.classList.toggle("barre--active", k === i));
      const b = barres[i];
      lecture.textContent = `${b.dataset.etiquette} : ${Number(b.dataset.valeur).toLocaleString("fr-FR")} ${b.dataset.unite || ""}`.trim();
    };
    const depuisPointeur = (e) => {
      const r = svg.getBoundingClientRect();
      montrer(Math.min(barres.length - 1, Math.max(0, Math.floor(((e.clientX - r.left) / r.width) * barres.length))));
    };
    svg.addEventListener("keydown", (e) => {
      const cible = { ArrowRight: courante + 1, ArrowLeft: courante < 0 ? 0 : courante - 1, Home: 0, End: barres.length - 1 }[e.key];
      if (cible === undefined) return;
      e.preventDefault();
      montrer(Math.min(barres.length - 1, Math.max(0, cible)));
    });
    svg.addEventListener("pointermove", depuisPointeur);
    svg.addEventListener("pointerdown", depuisPointeur);
  });
})();

// Sélection du texte d'un champ en lecture seule (liens à copier), sans gestionnaire en ligne (CSP).
document.addEventListener("focusin", (e) => { if (e.target.matches && e.target.matches("[data-selectionner]")) e.target.select(); });

// Recherche au clavier (Ctrl ou ⌘ + K) et listes déroulantes de la barre haute : Échap ou un clic ailleurs les referme.
document.addEventListener("keydown", (e) => {
  if (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey) {
    const champ = document.getElementById("q-global");
    if (champ) { e.preventDefault(); champ.focus(); champ.select(); }
  }
  if (e.key !== "Escape") return;
  document.querySelectorAll("details[data-fermeture][open]").forEach((d) => {
    const dedans = d.contains(document.activeElement);
    d.open = false;
    if (dedans) d.querySelector("summary").focus();
  });
});
document.addEventListener("click", (e) => {
  document.querySelectorAll("details[data-fermeture][open]").forEach((d) => { if (!d.contains(e.target)) d.open = false; });
});
