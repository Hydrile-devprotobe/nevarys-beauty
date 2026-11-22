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
