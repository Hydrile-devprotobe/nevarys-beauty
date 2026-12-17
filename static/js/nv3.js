// NÉVARYS R2 — superpositions accessibles BEAUTY (B07 recherche, B08 filtres, B09 aperçu, B10 panier).
// Amélioration progressive : sans JavaScript (ou sans <dialog>), les liens et formulaires réels fonctionnent
// (page boutique, filtres latéraux, fiche produit, page panier). Aucune donnée n'est inventée : tout provient du DOM
// serveur. <dialog> modal natif : focus initial, Échap, arrière-plan inerte ; le focus est rendu au déclencheur.
(() => {
  if (typeof HTMLDialogElement === "undefined") return;
  // --- Effets décoratifs : profondeur au pointeur et apparition des sections sous le premier écran. ---
  // Jamais pour mouvement réduit (système ou préférence WORKSHOP), économie de données ou pointeur grossier ; aucun effet sur les formulaires.
  const calme = matchMedia("(prefers-reduced-motion: reduce)").matches || document.body.dataset.animations === "reduites" || (navigator.connection && navigator.connection.saveData);
  if (!calme) {
    if (matchMedia("(hover: hover) and (pointer: fine)").matches) {
      document.querySelectorAll(".ouverture-visuel, .fiche .galerie > .visuel").forEach((cible) => {
        cible.classList.add("nv-incline");
        let cadre = 0;
        cible.addEventListener("pointermove", (e) => {
          if (cadre) return;
          cadre = requestAnimationFrame(() => {
            const r = cible.getBoundingClientRect();
            cible.style.setProperty("--nv-ry", ((e.clientX - r.left) / r.width - 0.5) * 8 + "deg");
            cible.style.setProperty("--nv-rx", (0.5 - (e.clientY - r.top) / r.height) * 6 + "deg");
            cadre = 0;
          });
        });
        cible.addEventListener("pointerleave", () => { cible.style.setProperty("--nv-rx", "0deg"); cible.style.setProperty("--nv-ry", "0deg"); });
      });
    }
    if ("IntersectionObserver" in window) {
      const vus = new IntersectionObserver((liste) => liste.forEach((i) => { if (i.isIntersecting) { i.target.classList.add("nv-vu"); vus.unobserve(i.target); } }), { rootMargin: "0px 0px -8% 0px" });
      document.querySelectorAll(".b-principal .b-section, .b-principal .univers li, .b-principal .bandeau-paiement").forEach((n) => {
        if (n.getBoundingClientRect().top < innerHeight) return; // premier écran (LCP) : jamais masqué
        n.classList.add("nv-reveal");
        vus.observe(n);
      });
    }
  }
  const el = (balise, classe, texte) => { const n = document.createElement(balise); if (classe) n.className = classe; if (texte) n.textContent = texte; return n; };

  // Fabrique d'une superposition : en-tête avec titre et bouton Fermer, corps vide.
  const sup = (titre, variante) => {
    const d = el("dialog", "nv-sup" + (variante ? " nv-sup--" + variante : ""));
    const t = el("h2", "", titre);
    t.id = "nv-sup-" + Math.random().toString(36).slice(2, 8);
    d.setAttribute("aria-labelledby", t.id);
    const tete = el("div", "nv-sup__tete");
    const f = el("button", "nv3-btn", "Fermer");
    f.type = "button";
    f.setAttribute("aria-label", "Fermer la fenêtre : " + titre);
    f.addEventListener("click", () => d.close());
    tete.append(t, f);
    const corps = el("div", "nv-sup__corps");
    d.append(tete, corps);
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
    document.body.append(d);
    let origine = null;
    d.nvOuvrir = (declencheur) => { origine = declencheur || document.activeElement; d.showModal(); document.body.classList.add("nv-sup-ouverte"); };
    d.addEventListener("close", () => { document.body.classList.remove("nv-sup-ouverte"); if (origine && origine.focus && document.contains(origine)) origine.focus(); });
    return { d, corps };
  };

  // --- B07 Spotlight Search : les boutons « recherche » ouvrent un dialogue de recherche réel (GET vers la boutique). ---
  const declencheursRecherche = [...document.querySelectorAll("[data-nv3=recherche]")];
  const lienBoutique = document.querySelector('.nv3-bas a[href$="/boutique/"]');
  if (declencheursRecherche.length && lienBoutique) {
    let spot;
    const construire = () => {
      const s = sup("Recherche NÉVARYS", "haut");
      const f = el("form", "nv-sup__champ");
      f.method = "get"; f.action = lienBoutique.href; f.setAttribute("role", "search");
      const q = el("input"); q.type = "search"; q.name = "q"; q.maxLength = 80; q.placeholder = "Rechercher un produit"; q.setAttribute("aria-label", "Rechercher un produit");
      q.enterKeyHint = "search";
      const ok = el("button", "nv3-btn nv3-btn--or", "Rechercher"); ok.type = "submit";
      f.append(q, ok);
      s.corps.append(f);
      const blocs = el("div"); s.corps.append(blocs);
      const lien = (a) => { const li = el("li"); const c = el("a"); c.href = a.getAttribute("href"); c.textContent = a.textContent.trim(); li.append(c); return li; };
      const liste = (titre, items) => { if (!items.length) return; const h = el("h3", "nv-sup__sous", titre); const u = el("ul", "nv-sup__liste"); items.forEach((i) => u.append(i)); blocs.append(h, u); };
      s.rafraichir = () => {
        blocs.replaceChildren();
        liste("Catégories", [...document.querySelectorAll(".nv3-puces a, .nv4-puces a")].map(lien));
        liste("Accès rapide", [...document.querySelectorAll(".nv3-bas a")].map(lien));
      };
      s.q = q;
      return s;
    };
    const ouvrir = (decl) => { spot = spot || construire(); spot.rafraichir(); spot.d.nvOuvrir(decl); spot.q.value = ""; spot.q.focus(); };
    declencheursRecherche.forEach((d) => d.addEventListener("click", (e) => { if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return; e.preventDefault(); ouvrir(d); }));
    document.addEventListener("keydown", (e) => {
      const tape = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target.tagName || "")) || e.target.isContentEditable;
      if ((e.key === "k" && (e.ctrlKey || e.metaKey)) || (e.key === "/" && !tape && !e.ctrlKey && !e.metaKey && !e.altKey)) { e.preventDefault(); ouvrir(declencheursRecherche[0]); }
    });
  }

  // --- B08 Crystal Filters : au bureau, le formulaire de filtres réel vit dans un tiroir (retour en place sous 900 px). ---
  const dispo = document.querySelector(".catalogue-disposition");
  const filtres = document.getElementById("filtres-catalogue");
  const boutons = [...document.querySelectorAll("[data-nv3=filtres]")];
  const bouton = boutons[0];
  if (dispo && filtres && bouton) {
    const large = matchMedia("(min-width: 900px)");
    const marque = document.createComment("filtres");
    filtres.before(marque);
    const tiroir = sup("Filtres et tri", "tiroir nv-sup--gauche");
    const reinit = el("a", "nv3-btn", "Réinitialiser"); reinit.href = location.pathname.split("?")[0];
    // Le tiroir CSS (:target) est déjà hors flux : déplacer le formulaire dans le <dialog> ne change aucune mise en page.
    const placer = () => {
      if (large.matches) { tiroir.corps.append(filtres); filtres.append(reinit); }
      else { reinit.remove(); marque.after(filtres); if (tiroir.d.open) tiroir.d.close(); }
    };
    large.addEventListener("change", placer);
    placer();
    boutons.forEach((b) => b.addEventListener("click", (e) => { e.preventDefault(); tiroir.d.nvOuvrir(b); (filtres.querySelector(b.dataset.champ ? `[name="${b.dataset.champ}"], #${b.dataset.champ}` : "input, select") || filtres.querySelector("input, select") || tiroir.d).focus(); }));
  }

  // --- B09 Immersive Quick View : aperçu d'une carte produit (aucune route nouvelle ; la fiche réelle reste l'issue). ---
  let apercu;
  const plusGrande = (img) => {
    const c = (img.getAttribute("srcset") || "").split(",").map((x) => x.trim().split(/\s+/)).filter((x) => x[0]);
    c.sort((a, b) => parseInt(b[1] || "0", 10) - parseInt(a[1] || "0", 10));
    return c[0] ? c[0][0] : img.currentSrc || img.src;
  };
  const ouvrirApercu = (carte, decl) => {
    apercu = apercu || sup("Aperçu rapide");
    const { d, corps } = apercu;
    const nom = carte.querySelector(".nv3-carte__nom")?.textContent.trim() || "";
    d.querySelector("h2").textContent = "Aperçu rapide : " + nom;
    const img = carte.querySelector(".nv3-carte__visuel img, .visuel img");
    const lienFiche = carte.querySelector("a.nv3-carte__lien");
    const grille = el("div", "nv-apercu");
    if (img) { const i = el("img"); i.src = plusGrande(img); i.alt = img.alt || nom; i.width = img.width || 600; i.height = img.height || 600; grille.append(i); }
    const info = el("div", "nv-apercu__info");
    info.append(el("p", "titre-edito t-m", nom));
    const fm = carte.querySelector(".nv3-carte__format")?.textContent.trim(); if (fm) info.append(el("p", "petit", fm));
    const px = carte.querySelector(".nv3-carte__prix")?.textContent.trim(); if (px) info.append(el("p", "prix", px));
    const rup = carte.querySelector(".nv3-carte__rupture"); if (rup) info.append(el("p", "petit", rup.textContent.trim()));
    const formAjout = carte.querySelector(".nv3-carte__action form");
    if (formAjout) { const c = formAjout.cloneNode(true); c.querySelectorAll(".sr-only").forEach((n) => n.remove()); info.append(c); }
    const voir = el("a", "nv3-btn", "Voir la fiche complète"); voir.href = lienFiche.href; info.append(voir);
    grille.append(info);
    corps.replaceChildren(grille);
    d.nvOuvrir(decl);
  };
  document.querySelectorAll(".nv3-carte").forEach((carte) => {
    const nom = carte.querySelector(".nv3-carte__nom")?.textContent.trim();
    if (!nom || !carte.querySelector(".nv3-carte__visuel img, .visuel img")) return;
    const b = el("button", "nv3-apercu", "Aperçu"); b.type = "button"; b.dataset.nv3 = "apercu";
    b.setAttribute("aria-label", "Aperçu rapide de " + nom); b.setAttribute("aria-haspopup", "dialog");
    b.addEventListener("click", () => ouvrirApercu(carte, b));
    carte.append(b);
  });

  // --- B10 Floating Shopping Bag : le lien Panier de l'en-tête ouvre le vrai panier dans un tiroir (repli : page /panier/). ---
  const lienPanier = document.querySelector("a[data-nv3=sac]");
  if (lienPanier && location.pathname !== new URL(lienPanier.href).pathname && !/^\/(commande|panier)\//.test(location.pathname)) {
    let sac;
    lienPanier.addEventListener("click", async (e) => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
      e.preventDefault();
      sac = sac || sup("Mon panier", "tiroir");
      sac.corps.replaceChildren(el("p", "sr-only", "Chargement du panier…"));
      sac.d.nvOuvrir(lienPanier);
      try {
        const r = await fetch(lienPanier.href, { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } });
        if (!r.ok) throw new Error(String(r.status));
        const doc = new DOMParser().parseFromString(await r.text(), "text/html");
        const noeud = doc.querySelector("main .colonnes-achat, main .vide");
        if (!noeud) throw new Error("vide");
        noeud.querySelectorAll("script, ol.etapes, h1").forEach((n) => n.remove());
        noeud.querySelectorAll("[id]").forEach((n) => { n.id = "sac-" + n.id; });
        noeud.querySelectorAll("label[for]").forEach((n) => { n.htmlFor = "sac-" + n.htmlFor; });
        noeud.querySelectorAll("[aria-labelledby],[aria-describedby]").forEach((n) => {
          ["aria-labelledby", "aria-describedby"].forEach((a) => { if (n.hasAttribute(a)) n.setAttribute(a, n.getAttribute(a).split(" ").map((i) => "sac-" + i).join(" ")); });
        });
        sac.corps.replaceChildren(document.importNode(noeud, true));
      } catch (_e) { sac.d.close(); location.href = lienPanier.href; }
    });
  }
})();
