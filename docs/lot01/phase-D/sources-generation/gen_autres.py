from lib import *


def carte_produit(nom="Produit fictif", prix="15 000 FCFA", bouton="Réserver"):
    return f'<div class="carte">{img("photo produit", "carre")}<b>{e(nom)}</b><span class="prix">{e(prix)}</span>{btn(bouton, "", label=bouton + " " + nom)}</div>'


def recherche():
    return '<div class="champ"><label for="rech">Rechercher</label><input id="rech" type="search" value=""></div>'


def cats():
    return (
        '<nav class="rang" aria-label="Catégories">'
        + "".join(filtre(c) for c in ["Parfums", "Brumes", "Déodorants", "Coffrets"])
        + "</nav>"
    )


def accueil():
    E, S = [], []

    def add(i, t, c, n, tg, cl="", b=None):
        E.append(ecran(i, t, c, n, tg, cl, b))
        S.append((i, t))

    base_entete = entete("NÉVARYS", '<a href="#">Rechercher</a> · <a href="#">Ma réservation</a>')
    c1 = (
        base_entete
        + '<span class="surtitre">Sélection du moment</span><h2 class="t">Un parfum, une réservation en un geste</h2>'
        + img("produit vedette (photo fictive)", "haut")
        + '<b>Eau de parfum « Kaly »</b><span class="prix">À partir de 15 000 FCFA</span>'
        + btn("Réserver ce parfum", href="#")
        + btn("Voir tous les parfums", "sec")
        + '<h3 class="t">Notre sélection</h3><div class="grille">'
        + carte_produit("Produit A")
        + carte_produit("Produit B")
        + "</div>"
        + info("Réserver sans payer, sans compte : nous vous rappelons pour confirmer.")
    )
    add(
        "C1-M",
        "Variante C1 « Une signature, une action » — mobile 390 px",
        c1,
        [
            "Un produit vedette réservable DIRECTEMENT depuis l'accueil (un seul appel à l'action principal) ; sélection courte en dessous ; le bouton mène au formulaire de la fiche (jamais à un panier).",
            "Conséquence commerciale : concentre la conversion sur un produit ; risque de faible découverte du catalogue.",
        ],
        "PP1 ; AR-11",
    )
    c1d = (
        base_entete
        + '<div class="deux"><div>'
        + img("produit vedette", "haut")
        + '</div><div class="cadre sanspad"><span class="surtitre">Sélection du moment</span><h2 class="t">Un parfum, une réservation en un geste</h2><span class="prix">À partir de 15 000 FCFA</span>'
        + btn("Réserver ce parfum", href="#")
        + btn("Voir tous les parfums", "sec")
        + "</div></div>"
        + '<div class="grille quatre">'
        + carte_produit("Produit A")
        + carte_produit("Produit B")
        + carte_produit("Produit C")
        + carte_produit("Produit D")
        + "</div>"
    )
    add(
        "C1-D",
        "Variante C1 — bureau (≥ 1024 px)",
        c1d,
        ["Même hiérarchie : une action principale, puis une sélection de 4 produits."],
        "AR-11",
        "large",
    )
    c2 = (
        base_entete
        + recherche()
        + cats()
        + '<h3 class="t">Meilleures ventes</h3><div class="grille">'
        + carte_produit("Produit A")
        + carte_produit("Produit B")
        + carte_produit("Produit C")
        + carte_produit("Produit D")
        + "</div>"
        + '<p class="petit">Réserver sans payer : nous vous rappelons pour confirmer.</p>'
    )
    add(
        "C2-M",
        "Variante C2 « Boutique d'abord » — mobile 390 px",
        c2,
        [
            "Recherche et catégories (liens) en tête, grille de produits immédiatement ; pour un public qui sait ce qu'il cherche.",
            "Conséquence commerciale : meilleure découverte et recherche ; l'explication de la réservation est réduite à une ligne (risque d'incompréhension du principe « sans payer »).",
        ],
        "PP1 ; AR-11",
    )
    c2d = (
        base_entete
        + '<div class="deux">'
        + recherche()
        + cats()
        + "</div>"
        + '<div class="grille quatre">'
        + "".join(carte_produit(f"Produit {x}") for x in "ABCDEFGH")
        + "</div>"
    )
    add("C2-D", "Variante C2 — bureau", c2d, ["Grille dense de 8 produits ; filtres au catalogue."], "AR-11", "large")
    c3 = (
        base_entete
        + '<span class="surtitre">Comment ça marche</span><h2 class="t">Réservez. Nous vous rappelons. Vous recevez.</h2>'
        + '<ol class="liste"><li><b>1.</b> Choisissez un produit et réservez, sans payer.</li><li><b>2.</b> Nous vous appelons pour confirmer.</li><li><b>3.</b> Livraison et paiement convenus avec vous.</li></ol>'
        + img("visuel de marque", "ban")
        + '<h3 class="t">Notre sélection</h3><div class="grille">'
        + carte_produit("Produit A")
        + carte_produit("Produit B")
        + "</div>"
        + btn("Voir toute la boutique", "sec")
        + '<div class="rang">'
        + btn("Nous appeler", "sec")
        + btn("WhatsApp", "sec")
        + "</div>"
    )
    add(
        "C3-M",
        "Variante C3 « Confiance et explication » — mobile 390 px",
        c3,
        [
            "Explique le principe (réserver sans payer, appel de confirmation) avant la sélection ; contact direct visible.",
            "Conséquence commerciale : rassure un client qui n'a jamais réservé sans payer (hypothèse à tester) ; un peu plus de texte avant les produits (risque de ralentir les clients pressés).",
        ],
        "PP1 ; AR-11",
    )
    c3d = (
        base_entete
        + '<div class="deux"><div class="cadre sanspad"><span class="surtitre">Comment ça marche</span><h2 class="t">Réservez. Nous vous rappelons. Vous recevez.</h2><ol class="liste"><li><b>1.</b> Réservez, sans payer.</li><li><b>2.</b> Nous vous appelons.</li><li><b>3.</b> Livraison convenue.</li></ol></div>'
        + img("visuel de marque", "haut")
        + "</div>"
        + '<div class="grille quatre">'
        + "".join(carte_produit(f"Produit {x}") for x in "ABCD")
        + "</div>"
    )
    add(
        "C3-D",
        "Variante C3 — bureau",
        c3d,
        ["Explication à gauche, visuel à droite, sélection dessous."],
        "AR-11",
        "large",
    )
    return E, S


RUBRIQUES = ["Accueil", "Produits et stocks", "Commandes et clients", "Finance", "Affiliés", "Équipe", "Paramètres"]


