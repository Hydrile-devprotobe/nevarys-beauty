/* NÉVARYS BEAUTY — LOT 01 phase D — expérience BEAUTY (client) : PP1, PP2, PP8, PP9 sur le moteur simulé. */
(function () {
  "use strict";
  var NX = window.NX, UI = window.UI, esc = UI.esc, P = UI.params();
  var ACC = (P.acc || "c1").toLowerCase(), FORM = (P.form || "a").toLowerCase();
  var attribution = null;
  var brouillon = { prenom: "", nom: "", tel: "", ville: "Douala", villeAutre: "", quartier: "", varianteId: null, qte: 1 };
  try { var bs = JSON.parse(sessionStorage.getItem("nx-brouillon") || "null"); if (bs) { brouillon = Object.assign(brouillon, bs); } } catch (e) { /* ignoré */ }
  function garder() { try { sessionStorage.setItem("nx-brouillon", JSON.stringify(brouillon)); } catch (e) { /* ignoré */ } }
  var erreurs = {}, cle = null, envoi = false, alerteForm = "";
  var M = window.NXM = { t0: performance.now(), clics: 0, touches: 0, defil: 0, erreurs: 0, parcours: [] };

  /* Attribution affiliée et canal d'entrée : deux informations distinctes, conservées pendant la visite */
  (function () {
    var s = null; try { s = JSON.parse(sessionStorage.getItem("nx-attr") || "null"); } catch (e) { s = null; }
    if (P.ref && NX.affilie(P.ref)) { s = { ref: NX.affilie(P.ref).code, canal: P.canal || (s && s.canal) || "" }; try { sessionStorage.setItem("nx-attr", JSON.stringify(s)); } catch (e) { /* ignoré */ } }
    attribution = s;
  })();
  function origine() {
    var c = attribution && attribution.canal;
    if (c === "whatsapp") { return "WhatsApp"; }
    if (c === "telephone") { return "Téléphone"; }
    return attribution ? "Affilié" : "Direct";
  }
  document.addEventListener("click", function () { M.clics += 1; }, true);
  document.addEventListener("keydown", function () { M.touches += 1; }, true);
  window.addEventListener("scroll", function () { M.defil += 1; }, { passive: true });

  function contact() {
    var p = NX.db.params, b = "";
    if (p.numeroAppel) { b += '<button type="button" class="btn sec" data-action="contact-sim" data-type="appel">Nous appeler</button>'; }
    if (p.numeroWhatsApp) { b += '<button type="button" class="btn sec" data-action="contact-sim" data-type="whatsapp">Écrire sur WhatsApp</button>'; }
    return b || '<p class="petit">Contact par téléphone indisponible pour le moment : utilisez « Retrouver ma réservation » ou revenez plus tard.</p>';
  }
  UI.action("contact-sim", function (el) {
    var p = NX.db.params, t = el.getAttribute("data-type");
    UI.dialogue({ titre: t === "appel" ? "Appel simulé" : "WhatsApp simulé", html: '<p>Prototype : aucun appel ni message n’est lancé. Numéro configuré (fictif) : <b>' + esc(t === "appel" ? p.numeroAppel : p.numeroWhatsApp) + '</b></p><button type="button" class="btn" data-action="dlg-fermer">Compris</button>' });
  });

  function pied() {
    return '<footer class="pied"><ul><li><a href="#/aide">Aide</a></li><li><a href="#/a-propos">À propos</a></li><li><a href="#/mentions">Mentions légales</a></li><li><a href="#/retrouver">Retrouver ma réservation</a></li></ul><div class="rang">' + contact() + '</div><p class="petit">Horaires : lun–sam 8 h–19 h, heure de Douala. © NÉVARYS BEAUTY — prototype fictif.</p></footer>';
  }
  function prixDe(p) { return p.variantes[0].prix; }
  function carteProduit(p) {
    var d = NX.dispo(p);
    return '<div class="carte-p">' + UI.img(p.nom) + '<a class="nom" href="#/produit/' + p.id + '">' + esc(p.nom) + '</a><span class="prix">' + (p.variantes.length > 1 ? "À partir de " : "") + NX.fcfa(prixDe(p)) + "</span>" +
      (d > 0 ? '<a class="btn" href="#/produit/' + p.id + '" aria-label="Réserver ' + esc(p.nom) + '">Réserver</a>' : '<span class="badge">Épuisé pour le moment</span>') + "</div>";
  }
  function publies() { return NX.db.produits.filter(function (p) { return p.statut === "publié"; }); }

  /* —— Accueils C1 à C4 (aucun choix définitif) —— */
  function accueil() {
    var ps = publies(), vedette = ps[0];
    var grille = '<div class="grille-produits">' + ps.map(carteProduit).join("") + "</div>";
    if (ACC === "c2") {
      return '<h1>Parfums et soins</h1><p>Choisissez, réservez, nous vous rappelons.</p>' + grille;
    }
    if (ACC === "c3") {
      return '<h1>Réservez. Nous vous rappelons.</h1><ol class="etapes"><li>Choisissez un produit et laissez vos coordonnées.</li><li>Nous vous rappelons pour confirmer.</li><li>Aucun paiement n’est demandé à la réservation ; les modalités de paiement vous sont expliquées lors du rappel.</li></ol><a class="btn" href="#/produit/' + vedette.id + '">Réserver un parfum</a><h2 class="t">Nos produits</h2>' + grille;
    }
    if (ACC === "c4") {
      return '<h1>Parfums et soins</h1><ul class="rassurance" aria-label="En bref"><li>Réservation gratuite, sans paiement</li><li>Sans compte</li><li>Nous vous rappelons pour confirmer</li></ul>' + grille;
    }
    return '<div class="hero"><div>' + UI.img(vedette.nom) + '</div><div><span class="surtitre">Sélection du moment</span><h1>' + esc(vedette.nom) + '</h1><p>Réservez sans payer, sans compte. Nous vous rappelons.</p><a class="btn" href="#/produit/' + vedette.id + '">Réserver ce parfum</a></div></div><h2 class="t">Aussi disponible</h2><div class="grille-produits">' + ps.slice(1).map(carteProduit).join("") + "</div>";
  }

  /* —— Formulaire (A intégré, B feuille, C écran dédié) : mêmes champs, mêmes règles —— */
  function formulaire(p, ou) {
    var v = brouillon, vs = p.variantes;
    if (!v.varianteId || !vs.some(function (x) { return x.id === v.varianteId; })) { v.varianteId = vs[0].id; }
    var va = vs.filter(function (x) { return x.id === v.varianteId; })[0], tot = va.prix * v.qte, id = "f" + ou;
    var ids = { prenom: id + "-prenom", nom: id + "-nom", tel: id + "-tel", ville: id + "-ville-douala", quartier: id + "-quartier" };
    var h = '<form data-submit="reserver" data-input="saisie" novalidate data-prod="' + p.id + '" data-ou="' + ou + '">' + UI.resumeErreurs(erreurs, ids) + alerteForm;
    h += '<div class="info">Réserver sans payer. Aucun compte, aucun panier, aucun e-mail.</div>';
    if (vs.length > 1) { h += UI.options("varianteId", "Format", vs.map(function (x) { return [x.id, x.nom + " — " + NX.fcfa(x.prix)]; }), v.varianteId); }
    h += '<div><span class="petit" id="' + id + '-ql">Quantité</span><div class="stepper" role="group" aria-labelledby="' + id + '-ql"><button type="button" data-action="qte" data-d="-1" aria-label="Diminuer la quantité">−</button><output aria-live="polite">' + v.qte + '</output><button type="button" data-action="qte" data-d="1" aria-label="Augmenter la quantité">+</button></div></div>';
    h += UI.champ({ id: ids.prenom, nom: "prenom", label: "Prénom", valeur: v.prenom, erreur: erreurs.prenom, ac: "given-name" });
    h += UI.champ({ id: ids.nom, nom: "nom", label: "Nom", valeur: v.nom, erreur: erreurs.nom, ac: "family-name" });
    h += UI.champ({ id: ids.tel, nom: "tel", label: "Téléphone", valeur: v.tel, erreur: erreurs.tel, type: "tel", ac: "tel-national", mode: "tel", aide: "Exemple : 6 00 00 00 00" });
    h += UI.options("ville", "Ville", [["Douala", "Douala"], ["Yaoundé", "Yaoundé"], ["Autre", "Autre ville"]], v.ville).replace('name="ville" value="Douala"', 'id="' + ids.ville + '" name="ville" value="Douala"');
    if (v.ville === "Autre") { h += UI.champ({ id: id + "-autre", nom: "villeAutre", label: "Votre ville", valeur: v.villeAutre, aide: "Nous vérifions si nous livrons chez vous." }); }
    h += UI.champ({ id: ids.quartier, nom: "quartier", label: "Quartier", valeur: v.quartier, erreur: erreurs.quartier, ac: "address-level3" });
    h += '<p class="prix">Total estimé hors livraison : ' + NX.fcfa(tot) + "</p>";
    h += '<button type="submit" class="btn"' + (envoi ? ' aria-disabled="true"' : "") + ">" + (envoi ? "Envoi en cours…" : "Réserver") + "</button></form>";
    return h;
  }
  UI.action("qte", function (el) { brouillon.qte = Math.max(1, Math.min(NX.db.params.maxQte, brouillon.qte + parseInt(el.getAttribute("data-d"), 10))); garder(); rafraichirForm(el); });
  UI.action("saisie", function (f, ev) {
    var tg = ev.target; if (tg && tg.name && erreurs[tg.name]) { delete erreurs[tg.name]; tg.removeAttribute("aria-invalid"); var ch = tg.closest(".champ"); if (ch) { ch.classList.remove("erreur"); var me = UI.$(".msg-erreur", ch); if (me) { me.parentNode.removeChild(me); } } }
    var v = UI.valeurs(f); ["prenom", "nom", "tel", "ville", "villeAutre", "quartier", "varianteId"].forEach(function (k) { if (v[k] !== undefined) { brouillon[k] = v[k]; } }); garder();
    if (ev.target.name === "ville" || ev.target.name === "varianteId") { rafraichirForm(f); }
  });
  function rafraichirForm(depuis) {
    var focusNom = document.activeElement && document.activeElement.getAttribute && document.activeElement.getAttribute("name");
    var ou = (depuis.closest("form") || depuis).getAttribute("data-ou");
    var z = ou === "dlg" ? UI.$(".dlg-corps") : UI.$("#zone-form");
    var p = NX.produit((depuis.closest("form") || UI.$("form[data-prod]")).getAttribute("data-prod"));
    if (z) { z.innerHTML = formulaire(p, ou); var re = focusNom && (UI.$('[name="' + focusNom + '"]:checked', z) || UI.$('[name="' + focusNom + '"]', z)); if (re && focusNom !== "qte") { re.focus(); } else { var b = UI.$('[data-action="qte"]', z); if (b && depuis.getAttribute && depuis.getAttribute("data-action") === "qte") { UI.$('[data-d="' + depuis.getAttribute("data-d") + '"]', z).focus(); } } }
  }
  UI.action("reserver", function (f) {
    if (envoi) { return; }
    var v = UI.valeurs(f); brouillon.prenom = v.prenom || ""; brouillon.nom = v.nom || ""; brouillon.tel = v.tel || ""; brouillon.quartier = v.quartier || ""; brouillon.ville = v.ville || "Douala";
    var ville = brouillon.ville === "Autre" ? (brouillon.villeAutre || "").trim() : brouillon.ville;
    var d = { produitId: f.getAttribute("data-prod"), varianteId: brouillon.varianteId, qte: brouillon.qte, prenom: brouillon.prenom, nom: brouillon.nom, tel: brouillon.tel, ville: ville, quartier: brouillon.quartier, origine: origine(), ref: attribution && attribution.ref, cle: cle || (cle = "k" + Date.now() + Math.random().toString(36).slice(2)) };
    erreurs = {}; alerteForm = "";
    var ou = f.getAttribute("data-ou");
    envoi = true; var r = NX.reserver(d); envoi = false;
    if (r.ok) {
      M.parcours.push({ ms: Math.round(performance.now() - M.t0), clics: M.clics, touches: M.touches, defil: M.defil, erreurs: M.erreurs, variante: FORM, accueil: ACC }); M.derniere = M.parcours[M.parcours.length - 1];
      cle = null; var rid = r.reservation.id; brouillon = { prenom: "", nom: "", tel: "", ville: "Douala", villeAutre: "", quartier: "", varianteId: null, qte: 1 }; garder();
      if (UI.dialogueOuvert()) { UI.fermerDialogue(true); }
      location.hash = "#/confirmation/" + rid; return;
    }
    M.erreurs += 1;
    if (r.code === "validation") { erreurs = r.erreurs; }
    else if (r.code === "reseau" || r.code === "reponse_perdue") { alerteForm = '<div class="alerte" role="alert"><b>Erreur : connexion</b>' + esc(r.message) + '<div class="rang"><button type="submit" class="btn sec">Réessayer</button></div></div>'; }
    else { alerteForm = '<div class="alerte" role="alert"><b>Erreur : ' + (r.code === "stock" ? "stock" : "réservation impossible") + "</b>" + esc(r.message) + '<div class="rang"><a class="btn sec" href="#/">Voir d’autres produits</a></div></div>'; }
    var z = ou === "dlg" ? UI.$(".dlg-corps") : UI.$("#zone-form"); var p = NX.produit(d.produitId);
    if (z) { z.innerHTML = formulaire(p, ou); }
    var cible = UI.$("#resume-erreurs") || UI.$("#vue .alerte, .dlg .alerte"); if (cible) { cible.setAttribute("tabindex", "-1"); cible.focus(); }
    UI.annonce("Erreur dans le formulaire de réservation.");
  });

  function fiche(pid) {
    var p = NX.produit(pid); if (!p) { return '<h1>Produit introuvable</h1><a class="btn" href="#/">Retour à l’accueil</a>'; }
    var d = NX.dispo(p), va = p.variantes[0];
    var h = '<a href="#/" class="petit">← Retour aux produits</a><div class="fiche"><div>' + UI.img(p.nom) + '</div><div><h1>' + esc(p.nom) + '</h1><p class="prix">' + (p.variantes.length > 1 ? "À partir de " : "") + NX.fcfa(va.prix) + "</p>";
    if (d <= 0) { return h + '<div class="alerte" role="status"><b>Plus disponible pour le moment</b>Ce produit est épuisé ou entièrement réservé. Revenez bientôt.</div><a class="btn sec" href="#/">Voir d’autres produits</a></div></div>'; }
    if (d === 1) { h += '<p class="petit">Dernier exemplaire.</p>'; }
    if (FORM === "a") { h += '<div id="zone-form">' + formulaire(p, "int") + "</div>"; }
    else if (FORM === "c") { h += '<a class="btn" id="btn-reserver" href="#/reserver/' + p.id + '">Réserver</a><p class="petit">Un écran dédié s’ouvre : sans compte, sans paiement.</p>'; }
    else { h += '<p class="petit">Réserver sans payer, sans compte.</p>'; }
    h += "</div></div>";
    if (FORM === "b") { h += '<div class="barre-fixe" id="barre-reserver"><div class="info-barre"><b>' + esc(p.nom) + '</b><span class="prix">' + NX.fcfa(va.prix) + '</span></div><button type="button" class="btn" data-action="ouvrir-feuille" data-prod="' + p.id + '">Réserver</button></div>'; }
    return h;
  }
  UI.action("ouvrir-feuille", function (el) {
    var p = NX.produit(el.getAttribute("data-prod"));
    erreurs = {}; alerteForm = "";
    UI.dialogue({ titre: "Réserver — " + p.nom, html: formulaire(p, "dlg") });
  });
  function ecranReserver(pid) {
    var p = NX.produit(pid);
    if (!p || p.statut !== "publié") { return '<h1>Produit introuvable</h1><p>Ce produit n’est pas proposé.</p><a class="btn" href="#/">Voir la boutique</a>'; }
    return '<a href="#/produit/' + pid + '" class="petit">← Retour au produit</a><h1>Réserver — ' + esc(p.nom) + '</h1><div id="zone-form">' + formulaire(p, "ded") + "</div>";
  }

  /* —— Confirmation (B09 / B09b), suivi (B10), annulation, récupération —— */
  function lienSuivi(r) { return location.href.split("#")[0].replace(/\?.*$/, "") + "#/suivi/" + r.lien.jeton; }
  function confirmation(rid) {
    var r = NX.resa(rid); if (!r) { return "<h1>Réservation introuvable</h1>"; }
    var p = NX.produit(r.produitId), va = p.variantes.filter(function (x) { return x.id === r.varianteId; })[0];
    var h = '<div class="alerte ok" role="status"><h1>Réservation enregistrée' + (r.horsHoraires ? " hors horaires" : "") + ' ✔</h1><p class="m0">Référence : <b id="ref-resa">' + esc(r.id) + '</b></p><div class="rang"><button type="button" class="btn sec petit-b" data-action="copier" data-texte="' + esc(r.id) + '" aria-label="Copier la référence ' + esc(r.id) + '">Copier la référence</button></div></div>';
    h += '<div class="carte"><b>' + esc(p.nom) + " — " + esc(va.nom) + " × " + r.qte + '</b><span>Total estimé hors livraison : ' + NX.fcfa(r.prixUnit * r.qte) + '</span><span class="petit">Aucun paiement n’a été demandé.</span></div>';
    h += '<div class="carte"><h2 class="t">Et maintenant ?</h2><ol class="petit liste-num">';
    if (r.horsHoraires) { h += "<li>Nous sommes fermés : votre réservation sera traitée à l’ouverture, dans l’ordre d’arrivée. Aucun délai précis n’est garanti.</li><li>Le produit est gardé pour vous <b>au plus tard jusqu’au " + esc(NX.fmt(r.echeance)) + "</b> (limite absolue). Passé ce moment sans rappel, il est remis en vente.</li>"; }
    else { h += "<li>Nous vous rappelons pendant nos horaires, dans l’ordre d’arrivée (aucun délai précis n’est garanti).</li><li>Le produit est gardé pour vous jusqu’à <b>" + esc(NX.fmt(r.echeance)) + "</b>, puis remis en vente automatiquement.</li>"; }
    h += "<li>Vous pouvez annuler à tout moment depuis cet appareil.</li></ol></div>";
    h += '<div class="carte"><h2 class="t">Votre lien privé de suivi</h2><span class="petit casse" id="lien-prive">' + esc(lienSuivi(r)) + '</span><div class="rang"><button type="button" class="btn" data-action="copier" data-texte="' + esc(lienSuivi(r)) + '" aria-label="Copier le lien privé de ' + esc(r.id) + '">Copier le lien privé</button><button type="button" class="btn sec" data-action="partager-suivi" data-rid="' + r.id + '">Partager le lien</button><a class="btn sec" href="#/suivi/' + r.lien.jeton + '">Suivre ma réservation</a></div><p class="petit"><b>Attention :</b> ce lien permet de <b>consulter</b> cette réservation. Ne le partagez qu’avec des personnes de confiance. L’annuler demande de passer par l’appareil d’origine ou par une vérification.</p></div>';
    return h + '<div class="rang">' + contact() + "</div>";
  }
  UI.action("copier", function (el) { UI.copier(el.getAttribute("data-texte"), "Copié (simulation du presse-papiers)."); });
  UI.action("partager-suivi", function (el) {
    var r = NX.resa(el.getAttribute("data-rid"));
    UI.dialogue({ titre: "Partager le lien (simulation)", html: '<p>Message préparé, <b>non envoyé</b> :</p><p class="carte casse">Voici ma réservation NÉVARYS : ' + esc(lienSuivi(r)) + '</p><p class="petit">Ce lien permet de consulter, pas d’annuler depuis un autre appareil.</p><button type="button" class="btn" data-action="dlg-fermer">Fermer</button>' });
  });
  var FRISE = ["Reçue", "Confirmée", "En préparation", "En livraison", "Livrée"];
  function suivi(jet) {
    var v = NX.vueSuivi(jet);
    if (!v.ok) { return '<h1>' + (v.code === "expire" ? "Lien expiré" : v.code === "revoque" ? "Lien désactivé" : "Lien invalide") + '</h1><div class="alerte" role="status"><b>' + esc(v.message) + '</b></div><a class="btn" href="#/retrouver">Retrouver ma réservation</a>'; }
    var h = '<h1>Réservation ' + esc(v.id) + "</h1>";
    if (v.etat === "Expirée" || v.etat === "Annulée") {
      h += '<div class="alerte" role="status"><b>' + v.etat + "</b>" + (v.etat === "Expirée" ? "Le délai de garde est dépassé : le produit a été remis en vente. Vous pouvez réserver à nouveau." : "Cette réservation est annulée. Le produit est de nouveau disponible.") + "</div>";
    } else {
      h += '<ol class="frise" aria-label="Avancement">' + FRISE.map(function (e) { return "<li" + (e === v.etat ? ' aria-current="step"' : "") + ">" + e + (e === v.etat ? '<span class="petit"> (étape actuelle)</span>' : "") + "</li>"; }).join("") + "</ol>";
    }
    h += '<div class="carte"><b>' + esc(v.produit) + " × " + v.qte + "</b><span>Total estimé hors livraison : " + NX.fcfa(v.total) + "</span>" + (v.etat === "Reçue" ? '<span class="petit">Gardé pour vous jusqu’à ' + esc(NX.fmt(v.echeance)) + ".</span>" : "") + "</div>";
    if (v.verification === "en attente") { h += '<div class="alerte" role="status"><b>Demande de vérification reçue</b>Nous vous appelons au numéro enregistré pour confirmer l’annulation. Les quatre derniers chiffres ne suffisent pas à l’autoriser.</div>'; }
    h += '<div class="rang">';
    if (v.peutAnnuler && v.etat !== "Livrée") { h += '<button type="button" class="btn tert" data-action="annuler-ma" data-jet="' + jet + '" data-rid="' + v.id + '">Annuler ma réservation</button>'; }
    h += '<button type="button" class="btn sec" data-action="partager-suivi" data-rid="' + v.id + '">Partager ce lien</button>';
    if (v.etat === "Expirée" || v.etat === "Annulée") { h += '<a class="btn" href="#/">Réserver à nouveau</a>'; }
    h += "</div><p class=\"petit\">Vous consultez ce lien : l’annulation n’est possible directement que depuis l’appareil qui a fait la réservation.</p>" + '<div class="rang">' + contact() + "</div>";
    return h;
  }
  UI.action("annuler-ma", function (el) {
    var jet = el.getAttribute("data-jet"), rid = el.getAttribute("data-rid");
    UI.dialogue({ titre: "Annuler cette réservation ?", html: '<p>Le produit sera remis en vente. Cette action ne coûte rien.</p><div id="zone-annul"></div><div class="rang"><button type="button" class="btn" data-action="annuler-ok" data-jet="' + jet + '" data-rid="' + rid + '">Oui, annuler</button><button type="button" class="btn sec" data-action="dlg-fermer">Non, garder</button></div>' });
  });
  UI.action("annuler-ok", function (el) {
    var r = NX.annulerClient(el.getAttribute("data-rid"), el.getAttribute("data-jet"));
    if (r.ok) { UI.fermerDialogue(true); UI.toast("Réservation annulée."); UI.rendu(); return; }
    var z = UI.$("#zone-annul");
    if (r.code === "verification_requise") { z.innerHTML = '<div class="alerte" role="alert"><b>Vérification nécessaire</b>' + esc(r.message) + '<div class="rang"><button type="button" class="btn sec" data-action="demander-verif" data-jet="' + el.getAttribute("data-jet") + '" data-rid="' + el.getAttribute("data-rid") + '">Demander une vérification par appel</button></div></div>'; }
    else { z.innerHTML = '<div class="alerte" role="alert"><b>Erreur</b>' + esc(r.message) + "</div>"; }
    var a = UI.$("#zone-annul .alerte"); if (a) { a.setAttribute("tabindex", "-1"); a.focus(); }
  });
  UI.action("demander-verif", function (el) { NX.demanderVerification(el.getAttribute("data-rid"), el.getAttribute("data-jet"), "appel"); UI.fermerDialogue(true); UI.toast("Demande enregistrée : nous vous appelons."); UI.rendu(); });
  function retrouver(msg) {
    return '<h1>Retrouver ma réservation</h1><p>Indiquez le numéro utilisé pour réserver. Pour votre sécurité, aucune information n’est affichée ici : notre équipe vous rappelle au numéro enregistré.</p><form data-submit="retrouver" novalidate>' + UI.champ({ id: "rt-tel", nom: "tel", label: "Téléphone", type: "tel", ac: "tel-national", mode: "tel" }) + '<button type="submit" class="btn">Demander un rappel</button></form>' + (msg ? '<div class="alerte ok" role="status" tabindex="-1" id="rt-msg">' + esc(msg) + "</div>" : "");
  }
  var msgRetrouver = "";
  UI.action("retrouver", function (f) { var r = NX.retrouver(UI.valeurs(f).tel); msgRetrouver = r.message; UI.rendu(); var m = UI.$("#rt-msg"); if (m) { m.focus(); } });

  function statique(t, corps) { return "<h1>" + t + "</h1><p>" + corps + "</p><p class=\"petit\">Texte provisoire : contenu à rédiger et à faire valider (juridique pour les mentions).</p>"; }

  /* —— Routage —— */
  function vue() {
    var h = location.hash.replace(/^#\/?/, "").split("/");
    switch (h[0]) {
      case "produit": return fiche(h[1]);
      case "reserver": return ecranReserver(h[1]);
      case "confirmation": return confirmation(h[1]);
      case "suivi": return suivi(h[1]);
      case "retrouver": return retrouver(msgRetrouver);
      case "aide": return statique("Aide", "Réserver : choisissez un produit, indiquez vos coordonnées, nous vous rappelons pour confirmer.");
      case "a-propos": return statique("À propos", "NÉVARYS BEAUTY — parfums et soins.");
      case "mentions": return statique("Mentions légales", "Informations légales de l’éditeur.");
      default: return accueil();
    }
  }
  function entete() {
    return '<header class="entete-app"><a class="logo" href="#/"><img src="../../../../static/img/nevarys-beauty-ivoire.svg" alt="NÉVARYS BEAUTY — accueil" width="109" height="30"></a><nav aria-label="Navigation principale"><a href="#/">Boutique</a><a href="#/retrouver">Ma réservation</a></nav></header>';
  }
  var dernierHash = null;
  function rendu() {
    var cible = UI.$("#vue"); cible.innerHTML = vue();
    UI.$("#entete").innerHTML = entete(); UI.$("#pied").innerHTML = pied();
    var sz = UI.$("#sim-zone"), ouvert = sz.firstChild && sz.firstChild.open; sz.innerHTML = UI.sim(selecteurVariantes() + mesure()); if (ouvert) { sz.firstChild.open = true; }
    if (location.hash !== dernierHash) { var premier = dernierHash === null; dernierHash = location.hash; erreurs = {}; alerteForm = ""; UI.focusTitre(premier); window.scrollTo(0, 0); if (/^#\/(confirmation|suivi)/.test(location.hash)) { UI.annonce(UI.$("#vue h1").textContent); } }
  }
  function selecteurVariantes() {
    function lien(k, v, t, cur) { var q = new URLSearchParams(location.search); q.set(k, v); return '<a href="?' + q.toString() + location.hash + '"' + (cur ? ' aria-current="true"' : "") + ">" + t + "</a>"; }
    return '<p class="petit">Variantes à comparer (aucun choix définitif).</p><div class="liens-banc" role="group" aria-label="Accueil">' + ["c1", "c2", "c3", "c4"].map(function (c) { return lien("acc", c, "Accueil " + c.toUpperCase(), ACC === c); }).join("") + '</div><div class="liens-banc" role="group" aria-label="Formulaire">' + [["a", "A intégré"], ["b", "B bouton persistant + feuille"], ["c", "C écran dédié"]].map(function (c) { return lien("form", c[0], "Formulaire " + c[1], FORM === c[0]); }).join("") + '</div><p class="petit">Liens affiliés : ajoutez <code>?ref=AMINATA</code> et <code>&amp;canal=whatsapp</code>. Attribution actuelle : ' + esc(attribution ? attribution.ref + (attribution.canal ? " via " + attribution.canal : "") : "aucune") + ".</p>";
  }
  function mesure() { return '<p class="mesure" id="mesure">Mesure du parcours (outil de test, local) : ' + (M.derniere ? M.derniere.ms + " ms, " + M.derniere.clics + " clics, " + M.derniere.touches + " touches, " + M.derniere.defil + " défilements, " + M.derniere.erreurs + " erreur(s)" : "aucune réservation terminée") + ".</p>"; }
  UI._rendu = rendu;
  window.addEventListener("hashchange", rendu);
  document.addEventListener("DOMContentLoaded", rendu);
  if (document.readyState !== "loading") { rendu(); }
})();
