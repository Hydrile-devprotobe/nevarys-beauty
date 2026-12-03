/* NÉVARYS BEAUTY — LOT 01 phase D — moteur SIMULÉ commun aux quatre expériences.
   Données fictives, stockées dans localStorage du navigateur de test. Aucun appel réseau, aucun envoi, aucune donnée réelle.
   Les règles chiffrées (délais, plafonds, taux) sont des PARAMÈTRES DE DÉMONSTRATION, non décidés (LOT 02, 04, 05). */
(function () {
  "use strict";
  var CLE = "nx-proto-db-v1";
  var CLE_APPAREIL = "nx-proto-appareil-v1";
  var H = 3600000, J = 24 * H, DOUALA = H; // Africa/Douala = UTC+1, sans heure d'été

  function neuf() {
    return {
      t: Date.UTC(2026, 11, 7, 9, 0), // lundi 7 décembre 2026, 10 h 00 à Douala
      seq: 100,
      params: {
        detentionH: 4, plafondAbsoluH: 24, tentativesRappel: 3, maxActivesParNumero: 3, objectifRappelMin: 30,
        maxQte: 2, ouverture: 8, fermeture: 19, joursOuverts: [1, 2, 3, 4, 5, 6],
        numeroAppel: "", numeroWhatsApp: "", modeAchat: "reservation",
        tauxDemo: 10, doubleValidation: false, petiteEquipe: false, lienConsultationJours: 7
      },
      sim: { reseau: "ok", reponsePerdue: false, prestataire: "ok" },
      produits: [
        { id: "kaly", nom: "Eau de parfum « Kaly »", cat: "Parfums", statut: "publié", stock: 5, variantes: [
          { id: "50", nom: "50 ml", prix: 15000 }, { id: "100", nom: "100 ml", prix: 24000 }] },
        { id: "nuit", nom: "Brume « Nuit d'or »", cat: "Soins", statut: "publié", stock: 1, variantes: [{ id: "100", nom: "100 ml", prix: 9000 }] },
        { id: "soie", nom: "Huile « Soie »", cat: "Soins", statut: "publié", stock: 0, variantes: [{ id: "50", nom: "50 ml", prix: 12000 }] }
      ],
      reservations: [], commandes: [], commissions: [], retraits: [], journal: [], taches: [], recuperations: [],
      affilies: [
        { id: "A-017", nom: "Aminata (fictive)", code: "AMINATA", suspendu: false },
        { id: "A-021", nom: "Brice (fictif)", code: "BRICE", suspendu: false }
      ],
      utilisateurs: [
        { id: "u-awa", nom: "Awa (administratrice)", role: "admin" },
        { id: "u-kevin", nom: "Kévin (agent)", role: "agent" },
        { id: "u-nadia", nom: "Nadia (catalogue)", role: "catalogue" },
        { id: "u-samuel", nom: "Samuel (finance)", role: "finance" },
        { id: "u-rita", nom: "Rita (rapprochement)", role: "rapprochement" }
      ]
    };
  }

  var db = null;
  function charger() {
    try { var s = localStorage.getItem(CLE); db = s ? JSON.parse(s) : neuf(); derniereRev = db.rev || 0; } catch (e) { db = neuf(); }
    return db;
  }
  var derniereRev = 0;
  function sauver() { try { db.rev = (db.rev || 0) + 1; derniereRev = db.rev; localStorage.setItem(CLE, JSON.stringify(db)); } catch (e) { /* stockage indisponible : mode mémoire */ } }
  function reinit() { db = neuf(); sauver(); try { sessionStorage.removeItem(CLE_APPAREIL); } catch (e) { /* ignoré */ } return db; }

  function appareil() { try { return JSON.parse(sessionStorage.getItem(CLE_APPAREIL) || "{}"); } catch (e) { return {}; } }
  function majAppareil(o) { try { sessionStorage.setItem(CLE_APPAREIL, JSON.stringify(o)); } catch (e) { /* ignoré */ } }

  function id(prefixe) { db.seq += 1; return prefixe + "-" + db.seq.toString(36).toUpperCase() + Math.floor((db.seq * 7919) % 97).toString(36).toUpperCase(); }
  function jeton() { /* aléatoire cryptographique du navigateur ; côté serveur : CSPRNG + stockage haché (LOT 02) */
    var o = new Uint8Array(16); window.crypto.getRandomValues(o); var s = ""; for (var i = 0; i < o.length; i++) { s += (o[i] + 256).toString(16).slice(1); } return s;
  }
  function rafraichir() { try { var x = localStorage.getItem(CLE); if (x) { var o = JSON.parse(x); if ((o.rev || 0) !== derniereRev) { db = o; derniereRev = o.rev || 0; } } } catch (e) { /* mémoire */ } }
  function trace(qui, action, objet, detail) { db.journal.unshift({ t: db.t, qui: qui, action: action, objet: objet || "", detail: detail || "" }); }

  /* ——— Temps simulé (Africa/Douala) ——— */
  function local(t) { return new Date(t + DOUALA); }
  function ouvertA(t) { var d = local(t); return db.params.joursOuverts.indexOf(d.getUTCDay()) >= 0 && d.getUTCHours() >= db.params.ouverture && d.getUTCHours() < db.params.fermeture; }
  function prochaineOuverture(t) {
    var x = t; for (var i = 0; i < 24 * 8; i++) { if (ouvertA(x) && !ouvertA(x - H)) { return x; } x += H; if (ouvertA(t)) { return t; } }
    return t;
  }
  var JOURS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
  function fmt(t) { var d = local(t); function z(n) { return (n < 10 ? "0" : "") + n; } return JOURS[d.getUTCDay()] + " " + d.getUTCDate() + "/" + z(d.getUTCMonth() + 1) + " à " + d.getUTCHours() + " h " + z(d.getUTCMinutes()); }
  function fcfa(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " FCFA"; }

  /* ——— Accès ——— */
  function produit(pid) { return db.produits.filter(function (p) { return p.id === pid; })[0]; }
  function reserve(p) { return db.reservations.filter(function (r) { return r.produitId === p.id && actif(r); }).reduce(function (s, r) { return s + r.qte; }, 0) + db.commandes.filter(function (c) { return c.produitId === p.id && c.stockEngage && c.etat !== "annulée"; }).reduce(function (s, c) { return s + c.qte; }, 0); }
  function dispo(p) { return p.stock - reserve(p); }
  function actif(r) { return r.etat === "reçue" || r.etat === "rappelée"; }
  function resa(rid) { return db.reservations.filter(function (r) { return r.id === rid; })[0]; }
  function commande(cid) { return db.commandes.filter(function (c) { return c.id === cid; })[0]; }
  function user(uid) { return db.utilisateurs.filter(function (u) { return u.id === uid; })[0]; }
  function affilie(a) { return db.affilies.filter(function (x) { return x.id === a || x.code === a; })[0]; }

  var DROITS = {
    admin: ["accueil", "produits", "commandes", "finance", "affilies", "equipe", "parametres", "rappeler", "confirmer", "assistee", "annuler", "stock", "prix", "valider_commission", "approuver", "traiter", "rapprocher", "attribuer", "revoquer", "securite"],
    agent: ["accueil", "commandes", "affilies_lecture", "rappeler", "confirmer", "assistee", "annuler", "revoquer"],
    catalogue: ["accueil", "produits", "stock", "prix"],
    finance: ["accueil", "finance", "commandes_lecture", "affilies", "valider_commission", "approuver", "traiter"],
    rapprochement: ["accueil", "finance", "rapprocher"]
  };
  function peut(u, action) { var x = typeof u === "string" ? user(u) : u; return !!x && DROITS[x.role].indexOf(action) >= 0; }
  var RUBRIQUES = [
    ["accueil", "Accueil"], ["produits", "Produits et stocks"], ["commandes", "Commandes et clients"], ["finance", "Finance"],
    ["affilies", "Affiliés"], ["equipe", "Équipe"], ["parametres", "Paramètres"]
  ];
  function rubriquesVisibles(u) { return RUBRIQUES.filter(function (r) { return peut(u, r[0]) || (r[0] === "commandes" && peut(u, "commandes_lecture")) || (r[0] === "affilies" && peut(u, "affilies_lecture")); }); }

  /* ——— Validation et réservation (PP1, PP8, PP9) ——— */
  function normTel(t) { return String(t || "").replace(/[\s.\-()]/g, "").replace(/^\+?237/, ""); }
  function valider(d) {
    var e = {};
    if (!String(d.prenom || "").trim()) { e.prenom = "Indiquez votre prénom."; }
    if (!String(d.nom || "").trim()) { e.nom = "Indiquez votre nom."; }
    if (!/^[62]\d{8}$|^2\d{7}$/.test(normTel(d.tel))) { e.tel = "Indiquez un numéro camerounais valide, par exemple 6 00 00 00 00."; }
    if (!String(d.ville || "").trim()) { e.ville = "Choisissez votre ville."; }
    if (!String(d.quartier || "").trim()) { e.quartier = "Indiquez votre quartier."; }
    return e;
  }
  function echeance(t) {
    var base = t, p = db.params;
    if (!ouvertA(t)) { base = prochaineOuverture(t); }
    var normale = base + p.detentionH * H, plafond = t + p.plafondAbsoluH * H;
    return Math.min(normale, plafond);
  }
  function reserver(d) {
    rafraichir();
    var p = db.params;
    if (d.cle) { var ex = db.reservations.filter(function (r) { return r.cle === d.cle; })[0]; if (ex) { return { ok: true, reservation: ex, rejouee: true }; } }
    if (db.sim.reseau === "coupe") { return { ok: false, code: "reseau", message: "Connexion interrompue. Vos informations sont conservées : réessayez." }; }
    var err = valider(d);
    if (Object.keys(err).length) { return { ok: false, code: "validation", erreurs: err }; }
    var pr = produit(d.produitId), va = pr && pr.variantes.filter(function (v) { return v.id === d.varianteId; })[0];
    if (!pr || !va || pr.statut !== "publié") { return { ok: false, code: "indisponible", message: "Ce produit n'est plus proposé." }; }
    var qte = parseInt(d.qte, 10) || 1;
    if (qte < 1 || qte > p.maxQte) { return { ok: false, code: "quantite", message: "Quantité limitée à " + p.maxQte + " par réservation." }; }
    var af = d.ref ? affilie(String(d.ref).toUpperCase()) : null; d.ref = af ? af.code : null;
    var tel = normTel(d.tel);
    var actives = db.reservations.filter(function (r) { var c = r.commandeId && commande(r.commandeId); return normTel(r.client.tel) === tel && (actif(r) || (r.etat === "confirmée" && c && c.etat !== "annulée" && c.livraison !== "livrée")); }).length;
    if (actives >= p.maxActivesParNumero) { return { ok: false, code: "plafond_numero", message: "Vous avez déjà plusieurs réservations en cours avec ce numéro. Contactez-nous pour en ajouter." }; }
    if (dispo(pr) < qte) { return { ok: false, code: "stock", message: dispo(pr) <= 0 ? "Ce produit n'est plus disponible pour le moment." : "Il ne reste que " + dispo(pr) + " exemplaire(s).", disponible: dispo(pr) }; }
    var r = {
      id: id("RSV"), cle: d.cle || null, produitId: pr.id, varianteId: va.id, qte: qte, prixUnit: va.prix,
      client: { prenom: d.prenom.trim(), nom: d.nom.trim(), tel: tel, ville: d.ville, quartier: d.quartier.trim() },
      origine: d.origine || "Direct", attribution: d.ref || null, saisie: d.agent ? "assistée" : "client", agent: d.agent || null,
      etat: "reçue", creeA: db.t, horsHoraires: !ouvertA(db.t), echeance: echeance(db.t), tentatives: 0,
      lien: { jeton: jeton(), exp: db.t + p.lienConsultationJours * J, revoque: false }, jetonAnnulation: jeton(),
      verification: null, verrou: null, commandeId: null, histoire: [{ t: db.t, e: "Réservation reçue" }]
    };
    db.reservations.push(r);
    trace(d.agent || "client", "réservation", r.id, "origine " + r.origine + (r.attribution ? ", attribution " + r.attribution : ""));
    if (!d.agent) { var a = appareil(); a[r.id] = r.jetonAnnulation; majAppareil(a); }
    sauver();
    if (db.sim.reponsePerdue) { db.sim.reponsePerdue = false; sauver(); return { ok: false, code: "reponse_perdue", message: "Connexion interrompue pendant l'envoi. Réessayez : votre réservation ne sera pas doublée." }; }
    return { ok: true, reservation: r };
  }

  /* ——— Temps : expiration, libération du stock ——— */
  function avancer(minutes) {
    db.t += minutes * 60000;
    db.reservations.forEach(function (r) {
      if (actif(r) && r.echeance <= db.t) { r.etat = "expirée"; r.histoire.push({ t: db.t, e: "Expirée : produit remis en vente" }); trace("système", "expiration", r.id, ""); }
    });
    sauver();
  }

  /* ——— Suivi public (PP2, PP9) : états publics en langage simple ——— */
  function etatPublic(r) {
    var c = r.commandeId && commande(r.commandeId);
    if (r.etat === "annulée") { return "Annulée"; }
    if (r.etat === "expirée") { return "Expirée"; }
    if (c) {
      if (c.etat === "annulée") { return "Annulée"; }
      if (c.livraison === "livrée") { return "Livrée"; }
      if (c.livraison === "remise au livreur") { return "En livraison"; }
      if (c.etat === "en préparation") { return "En préparation"; }
      return "Confirmée";
    }
    return r.etat === "confirmée" ? "Confirmée" : "Reçue";
  }
  function vueSuivi(jet) {
    var r = db.reservations.filter(function (x) { return x.lien.jeton === jet; })[0];
    if (!r) { return { ok: false, code: "inconnu", message: "Ce lien n'est pas valide." }; }
    if (r.lien.revoque) { return { ok: false, code: "revoque", message: "Ce lien a été désactivé. Contactez-nous pour en obtenir un nouveau." }; }
    if (r.lien.exp <= db.t) { return { ok: false, code: "expire", message: "Ce lien a expiré. Utilisez « Retrouver ma réservation »." }; }
    var pr = produit(r.produitId), va = pr.variantes.filter(function (v) { return v.id === r.varianteId; })[0];
    return { ok: true, id: r.id, etat: etatPublic(r), produit: pr.nom + " — " + va.nom, qte: r.qte, total: r.prixUnit * r.qte, echeance: r.echeance, prenom: r.client.prenom, verification: r.verification && r.verification.etat, peutAnnuler: actif(r) || r.etat === "confirmée" };
  }
  function lienValide(r, jetonLien) { return !!r && r.lien.jeton === jetonLien && !r.lien.revoque && r.lien.exp > db.t; }
  function annulableEnLigne(r) { var c = r.commandeId && commande(r.commandeId); return (actif(r) || r.etat === "confirmée") && (!c || (c.etat === "confirmée" && c.encaissement === "en attente" && !c.livraison)); }
  function annulerClient(rid, jetonLien) {
    rafraichir();
    var r = resa(rid), a = appareil();
    if (!lienValide(r, jetonLien)) { return { ok: false, code: "inconnu", message: "Action impossible." }; }
    if (!annulableEnLigne(r)) { return { ok: false, code: "non_annulable", message: "Cette réservation ne peut plus être annulée en ligne. Contactez-nous." }; }
    if (a[r.id] !== r.jetonAnnulation) { return { ok: false, code: "verification_requise", message: "Pour votre sécurité, l'annulation depuis un autre appareil demande une vérification." }; }
    return annulerInterne(r, "client (appareil d'origine)", "à la demande du client");
  }
  function annulerInterne(r, qui, motif) {
    r.etat = "annulée"; r.histoire.push({ t: db.t, e: "Annulée (" + motif + ")" });
    if (r.commandeId) { var c = commande(r.commandeId); c.etat = "annulée"; c.stockEngage = false; recalc(); }
    trace(qui, "annulation", r.id, motif); sauver(); return { ok: true };
  }
  function demanderVerification(rid, jetonLien, canal) {
    var r = resa(rid);
    if (!lienValide(r, jetonLien)) { return { ok: false, code: "inconnu", message: "Action impossible." }; }
    if (!annulableEnLigne(r)) { return { ok: false, code: "non_annulable", message: "Cette réservation ne peut plus être annulée en ligne. Contactez-nous." }; }
    if (r.verification && r.verification.etat === "en attente") { return { ok: true, deja: true }; }
    r.verification = { etat: "en attente", canal: canal || "appel au numéro enregistré", t: db.t };
    trace("client", "demande de vérification", r.id, "annulation depuis un autre appareil");
    sauver(); return { ok: true };
  }
  function validerVerification(rid, uid, verif) {
    var r = resa(rid);
    if (!peut(uid, "annuler") || !r || !r.verification) { return { ok: false, code: "interdit", message: "Action non autorisée." }; }
    if (!annulableEnLigne(r)) { return { ok: false, code: "non_annulable", message: "Cette réservation ne peut plus être annulée en ligne." }; }
    if (!verif || verif.appelNumeroEnregistre !== true || verif.quatreChiffresSeuls) { return { ok: false, code: "verification_insuffisante", message: "La vérification exige un appel au numéro enregistré ; les quatre derniers chiffres ne suffisent pas." }; }
    r.verification.etat = "validée"; return annulerInterne(r, user(uid).nom, "vérification par appel au numéro enregistré");
  }
  var recup = {};
  function retrouver(tel) {
    var k = normTel(tel), n = (recup[k] = (recup[k] || 0) + 1);
    var neutre = { ok: true, message: "Si une réservation correspond à ce numéro, notre équipe vous rappelle au numéro enregistré. Aucune information n'est affichée ici." };
    if (n > 3) { return { ok: true, limite: true, message: "Trop de demandes pour ce numéro. Réessayez plus tard ou contactez-nous." }; }
    if (/^[62]\d{8}$/.test(k)) { db.recuperations.unshift({ t: db.t, tel: k }); trace("client", "récupération demandée", "", "aucune donnée exposée"); sauver(); }
    return neutre;
  }
  function revoquerLien(rid, uid) {
    var r = resa(rid); if (!peut(uid, "revoquer") || !r) { return { ok: false, message: "Action non autorisée." }; }
    r.lien = { jeton: jeton(), exp: db.t + db.params.lienConsultationJours * J, revoque: false };
    trace(user(uid).nom, "lien de consultation renouvelé", r.id, "ancien lien invalidé"); sauver(); return { ok: true, jeton: r.lien.jeton };
  }

  /* ——— Équipe (PP3, PP4, PP8) ——— */
  function verrouiller(rid, uid) { var r = resa(rid); if (r.verrou && r.verrou.par !== uid && r.verrou.exp > db.t) { return false; } r.verrou = { par: uid, exp: db.t + 5 * 60000 }; return true; }
  function rappeler(rid, uid, joint) {
    var r = resa(rid); if (!peut(uid, "rappeler") || !r) { return { ok: false, message: "Action non autorisée." }; }
    if (!actif(r)) { return { ok: false, code: "etat", message: "Cette réservation n'est plus à rappeler (" + r.etat + ")." }; }
    if (!verrouiller(rid, uid)) { return { ok: false, code: "conflit", message: "Un collègue traite déjà cette réservation. Rechargez avant d'agir." }; }
    r.tentatives += 1; r.etat = joint ? "rappelée" : r.etat;
    r.histoire.push({ t: db.t, e: joint ? "Client joint" : "Tentative sans réponse n°" + r.tentatives });
    trace(user(uid).nom, joint ? "rappel abouti" : "rappel sans réponse", r.id, "tentative " + r.tentatives);
    var limite = !joint && r.tentatives >= db.params.tentativesRappel;
    sauver(); return { ok: true, limite: limite };
  }
  function confirmer(rid, uid, livraison) {
    rafraichir();
    var r = resa(rid); if (!peut(uid, "confirmer") || !r) { return { ok: false, message: "Action non autorisée." }; }
    if (r.etat === "expirée" || r.etat === "annulée") { return { ok: false, code: "etat", message: "Réservation " + r.etat + " : impossible de confirmer." }; }
    if (r.etat === "confirmée") { return { ok: true, commandeId: r.commandeId, deja: true }; }
    if (!verrouiller(rid, uid)) { return { ok: false, code: "conflit", message: "Conflit : un collègue a ouvert cette réservation à l'instant. Rechargez la fiche avant de confirmer." }; }
    var pr = produit(r.produitId);
    if (pr.stock - (reserve(pr) - r.qte) < r.qte) { return { ok: false, code: "stock", message: "Stock insuffisant à la confirmation." }; }
    var c = {
      id: id("CMD"), resaId: r.id, produitId: r.produitId, varianteId: r.varianteId, qte: r.qte, prixUnit: r.prixUnit,
      remises: 0, remboursements: 0, livraisonFrais: Math.max(0, parseInt(livraison, 10) || 0), client: r.client, origine: r.origine, attribution: r.attribution,
      saisiePar: r.agent || uid, confirmePar: uid, etat: "confirmée", livraison: null, encaissement: "en attente", encaisse: 0, stockEngage: true, creeA: db.t
    };
    r.etat = "confirmée"; r.commandeId = c.id; r.histoire.push({ t: db.t, e: "Confirmée avec le client" });
    db.commandes.push(c);
    if (c.attribution) { db.commissions.push({ id: id("COM"), commandeId: c.id, affilieId: affilie(c.attribution).id, validePar: null, annulee: false, ajustement: 0, taux: db.params.tauxDemo }); }
    trace(user(uid).nom, "confirmation", r.id, "commande " + c.id); recalc(); sauver(); return { ok: true, commandeId: c.id };
  }
  function creerCommandeAssistee(d, uid) {
    if (!peut(uid, "assistee")) { return { ok: false, message: "Action non autorisée." }; }
    if (d.refManuelle && !peut(uid, "attribuer")) { return { ok: false, code: "interdit", message: "L'attribution manuelle est réservée aux administrateurs." }; }
    if (d.refManuelle && !String(d.motif || "").trim()) { return { ok: false, code: "motif", message: "Un motif est obligatoire pour une attribution manuelle." }; }
    d.agent = uid; d.origine = d.origine || "Téléphone"; d.ref = d.refManuelle || d.ref || null;
    var x = reserver(d); if (!x.ok) { return x; }
    if (d.refManuelle) { trace(user(uid).nom, "attribution manuelle", x.reservation.id, "motif : " + d.motif); }
    var y = confirmer(x.reservation.id, uid, d.livraison); return y.ok ? { ok: true, reservation: x.reservation, commandeId: y.commandeId } : y;
  }
  function metEnPreparation(cid, uid) { var c = commande(cid); if (!peut(uid, "confirmer") || c.etat !== "confirmée") { return { ok: false, message: "Action impossible." }; } c.etat = "en préparation"; c.livraison = "préparée"; trace(user(uid).nom, "préparation", cid); recalc(); sauver(); return { ok: true }; }
  function livrer(cid, uid, etape) { var c = commande(cid); if (!peut(uid, "confirmer") || !c.livraison) { return { ok: false, message: "Action impossible." }; } c.livraison = etape; trace(user(uid).nom, "livraison : " + etape, cid); recalc(); sauver(); return { ok: true }; }
  function encaisser(cid, uid) { var c = commande(cid); if (!(peut(uid, "valider_commission") || peut(uid, "finance"))) { return { ok: false, message: "Action non autorisée." }; } if (!c || c.etat === "annulée" || c.encaissement !== "en attente") { return { ok: false, message: "Encaissement impossible pour cette commande." }; } c.encaissement = "encaissé"; c.encaisse = baseCommande(c) + c.livraisonFrais; trace(user(uid).nom, "encaissement (simulé)", cid); recalc(); sauver(); return { ok: true }; }

  /* ——— Commission : base nette hors livraison, après remises et remboursements ——— */
  function baseCommande(c) { return Math.max(0, c.prixUnit * c.qte - c.remises - c.remboursements); }
  function montantCommission(co) { var c = commande(co.commandeId); return Math.max(0, Math.round(baseCommande(c) * (co.taux !== undefined ? co.taux : db.params.tauxDemo) / 100)); }
  function conditionsRemplies(co) { var c = commande(co.commandeId); return c.encaissement === "encaissé" && c.livraison === "livrée" && !!co.validePar && c.etat !== "annulée" && !co.annulee; }
  function valideCommission(coid, uid) {
    var co = db.commissions.filter(function (x) { return x.id === coid; })[0], c = co && commande(co.commandeId);
    if (!peut(uid, "valider_commission") || !co) { return { ok: false, message: "Action non autorisée." }; }
    if (c.saisiePar === uid) { return { ok: false, code: "separation", message: "Séparation des tâches : la personne qui a saisi la vente ne peut pas valider sa commission." }; }
    if (co.validePar) { return { ok: false, code: "deja", message: "Cette commission est déjà validée : la validation ne peut pas être remplacée." }; }
    if (c.confirmePar === uid) { return { ok: false, code: "separation", message: "Séparation des tâches : la personne qui a confirmé la vente ne peut pas valider sa commission." }; }
    co.validePar = uid; trace(user(uid).nom, "validation commerciale", coid); recalc(); sauver(); return { ok: true };
  }
  function recalc() {
    db.commissions.forEach(function (co) { var c = commande(co.commandeId); if (c.etat === "annulée" || (c.encaissement === "remboursé" && baseCommande(c) === 0)) { co.annulee = true; } });
    sauver();
  }
  /* Soldes d'un affilié : allocation FIFO du versé et du bloqué sur les commissions (états affichés) */
  function soldes(aid) {
    var cos = db.commissions.filter(function (x) { return x.affilieId === aid; }), rets = db.retraits.filter(function (x) { return x.affilieId === aid; });
    var bloque = rets.filter(function (r) { return ["demandé", "approuvé", "en traitement", "à vérifier"].indexOf(r.etat) >= 0; }).reduce(function (s, r) { return s + r.montant; }, 0);
    var verse = rets.filter(function (r) { return r.etat === "confirmé"; }).reduce(function (s, r) { return s + r.montant; }, 0);
    var lignes = cos.map(function (co) { var m = montantCommission(co); var ok = !co.annulee && conditionsRemplies(co); return { co: co, montant: m, dispo: ok ? m : 0, etat: co.annulee ? "annulée" : ok ? "disponible" : "en attente" }; });
    var rb = bloque, rv = verse;
    lignes.forEach(function (l) { if (l.etat !== "disponible") { return; } var pris = Math.min(rv, l.dispo); rv -= pris; var rest = l.dispo - pris; var pb = Math.min(rb, rest); rb -= pb; if (pris === l.dispo && pris > 0) { l.etat = "versée"; } else if (pb > 0) { l.etat = "bloquée pour retrait"; } else if (pris > 0) { l.etat = "versée (partiel)"; } if (l.co.ajuste) { l.etat = "ajustée"; } });
    var enAttente = lignes.filter(function (l) { return l.etat === "en attente"; }).reduce(function (s, l) { return s + l.montant; }, 0);
    var totalDispo = lignes.reduce(function (s, l) { return s + l.dispo; }, 0);
    return { lignes: lignes, enAttente: enAttente, disponible: Math.max(0, totalDispo - bloque - verse), bloque: bloque, verse: verse, dette: Math.max(0, bloque + verse - totalDispo) };
  }
  function remboursement(cid, montant, uid) {
    var c = commande(cid); if (!peut(uid, "valider_commission") || !c) { return { ok: false, message: "Action non autorisée." }; }
    montant = Number(montant); if (!isFinite(montant) || montant <= 0 || Math.floor(montant) !== montant) { return { ok: false, code: "montant", message: "Montant de remboursement invalide." }; }
    montant = Math.min(montant, baseCommande(c)); c.remboursements += montant; if (baseCommande(c) === 0) { c.encaissement = "remboursé"; }
    db.commissions.filter(function (x) { return x.commandeId === cid; }).forEach(function (co) { if (soldes(co.affilieId).verse > 0) { co.ajuste = true; } });
    trace(user(uid).nom, "remboursement", cid, fcfa(montant)); recalc(); sauver(); return { ok: true };
  }

  /* ——— Retraits d'argent (PP6) ——— */
  function demanderRetrait(aid, montant, requeteId) {
    rafraichir();
    if (requeteId) { var ex = db.retraits.filter(function (r) { return r.requeteId === requeteId; })[0]; if (ex && (ex.affilieId === aid || (affilie(aid) && ex.affilieId === affilie(aid).id))) { return { ok: true, retrait: ex, rejoue: true }; } if (ex) { return { ok: false, code: "requete", message: "Requête invalide." }; } }
    var a = affilie(aid); if (!a) { return { ok: false, code: "affilie", message: "Affilié inconnu." }; } var s = soldes(a.id); montant = parseInt(montant, 10);
    if (a.suspendu) { return { ok: false, code: "suspendu", message: "Votre compte est suspendu : contactez-nous." }; }
    if (db.retraits.some(function (r) { return r.affilieId === a.id && r.etat === "à vérifier"; })) { return { ok: false, code: "a_verifier", message: "Un retrait précédent est en cours de vérification : aucune nouvelle demande pour le moment." }; }
    if (!(montant > 0)) { return { ok: false, code: "montant", message: "Indiquez un montant en FCFA." }; }
    if (montant > s.disponible) { return { ok: false, code: "solde", message: "Montant supérieur au solde disponible (" + fcfa(s.disponible) + ")." }; }
    var r = { id: id("RET"), requeteId: requeteId || null, affilieId: a.id, montant: montant, devise: "XAF", etat: "demandé", creeA: db.t, approuvePar: null, compensation: false, histoire: [{ t: db.t, e: "Demandé" }], numero: "MTN ****0000 (fictif)" };
    db.retraits.unshift(r); trace(a.nom, "demande de retrait", r.id, fcfa(montant) + " bloqués"); sauver(); return { ok: true, retrait: r };
  }
  function retraitCouvert(r) {
    var s = soldes(r.affilieId), total = s.lignes.reduce(function (t, l) { return t + l.dispo; }, 0);
    return total >= s.bloque + s.verse;
  }
  function intervenants(r) {
    var cos = db.commissions.filter(function (x) { return x.affilieId === r.affilieId; }), ids = {};
    cos.forEach(function (co) { if (co.validePar) { ids[co.validePar] = "valideur de la commission"; } var c = commande(co.commandeId); ids[c.saisiePar] = ids[c.saisiePar] || "agent ayant saisi la vente"; });
    return ids;
  }
  function approuver(rid, uid, opts) {
    rafraichir();
    var r = db.retraits.filter(function (x) { return x.id === rid; })[0], u = user(uid);
    if (!peut(uid, "approuver") || !r) { return { ok: false, code: "interdit", message: "Action non autorisée pour votre rôle." }; }
    if (r.etat === "approuvé" && r.attend2 && (r.approbateurs || []).indexOf(uid) < 0) {
      if (!retraitCouvert(r)) { return { ok: false, code: "solde", message: "Le solde disponible ne couvre plus ce retrait." }; }
      r.approbateurs.push(uid); r.attend2 = false; r.histoire.push({ t: db.t, e: "Seconde approbation par une autre personne" }); trace(u.nom, "approbation 2/2", rid); sauver(); return { ok: true };
    }
    if (r.etat !== "demandé") { return { ok: false, code: "etat", message: "Ce retrait est déjà " + r.etat + "." }; }
    if (u.affilieId && u.affilieId === r.affilieId) { return { ok: false, code: "auto", message: "Vous ne pouvez pas approuver votre propre demande." }; }
    var conflit = intervenants(r)[uid];
    if (conflit) {
      if (db.params.petiteEquipe && u.role === "admin" && opts && opts.compensation) { r.compensation = true; trace(u.nom, "contrôle compensatoire", r.id, "approbation avec " + conflit + " : revue a posteriori obligatoire"); }
      else { return { ok: false, code: "separation", message: "Séparation des tâches : vous êtes " + conflit + ". Un autre rôle doit approuver." + (db.params.petiteEquipe ? " (Petite équipe : l'administrateur peut approuver avec contrôle compensatoire.)" : "") }; }
    }
    if (!retraitCouvert(r)) { return { ok: false, code: "solde", message: "Le solde disponible ne couvre plus ce retrait (remboursement ou ajustement) : approbation impossible." }; }
    if (db.params.doubleValidation) { r.etat = "approuvé"; r.approuvePar = uid; r.approbateurs = [uid]; r.attend2 = true; r.histoire.push({ t: db.t, e: "Première approbation (double validation simulée)" }); trace(u.nom, "approbation 1/2", rid); sauver(); return { ok: true, attend2: true }; }
    r.etat = "approuvé"; r.approbateurs = [uid]; r.approuvePar = uid; r.histoire.push({ t: db.t, e: "Approuvé" }); trace(u.nom, "approbation", rid); sauver(); return { ok: true };
  }
  function refuser(rid, uid, motif) {
    var r = db.retraits.filter(function (x) { return x.id === rid; })[0];
    if (!peut(uid, "approuver") || !r || r.etat !== "demandé") { return { ok: false, message: "Action impossible." }; }
    if (!String(motif || "").trim()) { return { ok: false, code: "motif", message: "Un motif est obligatoire." }; }
    r.etat = "refusé"; r.histoire.push({ t: db.t, e: "Refusé : " + motif }); trace(user(uid).nom, "refus", rid, motif); sauver(); return { ok: true };
  }
  function traiter(rid, uid) {
    rafraichir();
    var r = db.retraits.filter(function (x) { return x.id === rid; })[0];
    if (!peut(uid, "traiter") || !r || r.etat !== "approuvé") { return { ok: false, message: "Action impossible : le retrait doit être approuvé." }; }
    if (r.attend2) { return { ok: false, code: "double", message: "Seconde validation requise avant le traitement." }; }
    if (!retraitCouvert(r)) { return { ok: false, code: "solde", message: "Le solde disponible ne couvre plus ce retrait : traitement bloqué, revue nécessaire." }; }
    r.etat = "en traitement"; r.histoire.push({ t: db.t, e: "Envoi au prestataire (simulé)" });
    var res = db.sim.prestataire;
    r.etat = res === "ok" ? "confirmé" : res === "echec" ? "échoué" : "à vérifier";
    r.histoire.push({ t: db.t, e: res === "ok" ? "Confirmé par le prestataire (simulé)" : res === "echec" ? "Échec final confirmé" : "Statut inconnu : à vérifier" });
    trace(user(uid).nom, "traitement", rid, r.etat); sauver(); return { ok: true, etat: r.etat };
  }
  function rapprocher(rid, uid, resolution, piece) {
    var r = db.retraits.filter(function (x) { return x.id === rid; })[0];
    if (!peut(uid, "rapprocher") || !r || r.etat !== "à vérifier") { return { ok: false, message: "Action impossible." }; }
    if (r.approuvePar === uid) { return { ok: false, code: "separation", message: "Le rapprochement doit être fait par une autre personne que l'approbateur." }; }
    if (resolution !== "confirme" && resolution !== "echec") { return { ok: false, code: "resolution", message: "Résolution inconnue : le retrait reste à vérifier." }; }
    if (!String(piece || "").trim()) { return { ok: false, code: "piece", message: "Indiquez la pièce du prestataire (référence du relevé)." }; }
    r.etat = resolution === "confirme" ? "confirmé" : "échoué"; r.histoire.push({ t: db.t, e: "Rapproché : " + r.etat + " (pièce " + piece + ")" });
    trace(user(uid).nom, "rapprochement", rid, r.etat + " / " + piece); sauver(); return { ok: true };
  }

  /* ——— Catalogue (PP7) ——— */
  function majProduit(pid, champs, uid) {
    var p = produit(pid); if (!p) { return { ok: false, message: "Produit introuvable." }; }
    if ((champs.stock !== undefined && !peut(uid, "stock")) || (champs.prix !== undefined && !peut(uid, "prix"))) { return { ok: false, message: "Action non autorisée." }; }
    if (champs.stock !== undefined) { var s = parseInt(champs.stock, 10); if (!(s >= 0)) { return { ok: false, message: "Stock invalide." }; } if (s < reserve(p)) { return { ok: false, code: "sous_reserve", message: "Impossible : " + reserve(p) + " exemplaire(s) sont réservés ou engagés." }; } trace(user(uid).nom, "stock", pid, p.stock + " → " + s); p.stock = s; }
    if (champs.prix !== undefined) { var px = parseInt(champs.prix, 10); if (!(px > 0)) { return { ok: false, message: "Prix invalide." }; } var v = p.variantes[0]; trace(user(uid).nom, "prix", pid, fcfa(v.prix) + " → " + fcfa(px)); v.prix = px; }
    sauver(); return { ok: true };
  }
  function creerProduit(d, uid) {
    if (!peut(uid, "stock")) { return { ok: false, message: "Action non autorisée." }; }
    if (!String(d.nom || "").trim() || !(parseInt(d.prix, 10) > 0)) { return { ok: false, message: "Nom et prix obligatoires." }; }
    var p = { id: "p" + (db.produits.length + 1), nom: d.nom.trim(), cat: d.cat || "Parfums", statut: "brouillon", stock: parseInt(d.stock, 10) || 0, variantes: [{ id: "u", nom: d.format || "Format unique", prix: parseInt(d.prix, 10) }] };
    db.produits.push(p); trace(user(uid).nom, "produit créé (brouillon)", p.id); sauver(); return { ok: true, produit: p };
  }
  function publier(pid, uid) { var p = produit(pid); if (!peut(uid, "stock") || !p) { return { ok: false, message: "Action non autorisée." }; } p.statut = "publié"; trace(user(uid).nom, "publication", pid); sauver(); return { ok: true }; }

  function majParams(champs, uid) {
    if (!peut(uid, "parametres")) { return { ok: false, message: "Action non autorisée." }; }
    var BORNES = { tauxDemo: [0, 100], detentionH: [1, 72], plafondAbsoluH: [1, 168], tentativesRappel: [1, 10], maxActivesParNumero: [1, 10], objectifRappelMin: [1, 240], maxQte: [1, 10], lienConsultationJours: [1, 90] };
    for (var kk in champs) { if (BORNES[kk]) { var n = Number(champs[kk]); if (!isFinite(n) || n < BORNES[kk][0] || n > BORNES[kk][1]) { return { ok: false, code: "borne", message: "Valeur hors limites pour " + kk + " (" + BORNES[kk][0] + " à " + BORNES[kk][1] + ")." }; } champs[kk] = n; } }
    Object.keys(champs).forEach(function (k) { if (String(db.params[k]) !== String(champs[k])) { trace(user(uid).nom, "paramètre", k, db.params[k] + " → " + champs[k]); db.params[k] = champs[k]; } });
    sauver(); return { ok: true };
  }

  /* ——— Affiliés (PP5) ——— */
  function lienAffilie(code, pid, canal) { return "beauty.html?ref=" + encodeURIComponent(code) + (canal ? "&canal=" + canal : "") + "#/produit/" + (pid || "kaly"); }
  function attribuerManuel(rid, code, motif, uid) {
    var r = resa(rid); if (!peut(uid, "attribuer") || !r) { return { ok: false, message: "Action non autorisée." }; }
    if (!affilie(String(code || "").toUpperCase())) { return { ok: false, code: "affilie", message: "Code affilié inconnu." }; }
    code = String(code).toUpperCase();
    if (!String(motif || "").trim()) { return { ok: false, code: "motif", message: "Un motif est obligatoire." }; }
    if (r.attribution) { return { ok: false, code: "deja", message: "Une attribution existe déjà : pas de cumul." }; }
    r.attribution = affilie(code).code; var c = r.commandeId && commande(r.commandeId);
    if (c) { c.attribution = r.attribution; db.commissions.push({ id: id("COM"), commandeId: c.id, affilieId: affilie(code).id, validePar: null, annulee: false, ajustement: 0, taux: db.params.tauxDemo }); }
    trace(user(uid).nom, "attribution manuelle", rid, code + " — motif : " + motif); sauver(); return { ok: true };
  }

  /* ——— Six axes d'état d'une vente (distincts, jamais fusionnés) ——— */
  function axes(r) {
    var c = r.commandeId ? commande(r.commandeId) : null, co = c ? db.commissions.filter(function (x) { return x.commandeId === c.id; })[0] : null, ret = null;
    var st = co ? soldes(co.affilieId).lignes.filter(function (l) { return l.co === co; })[0] : null;
    if (co) { ret = db.retraits.filter(function (x) { return x.affilieId === co.affilieId; })[0]; }
    return {
      "Réservation": r.etat, "Commande": c ? c.etat : "—", "Livraison": c ? (c.livraison || "pas encore préparée") : "—",
      "Encaissement": c ? c.encaissement : "—", "Commission": co ? st.etat : "—", "Retrait d'argent": ret ? ret.etat : "—"
    };
  }

  charger();
  window.NX = {
    get db() { return db; }, reinit: reinit, sauver: sauver, charger: charger, appareil: appareil, majAppareil: majAppareil, autreAppareil: function () { majAppareil({}); },
    fmt: fmt, fcfa: fcfa, ouvertA: ouvertA, produit: produit, dispo: dispo, resa: resa, commande: commande, user: user, affilie: affilie,
    peut: peut, rubriquesVisibles: rubriquesVisibles, RUBRIQUES: RUBRIQUES,
    valider: valider, reserver: reserver, avancer: avancer, vueSuivi: vueSuivi, etatPublic: etatPublic, annulerClient: annulerClient, demanderVerification: demanderVerification,
    validerVerification: validerVerification, retrouver: retrouver, revoquerLien: revoquerLien,
    verrouiller: verrouiller, rappeler: rappeler, confirmer: confirmer, creerCommandeAssistee: creerCommandeAssistee, metEnPreparation: metEnPreparation,
    livrer: livrer, encaisser: encaisser, valideCommission: valideCommission, remboursement: remboursement, soldes: soldes, baseCommande: baseCommande, montantCommission: montantCommission,
    demanderRetrait: demanderRetrait, approuver: approuver, refuser: refuser, traiter: traiter, rapprocher: rapprocher, intervenants: intervenants,
    majProduit: majProduit, creerProduit: creerProduit, publier: publier, majParams: majParams, lienAffilie: lienAffilie, attribuerManuel: attribuerManuel, axes: axes
  };
})();
