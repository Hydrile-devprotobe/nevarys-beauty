// NÉVARYS BEAUTY — amélioration progressive : les formulaires fonctionnent sans JavaScript.
// Changer de variante, de tri ou de disponibilité recharge la page avec le bon paramètre.
document.addEventListener("change", (evenement) => {
  const champ = evenement.target;
  if (champ instanceof HTMLInputElement || champ instanceof HTMLSelectElement) {
    if (champ.hasAttribute("data-envoi-auto") && champ.form) {
      champ.form.requestSubmit();
    }
  }
});

// Après rechargement par choix de variante, le focus revient sur la variante choisie.
document.addEventListener("DOMContentLoaded", () => {
  if (new URLSearchParams(location.search).has("variante")) {
    document.querySelector('input[name="variante"]:checked')?.focus();
  }
});

// Livraison et paiement : total recalculé et quartiers filtrés selon la ville.
document.addEventListener("DOMContentLoaded", () => {
  const formulaire = document.querySelector("[data-commande]");
  if (!formulaire) return;
  const format = (n) => new Intl.NumberFormat("fr-FR").format(n).replace(/\s/g, " ") + " FCFA";
  const sousTotal = Number(formulaire.querySelector("[data-sous-total]").dataset.sousTotal);
  const carte = Number(formulaire.querySelector("[data-sous-total]").dataset.carte || 0); // solde de carte cadeau applicable
  const quartier = formulaire.querySelector("#id_quartier");
  const appliquer = () => {
    const zone = formulaire.querySelector('input[name="zone"]:checked');
    quartier.querySelectorAll("optgroup").forEach((groupe) => {
      const visible = !zone || groupe.dataset.zone === zone.value;
      groupe.hidden = !visible;
      groupe.disabled = !visible;
    });
    if (!zone) return;
    const frais = Number(zone.dataset.frais);
    formulaire.querySelector("dd[data-frais]").textContent = format(frais);
    formulaire.querySelectorAll("[data-total]").forEach((el) => { el.textContent = format(Math.max(0, sousTotal + frais - carte)); });
    formulaire.querySelector("[data-total-attendu]").value = String(Math.max(0, sousTotal + frais - carte));
  };
  formulaire.addEventListener("change", (evenement) => {
    if (evenement.target.name === "zone") { quartier.value = ""; appliquer(); }
    if (evenement.target === quartier) { // un quartier choisi en premier désigne sa zone
      const groupe = quartier.selectedOptions[0]?.closest("optgroup");
      const zone = groupe && formulaire.querySelector(`input[name="zone"][value="${CSS.escape(groupe.dataset.zone)}"]`);
      if (zone && !zone.checked) { zone.checked = true; appliquer(); }
    }
  });
  appliquer();
  document.getElementById("resume-erreurs")?.focus();
});

// Connexion perdue : bandeau d'information (aucun succès fictif, aucune action n'est rejouée en arrière-plan).
// Le panier et les commandes sont conservés côté serveur ; « Réessayer » recharge la page.
(() => {
  const bandeau = document.querySelector("[data-reseau]");
  if (!bandeau) return;
  const maj = () => { bandeau.hidden = navigator.onLine; };
  window.addEventListener("offline", maj);
  window.addEventListener("online", maj);
  bandeau.querySelector("[data-reseau-recharger]")?.addEventListener("click", () => location.reload());
  maj();
})();

