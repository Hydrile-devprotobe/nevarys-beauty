// Suivi invité : vérifie le statut toutes les 10 s pendant 2 minutes tant que
// le paiement est en attente, puis recharge la page au changement d'état.
(() => {
  const bloc = document.querySelector("[data-suivi]");
  if (!bloc || bloc.dataset.statut !== "pending") return;
  let essais = 0;
  const minuterie = setInterval(async () => {
    essais += 1;
    if (essais > 12) { clearInterval(minuterie); return; }
    try {
      const reponse = await fetch(bloc.dataset.urlStatut, { headers: { Accept: "application/json" }, cache: "no-store" });
      if (!reponse.ok) return;
      const donnees = await reponse.json();
      if (donnees.statut !== "pending") { clearInterval(minuterie); location.reload(); }
    } catch (erreur) {
      // Hors connexion : on réessaie au prochain passage, sans bruit.
    }
  }, 10000);
})();
