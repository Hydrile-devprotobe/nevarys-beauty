// E02-E — bascule Imperial Nocturne / Quiet Luxury sur la page ouverte, sans rechargement : une saisie en cours reste en
// place. Le serveur valide le choix contre une liste fermée et pose lui-même le témoin ; ce script n'écrit aucun cookie.
(() => {
  const b = document.querySelector("[data-nv-etude]");
  if (!b) return;
  const etat = () => document.body.dataset.nvTheme === "quiet";
  // Feuille en service et feuille cible : seule celle du thème rendu est bloquante. La cible, placée après, l'emporte
  // quand les deux sont actives ; la feuille en service n'est donc jamais coupée, seulement activée au besoin.
  const base = document.querySelector('[data-nv-feuille="base"]'), feuille = document.querySelector('[data-nv-feuille="quiet"]');
  const poser = (quiet) => {
    if (base && !quiet) base.media = "all";
    if (feuille) feuille.media = quiet ? "all" : "not all";
    if (quiet) document.body.dataset.nvTheme = "quiet"; else delete document.body.dataset.nvTheme;
    b.setAttribute("aria-pressed", String(quiet));
  };
  b.hidden = false; poser(etat());
  let file = Promise.resolve(); // un envoi à la fois : le dernier choix est toujours le dernier enregistré
  b.addEventListener("click", () => {
    const voulu = !etat(), corps = new FormData();
    corps.set("csrfmiddlewaretoken", b.dataset.jeton);
    corps.set("theme", voulu ? "quiet" : "imperial");
    poser(voulu);
    file = file.then(async () => {
      const r = await fetch(b.dataset.nvEtude, { method: "POST", body: corps, credentials: "same-origin", keepalive: true });
      if (!r.ok) throw new Error(String(r.status));
    }).catch(() => poser(!voulu)); // choix non enregistré : l'affichage revient à l'état réel
  });
})();
