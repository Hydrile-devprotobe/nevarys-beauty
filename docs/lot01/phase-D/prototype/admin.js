/* NÉVARYS BEAUTY — LOT 01 phase D — expériences WORKSHOP et ÉQUIPE (même moteur, permissions par rôle simulé). */
(function () {
  "use strict";
  var NX = window.NX, UI = window.UI, esc = UI.esc;
  var EXP = document.documentElement.getAttribute("data-exp");
  var uid = null;
  try { uid = sessionStorage.getItem("nx-user-" + EXP); } catch (e) { uid = null; }
  if (!uid || !NX.user(uid)) { uid = EXP === "equipe" ? "u-kevin" : "u-awa"; }
  function moi() { return NX.user(uid); }
  var msg = "";

  var REQUIS = { accueil: "accueil", produits: "produits", commandes: "commandes", finance: "finance", affilies: "affilies", equipe: "equipe", parametres: "parametres" };
  function peutVoir(r) { var u = moi(); return NX.peut(u, REQUIS[r]) || (r === "commandes" && NX.peut(u, "commandes_lecture")) || (r === "affilies" && NX.peut(u, "affilies_lecture")); }
  function lectureSeule(r) { var u = moi(); return (r === "commandes" && !NX.peut(u, "commandes") && NX.peut(u, "commandes_lecture")) || (r === "affilies" && !NX.peut(u, "affilies") && NX.peut(u, "affilies_lecture")); }
  function badge(t, crit) { return UI.badge(t, false, crit); }
  function alerteMsg() { var m = msg; msg = ""; return m ? '<div class="alerte' + (/^OK/.test(m) ? " ok" : "") + '" role="' + (/^OK/.test(m) ? "status" : "alert") + '"><b>' + (/^OK/.test(m) ? "Fait" : "Erreur") + "</b>" + esc(m.replace(/^OK : ?/, "")) + "</div>" : ""; }
  function res(r, ok) { msg = r.ok ? "OK : " + (ok || "action effectuée") : r.message || "Action impossible."; if (!r.ok) { UI.annonce("Erreur : " + msg); } UI.rendu(); var a = UI.$("#vue .alerte"); if (a && !r.ok) { a.setAttribute("tabindex", "-1"); a.focus(); } }

  /* ——— Accueil ——— */
  function accueil() {
    var d = NX.db, aRappeler = d.reservations.filter(function (r) { return r.etat === "reçue" || r.etat === "rappelée"; }).sort(function (a, b) { return a.echeance - b.echeance; });
    var aPreparer = d.commandes.filter(function (c) { return c.etat === "confirmée"; }).length;
    var aApprouver = d.retraits.filter(function (r) { return r.etat === "demandé"; }).length, averifier = d.retraits.filter(function (r) { return r.etat === "à vérifier"; }).length;
    var h = "<h1>" + (EXP === "equipe" ? "Centre d’appels" : "Accueil") + "</h1>" + alerteMsg();
    if (averifier && NX.peut(moi(), "finance")) { h += '<div class="alerte" role="alert"><b>Critique : ' + averifier + ' retrait(s) « À vérifier »</b>Aucune nouvelle tentative tant que le statut n’est pas rapproché. <a href="#/finance">Ouvrir Finance</a></div>'; }
    if (NX.peut(moi(), "securite") && d.journal.some(function (j) { return /compensatoire/.test(j.action); })) { h += '<div class="alerte" role="alert"><b>Contrôle compensatoire à revoir</b>Une approbation a été faite hors séparation stricte. <a href="#/equipe">Ouvrir le journal de sécurité</a></div>'; }
    h += '<div class="tuiles">';
    if (NX.peut(moi(), "rappeler")) { h += '<div class="tuile"><span class="petit">Réservations à rappeler</span><b>' + aRappeler.length + "</b>" + (aRappeler[0] ? '<span class="petit">La plus urgente expire ' + esc(NX.fmt(aRappeler[0].echeance)) + "</span>" : "") + "</div><div class=\"tuile\"><span class=\"petit\">Commandes à préparer</span><b>" + aPreparer + "</b></div>"; }
    if (NX.peut(moi(), "approuver")) { h += '<div class="tuile"><span class="petit">Retraits à approuver</span><b>' + aApprouver + "</b></div>"; }
    if (NX.peut(moi(), "stock")) { h += '<div class="tuile"><span class="petit">Produits sous 2 en stock</span><b>' + d.produits.filter(function (p) { return NX.dispo(p) < 2; }).length + "</b></div>"; }
    h += '</div><h2 class="t">Actions rapides</h2><div class="rang">';
    if (NX.peut(moi(), "rappeler")) { h += '<a class="btn" href="#/commandes">Réservations à rappeler</a>'; }
    if (NX.peut(moi(), "assistee")) { h += '<a class="btn sec" href="#/assistee">Commande assistée</a>'; }
    if (NX.peut(moi(), "stock")) { h += '<a class="btn sec" href="#/produits">Modifier prix / stock</a>'; }
    if (NX.peut(moi(), "approuver")) { h += '<a class="btn sec" href="#/finance">Retrait d’argent</a>'; }
    return h + "</div>";
  }

  /* ——— Commandes et clients ——— */
  function listeResa() {
    var d = NX.db, ls = d.reservations.slice().sort(function (a, b) { return b.creeA - a.creeA; });
    var h = "<h1>Commandes et clients</h1>" + alerteMsg() + (lectureSeule("commandes") ? '<div class="info">Consultation seule : votre rôle ne permet pas d’agir ici.</div>' : "");
    if (NX.peut(moi(), "assistee")) { h += '<div class="rang"><a class="btn" href="#/assistee">Commande assistée</a></div>'; }
    h += '<h2 class="t">Réservations</h2>';
    if (!ls.length) { return h + '<div class="vide"><b>Aucune réservation</b><span class="petit">Créez-en depuis BEAUTY (index du prototype).</span></div>'; }
    h += '<ul class="liste">' + ls.map(function (r) {
      var p = NX.produit(r.produitId);
      return "<li><div class=\"ligne\"><b>" + esc(r.id) + "</b>" + badge(r.etat) + (actifR(r) ? badge("Expire " + NX.fmt(r.echeance), false, r.echeance - NX.db.t < 3600000) : "") + "</div><span>" + esc(p.nom) + " × " + r.qte + " — " + esc(r.client.prenom + " " + r.client.nom) + " (" + esc(r.client.ville) + ")</span><span class=\"petit\">" + badge("Origine : " + r.origine) + " " + (r.attribution ? badge("Attribution : " + r.attribution) : "") + (r.verification && r.verification.etat === "en attente" ? " " + badge("Vérification demandée", false, true) : "") + '</span><a class="btn sec" href="#/resa/' + r.id + '" aria-label="Ouvrir la fiche ' + esc(r.id) + '">Ouvrir</a></li>';
    }).join("") + "</ul>";
    var cs = d.commandes;
    if (cs.length) { h += '<h2 class="t">Commandes</h2><ul class="liste">' + cs.map(function (c) { return "<li><div class=\"ligne\"><b>" + esc(c.id) + "</b>" + badge(c.etat) + "</div><span class=\"petit\">" + NX.fcfa(NX.baseCommande(c)) + " hors livraison</span><a class=\"btn sec\" href=\"#/resa/" + c.resaId + '" aria-label="Ouvrir la fiche de ' + esc(c.id) + '">Ouvrir</a></li>'; }).join("") + "</ul>"; }
    return h;
  }
  function actifR(r) { return r.etat === "reçue" || r.etat === "rappelée"; }
  function fiche(rid) {
    var r = NX.resa(rid); if (!r) { return "<h1>Réservation introuvable</h1>"; }
    var p = NX.produit(r.produitId), c = r.commandeId && NX.commande(r.commandeId), ax = NX.axes(r), pu = NX.peut(moi(), "rappeler");
    var h = '<a href="#/commandes" class="petit">← Retour à la liste</a><h1>Réservation ' + esc(r.id) + "</h1>" + alerteMsg();
    h += '<dl class="axes" aria-label="États séparés">' + Object.keys(ax).map(function (k) { return "<div><dt>" + esc(k) + "</dt><dd>" + esc(ax[k]) + "</dd></div>"; }).join("") + "</dl>";
    h += '<div class="carte"><b>' + esc(r.client.prenom + " " + r.client.nom) + " — " + esc(r.client.tel) + '</b><span class="petit">' + esc(r.client.ville + ", " + r.client.quartier) + " · " + esc(p.nom) + " × " + r.qte + " · " + NX.fcfa(r.prixUnit * r.qte) + '</span><span class="petit">Origine d’entrée : <b>' + esc(r.origine) + "</b> (ne change jamais) · Attribution : <b>" + esc(r.attribution || "aucune") + "</b> · Saisie : " + esc(r.saisie) + (r.agent ? " (" + esc(NX.user(r.agent).nom) + ")" : "") + "</span>" + (actifR(r) ? '<span class="petit">Gardé jusqu’à ' + esc(NX.fmt(r.echeance)) + " · tentatives de rappel : " + r.tentatives + "/" + NX.db.params.tentativesRappel + "</span>" : "") + "</div>";
    if (r.verification && r.verification.etat === "en attente") { h += '<div class="alerte" role="alert"><b>Demande d’annulation à vérifier</b>Le client demande l’annulation depuis un autre appareil. Appelez le NUMÉRO ENREGISTRÉ ; les quatre derniers chiffres ne suffisent pas.' + (NX.peut(moi(), "annuler") ? '<div class="rang"><button type="button" class="btn" data-action="valider-verif" data-rid="' + r.id + '">J’ai appelé le numéro enregistré : annuler</button></div>' : "") + "</div>"; }
    h += '<div class="rang">';
    if (actifR(r)) {
      if (pu) { h += '<button type="button" class="btn" data-action="rappel" data-rid="' + r.id + '" data-joint="1">Client joint</button><button type="button" class="btn sec" data-action="rappel" data-rid="' + r.id + '" data-joint="0">Sans réponse</button>'; }
    }
    if (pu && r.etat !== "annulée" && r.etat !== "expirée" && r.etat !== "confirmée") { h += '<form data-submit="confirmer" data-rid="' + r.id + '" novalidate class="carte">' + UI.champ({ id: "fr-liv", nom: "liv", label: "Frais de livraison à confirmer (FCFA)", mode: "numeric", aide: "Hors base de commission." }) + '<button type="submit" class="btn">Confirmer avec le client</button></form>'; }
    if (NX.peut(moi(), "annuler") && (actifR(r) || r.etat === "confirmée")) { h += '<button type="button" class="btn tert" data-action="annuler-resa" data-rid="' + r.id + '">Annuler (motif)</button>'; }
    if (NX.peut(moi(), "revoquer")) { h += '<button type="button" class="btn sec" data-action="revoquer" data-rid="' + r.id + '">Renouveler le lien client</button>'; }
    if (actifR(r) && pu) { h += '<button type="button" class="btn sec" data-action="collegue" data-rid="' + r.id + '">Simuler : un collègue ouvre cette fiche</button>'; }
    h += "</div>";
    if (c) {
      h += "<h2 class=\"t\">Commande " + esc(c.id) + '</h2><div class="rang">';
      if (c.etat === "confirmée" && pu) { h += '<button type="button" class="btn" data-action="prep" data-cid="' + c.id + '">Mettre en préparation</button>'; }
      if (c.livraison === "préparée" && pu) { h += '<button type="button" class="btn sec" data-action="liv" data-cid="' + c.id + '" data-e="remise au livreur">Remise au livreur</button>'; }
      if (c.livraison === "remise au livreur" && pu) { h += '<button type="button" class="btn sec" data-action="liv" data-cid="' + c.id + '" data-e="livrée">Livrée</button><button type="button" class="btn tert" data-action="liv" data-cid="' + c.id + '" data-e="échec">Échec de livraison</button>'; }
      if (c.encaissement === "en attente") { h += NX.peut(moi(), "finance") ? '<button type="button" class="btn sec" data-action="encaisser" data-cid="' + c.id + '">Marquer encaissé (simulé)</button>' : '<button type="button" class="btn sec off" aria-disabled="true" data-action="refus-droit">Encaisser (réservé à Finance)</button>'; }
      if (NX.peut(moi(), "valider_commission") && c.encaissement === "encaissé") { h += '<button type="button" class="btn tert" data-action="rembourser" data-cid="' + c.id + '">Rembourser 5 000 FCFA (simulé)</button>'; }
      h += '</div><p class="petit">Paiement à la livraison : indisponible (désactivé). Aucun PIN n’est jamais demandé.</p>';
    }
    h += '<h2 class="t">Historique</h2><ul class="liste">' + r.histoire.map(function (x) { return '<li class="petit">' + esc(NX.fmt(x.t)) + " — " + esc(x.e) + "</li>"; }).join("") + "</ul>";
    return h;
  }
  UI.action("refus-droit", function () { msg = "Votre rôle ne permet pas l’encaissement."; UI.rendu(); });
  UI.action("rappel", function (el) { var r = NX.rappeler(el.getAttribute("data-rid"), uid, el.getAttribute("data-joint") === "1"); res(r, "rappel enregistré" + (r.limite ? " — limite de tentatives atteinte : prévenir le client et libérer le produit" : "")); });
  UI.action("confirmer", function (f) { res(NX.confirmer(f.getAttribute("data-rid"), uid, UI.valeurs(f).liv), "commande confirmée"); });
  UI.action("collegue", function (el) { var r = NX.resa(el.getAttribute("data-rid")); r.verrou = { par: "u-rita", exp: NX.db.t + 300000 }; NX.sauver(); msg = "Simulation : un collègue vient d’ouvrir cette réservation."; UI.rendu(); });
  UI.action("prep", function (el) { res(NX.metEnPreparation(el.getAttribute("data-cid"), uid), "mise en préparation"); });
  UI.action("liv", function (el) { res(NX.livrer(el.getAttribute("data-cid"), uid, el.getAttribute("data-e")), "livraison mise à jour"); });
  UI.action("encaisser", function (el) { res(NX.encaisser(el.getAttribute("data-cid"), uid), "encaissement simulé"); });
  UI.action("rembourser", function (el) { res(NX.remboursement(el.getAttribute("data-cid"), 5000, uid), "remboursement enregistré"); });
  UI.action("revoquer", function (el) { res(NX.revoquerLien(el.getAttribute("data-rid"), uid), "ancien lien invalidé, nouveau lien créé"); });
  UI.action("valider-verif", function (el) { res(NX.validerVerification(el.getAttribute("data-rid"), uid, { appelNumeroEnregistre: true }), "annulation validée après appel"); });
  UI.action("annuler-resa", function (el) {
    UI.dialogue({ titre: "Annuler la réservation", html: '<form data-submit="annuler-ok-admin" data-rid="' + el.getAttribute("data-rid") + '" novalidate><fieldset class="vertical"><legend><b>Motif</b></legend><label class="option"><input type="radio" name="motif" value="À la demande du client" checked> <span>À la demande du client</span></label><label class="option"><input type="radio" name="motif" value="Client injoignable"> <span>Client injoignable</span></label><label class="option"><input type="radio" name="motif" value="Produit indisponible"> <span>Produit indisponible</span></label></fieldset><button type="submit" class="btn">Annuler la réservation</button></form>' });
  });
  UI.action("annuler-ok-admin", function (f) {
    var r = NX.resa(f.getAttribute("data-rid")); UI.fermerDialogue(true);
    if (!NX.peut(moi(), "annuler")) { msg = "Action non autorisée."; return UI.rendu(); }
    NX.db.reservations.forEach(function () { /* fiche inchangée */ });
    r.etat = "annulée"; r.histoire.push({ t: NX.db.t, e: "Annulée par l’équipe : " + UI.valeurs(f).motif }); if (r.commandeId) { var c = NX.commande(r.commandeId); c.etat = "annulée"; c.stockEngage = false; }
    NX.db.journal.unshift({ t: NX.db.t, qui: moi().nom, action: "annulation", objet: r.id, detail: UI.valeurs(f).motif }); NX.sauver(); msg = "OK : réservation annulée, produit libéré."; UI.rendu();
  });

  /* Commande assistée (PP4) : origine d'entrée, mode de saisie assistée et attribution sont trois choses distinctes */
  function assistee() {
    if (!NX.peut(moi(), "assistee")) { return refus(); }
    var ps = NX.db.produits.filter(function (p) { return p.statut === "publié"; });
    return '<a href="#/commandes" class="petit">← Retour</a><h1>Commande assistée</h1>' + alerteMsg() + '<div class="info">Même moteur que la réservation en ligne. Aucun paiement à la livraison. Aucun envoi réel.</div><form data-submit="assistee" novalidate>' +
      UI.options("origine", "Origine d’entrée (immuable)", [["Téléphone", "Téléphone"], ["WhatsApp", "WhatsApp"]], "Téléphone") +
      UI.options("produitId", "Produit", ps.map(function (p) { return [p.id, p.nom + " — " + NX.fcfa(p.variantes[0].prix), NX.dispo(p) <= 0]; }), ps[0].id) +
      UI.champ({ id: "as-qte", nom: "qte", label: "Quantité", valeur: "1", mode: "numeric" }) + UI.champ({ id: "as-prenom", nom: "prenom", label: "Prénom" }) + UI.champ({ id: "as-nom", nom: "nom", label: "Nom" }) + UI.champ({ id: "as-tel", nom: "tel", label: "Téléphone", type: "tel", mode: "tel" }) +
      UI.options("ville", "Ville", [["Douala", "Douala"], ["Yaoundé", "Yaoundé"]], "Douala") + UI.champ({ id: "as-quartier", nom: "quartier", label: "Quartier" }) + UI.champ({ id: "as-liv", nom: "livraison", label: "Frais de livraison (FCFA)", mode: "numeric" }) +
      (NX.peut(moi(), "attribuer") ? UI.options("refManuelle", "Attribution manuelle à un affilié (facultatif, motif obligatoire)", [["", "Aucune"]].concat(NX.db.affilies.map(function (a) { return [a.code, a.nom]; })), "") + UI.champ({ id: "as-motif", nom: "motif", label: "Motif de l’attribution manuelle" }) : '<p class="petit">L’attribution manuelle est réservée aux administrateurs.</p>') +
      '<button type="submit" class="btn">Vérifier puis confirmer la commande</button></form>';
  }
  UI.action("assistee", function (f) {
    var v = UI.valeurs(f); v.varianteId = NX.produit(v.produitId).variantes[0].id; v.refManuelle = v.refManuelle || "";
    var r = NX.creerCommandeAssistee(v, uid); if (r.ok) { msg = "OK : commande " + r.commandeId + " créée."; location.hash = "#/resa/" + r.reservation.id; return; }
    if (r.code === "validation") { msg = Object.keys(r.erreurs).map(function (k) { return r.erreurs[k]; }).join(" "); } else { msg = r.message; } UI.rendu();
  });

  /* ——— Produits et stocks ——— */
  function produits() {
    if (!peutVoir("produits")) { return refus(); }
    var h = "<h1>Produits et stocks</h1>" + alerteMsg() + '<ul class="liste">' + NX.db.produits.map(function (p) {
      return "<li><div class=\"ligne\"><b>" + esc(p.nom) + "</b>" + badge(p.statut) + "</div><span class=\"petit\">Prix : " + NX.fcfa(p.variantes[0].prix) + " · Stock : " + p.stock + " · Réservé ou engagé : " + (p.stock - NX.dispo(p)) + " · Disponible : " + NX.dispo(p) + '</span><div class="rang"><button type="button" class="btn sec" data-action="edit-prod" data-pid="' + p.id + '" aria-label="Modifier prix / stock — ' + esc(p.nom) + '">Modifier prix / stock</button>' + (p.statut === "brouillon" ? '<button type="button" class="btn" data-action="publier" data-pid="' + p.id + '" aria-label="Publier ' + esc(p.nom) + '">Publier</button>' : "") + "</div></li>";
    }).join("") + "</ul>";
    return h + '<h2 class="t">Ajouter un produit</h2><form data-submit="creer-prod" novalidate>' + UI.champ({ id: "np-nom", nom: "nom", label: "Nom du produit", valeur: np.nom, erreur: npErr.nom }) + UI.champ({ id: "np-prix", nom: "prix", label: "Prix (FCFA)", mode: "numeric", valeur: np.prix, erreur: npErr.prix }) + UI.champ({ id: "np-stock", nom: "stock", label: "Stock initial", mode: "numeric", valeur: np.stock }) + '<div class="info">Le produit est créé en brouillon ; la publication est une action séparée et journalisée.</div><button type="submit" class="btn">Enregistrer le brouillon</button></form>';
  }
  UI.action("edit-prod", function (el) {
    var p = NX.produit(el.getAttribute("data-pid"));
    UI.dialogue({ titre: "Prix et stock — " + p.nom, html: '<form data-submit="maj-prod" data-pid="' + p.id + '" novalidate>' + UI.champ({ id: "ep-prix", nom: "prix", label: "Prix (FCFA)", valeur: String(p.variantes[0].prix), mode: "numeric" }) + UI.champ({ id: "ep-stock", nom: "stock", label: "Stock", valeur: String(p.stock), mode: "numeric", aide: "Impossible de descendre sous le réservé ou engagé." }) + '<button type="submit" class="btn">Enregistrer (journalisé)</button></form>' });
  });
  UI.action("maj-prod", function (f) { var v = UI.valeurs(f), pid = f.getAttribute("data-pid"), r1 = NX.majProduit(pid, { prix: v.prix }, uid), r2 = r1.ok ? NX.majProduit(pid, { stock: v.stock }, uid) : r1; UI.fermerDialogue(true); res(r2, "produit mis à jour"); });
  var np = { nom: "", prix: "", stock: "" }, npErr = {};
  UI.action("creer-prod", function (f) {
    var v = UI.valeurs(f); np = { nom: v.nom || "", prix: v.prix || "", stock: v.stock || "" }; npErr = {};
    if (!np.nom.trim()) { npErr.nom = "Indiquez le nom du produit."; }
    if (!(parseInt(np.prix, 10) > 0)) { npErr.prix = "Indiquez un prix en FCFA supérieur à 0."; }
    if (Object.keys(npErr).length) { res({ ok: false, message: "Corrigez les champs signalés." }); return; }
    var r = NX.creerProduit(v, uid); if (r.ok) { np = { nom: "", prix: "", stock: "" }; } res(r, "brouillon créé");
  });
  UI.action("publier", function (el) { res(NX.publier(el.getAttribute("data-pid"), uid), "produit publié"); });

  /* ——— Finance ——— */
  function finance() {
    if (!peutVoir("finance")) { return refus(); }
    var d = NX.db, h = "<h1>Finance</h1>" + alerteMsg();
    h += '<h2 class="t">Retraits d’argent</h2>';
    if (!d.retraits.length) { h += '<div class="vide"><b>Aucune demande</b><span class="petit">Les demandes des affiliés apparaissent ici.</span></div>'; }
    h += '<ul class="liste">' + d.retraits.map(function (r) {
      var a = NX.affilie(r.affilieId), b = "";
      if (r.etat === "demandé" && NX.peut(moi(), "approuver")) { b = '<button type="button" class="btn sec" data-action="approuver" data-id="' + r.id + '" aria-label="Approuver le retrait ' + r.id + '">Approuver</button><button type="button" class="btn tert" data-action="refuser" data-id="' + r.id + '" aria-label="Refuser (motif) — retrait ' + r.id + '">Refuser (motif)</button>'; }
      if (r.etat === "approuvé" && NX.peut(moi(), "traiter")) { b = '<button type="button" class="btn" data-action="traiter" data-id="' + r.id + '" aria-label="Envoyer au prestataire (simulé) — retrait ' + r.id + '">Envoyer au prestataire (simulé)</button>'; }
      if (r.etat === "à vérifier" && NX.peut(moi(), "rapprocher")) { b = '<form data-submit="rapprocher" data-id="' + r.id + '" novalidate class="carte">' + UI.champ({ id: "rp-" + r.id, nom: "piece", label: "Pièce du prestataire (référence du relevé)" }) + UI.options("resolution", "Résolution", [["confirme", "Confirmé"], ["echoue", "Échoué"]], "confirme") + '<button type="submit" class="btn sec">Rapprocher</button></form>'; }
      return "<li><div class=\"ligne\"><b>" + esc(r.id) + "</b>" + badge(r.etat, false, r.etat === "à vérifier" || r.etat === "échoué") + '</div><span>' + NX.fcfa(r.montant) + " (XAF) — " + esc(a.nom) + " — " + esc(r.numero) + '</span><span class="petit">' + (r.compensation ? "Contrôle compensatoire : revue a posteriori obligatoire. " : "") + (r.attend2 ? "En attente d’une seconde approbation (double validation simulée). " : "") + "Aucun code secret (PIN) n’est demandé ni stocké.</span>" + (b ? '<div class="rang">' + b + "</div>" : "") + "</li>";
    }).join("") + "</ul>";
    h += '<h2 class="t">Commissions à valider (validation commerciale)</h2>';
    var aval = d.commissions.filter(function (c) { return !c.validePar && !c.annulee; });
    h += aval.length ? '<ul class="liste">' + aval.map(function (co) { var c = NX.commande(co.commandeId); return "<li><div class=\"ligne\"><b>Vente " + esc(c.id) + "</b>" + badge(c.livraison || "Pas encore livrée") + badge("Encaissement : " + c.encaissement) + '</div><span class="petit">Base de calcul hors livraison : ' + NX.fcfa(NX.baseCommande(c)) + ' · Saisie par ' + esc(NX.user(c.saisiePar).nom) + '</span><button type="button" class="btn sec" data-action="valider-com" data-id="' + co.id + '" aria-label="Valider — commission de ' + esc(c.id) + '">Valider</button></li>'; }).join("") + "</ul>" : '<div class="vide"><b>Aucune commission en attente de validation</b></div>';
    h += '<h2 class="t">Encaissements</h2>' + (d.commandes.length ? '<ul class="liste">' + d.commandes.map(function (c) { return "<li><div class=\"ligne\"><b>" + esc(c.id) + "</b>" + badge(c.encaissement) + "</div>" + (c.encaissement === "en attente" && NX.peut(moi(), "finance") ? '<button type="button" class="btn sec" data-action="encaisser" data-cid="' + c.id + '" aria-label="Marquer encaissé (simulé) — ' + c.id + '">Marquer encaissé (simulé)</button>' : "") + "</li>"; }).join("") + "</ul>" : '<div class="vide"><b>Aucune commande</b></div>');
    return h;
  }
  UI.action("approuver", function (el) {
    var id = el.getAttribute("data-id"), r = NX.approuver(id, uid, { compensation: false });
    if (!r.ok && r.code === "separation" && NX.db.params.petiteEquipe && moi().role === "admin") {
      UI.dialogue({ titre: "Contrôle compensatoire", html: '<p>' + esc(r.message) + '</p><p>Petite équipe : vous pouvez approuver avec revue a posteriori obligatoire (journal de sécurité, alerte à l’accueil).</p><div class="rang"><button type="button" class="btn" data-action="approuver-comp" data-id="' + id + '">Approuver avec contrôle compensatoire</button><button type="button" class="btn sec" data-action="dlg-fermer">Annuler</button></div>' }); return;
    }
    res(r, r.attend2 ? "première approbation enregistrée (seconde requise)" : "retrait approuvé");
  });
  UI.action("approuver-comp", function (el) { UI.fermerDialogue(true); res(NX.approuver(el.getAttribute("data-id"), uid, { compensation: true }), "approuvé avec contrôle compensatoire"); });
  UI.action("refuser", function (el) { UI.dialogue({ titre: "Refuser le retrait", html: '<form data-submit="refuser-ok" data-id="' + el.getAttribute("data-id") + '" novalidate><div id="rf-err" role="alert" tabindex="-1"></div>' + UI.champ({ id: "rf-motif", nom: "motif", label: "Motif (obligatoire)" }) + '<button type="submit" class="btn">Refuser</button></form>' }); });
  UI.action("refuser-ok", function (f) { var r = NX.refuser(f.getAttribute("data-id"), uid, UI.valeurs(f).motif); if (!r.ok) { var z = UI.$("#rf-err"), m = UI.$("#rf-motif"); if (z) { z.textContent = "Erreur : " + (r.message || "Action impossible."); z.focus(); } if (m) { m.setAttribute("aria-invalid", "true"); m.setAttribute("aria-describedby", "rf-err"); } return; } UI.fermerDialogue(true); res(r, "retrait refusé, montant libéré"); });
  UI.action("traiter", function (el) { var r = NX.traiter(el.getAttribute("data-id"), uid); res(r, "envoi simulé : " + (r.etat || "")); });
  UI.action("rapprocher", function (f) { var v = UI.valeurs(f); res(NX.rapprocher(f.getAttribute("data-id"), uid, v.resolution, v.piece), "retrait rapproché"); });
  UI.action("valider-com", function (el) { res(NX.valideCommission(el.getAttribute("data-id"), uid), "commission validée"); });

  /* ——— Affiliés (administration) ——— */
  function affilies() {
    if (!peutVoir("affilies")) { return refus(); }
    var d = NX.db, h = "<h1>Affiliés</h1>" + alerteMsg() + (lectureSeule("affilies") ? '<div class="info">Consultation seule.</div>' : "") + '<ul class="liste">' + d.affilies.map(function (a) {
      var s = NX.soldes(a.id); return "<li><div class=\"ligne\"><b>" + esc(a.nom) + "</b>" + badge(a.suspendu ? "Suspendu" : "Actif") + '</div><span class="petit">En attente : ' + NX.fcfa(s.enAttente) + " · Disponible : " + NX.fcfa(s.disponible) + " · Bloqué pour retrait : " + NX.fcfa(s.bloque) + " · Versé : " + NX.fcfa(s.verse) + (s.dette ? " · À compenser : " + NX.fcfa(s.dette) : "") + "</span></li>";
    }).join("") + "</ul>";
    if (NX.peut(moi(), "attribuer")) {
      var sans = d.reservations.filter(function (r) { return !r.attribution && r.etat !== "annulée" && r.etat !== "expirée"; });
      h += '<h2 class="t">Attribution manuelle</h2><div class="info">L’origine d’entrée ne change jamais. Seule l’attribution peut être corrigée, avec motif, journalisée. Pas de cumul parrainage/affiliation.</div>' + (sans.length ? '<form data-submit="attribuer" novalidate>' + UI.options("rid", "Vente", sans.map(function (r) { return [r.id, r.id + " — " + r.client.prenom]; }), sans[0].id) + UI.options("code", "Affilié", d.affilies.map(function (a) { return [a.code, a.nom]; }), d.affilies[0].code) + UI.champ({ id: "at-motif", nom: "motif", label: "Motif (obligatoire)" }) + '<button type="submit" class="btn">Attribuer</button></form>' : '<div class="vide"><b>Aucune vente sans attribution</b></div>');
    }
    return h;
  }
  UI.action("attribuer", function (f) { var v = UI.valeurs(f); res(NX.attribuerManuel(v.rid, v.code, v.motif, uid), "attribution enregistrée"); });

  /* ——— Équipe, Paramètres, avancé ——— */
  function equipe() {
    if (!peutVoir("equipe")) { return refus(); }
    var d = NX.db;
    return '<h1>Équipe — membres, rôles, journal de sécurité</h1><table class="t"><caption>Membres et rôles (exemples fictifs)</caption><thead><tr><th scope="col">Nom</th><th scope="col">Rôle</th></tr></thead><tbody>' + d.utilisateurs.map(function (u) { return '<tr><th scope="row">' + esc(u.nom) + "</th><td>" + esc(u.role) + "</td></tr>"; }).join("") + '</tbody></table><h2 class="t">Journal de sécurité</h2>' + (d.journal.length ? '<div class="scroll-x" tabindex="0" role="region" aria-label="Journal, défilement horizontal possible"><table class="t"><caption>Dernières actions (fictives)</caption><thead><tr><th scope="col">Quand</th><th scope="col">Qui</th><th scope="col">Action</th><th scope="col">Objet</th><th scope="col">Détail</th></tr></thead><tbody>' + d.journal.slice(0, 40).map(function (j) { return "<tr><td>" + esc(NX.fmt(j.t)) + "</td><td>" + esc(j.qui) + "</td><td>" + esc(j.action) + "</td><td>" + esc(j.objet) + "</td><td>" + esc(j.detail) + "</td></tr>"; }).join("") + "</tbody></table></div>" : '<div class="vide"><b>Journal vide</b></div>');
  }
  function parametres() {
    if (!peutVoir("parametres")) { return refus(); }
    var p = NX.db.params;
    return '<h1>Paramètres</h1>' + alerteMsg() + '<div class="info">Valeurs pilotes à titre d’exemple ; chaque changement est journalisé. Aucune règle commerciale n’est décidée ici (LOT 02).</div><form data-submit="maj-params" novalidate>' +
      UI.champ({ id: "pa-det", nom: "detentionH", label: "Durée de détention (heures)", valeur: String(p.detentionH), mode: "numeric" }) +
      UI.champ({ id: "pa-pla", nom: "plafondAbsoluH", label: "Plafond absolu de détention (heures)", valeur: String(p.plafondAbsoluH), mode: "numeric", aide: "Aucune détention indéfinie : au-delà, le produit est remis en vente." }) +
      UI.champ({ id: "pa-ten", nom: "tentativesRappel", label: "Tentatives de rappel avant clôture", valeur: String(p.tentativesRappel), mode: "numeric" }) +
      UI.champ({ id: "pa-act", nom: "maxActivesParNumero", label: "Réservations actives maximum par numéro", valeur: String(p.maxActivesParNumero), mode: "numeric" }) +
      UI.champ({ id: "pa-app", nom: "numeroAppel", label: "Numéro d’appel public (fictif)", valeur: p.numeroAppel, type: "tel", aide: "Vide : les boutons d’appel sont masqués. Exemple : +237 6 00 00 00 00" }) +
      UI.champ({ id: "pa-wa", nom: "numeroWhatsApp", label: "Numéro WhatsApp professionnel (fictif)", valeur: p.numeroWhatsApp, type: "tel", aide: "Vide : les boutons WhatsApp sont masqués. Aucun envoi automatique." }) +
      '<button type="submit" class="btn">Enregistrer (journalisé)</button></form>';
  }
  UI.action("maj-params", function (f) { var v = UI.valeurs(f); ["detentionH", "plafondAbsoluH", "tentativesRappel", "maxActivesParNumero"].forEach(function (k) { v[k] = parseInt(v[k], 10); }); var mauvais = ["detentionH", "plafondAbsoluH", "tentativesRappel", "maxActivesParNumero"].filter(function (k) { return !(v[k] > 0); }); if (mauvais.length) { res({ ok: false, message: "Valeur invalide pour : " + mauvais.join(", ") + ". Indiquez un nombre entier positif." }); return; } res(NX.majParams(v, uid), "paramètres enregistrés"); });
  var AVANCE = ["Fidélité et PRIVILÈGE", "Cartes cadeaux", "Après-vente et retours", "Analyses et rapports", "CRM et segments", "Coffrets, Box et abonnements", "Avis clients", "Messagerie et tickets", "Contenus éditoriaux", "Promotions"];
  function avance() { return '<h1>Fonctions avancées</h1><div class="info">Fonctions historiques du moteur actuel, conservées sous « Plus » selon les permissions. Non simulées dans ce prototype : consultation de la liste uniquement.</div><ul class="liste">' + AVANCE.map(function (a) { return "<li><b>" + a + '</b><span class="petit">Disponible dans le moteur actuel — hors périmètre du prototype.</span></li>'; }).join("") + "</ul>"; }
  function refus() { return '<h1>Accès refusé</h1><div class="alerte" role="alert"><b>Votre rôle ne donne pas accès à cette page</b>Les actions que vous pouvez faire sont sur l’Accueil.</div><a class="btn" href="#/accueil">Retour à l’accueil</a>'; }

  /* ——— Coquille : menu par rôle, sélecteur de rôle ——— */
  function ordre() { var v = NX.rubriquesVisibles(moi()).map(function (r) { return r[0]; }), pref = EXP === "equipe" ? ["accueil", "commandes", "affilies"] : ["accueil", "commandes", "produits", "finance"]; var p = pref.filter(function (x) { return v.indexOf(x) >= 0; }); v.forEach(function (x) { if (p.indexOf(x) < 0) { p.push(x); } }); return p; }
  function nomR(k) { return NX.RUBRIQUES.filter(function (r) { return r[0] === k; })[0][1]; }
  function route() { return location.hash.replace(/^#\/?/, "").split("/"); }
  function vue() {
    var h = route();
    switch (h[0]) {
      case "commandes": return peutVoir("commandes") ? listeResa() : refus();
      case "resa": return peutVoir("commandes") ? fiche(h[1]) : refus();
      case "assistee": return assistee();
      case "produits": return produits();
      case "finance": return finance();
      case "affilies": return affilies();
      case "equipe": return equipe();
      case "parametres": return parametres();
      case "avance": return avance();
      default: return accueil();
    }
  }
  function courant() { var r = route()[0] || "accueil"; return r === "resa" || r === "assistee" ? "commandes" : r; }
  function entete() {
    var u = moi(), opts = NX.db.utilisateurs.map(function (x) { return '<option value="' + x.id + '"' + (x.id === uid ? " selected" : "") + ">" + esc(x.nom) + "</option>"; }).join("");
    return '<header class="entete-app"><a class="logo" href="#/accueil"><img src="../../../../static/img/nevarys-beauty-ivoire.svg" alt="NÉVARYS ' + (EXP === "equipe" ? "ÉQUIPE" : "WORKSHOP") + ' — accueil" width="109" height="30"></a><label class="petit">Rôle simulé<select data-change="role" aria-label="Changer de rôle simulé">' + opts + "</select></label></header>";
  }
  UI.action("role", function (el) { uid = el.value; try { sessionStorage.setItem("nx-user-" + EXP, uid); } catch (e) { /* ignoré */ } UI.annonce("Rôle simulé : " + NX.user(uid).nom + ". Page d’accueil affichée."); if (location.hash === "#/accueil") { UI.rendu(); } else { location.hash = "#/accueil"; } });
  UI.action("plus", function () {
    var items = ordre().map(function (k) { return '<li><a class="btn sec" href="#/' + k + '" data-action="dlg-fermer-nav">' + nomR(k) + (k === "equipe" ? " (membres et rôles · journal de sécurité)" : "") + "</a></li>"; }).join("");
    UI.dialogue({ titre: "Rubriques", html: '<nav aria-label="Toutes les rubriques"><ul class="liste">' + items + '<li><a class="btn sec" href="#/avance" data-action="dlg-fermer-nav">Fonctions avancées</a></li></ul></nav>' });
  });
  UI.action("dlg-fermer-nav", function (el) { var h = el.getAttribute("href"); UI.fermerDialogue(true); location.hash = h; });
  function pied() { return ""; }
  var dernierHash = null;
  function rendu() {
    var c = courant(), vis = ordre(), principal = vis.slice(0, 3);
    UI.$("#entete").innerHTML = entete();
    var nav = '<nav class="rubriques" aria-label="Rubriques"><ul>' + vis.map(function (k) { return '<li><a href="#/' + k + '"' + (k === c ? ' aria-current="page"' : "") + ">" + nomR(k) + (k === "equipe" ? "<span class=\"sr-only\"> : membres et rôles, journal de sécurité</span>" : "") + "</a></li>"; }).join("") + '<li><a href="#/avance"' + (c === "avance" ? ' aria-current="page"' : "") + ">Fonctions avancées</a></li></ul></nav>";
    var bas = '<nav class="admin-mobile-nav" aria-label="Navigation principale">' + principal.map(function (k) { return '<a href="#/' + k + '"' + (k === c ? ' aria-current="page"' : "") + ">" + nomR(k) + "</a>"; }).join("") + '<button type="button" data-action="plus">Plus</button></nav>';
    UI.$("#vue").outerHTML = '<div class="admin">' + nav + '<main id="vue">' + vue() + "</main></div>" + bas;
    var sz = UI.$("#sim-zone"), ouvert = sz.firstChild && sz.firstChild.open; sz.innerHTML = UI.sim(""); if (ouvert) { sz.firstChild.open = true; }
    if (location.hash !== dernierHash) { var premier = dernierHash === null; dernierHash = location.hash; UI.focusTitre(premier); window.scrollTo(0, 0); }
  }
  UI._rendu = function () {
    var coque = UI.$(".coque"), admin = UI.$(".admin"), bas = UI.$(".admin-mobile-nav");
    if (admin) { var m = document.createElement("main"); m.id = "vue"; coque.insertBefore(m, admin); admin.remove(); if (bas) { bas.remove(); } }
    rendu();
  };
  window.addEventListener("hashchange", UI._rendu);
  if (document.readyState !== "loading") { UI._rendu(); } else { document.addEventListener("DOMContentLoaded", UI._rendu); }
  document.getElementById("pied").innerHTML = pied();
})();