// Visionneuse d'images de la fiche produit (B025, T024) : chaque image de la galerie devient un bouton qui ouvre
// un <dialog> modal (précédente/suivante, flèches du clavier, zoom, Échap). Sans JavaScript, la galerie reste
// une simple suite d'images. L'image agrandie est le plus grand dérivé publié (srcset), jamais l'original.
(() => {
  const galerie = document.querySelector(".galerie");
  if (!galerie || typeof HTMLDialogElement === "undefined") return;
  const images = [...galerie.querySelectorAll(".visuel img")];
  if (!images.length) return;
  const grande = (img) => {
    const candidats = (img.getAttribute("srcset") || "").split(",").map((c) => c.trim().split(/\s+/)).filter((c) => c[0]);
    candidats.sort((a, b) => parseInt(b[1] || "0", 10) - parseInt(a[1] || "0", 10));
    return candidats[0] ? candidats[0][0] : img.currentSrc || img.src;
  };
  const bouton = (classe, libelle, texte) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = classe;
    b.setAttribute("aria-label", libelle);
    if (texte) b.textContent = texte;
    return b;
  };
  let dialogue, scene, vue, compteur, precedent, suivant, zoom, courant = 0;
  const afficher = (i) => {
    courant = (i + images.length) % images.length;
    const source = images[courant];
    vue.src = grande(source);
    vue.alt = source.alt || "";
    compteur.textContent = `${courant + 1} / ${images.length}`;
    scene.classList.remove("zoom");
    zoom.setAttribute("aria-pressed", "false");
  };
  const construire = () => {
    dialogue = document.createElement("dialog");
    dialogue.className = "visionneuse";
    dialogue.setAttribute("aria-label", "Visionneuse d’images");
    const barre = document.createElement("div");
    barre.className = "visionneuse-barre";
    compteur = document.createElement("span");
    compteur.className = "num";
    compteur.setAttribute("aria-live", "polite");
    zoom = bouton("btn btn--discret btn--compact", "Zoom", "Zoom");
    zoom.setAttribute("aria-pressed", "false");
    const fermer = bouton("btn btn--discret btn--compact", "Fermer la visionneuse", "Fermer");
    barre.append(compteur, zoom, fermer);
    scene = document.createElement("div");
    scene.className = "visionneuse-scene";
    vue = document.createElement("img");
    scene.append(vue);
    const nav = document.createElement("div");
    nav.className = "visionneuse-nav";
    precedent = bouton("btn btn--discret", "Image précédente", "‹");
    suivant = bouton("btn btn--discret", "Image suivante", "›");
    if (images.length > 1) nav.append(precedent, suivant);
    dialogue.append(barre, scene, nav);
    document.body.append(dialogue);
    precedent.addEventListener("click", () => afficher(courant - 1));
    suivant.addEventListener("click", () => afficher(courant + 1));
    zoom.addEventListener("click", () => zoom.setAttribute("aria-pressed", String(scene.classList.toggle("zoom"))));
    vue.addEventListener("click", () => zoom.click());
    fermer.addEventListener("click", () => dialogue.close());
    dialogue.addEventListener("click", (e) => { if (e.target === dialogue) dialogue.close(); });
    dialogue.addEventListener("keydown", (e) => {
      if (images.length < 2) return;
      if (e.key === "ArrowLeft") afficher(courant - 1);
      if (e.key === "ArrowRight") afficher(courant + 1);
    });
  };
  images.forEach((img, i) => {
    const b = bouton("visuel-bouton", `Agrandir l’image ${i + 1} sur ${images.length}${img.alt ? ` : ${img.alt}` : ""}`);
    img.replaceWith(b);
    b.append(img);
    b.addEventListener("click", () => {
      if (!dialogue) construire();
      afficher(i);
      dialogue.showModal();
      fermerBouton(dialogue)?.focus();
    });
  });
  const fermerBouton = (d) => d.querySelector(".visionneuse-barre button:last-child");
  // Bouton d'agrandissement de la maquette B03 : ouvre la visionneuse sur l'image affichée.
  const plein = galerie.querySelector("[data-nb-plein]");
  if (plein) {
    plein.hidden = false;
    plein.addEventListener("click", () => {
      const vues = [...galerie.querySelectorAll(".nb-galerie__rail li a")];
      const i = Math.max(0, vues.findIndex((a) => a.getAttribute("aria-current") === "true"));
      galerie.querySelectorAll(".visuel-bouton")[i]?.click();
    });
  }
})();

// Configurateur de Box (D05) : compteur et blocage au-delà du nombre d'articles à choisir.
// Amélioration progressive : le serveur reste la seule garantie (exactement N articles valides).
(() => {
  const formulaire = document.querySelector("[data-configurateur]");
  if (!formulaire) return;
  const maximum = parseInt(formulaire.dataset.max || "0", 10);
  const cases = [...formulaire.querySelectorAll('input[type="checkbox"][name="selection"]')];
  const compteur = formulaire.querySelector("[data-compteur]");
  const maj = () => {
    const choisis = cases.filter((c) => c.checked).length;
    cases.forEach((c) => {
      const epuise = c.dataset.epuise === "1";
      c.disabled = epuise || (!c.checked && choisis >= maximum);
    });
    if (compteur) compteur.textContent = choisis === maximum ? `${choisis} sur ${maximum} choisi(s) : sélection complète.` : `${choisis} sur ${maximum} choisi(s).`;
  };
  cases.forEach((c) => { if (c.disabled) c.dataset.epuise = "1"; c.addEventListener("change", maj); });
  maj();
})();

// Compte à rebours des ventes flash (D06). La fin vient du serveur ; la remise est de toute façon revérifiée par le serveur.
(() => {
  const minuteurs = [...document.querySelectorAll("[data-compte-a-rebours]")];
  if (!minuteurs.length) return;
  const maj = () => {
    const maintenant = Date.now();
    minuteurs.forEach((el) => {
      const reste = Math.max(0, new Date(el.dataset.compteARebours).getTime() - maintenant);
      const t = el.querySelector("time");
      if (!t) return;
      if (reste === 0) { t.textContent = "0 s"; return; }
      const j = Math.floor(reste / 86400000), h = Math.floor(reste / 3600000) % 24, m = Math.floor(reste / 60000) % 60, s = Math.floor(reste / 1000) % 60;
      t.textContent = j ? `${j} j ${h} h ${m} min` : h ? `${h} h ${String(m).padStart(2, "0")} min ${String(s).padStart(2, "0")} s` : `${m} min ${String(s).padStart(2, "0")} s`;
    });
  };
  maj();
  setInterval(maj, 1000);
})();

// Copie d'un lien (parrainage). Amélioration progressive : le champ reste sélectionnable à la main.
document.addEventListener("click", async (e) => {
  const bouton = e.target.closest("[data-copier]");
  if (!bouton) return;
  const champ = document.querySelector(bouton.dataset.copier);
  if (!champ) return;
  try { await navigator.clipboard.writeText(champ.value); bouton.lastChild.textContent = " Lien copié"; }
  catch { champ.select(); }
});

// Sélection du texte d'un champ en lecture seule (lien de parrainage), sans gestionnaire en ligne (CSP).
document.addEventListener("focusin", (e) => { if (e.target.matches && e.target.matches("[data-selectionner]")) e.target.select(); });
