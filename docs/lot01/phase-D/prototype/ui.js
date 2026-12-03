/* NÉVARYS BEAUTY — LOT 01 phase D — utilitaires d'interface communs (dialogue accessible, annonces, simulateur).
   Aucun script ni style en ligne ; aucun envoi réseau. */
(function () {
  "use strict";
  var UI = {};
  var ACTIONS = {};

  UI.esc = function (s) { return String(s === undefined || s === null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  UI.$ = function (s, r) { return (r || document).querySelector(s); };
  UI.$$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  UI.params = function () { var o = {}; new URLSearchParams(location.search).forEach(function (v, k) { o[k] = v; }); return o; };
  UI.action = function (nom, fn) { ACTIONS[nom] = fn; };

  /* Annonces lecteur d'écran (région live unique) */
  UI.annonce = function (msg) {
    var z = UI.$("#annonce"); if (!z) { return; }
    z.textContent = ""; setTimeout(function () { z.textContent = msg; }, 30);
  };
  UI.toast = function (msg) {
    var t = UI.$("#toast"); if (!t) { return; }
    t.textContent = msg; t.hidden = false; UI.annonce(msg);
    clearTimeout(UI._tt); UI._tt = setTimeout(function () { t.hidden = true; }, 4000);
  };

  /* Dialogue modal : focus piégé, fond inerte, Échap, restitution du focus, défilement du fond verrouillé */
  var pile = [];
  UI.dialogue = function (opt) {
    var ouvrant = document.activeElement;
    var id = "dlg" + (pile.length + 1) + "t";
    var voile = document.createElement("div");
    voile.className = "dlg-voile"; voile.setAttribute("data-voile", "1");
    voile.innerHTML = '<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="' + id + '"><div class="dlg-tete"><h2 class="t" id="' + id + '">' + UI.esc(opt.titre) + '</h2>' +
      '<button type="button" class="btn sec petit-b" data-action="dlg-fermer">Fermer</button></div><div class="dlg-corps">' + opt.html + "</div></div>";
    document.body.appendChild(voile);
    var app = UI.$("#app"); if (app) { app.setAttribute("inert", ""); }
    document.documentElement.classList.add("fige");
    var d = { voile: voile, ouvrant: ouvrant, opt: opt };
    pile.push(d);
    var premier = UI.$("input, select, textarea, button.btn:not([data-action='dlg-fermer'])", voile) || UI.$("button", voile);
    (premier || voile).focus();
    if (opt.surOuverture) { opt.surOuverture(voile); }
    return d;
  };
  UI.fermerDialogue = function (valide) {
    var d = pile.pop(); if (!d) { return; }
    d.voile.remove();
    if (!pile.length) {
      var app = UI.$("#app"); if (app) { app.removeAttribute("inert"); }
      document.documentElement.classList.remove("fige");
    }
    if (d.opt.surFermeture) { d.opt.surFermeture(!!valide); }
    if (d.ouvrant && document.contains(d.ouvrant)) { d.ouvrant.focus(); }
  };
  UI.dialogueOuvert = function () { return pile.length > 0; };
  UI.action("dlg-fermer", function () { UI.fermerDialogue(false); });

  document.addEventListener("keydown", function (ev) {
    if (!pile.length) { return; }
    var d = pile[pile.length - 1];
    if (ev.key === "Escape") { ev.preventDefault(); UI.fermerDialogue(false); return; }
    if (ev.key === "Tab") {
      var foc = UI.$$("a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex='-1'])", d.voile).filter(function (x) { return x.offsetParent !== null; });
      if (!foc.length) { return; }
      var p = foc[0], u = foc[foc.length - 1];
      if (ev.shiftKey && document.activeElement === p) { ev.preventDefault(); u.focus(); }
      else if (!ev.shiftKey && document.activeElement === u) { ev.preventDefault(); p.focus(); }
      else if (!d.voile.contains(document.activeElement)) { ev.preventDefault(); p.focus(); }
    }
  });
  document.addEventListener("click", function (ev) {
    var v = ev.target; if (v && v.getAttribute && v.getAttribute("data-voile")) { UI.fermerDialogue(false); return; }
    var el = ev.target.closest ? ev.target.closest("[data-action]") : null;
    if (!el) { return; }
    var fn = ACTIONS[el.getAttribute("data-action")];
    if (fn) { if (el.tagName === "A") { ev.preventDefault(); } fn(el, ev); }
  });
  document.addEventListener("submit", function (ev) {
    var f = ev.target.closest ? ev.target.closest("form[data-submit]") : null;
    if (!f) { return; }
    ev.preventDefault(); var fn = ACTIONS[f.getAttribute("data-submit")]; if (fn) { fn(f, ev); }
  });
  document.addEventListener("input", function (ev) {
    var f = ev.target.closest ? ev.target.closest("form[data-input]") : null;
    if (f && ACTIONS[f.getAttribute("data-input")]) { ACTIONS[f.getAttribute("data-input")](f, ev); }
  });
  document.addEventListener("change", function (ev) {
    var el = ev.target.closest ? ev.target.closest("[data-change]") : null;
    if (el && ACTIONS[el.getAttribute("data-change")]) { ACTIONS[el.getAttribute("data-change")](el, ev); }
  });

  /* Formulaires : valeurs et erreurs accessibles */
  UI.valeurs = function (f) { var o = {}; new FormData(f).forEach(function (v, k) { o[k] = v; }); return o; };
  UI.champ = function (o) {
    var id = o.id, err = o.erreur, d = [];
    var h = '<div class="champ' + (err ? " erreur" : "") + '"><label for="' + id + '">' + UI.esc(o.label) + "</label>";
    if (o.aide) { h += '<span class="aide" id="' + id + '-a">' + UI.esc(o.aide) + "</span>"; d.push(id + "-a"); }
    if (err) { h += '<span class="msg-erreur" id="' + id + '-e">Erreur : ' + UI.esc(err) + "</span>"; d.push(id + "-e"); }
    h += '<input id="' + id + '" name="' + (o.nom || id) + '" type="' + (o.type || "text") + '" value="' + UI.esc(o.valeur || "") + '"' + (d.length ? ' aria-describedby="' + d.join(" ") + '"' : "") + (err ? ' aria-invalid="true"' : "") + (o.ac ? ' autocomplete="' + o.ac + '"' : "") + (o.mode ? ' inputmode="' + o.mode + '"' : "") + (o.requis ? " required" : "") + "></div>";
    return h;
  };
  UI.options = function (nom, legende, liste, choisi) {
    return '<fieldset class="vertical"><legend><b>' + UI.esc(legende) + "</b></legend>" + liste.map(function (o, i) {
      var v = o[0], t = o[1];
      return '<label class="option"><input type="radio" name="' + nom + '" value="' + UI.esc(v) + '"' + (String(choisi) === String(v) ? " checked" : "") + (o[2] ? " disabled" : "") + "> <span>" + UI.esc(t) + "</span></label>";
    }).join("") + "</fieldset>";
  };
  UI.resumeErreurs = function (err, ids) {
    var cles = Object.keys(err); if (!cles.length) { return ""; }
    return '<div class="resume-erreurs" role="alert" tabindex="-1" id="resume-erreurs"><b>Erreur : ' + cles.length + " champ" + (cles.length > 1 ? "s" : "") + " à corriger</b><ul>" +
      cles.map(function (k) { return '<li><a href="#' + (ids[k] || k) + '" data-action="aller-champ" data-cible="' + (ids[k] || k) + '">' + UI.esc(err[k]) + "</a></li>"; }).join("") + "</ul></div>";
  };
  UI.action("aller-champ", function (el) { var c = document.getElementById(el.getAttribute("data-cible")); if (c) { c.focus(); } });

  UI.badge = function (t, plein, crit) { return '<span class="badge' + (plein ? " plein" : "") + (crit ? " critique" : "") + '">' + UI.esc(t) + "</span>"; };
  UI.img = function (leg) { return '<div class="img carre" role="img" aria-label="Visuel provisoire — ' + UI.esc(leg) + '"><span>Visuel provisoire — ' + UI.esc(leg) + "</span></div>"; };
  UI.focusTitre = function (sansFocus) { var h = UI.$("#vue h1"); if (h) { h.setAttribute("tabindex", "-1"); if (!sansFocus) { h.focus({ preventScroll: false }); } document.title = h.textContent + " — prototype NÉVARYS (fictif)"; } };
  UI.copier = function (texte, msg) {
    try { if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(texte).catch(function () { /* repli : texte visible */ }); } } catch (e) { /* repli */ }
    UI.toast(msg || "Copié.");
  };

  /* Simulateur (banc d'essai) : agit sur le moteur, jamais sur des données réelles */
  UI.sim = function (extra) {
    var NX = window.NX, d = NX.db;
    function sel(nom, val, liste) { return '<label>' + nom + '<select data-change="sim-set" data-cle="' + val[0] + '">' + liste.map(function (o) { return '<option value="' + o[0] + '"' + (String(val[1]) === String(o[0]) ? " selected" : "") + ">" + o[1] + "</option>"; }).join("") + "</select></label>"; }
    return '<details class="sim" id="sim"><summary>Simulateur du banc d’essai (hors produit) — heure simulée : ' + UI.esc(NX.fmt(d.t)) + "</summary>" +
      '<p class="petit">Données fictives, moteur local au navigateur. Rien n’est envoyé. Les paramètres chiffrés sont des exemples non décidés.</p>' +
      '<div class="rang"><button type="button" class="btn sec" data-action="sim-avance" data-min="30">+ 30 min</button><button type="button" class="btn sec" data-action="sim-avance" data-min="240">+ 4 h</button><button type="button" class="btn sec" data-action="sim-avance" data-min="1440">+ 1 jour</button><button type="button" class="btn sec" data-action="sim-avance" data-min="10080">+ 7 jours</button></div>' +
      '<div class="rang">' + sel("Réseau", ["sim.reseau", d.sim.reseau], [["ok", "Normal"], ["coupe", "Coupé"]]) + sel("Prestataire Mobile Money (simulé)", ["sim.prestataire", d.sim.prestataire], [["ok", "Succès"], ["echec", "Échec final"], ["inconnu", "Statut inconnu"]]) + "</div>" +
      '<div class="rang"><button type="button" class="btn sec" data-action="sim-perdue">Perdre la prochaine réponse</button><button type="button" class="btn sec" data-action="sim-appareil">Simuler un autre appareil</button><button type="button" class="btn tert" data-action="sim-reinit">Réinitialiser les données</button></div>' +
      '<div class="rang"><label class="option"><input type="checkbox" data-change="sim-bool" data-cle="petiteEquipe"' + (d.params.petiteEquipe ? " checked" : "") + "> <span>Petite équipe (contrôles compensatoires)</span></label>" +
      '<label class="option"><input type="checkbox" data-change="sim-bool" data-cle="doubleValidation"' + (d.params.doubleValidation ? " checked" : "") + "> <span>Double validation des retraits (option)</span></label></div>" +
      (extra || "") + "</details>";
  };
  function simSet(el) {
    var NX = window.NX, cle = el.getAttribute("data-cle").split("."); NX.db[cle[0]][cle[1]] = el.value; NX.sauver(); UI.toast("Simulateur : " + el.getAttribute("data-cle") + " = " + el.value); UI.rendu(true);
  }
  UI.action("sim-set", simSet);
  UI.action("sim-bool", function (el) { window.NX.db.params[el.getAttribute("data-cle")] = el.checked; window.NX.sauver(); UI.toast("Paramètre simulé modifié."); UI.rendu(true); });
  UI.action("sim-avance", function (el) { window.NX.avancer(parseInt(el.getAttribute("data-min"), 10)); UI.toast("Temps avancé : " + window.NX.fmt(window.NX.db.t)); UI.rendu(true); });
  UI.action("sim-perdue", function () { window.NX.db.sim.reponsePerdue = true; window.NX.sauver(); UI.toast("La prochaine réponse sera perdue (réservation créée, réponse non reçue)."); });
  UI.action("sim-appareil", function () { window.NX.autreAppareil(); UI.toast("Vous simulez un autre appareil : l’appareil d’origine n’est plus reconnu."); UI.rendu(); });
  UI.action("sim-reinit", function () { window.NX.reinit(); UI.toast("Données réinitialisées."); UI.rendu(); });
  /* Re-rendu qui conserve le focus (et, si demandé, les saisies) : évite la perte de contexte au clavier */
  function selecteurFocus(el) {
    if (!el || el === document.body || !el.getAttribute) { return null; }
    var t = el.tagName.toLowerCase();
    if (el.id) { return "#" + el.id; }
    if (el.type === "radio" && el.name) { return t + '[name="' + el.name + '"]:checked'; }
    var s = t;
    ["data-action", "data-id", "data-pid", "data-cid", "data-min", "data-cle", "data-d", "data-change", "name"].forEach(function (a) { var v = el.getAttribute(a); if (v !== null) { s += "[" + a + '="' + v.replace(/"/g, "") + '"]'; } });
    return s === t ? null : s;
  }
  UI.rendu = function (garder) {
    var sel = selecteurFocus(document.activeElement), saisies = {};
    if (garder) { UI.$$("#vue input[id], #vue textarea[id]").forEach(function (i) { if (i.type !== "radio" && i.type !== "checkbox" && i.value) { saisies[i.id] = i.value; } }); }
    if (UI._rendu) { UI._rendu(); }
    Object.keys(saisies).forEach(function (k) { var i = document.getElementById(k); if (i && !i.value) { i.value = saisies[k]; } });
    var a = document.activeElement;
    if (sel && (!a || a === document.body) && !pile.length) { try { var n = document.querySelector(sel); if (n) { n.focus({ preventScroll: true }); } } catch (e) { /* sélecteur invalide : ignoré */ } }
  };
  /* Le bouton Retour ferme toute feuille ouverte (pas de feuille orpheline sur une autre route) */
  window.addEventListener("hashchange", function () { while (pile.length) { UI.fermerDialogue(false); } });
  UI.action("evite", function () { var v = UI.$("#vue"); if (v) { v.setAttribute("tabindex", "-1"); v.focus(); } });

  window.UI = UI;
})();