def workshop():
    E, S = [], []

    def add(i, t, c, n, tg, cl="", b=None):
        E.append(ecran(i, t, c, n, tg, cl, b))
        S.append((i, t))

    w1 = (
        entete("WORKSHOP", '<a href="#">Compte</a>')
        + '<div class="alerte" role="alert"><b>2 alertes critiques</b>Incident de sécurité · Paiement à vérifier. <a href="#">Ouvrir le journal de sécurité</a></div>'
        + '<h2 class="t">Aujourd\'hui</h2><div class="grille"><div class="carte"><b>3</b><span class="petit">Réservations à rappeler (la plus urgente : expire dans 20 min)</span></div><div class="carte"><b>3</b><span class="petit">Commandes à préparer</span></div><div class="carte"><b>2</b><span class="petit">Encaissements en attente</span></div><div class="carte"><b>1</b><span class="petit">Retrait d\'argent à valider</span></div></div>'
        + '<h3 class="t">Actions rapides</h3><div class="grille">'
        + btn("Ajouter un produit", "sec")
        + btn("Modifier prix / stock", "sec")
        + btn("Réservations", "sec")
        + btn("Confirmer une commande", "sec")
        + btn("Encaissements", "sec")
        + btn("Traiter les retraits d'argent", "sec")
        + "</div>"
        + "<p class=\"petit\">Chaque action respecte les permissions du rôle : une action non autorisée n'est pas affichée. Les alertes sont filtrées par rôle (le journal de sécurité n'est visible que des rôles autorisés).</p>"
        + menu_bas(["Accueil", "Rappels", "Commandes", "Plus"])
    )
    add(
        "W01",
        "Accueil (mobile, rôle : administrateur) : alertes critiques, indicateurs, 6 actions rapides",
        w1,
        [
            "Alertes critiques et incidents de sécurité VISIBLES sur l'Accueil (filtrés par permission) avec accès au journal : sinon invisibles sous « Avancé » (A2 §7). Compteurs cohérents avec E01 (3 réservations à rappeler).",
            "Quatre indicateurs seulement. 6 actions rapides (DEC-205) : chacune a un écran de destination (W07 ajouter un produit ; W04 prix/stock ; E01 réservations ; E05 confirmer une commande ; F02 encaissements ; F01 retraits).",
            "Barre inférieure PERSONNALISÉE par rôle : les 3 tâches principales du rôle + « Plus » (tiroir des 7 rubriques). Exemple agent : Accueil, Rappels, Commandes, Plus ; responsable financier : Accueil, Encaissements, Retraits, Plus (revue I-15).",
        ],
        "PP3, PP6, PP7 ; DEC-205",
    )
    w1d = (
        entete("WORKSHOP", '<a href="#">Compte</a>')
        + '<div class="deux"><nav class="tiroir" aria-label="Rubriques">'
        + "".join(
            f'<div class="item{" actif" if i == 0 else ""}"><span>{e(r)}</span>{"<span class=badge>2</span>" if r == "Accueil" else ""}</div>'
            for i, r in enumerate(RUBRIQUES)
        )
        + '</nav><div class="cadre sanspad"><div class="alerte" role="alert"><b>2 alertes critiques</b>Incident de sécurité · Paiement à vérifier</div><div class="grille trois"><div class="carte"><b>3</b><span class="petit">Réservations à rappeler</span></div><div class="carte"><b>3</b><span class="petit">Commandes à préparer</span></div><div class="carte"><b>2</b><span class="petit">Encaissements en attente</span></div></div><div class="grille trois">'
        + btn("Ajouter un produit", "sec")
        + btn("Modifier prix / stock", "sec")
        + btn("Réservations", "sec")
        + btn("Confirmer une commande", "sec")
        + btn("Encaissements", "sec")
        + btn("Traiter les retraits d'argent", "sec")
        + "</div></div></div>"
    )
    add(
        "W02",
        "Accueil (bureau) : navigation latérale des 7 rubriques, 6 actions rapides",
        w1d,
        [
            "Navigation latérale permanente : 7 rubriques, pas plus ; « Avancé » replié dans chaque rubrique ; les 6 actions rapides sont toutes présentes."
        ],
        "DEC-205",
        "large",
    )
    w3 = (
        entete("WORKSHOP", '<a href="#">Menu</a>')
        + '<nav class="tiroir" aria-label="Rubriques">'
        + "".join(
            f'<div class="item{" actif" if i == 2 else ""}"><span>{e(r)}</span><span aria-hidden="true">›</span></div>'
            + (
                '<div class="sous"><div>Réservations à rappeler</div><div>Commandes</div><div>Clients</div><div>Livraisons</div><div><b>Avancé ▸</b>&nbsp;Fidélité, cartes cadeaux, après-vente, analyses…</div></div>'
                if i == 2
                else ""
            )
            for i, r in enumerate(RUBRIQUES)
        )
        + "</nav>"
        + "<p class=\"petit\">Équipe : Membres et rôles · Journal de sécurité (administration des personnes), distinct de l'écran de travail du centre d'appels qui est dans « Commandes et clients > Réservations à rappeler ».</p>"
    )
    add(
        "W03",
        "Menu des 7 rubriques, niveaux « quotidien » et « avancé » (rubrique dépliée)",
        w3,
        [
            "Matrice des 77 sections existantes : docs/lot01/phase-A/A2_workshop_matrice.txt (16 quotidiennes, 61 avancées = HYPOTHÈSE sans donnée d'usage). « Avancé » est un repli, jamais une suppression : les 77 adresses restent.",
            "Un utilisateur ne voit que les rubriques et sous-entrées de ses permissions ; un accès direct non autorisé répond « Accès refusé » (contrôle serveur).",
            "La rubrique « Équipe » (nom imposé par DEC-205) est précisée par son sous-titre « membres, rôles, journal » pour éviter la confusion avec le travail du centre d'appels (revue B2).",
        ],
        "DEC-205, DEC-206",
    )
    w4 = (
        entete("WORKSHOP", '<a href="#">Produits et stocks</a>')
        + '<h2 class="t">Modifier prix / stock</h2>'
        + champ("Rechercher un produit", "Kaly", ident="rp")
        + '<ul class="liste"><li><b>Kaly 50 ml</b><div class="ligne"><span class="petit">Prix : 15 000 FCFA</span><span class="petit">Stock : 12 (dont 3 réservés)</span></div><div class="rang">'
        + btn("Modifier le prix", "sec")
        + btn("Modifier le stock", "sec")
        + "</div></li></ul>"
        + alerte(
            "Le stock ne peut pas descendre sous les 3 unités réservées",
            "Pour réduire davantage, annulez ou convertissez d'abord des réservations. Le prix demande la permission « prix » (réservée ; exemple).",
            "status",
        )
    )
    add(
        "W04",
        "Produits et stocks : modifier prix ou stock (2 à 3 gestes)",
        w4,
        [
            "Modifier un stock en 3 clics depuis l'accueil (aujourd'hui 3 ; A2 §6). Le stock distingue total et réservé ; refus de descendre sous le réservé (cas limite C-05 de la revue)."
        ],
        "PP7",
    )
    w7 = (
        entete("WORKSHOP", '<a href="#">Produits et stocks</a>')
        + '<h2 class="t">Ajouter un produit</h2>'
        + champ("Nom du produit", "", ident="np")
        + champ("Catégorie", "Parfums", ident="nc")
        + champ("Format (ml)", "50", ident="nf", extra='inputmode="numeric"')
        + champ("Prix (FCFA)", "", ident="nprix", extra='inputmode="numeric"')
        + champ("Stock initial", "", ident="ns", extra='inputmode="numeric"')
        + '<div class="info">Photo : ajout après création (hors maquette). Le produit est créé en BROUILLON ; la publication est une action séparée, journalisée.</div>'
        + btn("Enregistrer le brouillon")
        + btn("Publier", "sec")
    )
    add(
        "W07",
        "Ajouter un produit (3 clics jusqu'au brouillon, 6 jusqu'à la publication aujourd'hui)",
        w7,
        [
            "Destination de l'action rapide « Ajouter un produit ». Écran minimal : nom, catégorie, format, prix, stock ; brouillon puis publication (garde-fou existant, A2 §6)."
        ],
        "PP7",
    )
    w5 = (
        entete("WORKSHOP", '<a href="#">Paramètres</a>')
        + '<h2 class="t">Réservation — paramètres</h2><p class="petit">Valeurs pilotes : modifiables et à tester ; chaque changement est journalisé.</p>'
        + champ("Durée de détention (heures)", "4", ident="p1", extra='inputmode="numeric"')
        + champ("Réservations actives maximum par numéro", "3", ident="p2", extra='inputmode="numeric"')
        + champ("Objectif de rappel (minutes, heures d'ouverture)", "30", ident="p3", extra='inputmode="numeric"')
        + champ(
            "Plafond absolu de détention (heures)",
            "24",
            ident="p3b",
            extra='inputmode="numeric"',
            aide="Exemple non décidé (LOT 02). Aucune détention indéfinie : au-delà, le produit est remis en vente.",
        )
        + champ(
            "Tentatives de rappel avant clôture",
            "3",
            ident="p3c",
            extra='inputmode="numeric"',
            aide="Exemple non décidé (LOT 02). Au-delà, le client est averti et le produit libéré.",
        )
        + '<table class="t"><caption>Horaires d\'ouverture, fuseau Africa/Douala (exemple)</caption><thead><tr><th scope="col">Jour</th><th scope="col">Ouverture</th><th scope="col">Fermeture</th></tr></thead><tbody><tr><th scope="row">Lun–Sam</th><td>08:00</td><td>19:00</td></tr><tr><th scope="row">Dim</th><td>fermé</td><td>—</td></tr></tbody></table>'
        + '<fieldset class="vertical"><legend><b>Hors horaires</b></legend><label class="option"><input type="radio" name="hh" checked> <span>Le décompte de détention commence à l\'ouverture</span></label><label class="option"><input type="radio" name="hh"> <span>Détention prolongée jusqu\'au rappel (plafonnée)</span></label></fieldset>'
        + champ(
            "Numéro d'appel public",
            "",
            ident="p4a",
            type="tel",
            aide="Non fourni à ce stade : tant qu'il est vide, les boutons « Appeler » sont masqués.",
        )
        + champ(
            "Numéro WhatsApp professionnel",
            "",
            ident="p4",
            type="tel",
            aide="Non fourni à ce stade : tant qu'il est vide, les boutons « WhatsApp » sont masqués. Aucun envoi automatique.",
        )
        + '<fieldset class="vertical"><legend><b>Mode d\'achat</b></legend>'
        + option("Réservation (défaut V1)", True, nom="ma")
        + option("Panier", False, nom="ma")
        + option("Les deux", False, nom="ma")
        + option("Catalogue seul", False, nom="ma")
        + "</fieldset>"
        + btn("Enregistrer (journalisé)")
    )
    add(
        "W05",
        "Paramètres : réservation pilote, horaires structurés, numéros, mode d'achat",
        w5,
        [
            "Paramètres configurables et testables (AR-6) ; changement journalisé (qui, quand, avant/après). Horaires structurés (remplacent le texte libre actuel), fuseau Africa/Douala.",
            "Numéros d'appel et WhatsApp : NON fournis ; règle d'interface : bouton masqué tant que le numéro n'est pas configuré (revue I-08). Réservé à l'administrateur et à l'administrateur général.",
        ],
        "AR-4, AR-6, AR-7",
    )
    w8 = (
        entete("WORKSHOP", '<a href="#">Affiliés</a>')
        + '<h2 class="t">Affiliés</h2><div class="rang">'
        + filtre("Vendeurs", True)
        + filtre("À valider (1)")
        + filtre("Commissions à valider (1)")
        + "</div>"
        + '<ul class="liste"><li><div class="ligne"><b>Affilié « Aminata » (exemple)</b>'
        + badge("Actif")
        + '</div><span class="petit">Ventes apportées : 12 · commissions en attente : 3</span><div class="rang">'
        + btn("Ouvrir", "sec", label="Ouvrir la fiche de l'affilié Aminata")
        + "</div></li></ul>"
        + '<h3 class="t">Valider les commissions</h3><ul class="liste"><li><div class="ligne"><b>Vente V-102</b>'
        + badge("Livrée")
        + badge("Encaissée")
        + '</div><span class="petit">Conditions remplies sauf la validation commerciale.</span><div class="rang">'
        + btn("Valider")
        + btn("Bloquer (motif)", "tert")
        + "</div></li></ul>"
        + '<div class="info">« Valider » est faite par un autre rôle que celui qui a saisi la vente ; attribution manuelle d\'une vente à un affilié : motif obligatoire, double validation en option, rapport des attributions manuelles. Règles à valider au LOT 04.</div>'
    )
    add(
        "W08",
        "Affiliés (administration) : vendeurs, validation des commissions, attribution manuelle",
        w8,
        [
            "Écran qui manquait (revue I-10, I-12) : la « validation commerciale » est une condition de disponibilité d'une commission ; elle a un écran, un rôle (responsable financier ou administrateur) et une règle de séparation (≠ agent ayant saisi ≠ demandeur du retrait).",
            "Inscription d'un affilié : soumise à validation ; suspension possible (jamais de suppression) ; commissions en attente d'un affilié suspendu : règle à définir au LOT 04.",
        ],
        "PP5, PP6 ; AR-8, AR-13",
    )
    w9 = (
        entete("WORKSHOP", '<a href="#">Équipe</a>')
        + '<h2 class="t">Équipe — membres, rôles, journal</h2><div class="rang">'
        + filtre("Membres et rôles", True)
        + filtre("Journal de sécurité")
        + "</div>"
        + '<table class="t"><caption>Membres (exemples fictifs)</caption><thead><tr><th scope="col">Nom</th><th scope="col">Rôles</th><th scope="col">État</th></tr></thead><tbody><tr><th scope="row">K. (agent)</th><td>Agent commercial</td><td>Actif</td></tr><tr><th scope="row">M. (finance)</th><td>Responsable financier + consultation</td><td>Actif</td></tr></tbody></table>'
        + '<div class="info">Cumul de rôles possible si autorisé ; les rôles sont contrôlés côté serveur ; second facteur obligatoire pour le personnel ; aucune suppression (désactivation seulement).</div>'
    )
    add(
        "W09",
        "Équipe : membres, rôles et journal de sécurité (administration des personnes)",
        w9,
        [
            "Écran de la rubrique « Équipe » : scinde l'écran actuel « Équipe et sécurité » en deux (membres et rôles / journal) ; l'adresse /securite/ est conservée (A2)."
        ],
        "DEC-206",
    )
    f1 = (
        entete("WORKSHOP", '<a href="#">Finance</a>')
        + '<h2 class="t">Retraits d\'argent à valider</h2><ul class="liste"><li><div class="ligne"><b>Retrait R-0412</b>'
        + badge("Demandé", True)
        + '</div><div class="ligne"><span>20 000 FCFA (exemple)</span><span>MTN MoMo ****0000</span></div><span class="petit">Demandé par l\'affilié A-017 · Soldes cohérents avec son historique · À approuver par une personne autre que le demandeur, que l\'agent ayant saisi la vente et que le validateur de la commission.</span><div class="rang">'
        + btn("Approuver", "sec")
        + btn("Refuser (motif)", "tert")
        + "</div></li>"
        + '<li><div class="ligne"><b>Retrait R-0415</b>'
        + badge("Demandé", True)
        + '</div><div class="ligne"><span>5 000 FCFA (exemple)</span><span>Orange Money ****0000</span></div><span class="petit">Vous avez demandé ce retrait : vous ne pouvez pas l\'approuver (séparation obligatoire).</span><div class="rang"><button type="button" class="btn sec" aria-disabled="true">Approuver (indisponible)</button></div></li></ul>'
        + '<div class="info">Double validation : OPTION activable selon le risque (montant, nouveau numéro, nouvel affilié) ; aucun seuil n\'est fixé ici (AR-13) : décision au LOT 05 ; la séparation demandeur/approbateur est OBLIGATOIRE.</div>'
        + '<h3 class="t">Après approbation</h3><div class="rang">'
        + badge("Approuvé")
        + badge("En traitement")
        + badge("Confirmé")
        + badge("Échoué", False, True)
        + badge("À vérifier", False, True)
        + badge("Refusé")
        + "</div>"
        + alerte(
            "Statut inconnu du prestataire : « À vérifier »",
            "Jamais considéré comme un succès. Aucun nouveau versement pour la même demande tant qu'elle est « À vérifier » (aucun versement en double).",
            "status",
        )
    )
    add(
        "F01",
        "Finance : retraits d'argent à valider (demande ≠ approbation) et statuts",
        f1,
        [
            "Le contrôle est côté serveur et journalisé : approbateur ≠ demandeur ≠ agent ayant saisi la vente ≠ validateur de la commission (OWASP Business Logic ; revue I-14).",
            "Un statut inconnu devient « À vérifier » ; nouvelle tentative bloquée ; « Échoué » seulement sur échec FINAL confirmé par le prestataire ; « Refusé » libère le montant bloqué avec message à l'affilié.",
            "Aucun PIN Mobile Money demandé ni stocké ; numéro masqué ; interface indépendante du prestataire (MTN, Orange Money, agrégateur non choisi).",
        ],
        "PP6 ; AR-13, AR-14",
    )
    f3 = (
        entete("WORKSHOP", '<a href="#">Finance</a>')
        + '<h2 class="t">Rapprochement des retraits</h2><div class="scroll-x" tabindex="0" role="region" aria-label="Tableau, défilement horizontal possible"><table class="t"><caption>Retraits « À vérifier » (exemple)</caption><thead><tr><th scope="col">Retrait</th><th scope="col">Montant</th><th scope="col">Relevé du prestataire</th><th scope="col">Action</th></tr></thead><tbody><tr><th scope="row">R-0366</th><td>12 000</td><td>Aucune trace</td><td>'
        + btn("Marquer échoué (motif)", "sec petit-b")
        + '</td></tr><tr><th scope="row">R-0371</th><td>9 000</td><td>Versé</td><td>'
        + btn("Marquer confirmé", "sec petit-b")
        + "</td></tr></tbody></table></div>"
        + '<div class="info">Rôle de rapprochement distinct de celui qui approuve ; chaque résolution est journalisée avec la pièce du prestataire. Import du relevé : à spécifier en phase E.</div>'
    )
    add(
        "F03",
        "Finance : rapprochement des retraits « À vérifier »",
        f3,
        ["Écran manquant relevé par la revue (R-11) : sans lui, un retrait « À vérifier » ne se résout jamais."],
        "PP6 ; AR-14",
    )
    f2 = (
        entete("WORKSHOP", '<a href="#">Finance</a>')
        + '<h2 class="t">Encaissements</h2><div class="scroll-x" tabindex="0" role="region" aria-label="Tableau, défilement horizontal possible"><table class="t"><caption>Encaissements (exemples fictifs)</caption><thead><tr><th scope="col">Réf.</th><th scope="col">Commande</th><th scope="col">Montant</th><th scope="col">État</th></tr></thead><tbody><tr><th scope="row">P-221</th><td>NV-0019</td><td>15 000</td><td>'
        + badge("Encaissé")
        + '</td></tr><tr><th scope="row">P-222</th><td>NV-0020</td><td>24 000</td><td>'
        + badge("En attente")
        + '</td></tr><tr><th scope="row">P-223</th><td>NV-0021</td><td>9 000</td><td>'
        + badge("Échoué", False, True)
        + '</td></tr></tbody></table></div><p class="petit">État en un mot ; détails dans la fiche. En-têtes de colonnes et de lignes (WCAG 1.3.1). Deux encaissements en attente sont comptés à l\'Accueil.</p>'
    )
    add(
        "F02",
        "Finance : encaissements (tableau accessible, états en un mot)",
        f2,
        [
            "Identifiant lisible en première colonne, statut en mot, peu d'actions par ligne (NN/g, GOV.UK ; A7). Remboursements et rapprochement : sous-sections (avancé)."
        ],
        "PP6",
    )
    w6 = (
        entete("WORKSHOP")
        + '<h2 class="t">Accès refusé</h2><p>Votre rôle ne donne pas accès à cette page. Les actions que vous pouvez faire sont sur l\'Accueil.</p>'
        + btn("Retour à l'accueil", href="#")
        + info(
            "Le serveur applique la permission : l'écran n'est jamais seulement masqué. Même message pour une adresse tapée à la main."
        )
    )
    add(
        "W06",
        "Accès refusé (permission serveur) — aucun détail interne",
        w6,
        [
            "Rôles DEC-206 : administrateur général, administrateur, agent commercial et centre d'appels, gestionnaire catalogue/stock, logistique, responsable financier, vendeur affilié ; consultation seule en plus ; cumul possible. En consultation seule, les écrans d'action montrent les boutons absents (lecture) : cas C-18 à maquetter en phase C."
        ],
        "DEC-206",
    )
    w10 = (
        entete("WORKSHOP", '<a href="#">Affiliés</a>')
        + "<h2 class=\"t\">Attribution manuelle d'une vente</h2><div class=\"info\">L'origine d'entrée (Direct, Téléphone, WhatsApp, Affilié) ne change jamais ; seule l'attribution à un affilié peut être corrigée, avec motif.</div>"
        + champ("Vente concernée", "V-102", ident="av")
        + champ("Affilié à créditer", "Aminata (exemple)", ident="aa")
        + '<fieldset class="vertical"><legend><b>Motif (obligatoire)</b></legend>'
        + option("Lien non transmis au moment de la vente", True, nom="mo")
        + option("Conflit entre deux attributions", False, nom="mo")
        + option("Autre (précisez)", False, nom="mo")
        + "</fieldset>"
        + btn("Demander l'attribution")
        + '<div class="info">Pas de cumul parrainage et affiliation. Journal : qui, quand, avant/après, motif. Double validation en option ; rapport dédié. Règles de conflit : LOT 04.</div>'
    )
    add(
        "W10",
        "Affiliés : attribution manuelle motivée et journalisée",
        w10,
        [
            "Écran manquant relevé par la revue (R-09) : la correction d'attribution est distincte de l'origine d'entrée (DR-6)."
        ],
        "PP5 ; AR-8, DR-6",
    )
    w11 = (
        entete("WORKSHOP", '<a href="#">Commandes et clients</a>')
        + '<h2 class="t">Commandes et clients</h2><div class="rang">'
        + filtre("Commandes", True)
        + filtre("Clients")
        + "</div>"
        + '<ul class="liste"><li><div class="ligne"><b>Commande C-2041 (exemple)</b>'
        + badge("Confirmée")
        + '</div><span class="petit">Origine : Téléphone · Attribution : aucune</span><div class="rang">'
        + btn("Ouvrir la fiche", "sec")
        + "</div></li></ul>"
        + '<h3 class="t">Fiche : états séparés</h3><dl class="grille m0"><div class="carte"><dt class="petit">Réservation</dt><dd class="m0">'
        + badge("Convertie")
        + '</dd></div><div class="carte"><dt class="petit">Commande</dt><dd class="m0">'
        + badge("En préparation")
        + '</dd></div><div class="carte"><dt class="petit">Livraison</dt><dd class="m0">'
        + badge("Préparée")
        + '</dd></div><div class="carte"><dt class="petit">Encaissement</dt><dd class="m0">'
        + badge("En attente")
        + '</dd></div><div class="carte"><dt class="petit">Commission</dt><dd class="m0">'
        + badge("En attente")
        + "</dd></div></dl>"
        + "<div class=\"info\">Le retrait d'argent n'est pas un état de commande : il se suit dans Finance. Statut inconnu : « À vérifier ». Données clients : visibles selon la permission.</div>"
    )
    add(
        "W11",
        "Commandes et clients : liste et fiche (états séparés)",
        w11,
        [
            "Rubrique sans écran jusque-là (revue C1) : montre les cinq premiers axes d'état côte à côte, jamais fusionnés ; le sixième (retrait d'argent) est dans Finance."
        ],
        "PP4, PP6 ; AR-8",
    )
    return E, S


