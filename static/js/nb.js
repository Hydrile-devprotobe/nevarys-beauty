// NÉVARYS BEAUTY — fenêtres (recherche B07, filtres B08, aperçu B09, panier B10), galerie, quantités et onglets.
// Amélioration progressive : chaque crochet est un lien ou un formulaire réel qui fonctionne sans ce script.
// Tout le contenu vient du serveur ; le bouton Retour du navigateur ferme la fenêtre du dessus.
(() => {
  const $ = (s, racine = document) => racine.querySelector(s);
  const $$ = (s, racine = document) => [...racine.querySelectorAll(s)];
  const corps = document.body;
  const annonce = $("[data-nb-annonce]");
  const dire = (texte) => { if (annonce && texte) { annonce.textContent = ""; requestAnimationFrame(() => { annonce.textContent = texte; }); } };
  const simple = (e) => !(e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button);

  // Fragment HTML demandé au serveur de la boutique ; une réponse inattendue rend la main à la navigation normale.
  const demander = async (adresse, options = {}) => {
    const r = await fetch(adresse, { credentials: "same-origin", headers: { "X-Requested-With": "fetch" }, ...options });
    if (!r.ok) throw new Error(String(r.status));
    return new DOMParser().parseFromString(await r.text(), "text/html").body;
  };
  // Un bouton nommé « action » masque la propriété du même nom : l'adresse se lit toujours sur l'attribut.
  const adresseDe = (f) => f.getAttribute("action");
  const poser = (hote, source) => hote.replaceChildren(...[...source.childNodes].map((n) => document.importNode(n, true)));

  // --- Pile de fenêtres et historique ----------------------------------------------------------------------
  const pile = [];
  const nomDe = (d) => d.id.replace("nb-", "");
  const retirer = (d) => {
    const i = pile.indexOf(d);
    if (i >= 0) pile.splice(i, 1);
    corps.classList.remove("nb-ouvre-" + nomDe(d));
    if (d.open) d.close();
  };
  const fermer = () => { if (pile.length) history.back(); };
  const ouvrir = (d) => {
    if (d.open) return;
    pile.push(d);
    history.pushState({ nb: pile.length }, "");
    // Les maquettes B08 et B10 décalent la boutique à côté du panneau ; seulement en haut de page, pour ne rien faire défiler.
    if (scrollY < 240) corps.classList.add("nb-ouvre-" + nomDe(d));
    d.showModal();
    d.scrollTop = 0;
  };
  const preparer = (d) => {
    d.addEventListener("cancel", (e) => { e.preventDefault(); fermer(); });
    d.addEventListener("close", () => { if (pile.includes(d)) { retirer(d); history.back(); } });
    d.addEventListener("click", (e) => {
      if (e.target.closest("[data-nb-ferme]")) { e.preventDefault(); fermer(); return; }
      if (e.target !== d) return;
      const r = d.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) fermer();
    });
    return d;
  };
  addEventListener("popstate", (e) => {
    const voulu = (e.state && e.state.nb) || 0;
    while (pile.length > voulu) retirer(pile[pile.length - 1]);
  });
  if (history.state && history.state.nb) history.replaceState(null, "");
  const fenetres = Object.fromEntries($$("dialog.nb-fenetre").map((d) => [nomDe(d), preparer(d)]));

  // --- Quantités, galerie, onglets (page et fenêtres) --------------------------------------------------------
  const quantites = (racine) => $$("[data-nb-pas]", racine).forEach((bloc) => {
    const champ = $("input", bloc);
    const boutons = $$("[data-pas]", bloc);
    const borner = () => {
      const v = Math.min(Number(champ.max), Math.max(Number(champ.min), Math.trunc(Number(champ.value)) || 1));
      boutons.forEach((b) => { b.disabled = Number(b.dataset.pas) < 0 ? v <= Number(champ.min) : v >= Number(champ.max); });
      return v;
    };
    boutons.forEach((b) => { b.hidden = false; b.addEventListener("click", () => { champ.value = borner() + Number(b.dataset.pas); borner(); }); });
    champ.addEventListener("input", borner);
    borner();
  });

  const galeries = (racine) => $$("[data-nb-galerie]", racine).forEach((g) => {
    const scene = $(".nb-galerie__scene", g);
    const vues = $$("figure", scene);
    if (vues.length < 2) return;
    const media = g.parentElement;
    const liens = $$(".nb-galerie__rail a", g);
    const rang = $("[data-nb-rang]", media);
    let courant = 0, vise = null; // vise : image demandée tant que le défilement ne l'a pas atteinte.
    const position = () => Math.round(scene.scrollLeft / scene.clientWidth);
    const marquer = (i) => {
      courant = i;
      liens.forEach((l, n) => { if (n === i) l.setAttribute("aria-current", "true"); else l.removeAttribute("aria-current"); });
      if (rang) rang.textContent = String(i + 1);
      const rail = liens[i] && liens[i].closest("ul");
      if (rail) rail.scrollTo({ top: liens[i].offsetTop - rail.offsetTop - 40, left: liens[i].offsetLeft - rail.offsetLeft - 40 });
    };
    const aller = (i) => {
      const n = (i + vues.length) % vues.length;
      vise = position() === n ? null : n;
      scene.scrollTo({ left: n * scene.clientWidth, behavior: /essentiel/.test(corps.dataset.nvMouvement || "") ? "auto" : "smooth" });
      marquer(n);
    };
    liens.forEach((l, i) => l.addEventListener("click", (e) => { e.preventDefault(); aller(i); }));
    $$("[data-nb-vue]", media).forEach((b) => { b.hidden = false; b.addEventListener("click", () => aller(courant + Number(b.dataset.nbVue))); });
    $$("[data-nb-vues]", media).forEach((b) => { b.hidden = false; });
    scene.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); aller(courant + (e.key === "ArrowRight" ? 1 : -1)); }
    });
    let attente = 0;
    // Une pause entre deux images (appareil lent) ne doit pas faire retenir une image intermédiaire ; un geste reprend la main.
    ["pointerdown", "touchstart", "wheel"].forEach((t) => scene.addEventListener(t, () => { vise = null; }, { passive: true }));
    scene.addEventListener("scroll", () => { clearTimeout(attente); attente = setTimeout(() => { const i = position(); if (vise !== null && i !== vise) return; vise = null; marquer(i); }, 90); }, { passive: true });
  });

  const onglets = (racine) => $$("[data-nb-onglets]", racine).forEach((bloc) => {
    const barre = $(".nb-onglets__barre", bloc);
    const liens = $$("a", barre);
    const volet = (l) => bloc.querySelector(CSS.escape ? "#" + CSS.escape(l.hash.slice(1)) : l.hash);
    const choisir = (l, focus) => {
      liens.forEach((x) => {
        const actif = x === l;
        x.setAttribute("aria-selected", String(actif));
        x.tabIndex = actif ? 0 : -1;
        volet(x).hidden = !actif;
      });
      if (focus) l.focus();
    };
    barre.setAttribute("role", "tablist");
    liens.forEach((l) => {
      const v = volet(l);
      l.removeAttribute("aria-current");
      l.setAttribute("role", "tab");
      l.id = l.id || "tab-" + v.id;
      l.setAttribute("aria-controls", v.id);
      v.setAttribute("role", "tabpanel");
      v.setAttribute("aria-labelledby", l.id);
      l.addEventListener("click", (e) => { e.preventDefault(); choisir(l); });
      l.addEventListener("keydown", (e) => {
        const i = liens.indexOf(l);
        const vers = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: liens.length - 1 }[e.key];
        if (vers === undefined && e.key !== " ") return;
        e.preventDefault();
        choisir(liens[vers === undefined ? i : (vers + liens.length) % liens.length], true);
      });
    });
    const depuisAdresse = () => liens.find((l) => location.hash && l.hash === location.hash);
    choisir(depuisAdresse() || liens[0]);
    bloc.dataset.pret = "";
    addEventListener("hashchange", () => { const l = depuisAdresse(); if (l) choisir(l); });
    document.addEventListener("click", (e) => {
      const lien = e.target.closest && e.target.closest('a[href^="#"]');
      const l = lien && !barre.contains(lien) && liens.find((x) => x.hash === lien.hash);
      if (l) choisir(l);
    });
  });
  // Partage : la feuille de l'appareil si elle existe, sinon l'adresse est copiée ; sans l'un ni l'autre, pas de bouton.
  const partages = (racine) => $$("[data-nb-partage]", racine).forEach((b) => {
    if (!navigator.share && !(navigator.clipboard && isSecureContext)) return;
    b.hidden = false;
    b.addEventListener("click", () => {
      const url = new URL(b.dataset.adresse, location.href).href;
      if (navigator.share) navigator.share({ title: b.dataset.titre, url }).catch(() => {});
      else navigator.clipboard.writeText(url).then(() => { dire(b.dataset.copie); b.dataset.fait = ""; setTimeout(() => delete b.dataset.fait, 2400); }, () => {});
    });
  });
  const animer = (racine) => { quantites(racine); galeries(racine); onglets(racine); partages(racine); };
  animer(document);

  // Menu du compte : toujours ouvert sur grand écran, replié sur petit écran.
  $$("details[data-nb-menu]").forEach((menu) => {
    const large = matchMedia("(min-width: 1101px)");
    const regler = () => { menu.open = large.matches; };
    large.addEventListener("change", regler);
    regler();
    menu.dataset.pret = ""; // l'attente posée par la feuille (menu masqué avant le script) est levée
    $("summary", menu).addEventListener("click", (e) => { if (large.matches) e.preventDefault(); });
  });

  if (!window.HTMLDialogElement) return;

  // --- B07 : recherche ------------------------------------------------------------------------------------------
  const spot = fenetres.recherche;
  if (spot) {
    const champ = $("input[type=search]", spot);
    const zone = $("[data-nb-resultats]", spot);
    let tour = 0;
    let minuterie = 0;
    const chercher = async () => {
      const numero = ++tour;
      const adresse = spot.dataset.adresse + "?q=" + encodeURIComponent(champ.value.trim());
      try {
        const recu = await demander(adresse);
        if (numero !== tour) return;
        poser(zone, recu);
        dire($("[data-nb-total]", zone)?.textContent);
      } catch { if (numero === tour) zone.replaceChildren(); } // la touche Entrée envoie toujours la recherche complète
    };
    champ.addEventListener("input", () => { clearTimeout(minuterie); minuterie = setTimeout(chercher, 220); });
    fenetres.recherche.nbOuvrir = () => { ouvrir(spot); champ.focus(); champ.select(); chercher(); };
    document.addEventListener("keydown", (e) => {
      if (e.key.toLowerCase() !== "k" || !(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return;
      e.preventDefault();
      if (!spot.open) spot.nbOuvrir();
    });
  }

  // --- B08 : filtres ----------------------------------------------------------------------------------------------
  const crystal = fenetres.filtres;
  if (crystal) {
    const f = $("[data-nb-filtres]", crystal);
    const nombre = $("[data-nb-nombre]", f);
    const parametres = () => { const p = new URLSearchParams(); new FormData(f).forEach((v, c) => { if (v !== "") p.append(c, v); }); return p; };
    let tour = 0;
    let minuterie = 0;
    const compter = async () => {
      const numero = ++tour;
      const p = parametres();
      p.set("compte", "1");
      try {
        const r = await fetch(adresseDe(f) + "?" + p, { credentials: "same-origin", headers: { Accept: "application/json" } });
        const recu = r.ok ? await r.json() : null;
        if (numero === tour && nombre) nombre.textContent = recu ? ` (${recu.nombre})` : "";
      } catch { if (numero === tour && nombre) nombre.textContent = ""; }
    };
    f.addEventListener("input", () => { clearTimeout(minuterie); minuterie = setTimeout(compter, 250); });
    f.addEventListener("submit", (e) => { e.preventDefault(); location.href = adresseDe(f) + (String(parametres()) ? "?" + parametres() : ""); });

    // Deux curseurs sur les bornes réelles du catalogue ; les champs restent la valeur envoyée.
    const bloc = $("[data-nb-prix]", f);
    const rail = $(".nb-crystal__curseurs", bloc);
    const [mini, maxi] = $$(".nb-crystal__bornes input", bloc);
    const pas = Number(mini.step);
    const bas = Math.floor(Number(bloc.dataset.bas) / pas) * pas;
    const haut = Math.ceil(Number(bloc.dataset.haut) / pas) * pas;
    if (haut > bas) {
      const svg = (n) => document.createElementNS($("svg").namespaceURI, n);
      const trace = svg("svg");
      const portion = svg("rect");
      trace.setAttribute("aria-hidden", "true");
      portion.setAttribute("height", "4");
      trace.append(portion);
      const curseurs = [mini, maxi].map((champ, i) => {
        const c = document.createElement("input");
        Object.assign(c, { type: "range", min: bas, max: haut, step: pas });
        c.value = champ.value || (i ? haut : bas);
        c.setAttribute("aria-label", champ.labels[0].textContent.trim());
        return c;
      });
      const dessiner = () => {
        const [a, b] = curseurs.map((c) => ((Number(c.value) - bas) / (haut - bas)) * 100);
        portion.setAttribute("x", a + "%");
        portion.setAttribute("width", Math.max(0, b - a) + "%");
        curseurs.forEach((c) => c.setAttribute("aria-valuetext", new Intl.NumberFormat("fr-FR").format(c.value) + " FCFA"));
      };
      curseurs.forEach((c, i) => c.addEventListener("input", () => {
        if (i === 0 && Number(c.value) > Number(curseurs[1].value)) c.value = curseurs[1].value;
        if (i === 1 && Number(c.value) < Number(curseurs[0].value)) c.value = curseurs[0].value;
        const extreme = Number(c.value) === (i ? haut : bas);
        (i ? maxi : mini).value = extreme ? "" : c.value;
        dessiner();
      }));
      [mini, maxi].forEach((champ, i) => champ.addEventListener("input", () => { curseurs[i].value = champ.value || (i ? haut : bas); dessiner(); }));
      rail.append(trace, ...curseurs);
      rail.hidden = false;
      dessiner();
    }
    crystal.nbOuvrir = (lien) => {
      ouvrir(crystal);
      const vise = lien && lien.dataset.champ && document.getElementById(lien.dataset.champ);
      if (vise) { vise.scrollIntoView({ block: "center" }); vise.focus(); }
    };
  }

  // --- B09 : aperçu rapide --------------------------------------------------------------------------------------------
  let apercu;
  // La feuille de la fiche n'est chargée qu'au premier aperçu, sauf sur les pages qui l'ont déjà.
  const feuilleFiche = () => new Promise((suite) => {
    const adresse = corps.dataset.nbCatalogue;
    if (!adresse || $(`link[href="${adresse}"]`)) { suite(); return; }
    const l = document.createElement("link");
    l.rel = "stylesheet"; l.href = adresse; l.onload = suite; l.onerror = suite;
    document.head.append(l);
  });
  // Seule la réponse à la dernière demande est posée : une réponse ou un échec dépassés, arrivés en retard, sont ignorés.
  let demandeApercu = 0;
  const chargerApercu = async (adresse) => {
    const numero = ++demandeApercu;
    let recu;
    try { recu = await demander(adresse); } catch (e) { if (numero !== demandeApercu) return false; throw e; }
    if (numero !== demandeApercu) return false;
    poser(apercu, recu); animer(apercu);
    return true;
  };
  const ouvrirApercu = async (lien) => {
    if (!apercu) {
      apercu = document.createElement("dialog");
      apercu.id = "nb-apercu";
      apercu.className = "nb-fenetre nb-apercu";
      apercu.setAttribute("aria-labelledby", "t-apercu");
      corps.append(preparer(apercu));
    }
    lien.setAttribute("aria-busy", "true");
    try {
      const [, posee] = await Promise.all([feuilleFiche(), chargerApercu(lien.dataset.adresse)]);
      if (posee) { ouvrir(apercu); $("[data-nb-ferme]", apercu).focus(); }
    }
    catch { location.href = lien.href; }
    finally { lien.removeAttribute("aria-busy"); }
  };
  document.addEventListener("change", async (e) => {
    const f = e.target.form;
    if (!f || !f.matches("[data-nb-variante]")) return;
    const sku = new FormData(f).get("variante");
    try {
      const posee = await chargerApercu($(".nb-apercu__contenu", apercu).dataset.adresse + "?variante=" + encodeURIComponent(sku));
      if (posee) $("input[name=variante]:checked", apercu)?.focus();
    } catch { f.submit(); }
  });

  // --- B10 : panier ------------------------------------------------------------------------------------------------------
  const sac = fenetres.sac;
  const horsTiroir = /^\/(panier|commande|paiement)\//.test(location.pathname);
  const recevoirPanier = (recu) => {
    const contenu = $(".nb-sac__contenu", recu);
    if (!contenu) throw new Error("panier");
    poser(sac, recu);
    const n = Number(contenu.dataset.nbArticles);
    $$("[data-nb-compte]").forEach((p) => { p.textContent = String(n); p.hidden = !n && p.classList.contains("nb-pastille"); });
    const libelle = $(".nb-sac__titre p", sac).textContent;
    $$("[data-nb-compte-texte]").forEach((t) => { t.textContent = t.textContent.split(",")[0] + ", " + libelle; });
    dire($(".messages", sac)?.textContent.trim() || libelle);
  };
  // Un geste à la fois : le contenu affiché est toujours celui de la dernière réponse du serveur.
  let file = Promise.resolve(), ecritures = 0, echec = false;
  const panier = (adresse, options) => {
    const tour = file.then(async () => recevoirPanier(await demander(adresse, options)));
    if (options) { if (!ecritures) echec = false; ecritures += 1; } // un échec ne vaut que pour la série en cours
    file = tour.catch(() => { if (options) echec = true; }).then(() => { if (options) ecritures -= 1; });
    return tour;
  };
  const envoyer = (f, bouton) => {
    const donnees = new FormData(f);
    if (bouton && bouton.name) donnees.set(bouton.name, bouton.value);
    donnees.set("fenetre", "1");
    return panier(adresseDe(f), { method: "POST", body: donnees });
  };
  // Envoi ordinaire de secours : la valeur du bouton part avec le formulaire, même si le tiroir l'a déjà remplacé.
  const secours = (f, bouton) => {
    if (bouton && bouton.name) f.append(Object.assign(document.createElement("input"), { type: "hidden", name: bouton.name, value: bouton.value }));
    if (!f.isConnected) { f.hidden = true; corps.append(f); }
    HTMLFormElement.prototype.submit.call(f);
  };
  if (sac && !horsTiroir) {
    sac.nbOuvrir = async (lien) => {
      ouvrir(sac);
      try { await panier(sac.dataset.adresse); $("[data-nb-ferme]", sac).focus(); }
      catch { location.href = lien.href; }
    };
    document.addEventListener("submit", async (e) => {
      const f = e.target;
      const geste = f.matches("[data-nb-panier-geste]");
      if (e.defaultPrevented || !(geste || f.matches("[data-nb-ajout]"))) return;
      const bouton = e.submitter;
      if (bouton && bouton.name === "suite") return; // « Acheter maintenant » : navigation normale vers la commande
      e.preventDefault();
      if (f.getAttribute("aria-busy") === "true") return;
      f.setAttribute("aria-busy", "true");
      const repere = geste && bouton ? [new FormData(f).get("sku"), bouton.value] : null;
      try {
        await envoyer(f, bouton);
        ouvrir(sac);
        const meme = repere && $$("[data-nb-panier-geste]", sac).find((x) => x.elements.sku && x.elements.sku.value === repere[0]);
        const cible = meme && $$("button", meme).find((b) => b.value === repere[1] && !b.disabled);
        (cible || $("[data-nb-ferme]", sac)).focus();
      } catch { secours(f, bouton); }
      f.removeAttribute("aria-busy");
    }, true); // en capture : avant le verrou d'envoi unique de nv-mouvement.js
  }

  // --- Un seul écouteur pour tous les liens qui ouvrent une fenêtre ------------------------------------------------------
  document.addEventListener("click", (e) => {
    const lien = e.target.closest && e.target.closest("[data-nb]");
    if (!lien || !simple(e)) return;
    if (lien.dataset.nb === "apercu") { e.preventDefault(); ouvrirApercu(lien); return; }
    const d = fenetres[lien.dataset.nb];
    if (!d || !d.nbOuvrir) return;
    e.preventDefault();
    d.nbOuvrir(lien);
  });
  // Quitter la page pendant qu'un geste du panier attend le perdrait (réseau lent) : le lien n'est suivi qu'une fois la
  // file vidée, huit secondes au plus. Après un échec, l'envoi ordinaire de secours a déjà pris la main.
  document.addEventListener("click", (e) => {
    const lien = e.target.closest && e.target.closest("a[href]");
    if (!ecritures || !lien || e.defaultPrevented || !simple(e) || lien.target === "_blank" || lien.getAttribute("href")[0] === "#") return;
    e.preventDefault();
    lien.setAttribute("aria-busy", "true");
    Promise.race([file, new Promise((ok) => setTimeout(ok, 8000))]).then(() => { if (!echec) location.assign(lien.href); });
  });
})();
