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