def equipe():
    E, S = [], []

    def add(i, t, c, n, tg, cl="", b=None):
        E.append(ecran(i, t, c, n, tg, cl, b))
        S.append((i, t))

    # (ref, produit, lieu, reçue, expire dans, rappel, origine, attribution)
    lignes = [
        (
            "RSV-5X1P-40",
            "Kaly 100 ml × 1",
            "Douala · quartier à vérifier",
            "3 h 40",
            "20 min",
            "en retard de 3 h 10",
            "WhatsApp",
            None,
        ),
        (
            "RSV-2M8D-11",
            "Brume ambre × 2",
            "Yaoundé · Bastos",
            "1 h 05",
            "2 h 55",
            "en retard de 35 min",
            "Affilié (lien)",
            "apportée par A-017",
        ),
        ("RSV-7K3Q-92", "Kaly 50 ml × 1", "Douala · Akwa", "22 min", "3 h 38", "dans 8 min", "Direct", None),
    ]
    f = (
        '<nav class="rang" aria-label="Filtres">'
        + filtre("À rappeler (3)", True)
        + filtre("Rappelées (5)")
        + filtre("Confirmées (9)")
        + filtre("Expirantes")
        + '</nav><p class="petit">Tri : expiration la plus proche d\'abord ; le rappel en retard est signalé.</p><ul class="liste">'
    )
    for ref, prod, lieu, age, exp, rap, orig, attr in lignes:
        f += f'<li><div class="ligne"><b>{ref}</b>{badge("Expire dans " + exp, False, True)}</div><span>{prod} — {lieu}</span><div class="ligne"><span class="petit">Reçue il y a {age} · Rappel : {rap}</span></div><div class="ligne"><span>{badge("Origine : " + orig)} {badge(attr) if attr else ""}</span></div><div class="rang">{btn("Appeler", "sec", label="Appeler " + ref)}{btn("WhatsApp", "sec", label="WhatsApp " + ref)}{btn("Ouvrir", "", label="Ouvrir " + ref)}</div></li>'
    f += "</ul>"
    add(
        "E01",
        "File de rappels (triée par expiration, rappel en retard signalé)",
        entete("WORKSHOP", '<a href="#">Réservations</a>') + f + menu_bas(["Accueil", "Rappels", "Commandes", "Plus"]),
        [
            "DEUX échéances distinctes, nommées différemment : « Rappel » (objectif de 30 min en heures d'ouverture, paramètre) et « Expire dans » (détention de 4 h, paramètre) ; l'ordre affiché suit l'expiration (revue I-01, I-02).",
            "Chaque ligne : appeler (tel:), WhatsApp (lien direct, jamais « envoyé »), ouvrir. L'origine d'entrée et l'attribution sont deux badges séparés.",
            "Une réservation ouverte par un agent est signalée « prise en charge par … » (E06). Hors horaires : l'échéance est recalculée à l'ouverture (AR-6).",
        ],
        "PP3 ; DEC-202",
    )
    fiche = (
        entete("WORKSHOP", '<a href="#">Réservation RSV-7K3Q-92</a>')
        + '<div class="ligne">'
        + badge("Reçue", True)
        + badge("Origine : Direct")
        + "</div>"
        + '<div class="carte"><b>Awa Mbarga (fictif) — 6 00 00 00 00</b><span class="petit">Douala · Akwa · reçue à 14 h 02 · rappel avant 14 h 32 · expire à 18 h 02</span></div><div class="carte"><b>Kaly 50 ml × 1 — 15 000 FCFA</b><span class="petit">Stock : 12 (dont 3 réservés) · prix verrouillé à la réservation</span></div>'
        + '<div class="rang">'
        + btn("Appeler", "sec")
        + btn("WhatsApp", "sec")
        + "</div>"
        + '<div class="champ"><label for="note">Note d\'appel</label><textarea id="note" rows="2"></textarea></div><div class="rang">'
        + btn("Joint", "sec", label="Enregistrer l'appel : joint")
        + btn("Injoignable", "sec", label="Enregistrer l'appel : injoignable")
        + "</div>"
        + btn("Confirmer avec le client")
        + btn("Créer la commande assistée", "sec")
        + btn("Annuler avec motif", "tert")
        + '<h3 class="t">Historique (journal)</h3><ul class="liste"><li class="petit">14:02 Réservation reçue (direct)</li><li class="petit">14:14 Agent K. a ouvert la fiche</li></ul>'
    )
    add(
        "E02",
        "Fiche réservation : appeler, WhatsApp, confirmer, annuler, créer une commande assistée",
        fiche,
        [
            "Une seule action principale (« Confirmer avec le client ») ; appeler et WhatsApp sont secondaires ; « Confirmer » est réservé à l'agent (le client dit « Réserver »).",
            "Événements enregistrés : appel joint / injoignable / rappel demandé / WhatsApp ouvert (et non « envoyé » : on ne sait pas si le message est parti).",
            "Données personnelles visibles pour les rôles autorisés ; un affilié n'y a jamais accès. Prix verrouillé à la réservation (cas limite C-06). Le nombre de tentatives de rappel avant « injoignable » est un paramètre configurable (DR-3).",
        ],
        "PP3, PP4",
    )
    add(
        "E03",
        "Annulation motivée (obligatoire pour un agent)",
        entete("WORKSHOP", '<a href="#">Annuler RSV-7K3Q-92</a>')
        + '<div class="alerte" role="alertdialog" aria-labelledby="t-an"><b id="t-an">Annuler cette réservation ?</b>Le stock sera libéré immédiatement.</div>'
        + '<fieldset class="vertical"><legend><b>Motif (obligatoire)</b></legend>'
        + option("Client injoignable après plusieurs tentatives", nom="m")
        + option("Client a changé d'avis", nom="m")
        + option("Produit indisponible", nom="m")
        + option("Hors zone de livraison", nom="m")
        + option("Doublon", nom="m")
        + option("Autre (précisez)", nom="m")
        + "</fieldset>"
        + '<div class="rang">'
        + btn("Annuler la réservation")
        + btn("Retour", "sec")
        + "</div>",
        [
            "Liste courte de motifs + « Autre » ; annulation journalisée (qui, quand, motif) ; le stock est libéré par le moteur, pas par l'écran. Si le client a annulé en même temps : une seule transition gagne, message explicatif (cas C-03)."
        ],
        "PP3",
    )
    ass = (
        entete("WORKSHOP", '<a href="#">Commande assistée</a>')
        + "<div class=\"info\">Pré-remplie depuis la réservation RSV-7K3Q-92 (aucune ressaisie). Origine d'entrée : Direct (conservée) · Saisie assistée par l'agent K. · Attribution affilié : aucune (conservée si elle existait).</div>"
        + '<h3 class="t">Client</h3>'
        + champ("Prénom et nom", "Awa Mbarga (fictif)", ident="ca1")
        + champ("Téléphone", "6 00 00 00 00", ident="ca2", type="tel")
        + '<h3 class="t">Livraison</h3>'
        + champ("Adresse et repère", "Akwa, près de … (exemple)", ident="ca3")
        + champ(
            "Frais de livraison (saisis par l'agent selon la zone)",
            "",
            ident="ca4",
            aide="Non inventés : tarif non fixé ; laissé vide tant qu'il n'est pas validé.",
            extra='inputmode="numeric"',
        )
        + '<fieldset class="vertical"><legend><b>Paiement</b></legend>'
        + option("Mobile Money (paiement en ligne)", True, nom="pa")
        + option("Paiement à la livraison (désactivé)", False, True, nom="pa")
        + "</fieldset>"
        + '<div class="carte"><b>Total</b><span>Produit 15 000 FCFA + livraison (à saisir) = total à confirmer au client</span></div>'
        + btn("Vérifier puis transmettre à la préparation")
    )
    add(
        "E04",
        "Commande assistée à partir d'une réservation",
        ass,
        [
            "Même moteur que la commande en ligne ; on distingue l'ORIGINE D'ENTRÉE (immuable : Direct, Téléphone, WhatsApp, Affilié) du canal de saisie assistée et de l'ATTRIBUTION (affilié ou aucun), qui est conservée quand un agent assiste (AR-8 ; revue I-04).",
            "Attribution manuelle : motif obligatoire, journalisée, double validation en option, rapport dédié (revue R-09). Paiement à la livraison : visible mais désactivé (DEC-207) ; prix verrouillé à la réservation ou reconfirmation avec le client (C-06).",
        ],
        "PP4 ; AR-8",
    )
    liv = (
        entete("WORKSHOP", '<a href="#">Livraison NV-0042</a>')
        + '<div class="ligne">'
        + badge("Commande confirmée")
        + badge("En préparation")
        + "</div>"
        + '<h3 class="t">Vérifier avant transmission</h3><ul class="liste"><li><label><input type="checkbox" checked> Stock réservé et disponible</label></li><li><label><input type="checkbox" checked> Adresse et repère confirmés avec le client</label></li><li><label><input type="checkbox"> Frais de livraison et montant à encaisser validés</label></li></ul>'
        + btn("Transmettre à la préparation")
        + '<h3 class="t">Suivi de livraison</h3><ol class="frise" aria-label="Livraison"><li>Préparée</li><li aria-current="step">Remise au livreur</li><li>Livrée</li></ol><p class="petit">Autre issue : échec de livraison (retour du stock, effet sur la commission : cas C-10).</p>'
        + btn("Enregistrer un événement de livraison", "sec")
        + '<p class="petit">« Livrée » est l\'une des conditions de disponibilité de la commission (PP6).</p>'
    )
    add(
        "E05",
        "Vérifier la livraison, transmettre à la préparation, suivre la livraison (aussi : « confirmer une commande »)",
        liv,
        [
            "Destination de l'action rapide « Confirmer une commande » : la commande est confirmée puis transmise à la préparation. « Livrée » est un événement enregistré par le rôle logistique."
        ],
        "PP4 ; DEC-206",
    )
    conf = (
        entete("WORKSHOP", '<a href="#">Conflits</a>')
        + alerte(
            "Stock insuffisant",
            "Il reste 1 unité : une autre réservation a été confirmée il y a 2 minutes. Vous pouvez réduire la quantité ou proposer un autre format.",
            "alert",
        )
        + '<div class="rang">'
        + btn("Réduire à 1")
        + btn("Autre format", "sec")
        + "</div><hr>"
        + alerte(
            "Réservation en cours de traitement par l'agent K.",
            "Ouverte il y a 1 min. Vous pouvez la consulter ; pour la confirmer ou l'annuler, il faut la reprendre.",
            "status",
        )
        + btn("Reprendre la main (journalisé)", "tert")
        + "<p class=\"petit\">Contrôle serveur : confirmation atomique du stock (une seule confirmation peut réussir) ; le verrou est souple et expire ; la reprise n'est possible qu'après un délai, notifie l'agent précédent et est journalisée (revue R-13).</p>"
    )
    add(
        "E06",
        "Conflits : stock insuffisant et accès concurrents",
        conf,
        [
            "La liste d'attente (proposée avant) est retirée de la V1 : état, écran et notification n'existent pas (revue C-07).",
            "Cas couverts : deux agents sur une fiche, stock confirmé ailleurs ; cas à spécifier en phase E : expiration au moment de la confirmation (C-04), client qui annule pendant la confirmation (C-03), perte de connexion de l'agent (C-17).",
        ],
        "PP3, PP4, PP9",
    )
    org = (
        entete("WORKSHOP", '<a href="#">Origines et attribution</a>')
        + '<table class="t"><caption>Un seul moteur — deux notions distinctes</caption><thead><tr><th scope="col">Origine d\'entrée (immuable)</th><th scope="col">Attribution (qui a apporté la vente)</th></tr></thead><tbody><tr><th scope="row">Direct : le client réserve seul, sans lien d\'affilié</th><td>aucune</td></tr><tr><th scope="row">Téléphone : le client appelle, l\'agent saisit</th><td>aucune, ou affilié (attribution manuelle auditée)</td></tr><tr><th scope="row">WhatsApp : le client écrit, l\'agent saisit</th><td>aucune, ou affilié (attribution manuelle auditée)</td></tr><tr><th scope="row">Affilié : le client réserve via le lien personnel d\'un affilié</th><td>affilié (automatique)</td></tr></tbody></table>'
        + '<div class="info">L\'affilié ne saisit aucune donnée client : il partage son lien. Conflit entre deux affiliés : règle à valider au LOT 04 ; ici seule la présentation est conçue.</div>'
    )
    add(
        "E07",
        "Quatre origines, une attribution séparée",
        org,
        [
            "Corrige l'incohérence relevée (revue I-03) : « Affilié » = entrée par lien personnel ; l'attribution est un attribut distinct, conservé en cas d'assistance."
        ],
        "AR-8",
    )
    return E, S


