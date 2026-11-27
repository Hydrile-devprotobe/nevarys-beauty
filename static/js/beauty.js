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
    formulaire.querySelector("[data-frais]").textContent = format(frais);
    formulaire.querySelectorAll("[data-total]").forEach((el) => { el.textContent = format(sousTotal + frais); });
    formulaire.querySelector("[data-total-attendu]").value = String(sousTotal + frais);
  };
  formulaire.addEventListener("change", (evenement) => {
    if (evenement.target.name === "zone") { quartier.value = ""; appliquer(); }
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
