// NÉVARYS — niveau de mouvement : essentiel, standard ou immersif (jetons/motion.json).
// Priorité : réglage système « réduire les animations », puis choix de la personne, puis réseau et appareil.
// Les espaces de travail, le sac et le paiement ne dépassent jamais « standard ». Aucune donnée n'est envoyée.
(() => {
  const corps = document.body;
  const choix = corps.dataset.nvMouvement; // choix validé par le serveur, absent en mode automatique
  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  const fin = matchMedia("(hover: hover) and (pointer: fine)");
  const plafonne = /^(affilier|workshop)$/.test(corps.dataset.nvPlateforme) || /^\/(affilies|panier|commande|paiement)\//.test(location.pathname);
  const automatique = () => {
    const reseau = navigator.connection || {};
    if (reseau.saveData) return "essentiel";
    if (/2g|3g/.test(reseau.effectiveType || "") || !fin.matches) return "standard";
    return (navigator.hardwareConcurrency || 4) < 4 || (navigator.deviceMemory || 4) < 4 ? "standard" : "immersif";
  };
  const appliquer = () => {
    let niveau = calme.matches || corps.dataset.animations === "reduites" ? "essentiel" : choix || automatique();
    if (niveau === "immersif" && plafonne) niveau = "standard";
    corps.dataset.nvMouvement = niveau;
  };
  calme.addEventListener("change", appliquer);
  appliquer();

  // Appareil trop lent pour l'effet en cours : moins de 45 images par seconde sur 500 ms, le niveau baisse.
  const surveiller = () => {
    if (corps.dataset.nvMouvement !== "immersif" || document.hidden) return;
    const debut = performance.now();
    let images = 0;
    const compter = (t) => {
      images += 1;
      if (t - debut < 500) requestAnimationFrame(compter);
      else if (!document.hidden && images / ((t - debut) / 1000) < 45) corps.dataset.nvMouvement = "standard";
    };
    requestAnimationFrame(compter);
  };

  // Profondeur au pointeur : visuel principal d'une fiche ou de l'accueil. Rien au clavier, rien au toucher.
  document.querySelectorAll(".ouverture-visuel, .fiche .galerie > .visuel, .fiche .galerie > .visuel-bouton").forEach((cible) => {
    let cadre = 0;
    cible.classList.add("nv-incline");
    cible.addEventListener("pointerenter", surveiller, { once: true });
    cible.addEventListener("pointermove", (e) => {
      if (cadre || corps.dataset.nvMouvement !== "immersif") return;
      cadre = requestAnimationFrame(() => {
        const r = cible.getBoundingClientRect();
        cible.style.setProperty("--nv-ry", `${((e.clientX - r.left) / r.width - 0.5) * 8}deg`);
        cible.style.setProperty("--nv-rx", `${(0.5 - (e.clientY - r.top) / r.height) * 6}deg`);
        cible.classList.add("nv-incline--actif");
        cadre = 0;
      });
    });
    cible.addEventListener("pointerleave", () => { cancelAnimationFrame(cadre); cadre = 0; cible.classList.remove("nv-incline--actif"); });
  });

  // Envoi en cours : un seul envoi, bouton marqué occupé, aucun succès annoncé avant la réponse du serveur.
  document.addEventListener("submit", (e) => {
    const f = e.target;
    if (e.defaultPrevented || !f.matches("[data-nv-attente]")) return;
    if (f.getAttribute("aria-busy") === "true") { e.preventDefault(); return; }
    f.setAttribute("aria-busy", "true");
  });
  addEventListener("pageshow", () => document.querySelectorAll('form[aria-busy="true"]').forEach((f) => f.removeAttribute("aria-busy")));
})();
