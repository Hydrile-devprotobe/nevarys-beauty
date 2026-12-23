// E02-E — bascule Imperial Nocturne / Quiet Luxury sur la page ouverte, sans rechargement : une saisie en cours reste en
// place. Le choix tient dans un témoin de préférence, relu par le serveur contre une liste fermée.
(() => {
  const b = document.querySelector("[data-nv-etude]");
  if (!b) return;
  const etat = () => document.body.dataset.nvTheme === "quiet";
  const dire = () => { b.setAttribute("aria-pressed", String(etat())); };
  b.hidden = false; dire();
  b.addEventListener("click", () => {
    if (etat()) delete document.body.dataset.nvTheme; else document.body.dataset.nvTheme = "quiet";
    document.cookie = `nv_theme=${etat() ? "quiet" : "imperial"};path=/;max-age=2592000;samesite=lax`;
    dire();
  });
})();