def affilies():
    E, S = [], []

    def add(i, t, c, n, tg, cl="", b=None):
        E.append(ecran(i, t, c, n, tg, cl, b))
        S.append((i, t))

    a0 = (
        entete("AFFILIÉ")
        + '<h2 class="t">Connexion</h2>'
        + champ("Téléphone ou identifiant", "", ident="ac1")
        + champ("Mot de passe", "", type="password", ident="ac2", autocomplete="current-password")
        + btn("Se connecter")
        + '<p class="petit"><a href="#">Devenir vendeur affilié</a> — inscription soumise à validation.</p>'
        + '<div class="info">Authentification forte (second facteur) proposée en option selon les risques ; collage et gestionnaire de mots de passe autorisés. Un affilié ne voit que ses propres données ; aucun accès à WORKSHOP.</div>'
    )
    add(
        "A00",
        "Connexion et inscription d'un affilié (validation requise)",
        a0,
        [
            "Écran manquant relevé par la revue (R-07). Identifiants opaques dans les adresses ; contrôle d'objet côté serveur (IDOR)."
        ],
        "PP5 ; DEC-206",
    )
    a1 = (
        entete("AFFILIÉ", '<a href="#">Profil</a>')
        + '<h2 class="t">Bonjour Aminata</h2>'
        + '<div class="carte"><h3 class="t">Mon lien personnel</h3><span class="petit casse">https://…/r/k3x9p2… (exemple, opaque)</span>'
        + btn("Copier mon lien")
        + btn("Partager un produit", "sec")
        + "</div>"
        + '<h3 class="t">Mes commissions (montants fictifs)</h3><dl class="grille m0"><div class="carte"><dt class="petit">En attente</dt><dd class="m0"><b>45 000 FCFA</b></dd></div><div class="carte"><dt class="petit">Disponible</dt><dd class="m0"><b>8 000</b></dd></div><div class="carte"><dt class="petit">Déjà demandée en retrait</dt><dd class="m0"><b>47 000</b></dd></div><div class="carte"><dt class="petit">Versée</dt><dd class="m0"><b>60 000</b></dd></div></dl>'
        + '<p class="petit">Taux, seuils et délais ne sont pas fixés : valeurs d\'exemple.</p>'
        + btn("Retrait d'argent", "sec")
        + menu_bas(["Accueil", "Ventes", "Retrait d'argent", "Profil"])
    )
    add(
        "A01",
        "Accueil affilié (mobile) : lien personnel (action principale) et soldes par état",
        a1,
        [
            "Une seule action principale : le lien. « Retrait d'argent » est secondaire (et indisponible avec explication si rien n'est disponible).",
            "Soldes cohérents avec A06 : 47 000 = R-0412 (20 000) + R-0399 (15 000) + R-0366 (12 000) déjà demandés ; 8 000 encore disponibles. Libellés : « Déjà demandée en retrait » (= bloquée pour retrait) pour la compréhension.",
            "Un affilié ne voit que ses propres données.",
        ],
        "PP5, PP6 ; DEC-206",
    )
    a2 = (
        entete("AFFILIÉ", '<a href="#">Partager</a>')
        + '<h2 class="t">Partager un produit</h2>'
        + champ("Rechercher un produit", "", ident="ap")
        + '<div class="carte">'
        + img("photo produit", "carre")
        + "<b>Eau de parfum « Kaly »</b>"
        + btn("Partager sur WhatsApp")
        + btn("Copier le lien du produit", "sec")
        + "</div>"
        + "<div class=\"info\">Le message WhatsApp est GÉNÉRIQUE (nom du produit + votre lien), sans donnée personnelle. WhatsApp s'ouvre avec le texte prérempli : c'est vous qui appuyez sur Envoyer ; rien n'est envoyé automatiquement. Exemple : « Découvrez ce parfum sur NÉVARYS BEAUTY : [lien] ».</div>"
    )
    add(
        "A02",
        "Partage d'un produit avec le lien personnel",
        a2,
        [
            "Le lien conduit à la fiche avec le formulaire de réservation ; l'attribution est conservée côté serveur (durée et règles au LOT 04). L'affilié ne saisit aucune donnée client."
        ],
        "PP5 ; AR-7, AR-8",
    )
    ventes = (
        entete("AFFILIÉ", '<a href="#">Ventes</a>')
        + '<h2 class="t">Mes ventes et commissions</h2><ul class="liste">'
        + '<li><div class="ligne"><b>Vente 7QX2 — commission 0</b>'
        + badge("Aucune")
        + '</div><span class="petit">Réservation reçue, pas encore payée : aucune commission.</span></li>'
        + '<li><div class="ligne"><b>Vente 4MD9 — commission 1 500</b>'
        + badge("En attente")
        + '</div><span class="petit">Réservation confirmée · Commande confirmée · Encaissement en attente · Livraison : à venir</span></li>'
        + '<li><div class="ligne"><b>Vente 8TF1 — commission 1 500</b>'
        + badge("Disponible", True)
        + '</div><span class="petit">Encaissement : encaissé · Livraison : livrée · Validation commerciale : faite</span></li></ul>'
        + '<p class="petit">Chaque étape est affichée séparément : réservation, commande, encaissement, livraison, commission (le retrait est dans « Retrait d\'argent »). Les clients ne sont jamais nommés : seulement une référence opaque.</p>'
    )
    add(
        "A03",
        "Ventes et commissions : cartes avec le montant d'abord (remplace le tableau à 6 colonnes)",
        ventes,
        [
            "La revue a mesuré le tableau à 560 px dans 338 px visibles : la commission, colonne la plus importante, était hors écran. Cartes : montant et état en tête, étapes en dessous."
        ],
        "PP5, PP6",
    )
    a4 = (
        entete("AFFILIÉ", '<a href="#">Commissions</a>')
        + '<h2 class="t">Comment une commission devient disponible</h2><ol class="liste"><li><b>1.</b> Le client a payé (vente encaissée).</li><li><b>2.</b> La livraison est confirmée.</li><li><b>3.</b> La vente est validée par NÉVARYS.</li><li><b>4.</b> Les conditions de disponibilité sont satisfaites (délai à définir).</li></ol>'
        + '<div class="info"><b>Montant sur lequel la commission est calculée</b> : prix après remises et remboursements, sans la livraison (exemple : 15 000 FCFA). Le taux est un exemple, il n\'est pas fixé.</div>'
        + '<ul class="liste"><li><div class="ligne"><b>Vente 3AB7</b>'
        + badge("Annulée")
        + "</div><span class=\"petit\">Vente remboursée : commission annulée ; l'ajustement est visible dans l'historique. Montants d'exemple : aucun taux n'est fixé.</span></li></ul>"
    )
    add(
        "A04",
        "Commissions : conditions de disponibilité et ajustements",
        a4,
        [
            "La commission « disponible » exige : vente encaissée + livraison confirmée + validation commerciale + conditions satisfaites. Aucune commission sur une réservation non payée. Taux, seuils, délais NON fixés."
        ],
        "PP6 ; consigne phase B",
    )
    a5 = (
        entete("AFFILIÉ", '<a href="#">Retrait d\'argent</a>')
        + '<h2 class="t">Retrait d\'argent</h2><div class="info">Disponible : 8 000 FCFA (exemple)</div>'
        + champ(
            "Montant à retirer (FCFA)",
            "8 000",
            ident="am",
            aide="Entre le minimum (non fixé) et le disponible.",
            extra='inputmode="numeric"',
        )
        + '<fieldset class="vertical"><legend><b>Recevoir sur</b></legend>'
        + option("MTN Mobile Money", True, nom="op")
        + option("Orange Money", False, nom="op")
        + "</fieldset>"
        + champ(
            "Numéro Mobile Money",
            "6 00 00 00 00",
            ident="an",
            type="tel",
            autocomplete="tel-national",
            aide="Un nouveau numéro est vérifié avant le premier versement.",
        )
        + '<div class="alerte" role="status"><b>Nous ne vous demandons JAMAIS votre code secret (PIN).</b>Si une validation est nécessaire, elle se fait uniquement sur votre téléphone, chez votre opérateur.</div>'
        + btn("Envoyer la demande")
        + '<p class="petit">Votre demande est examinée par une personne différente de vous avant tout versement.</p>'
    )
    add(
        "A05",
        "Demande de retrait d'argent Mobile Money (MTN / Orange Money) — aucun PIN",
        a5,
        [
            "Interface indépendante du prestataire final. Anti double demande : le montant demandé est « bloqué pour retrait » immédiatement, donc le disponible diminue (concurrence de deux demandes : cas C-14).",
            "« Retrait d'argent » (et non « retrait » seul) pour éviter la confusion avec le retrait d'une commande en boutique (revue B2 I-13).",
        ],
        "PP6 ; AR-13",
    )
    a6 = (
        entete("AFFILIÉ", '<a href="#">Mes retraits</a>')
        + '<h2 class="t">Mes retraits d\'argent</h2><ul class="liste"><li><div class="ligne"><b>R-0412 — 20 000</b>'
        + badge("Demandé")
        + '</div></li><li><div class="ligne"><b>R-0399 — 15 000</b>'
        + badge("En traitement")
        + '</div></li><li><div class="ligne"><b>R-0388 — 10 000</b>'
        + badge("Confirmé", True)
        + '</div></li><li><div class="ligne"><b>R-0377 — 8 000</b>'
        + badge("Échoué", False, True)
        + '</div><span class="petit">L\'opérateur a refusé le versement. Le montant redevient disponible une fois l\'échec confirmé.</span></li><li><div class="ligne"><b>R-0366 — 12 000</b>'
        + badge("À vérifier", False, True)
        + '</div><span class="petit">Nous vérifions avec l\'opérateur. Inutile de refaire une demande : le montant reste réservé.</span></li><li><div class="ligne"><b>R-0359 — 5 000</b>'
        + badge("Refusé")
        + '</div><span class="petit">Motif : numéro non vérifié. Le montant est de nouveau disponible.</span></li></ul><p class="petit">États : demandé, approuvé, en traitement, confirmé, échoué, à vérifier, refusé.</p>'
    )
    add(
        "A06",
        "Historique des retraits (états, y compris « À vérifier » et « Refusé »)",
        a6,
        [
            "« À vérifier » n'est jamais un succès présumé et ne libère pas le montant ; « Échoué » seulement sur échec confirmé (revue R-10) ; « Refusé » ajouté avec motif visible."
        ],
        "PP6 ; AR-14",
    )
    a7 = (
        entete("AFFILIÉ", '<a href="#">Profil</a>')
        + '<h2 class="t">Mon profil</h2>'
        + champ("Nom", "Aminata (fictive)", ident="pn")
        + champ("Numéro Mobile Money par défaut", "6 00 00 00 00", ident="pt", type="tel")
        + btn("Modifier le numéro")
        + '<div class="alerte" role="status"><b>Changer de numéro est protégé</b>Nouvelle saisie du mot de passe, notification sur l\'ancien numéro et délai avant le premier versement sur le nouveau numéro (durée à définir).</div>'
        + '<h3 class="t">Parrainage et affiliation</h3><div class="info">Les points de parrainage historiques et les commissions d\'affiliation sont deux mécanismes distincts. Pour une vente apportée par un affilié, seule la commission s\'applique : pas de double rémunération. Règles à valider au LOT 04.</div>'
    )
    add(
        "A07",
        "Profil, protection du changement de numéro, parrainage / affiliation",
        a7,
        [
            "Contrôle contre la prise de contrôle de compte (revue R-06). Message de non-cumul ; règles de conflit non figées (AR-8)."
        ],
        "AR-8 ; AR-13",
    )
    add(
        "A08",
        "États vides et erreurs",
        entete("AFFILIÉ")
        + '<div class="vide"><h2 class="t">Aucune vente pour le moment</h2><p class="petit">Partagez votre lien : vos ventes apparaîtront ici dès qu\'un client réserve.</p>'
        + btn("Partager mon lien")
        + "</div>"
        + alerte(
            "Impossible de charger vos ventes",
            "Vérifiez votre connexion et réessayez. Vos informations ne sont pas perdues.",
            "alert",
        ),
        ["États vides rédigés ; erreurs sans jargon."],
        "PP9",
    )
    return E, S
