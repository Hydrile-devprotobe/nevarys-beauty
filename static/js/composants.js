// Composants transversaux BEAUTY et WORKSHOP (amélioration progressive : sans JavaScript, tout reste lisible).
//   T010 toasts : les messages Django deviennent des notifications passagères (les erreurs restent jusqu'à fermeture) ;
//   T013/T014 squelettes : les images en chargement montrent un fond animé (statique si « réduire les animations ») ;
//   T008/T009 panneau : [data-panneau="id"] ouvre l'élément #id en panneau latéral (large) ou feuille du bas (étroit) ;
//   T019 infobulles : purement CSS (.infobulle), accessibles au clavier (focus) et aux lecteurs d'écran (role=tooltip).
(() => {
  // --- Toasts ---------------------------------------------------------------------------------------------
  const toasts = () => {
    const liste = document.querySelector("ul.messages");
    if (!liste) return;
    liste.classList.add("toasts");
    liste.querySelectorAll("li").forEach((li, i) => {
      const fermer = document.createElement("button");
      fermer.type = "button";
      fermer.className = "toast-fermer";
      fermer.setAttribute("aria-label", "Fermer la notification");
      fermer.textContent = "×";
      fermer.addEventListener("click", () => li.remove());
      li.append(fermer);
      if (!li.classList.contains("avis--erreur")) {
        // Le délai ne court que si la notification est réellement lisible : onglet visible, ni survol ni focus.
        let reste = 6000 + i * 800;
        const horloge = setInterval(() => {
          if (!li.isConnected) { clearInterval(horloge); return; }
          if (document.hidden || li.matches(":hover, :focus-within")) return;
          reste -= 200;
          if (reste > 0) return;
          clearInterval(horloge);
          li.classList.add("toast-sortie");
          if (li.getAnimations().length) li.addEventListener("animationend", () => li.remove(), { once: true }); else li.remove();
        }, 200);
      }
    });
  };

  // --- Squelettes de chargement des images -------------------------------------------------------------------
  const squelettes = () => {
    document.querySelectorAll(".carte-produit img, .visuel img, .vignettes-liste img").forEach((img) => {
      if (img.complete && img.naturalWidth) return;
      const hote = img.parentElement;
      hote.classList.add("squelette");
      hote.setAttribute("aria-busy", "true");
      const fin = () => { hote.classList.remove("squelette"); hote.removeAttribute("aria-busy"); };
      img.addEventListener("load", fin, { once: true });
      img.addEventListener("error", fin, { once: true });
    });
  };

  // --- Panneau latéral / feuille du bas ---------------------------------------------------------------------
  const panneaux = () => {
    document.querySelectorAll("[data-panneau]").forEach((bouton) => {
      const cible = document.getElementById(bouton.dataset.panneau);
      if (!cible) return;
      const voile = document.createElement("div");
      voile.className = "panneau-voile";
      voile.hidden = true;
      document.body.append(voile);
      const fermer = () => {
        cible.classList.remove("panneau--ouvert"); voile.hidden = true;
        bouton.setAttribute("aria-expanded", "false"); document.body.classList.remove("panneau-actif"); bouton.focus();
      };
      const ouvrir = () => {
        cible.classList.add("panneau--ouvert"); voile.hidden = false;
        bouton.setAttribute("aria-expanded", "true"); document.body.classList.add("panneau-actif");
        (cible.querySelector("input, select, button, a[href]") || cible).focus();
      };
      bouton.setAttribute("aria-expanded", "false");
      bouton.setAttribute("aria-controls", cible.id);
      bouton.addEventListener("click", () => (cible.classList.contains("panneau--ouvert") ? fermer() : ouvrir()));
      voile.addEventListener("click", fermer);
      cible.querySelectorAll("[data-panneau-fermer]").forEach((b) => b.addEventListener("click", fermer));
      document.addEventListener("keydown", (e) => { if (e.key === "Escape" && cible.classList.contains("panneau--ouvert")) fermer(); });
    });
  };

  /* Mot de passe : bouton « afficher », ajouté seulement si le script tourne ; le champ reste masqué par défaut. */
  const secrets = () => {
    document.querySelectorAll("[data-nv-voir]").forEach((bloc) => {
      const champ = bloc.querySelector("input");
      const bouton = document.createElement("button");
      const ns = document.querySelector("svg").namespaceURI;
      const icone = document.createElementNS(ns, "svg"), trace = document.createElementNS(ns, "use");
      icone.setAttribute("class", "ico-nv"); icone.setAttribute("aria-hidden", "true"); trace.setAttribute("href", "#i-oeil");
      icone.append(trace);
      bouton.type = "button"; bouton.className = "nv-secret__voir";
      bouton.setAttribute("aria-label", bloc.dataset.nvVoir); bouton.setAttribute("aria-pressed", "false");
      bouton.append(icone); bloc.append(bouton);
      bouton.addEventListener("click", () => {
        const visible = champ.type === "password";
        champ.type = visible ? "text" : "password";
        bouton.setAttribute("aria-pressed", String(visible));
      });
    });
  };

  /* Listes et aides repliables [data-fermeture] : Échap ou un clic ailleurs les referme. */
  const fermetures = () => {
    const ouverts = () => document.querySelectorAll("details[data-fermeture][open]");
    document.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      ouverts().forEach((d) => {
        const dedans = d.contains(document.activeElement);
        d.open = false;
        if (dedans) d.querySelector("summary").focus();
      });
    });
    document.addEventListener("click", (e) => ouverts().forEach((d) => { if (!d.contains(e.target)) d.open = false; }));
  };

  const demarrer = () => { toasts(); squelettes(); panneaux(); secrets(); fermetures(); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", demarrer); else demarrer();
})();
