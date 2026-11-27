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

// Confirmation des actions sensibles (T007 modale, T011 confirmation, T012 suppression).
// Un bouton porte data-confirmer="message" (+ data-confirmer-titre, data-confirmer-danger). <dialog> natif :
// focus piégé, Échap annule, focus rendu au bouton. Sans JavaScript, le formulaire part directement : la
// permission, le motif et la traçabilité sont exigés par le serveur dans tous les cas.
const LIBELLES = { fr: { annuler: "Annuler", confirmer: "Confirmer", titre: "Confirmer cette action ?" } };
const ouvrirConfirmation = (formulaire, bouton) => {
  const l = LIBELLES[document.documentElement.lang] || LIBELLES.fr;
  const dialogue = document.createElement("dialog");
  dialogue.className = "dialogue-confirmation";
  const identifiant = `confirmation-${Date.now()}`;
  dialogue.setAttribute("aria-labelledby", `${identifiant}-t`);
  dialogue.setAttribute("aria-describedby", `${identifiant}-m`);
  const corps = document.createElement("form");
  corps.method = "dialog";
  corps.className = "dialogue";
  const titre = document.createElement("h2");
  titre.id = `${identifiant}-t`;
  titre.className = "titre-edito t-m";
  titre.textContent = bouton.dataset.confirmerTitre || l.titre;
  const message = document.createElement("p");
  message.id = `${identifiant}-m`;
  message.textContent = bouton.dataset.confirmer;
  const actions = document.createElement("div");
  actions.className = "actions";
  const annuler = document.createElement("button");
  annuler.value = "annuler";
  annuler.className = "btn btn--discret";
  annuler.textContent = l.annuler;
  annuler.autofocus = true;
  const confirmer = document.createElement("button");
  confirmer.value = "confirmer";
  confirmer.className = bouton.dataset.confirmerDanger === undefined ? "btn" : "btn btn--danger";
  confirmer.textContent = bouton.dataset.confirmerLibelle || l.confirmer;
  actions.append(annuler, confirmer);
  corps.append(titre, message, actions);
  dialogue.append(corps);
  dialogue.addEventListener("close", () => {
    const accepte = dialogue.returnValue === "confirmer";
    dialogue.remove();
    if (accepte) {
      formulaire.dataset.confirme = "1";
      formulaire.requestSubmit(bouton);
    } else {
      bouton.focus();
    }
  });
  document.body.append(dialogue);
  if (typeof dialogue.showModal === "function") dialogue.showModal();
  else dialogue.setAttribute("open", "");
};
document.addEventListener("submit", (evenement) => {
  const formulaire = evenement.target;
  const bouton = evenement.submitter;
  if (!(formulaire instanceof HTMLFormElement) || !bouton || !bouton.dataset.confirmer) return;
  if (formulaire.dataset.confirme === "1") {
    delete formulaire.dataset.confirme;
    return;
  }
  evenement.preventDefault();
  ouvrirConfirmation(formulaire, bouton);
});

// Envoi unique des formulaires POST (BEAUTY, WORKSHOP, comptes) : un second clic pendant l'envoi est
// ignoré. Le bouton n'est pas désactivé (sa valeur, ex. « publier », doit partir avec le formulaire) ;
// il est signalé occupé. Le serveur reste la garantie (idempotence, CSRF) ; ceci évite le double envoi.
document.addEventListener("submit", (evenement) => {
  const formulaire = evenement.target;
  if (evenement.defaultPrevented) return; // envoi suspendu par une confirmation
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
