/* NÉVARYS BEAUTY — LOT 01 phase D — expérience AFFILIÉS (mobile-first) : PP5 et PP6, sur le moteur simulé.
   Un affilié ne voit que ses propres données ; aucun accès à WORKSHOP ; aucun PIN Mobile Money demandé. */
(function () {
  "use strict";
  var NX = window.NX, UI = window.UI, esc = UI.esc;
  var aid = null; try { aid = sessionStorage.getItem("nx-aff"); } catch (e) { aid = null; }
  if (!aid || !NX.affilie(aid)) { aid = "A-017"; }
  var msg = "", cleRetrait = null, saisie = null, errMontant = "";
  function moi() { return NX.affilie(aid); }
  function alerteMsg() { var m = msg; msg = ""; return m ? '<div class="alerte' + (/^OK/.test(m) ? " ok" : "") + '" role="' + (/^OK/.test(m) ? "status" : "alert") + '"' + (/^OK/.test(m) ? "" : ' tabindex="-1" id="al-msg"') + "><b>" + (/^OK/.test(m) ? "Fait" : "Erreur") + "</b>" + esc(m.replace(/^OK : ?/, "")) + "</div>" : ""; }
  function lien(canal, pid) { return NX.lienAffilie(moi().code, pid, canal); }

  function accueil() {
    var s = NX.soldes(aid);
    return "<h1>Bonjour " + esc(moi().nom.split(" ")[0]) + '</h1>' + alerteMsg() + '<div class="carte"><h2 class="t">Mon lien de partage</h2><span class="petit casse" id="mon-lien">' + esc(lien("", "kaly")) + '</span><div class="rang"><button type="button" class="btn" data-action="copier-lien" data-canal="">Copier mon lien</button><button type="button" class="btn sec" data-action="partager-wa">Partager sur WhatsApp</button></div><p class="petit">Votre lien conserve votre attribution, y compris lorsqu’il est partagé par WhatsApp.</p></div>' +
      '<h2 class="t">Mes commissions (FCFA)</h2><dl class="axes"><div><dt>En attente</dt><dd>' + NX.fcfa(s.enAttente) + "</dd></div><div><dt>Disponible</dt><dd>" + NX.fcfa(s.disponible) + "</dd></div><div><dt>Bloqué pour retrait</dt><dd>" + NX.fcfa(s.bloque) + "</dd></div><div><dt>Versé</dt><dd>" + NX.fcfa(s.verse) + "</dd></div></dl>" + (s.dette ? '<div class="alerte" role="status"><b>Ajustement à compenser</b>Un remboursement après versement vous laisse ' + NX.fcfa(s.dette) + " à compenser sur vos prochaines commissions.</div>" : "") +
      '<p class="petit">Montants d’exemple : aucun taux, seuil ni délai n’est fixé à ce stade.</p><a class="btn sec" href="#/retrait">Retrait d’argent</a>';
  }
  UI.action("copier-lien", function (el) { UI.copier(lien(el.getAttribute("data-canal"), "kaly"), "Lien copié (simulation du presse-papiers)."); });
  UI.action("partager-wa", function () {
    UI.dialogue({ titre: "Partager sur WhatsApp (simulation)", html: '<p>Message préparé, <b>non envoyé</b> :</p><p class="carte casse" id="msg-wa">Découvrez ce parfum : ' + esc(lien("whatsapp", "kaly")) + '</p><p class="petit">Le lien ajoute « canal = whatsapp » : l’entrée est notée WhatsApp, votre attribution est conservée.</p><div class="rang"><button type="button" class="btn" data-action="copier-lien" data-canal="whatsapp">Copier le message</button><button type="button" class="btn sec" data-action="dlg-fermer">Fermer</button></div>' });
  });
  function ventes() {
    var cos = NX.db.commissions.filter(function (c) { return c.affilieId === aid; }), s = NX.soldes(aid);
    var h = "<h1>Mes ventes et commissions</h1>" + alerteMsg();
    if (!cos.length) { return h + '<div class="vide"><b>Aucune vente pour le moment</b><span class="petit">Partagez votre lien pour commencer.</span></div>'; }
    h += '<div class="info">Une commission est disponible seulement après encaissement, livraison confirmée, validation commerciale et conditions applicables. Elle est calculée sur le prix net, hors livraison, après remises et remboursements.</div><ul class="liste">';
    cos.forEach(function (co) {
      var c = NX.commande(co.commandeId), l = s.lignes.filter(function (x) { return x.co === co; })[0], p = NX.produit(c.produitId);
      h += "<li><div class=\"ligne\"><b>" + esc(c.id) + " — " + esc(p.nom) + "</b>" + UI.badge(l.etat) + "</div><dl class=\"axes\"><div><dt>Commande</dt><dd>" + esc(c.etat) + "</dd></div><div><dt>Livraison</dt><dd>" + esc(c.livraison || "pas encore préparée") + "</dd></div><div><dt>Encaissement</dt><dd>" + esc(c.encaissement) + "</dd></div><div><dt>Validation</dt><dd>" + (co.validePar ? "faite" : "en attente") + "</dd></div></dl><span>Commission : " + NX.fcfa(l.montant) + "</span></li>";
    });
    return h + "</ul>";
  }
  function retrait() {
    var s = NX.soldes(aid), bloque = NX.db.retraits.some(function (r) { return r.affilieId === aid && r.etat === "à vérifier"; });
    cleRetrait = cleRetrait || "q" + Date.now() + Math.random().toString(36).slice(2);
    var h = "<h1>Retrait d’argent</h1>" + alerteMsg() + '<div class="info">Disponible : <b>' + NX.fcfa(s.disponible) + "</b></div>";
    if (bloque) { h += '<div class="alerte" role="status"><b>Retrait en cours de vérification</b>Aucune nouvelle demande tant qu’il n’est pas résolu.</div>'; }
    if (s.disponible <= 0) { return h + '<div class="vide"><b>Rien à retirer pour le moment</b><span class="petit">Vos commissions deviennent disponibles après encaissement, livraison et validation.</span></div>' + historique(); }
    h += '<form data-submit="retirer" novalidate>' + UI.champ({ id: "rt-m", nom: "montant", label: "Montant à retirer (FCFA)", valeur: saisie ? saisie.montant : String(s.disponible), erreur: errMontant, mode: "numeric", aide: "Au plus le montant disponible." }) + UI.options("op", "Recevoir sur", [["MTN", "MTN Mobile Money"], ["Orange", "Orange Money"]], "MTN") + UI.champ({ id: "rt-n", nom: "numero", label: "Numéro Mobile Money", type: "tel", mode: "tel", ac: "tel-national", valeur: saisie ? saisie.numero : "6 00 00 00 00" }) +
      '<div class="info">Nous ne vous demandons <b>jamais</b> votre code secret (PIN). Le montant demandé est bloqué dès la demande ; un clic en double ne crée qu’une seule demande.</div><button type="submit" class="btn"' + (bloque ? ' aria-disabled="true"' : "") + ">Demander le retrait</button></form>";
    return h + historique();
  }
  UI.action("retirer", function (f) {
    var v = UI.valeurs(f), r = NX.demanderRetrait(aid, v.montant, cleRetrait);
    if (r.ok) { cleRetrait = null; saisie = null; errMontant = ""; msg = "OK : demande " + r.retrait.id + (r.rejoue ? " (déjà enregistrée, aucun doublon)" : " enregistrée ; " + NX.fcfa(r.retrait.montant) + " bloqués") + "."; } else { msg = r.message; saisie = { montant: v.montant || "", numero: v.numero || "" }; errMontant = r.message; }
    UI.rendu(); var a = UI.$("#al-msg"); if (a) { a.focus(); UI.annonce("Erreur : " + msg); }
  });
  function historique() {
    var rs = NX.db.retraits.filter(function (r) { return r.affilieId === aid; });
    return '<h2 class="t">Mes retraits d’argent</h2>' + (rs.length ? '<ul class="liste">' + rs.map(function (r) { return "<li><div class=\"ligne\"><b>" + esc(r.id) + " — " + NX.fcfa(r.montant) + "</b>" + UI.badge(r.etat, false, r.etat === "à vérifier" || r.etat === "échoué") + "</div><span class=\"petit\">" + esc(r.histoire[r.histoire.length - 1].e) + (r.etat === "à vérifier" ? " — nous vérifions auprès du prestataire ; ne refaites pas la demande." : "") + (r.etat === "refusé" ? " — le montant est de nouveau disponible." : "") + "</span></li>"; }).join("") + "</ul>" : '<div class="vide"><b>Aucun retrait</b></div>');
  }
  function profil() {
    return "<h1>Profil</h1>" + alerteMsg() + '<div class="carte"><b>' + esc(moi().nom) + '</b><span class="petit">Code : ' + esc(moi().code) + '</span></div><div class="info">Vous ne voyez que vos propres données. L’accès à l’administration n’est pas possible depuis cet espace.</div><label class="petit">Affilié simulé<select data-change="aff" aria-label="Changer d’affilié simulé">' + NX.db.affilies.map(function (a) { return '<option value="' + a.id + '"' + (a.id === aid ? " selected" : "") + ">" + esc(a.nom) + "</option>"; }).join("") + "</select></label>";
  }
  UI.action("aff", function (el) { aid = el.value; try { sessionStorage.setItem("nx-aff", aid); } catch (e) { /* ignoré */ } cleRetrait = null; UI.rendu(); });
  function route() { return location.hash.replace(/^#\/?/, "").split("/")[0] || "accueil"; }
  var ONGLETS = [["accueil", "Accueil"], ["ventes", "Ventes"], ["retrait", "Retrait d’argent"], ["profil", "Profil"]];
  var dernierHash = null;
  function rendu() {
    var r = route(), h;
    switch (r) { case "ventes": h = ventes(); break; case "retrait": h = retrait(); break; case "profil": h = profil(); break; default: h = accueil(); }
    UI.$("#entete").innerHTML = '<header class="entete-app"><a class="logo" href="#/accueil"><img src="../../../../static/img/nevarys-beauty-ivoire.svg" alt="NÉVARYS AFFILIÉS — accueil" width="109" height="30"></a></header>';
    UI.$("#vue").innerHTML = h;
    var nav = UI.$("#nav-bas"); if (!nav) { nav = document.createElement("nav"); nav.id = "nav-bas"; nav.className = "admin-mobile-nav"; nav.setAttribute("aria-label", "Navigation principale"); document.body.appendChild(nav); }
    nav.innerHTML = ONGLETS.map(function (o) { return '<a href="#/' + o[0] + '"' + (o[0] === r ? ' aria-current="page"' : "") + ">" + o[1] + "</a>"; }).join("");
    var sz = UI.$("#sim-zone"), ouvert = sz.firstChild && sz.firstChild.open; sz.innerHTML = UI.sim(""); if (ouvert) { sz.firstChild.open = true; }
    if (location.hash !== dernierHash) { var premier = dernierHash === null; dernierHash = location.hash; UI.focusTitre(premier); window.scrollTo(0, 0); }
  }
  UI._rendu = rendu;
  window.addEventListener("hashchange", rendu);
  if (document.readyState !== "loading") { rendu(); } else { document.addEventListener("DOMContentLoaded", rendu); }
})();
