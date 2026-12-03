from lib import *

PROD = "Eau de parfum « Kaly »"


def formulaire(erreurs=None, valeurs=None, ville_autre=False, ferme=False, envoi=False, limite=False, stock=None):
    erreurs = erreurs or {}
    v = valeurs or {}
    h = '<form id="formulaire" class="cadre sanspad" aria-labelledby="titre-form">'
    h += '<h3 class="t" id="titre-form">Réserver — sans paiement</h3><p class="petit">Tous les champs sont obligatoires.</p>'
    if limite:
        h += alerte(
            "Vous avez déjà 3 réservations en cours avec ce numéro.",
            "Terminez ou annulez l'une d'elles, ou appelez-nous : nous pouvons vous aider.",
        )
    h += (
        '<fieldset class="vertical"><legend class="petit"><b>Format</b></legend>'
        + option("50 ml — 15 000 FCFA", True, nom="v")
        + option("100 ml — 24 000 FCFA", False, nom="v")
        + "</fieldset>"
    )
    h += '<div class="ligne"><span><b>Quantité</b></span>' + stepper(v.get("q", 1)) + "</div>"
    if stock is not None:
        h += f'<p class="petit" role="status">Stock limité : {stock} au maximum par réservation.</p>'
    h += (
        '<div class="rang">'
        + champ("Prénom", v.get("prenom", ""), erreur=erreurs.get("prenom"), ident="prenom", autocomplete="given-name")
        + champ("Nom", v.get("nom", ""), erreur=erreurs.get("nom"), ident="nom", autocomplete="family-name")
        + "</div>"
    )
    h += champ(
        "Téléphone",
        v.get("tel", ""),
        aide="Exemple : 6 00 00 00 00 (9 chiffres). Nous vous rappelons à ce numéro.",
        erreur=erreurs.get("tel"),
        type="tel",
        ident="tel",
        autocomplete="tel-national",
        extra='inputmode="tel"',
    )
    h += (
        '<fieldset class="vertical"><legend class="petit"><b>Ville</b></legend>'
        + option("Douala", not ville_autre, nom="ville")
        + option("Yaoundé", False, nom="ville")
        + option("Autre ville", ville_autre, nom="ville")
        + "</fieldset>"
    )
    if ville_autre:
        h += champ(
            "Votre ville",
            "Bafoussam",
            ident="ville2",
            aide="Nous vérifions avec vous si la livraison est possible. Aucune livraison n'est promise à ce stade.",
        )
    h += champ(
        "Quartier",
        v.get("quartier", ""),
        aide="Écrivez votre quartier : des suggestions apparaissent. S'il n'y est pas, écrivez-le quand même : nous le vérifierons avec vous par téléphone.",
        erreur=erreurs.get("quartier"),
        ident="quartier",
        extra='list="quartiers" autocomplete="off"',
    )
    h += '<datalist id="quartiers"><option value="Akwa"><option value="Bonanjo"><option value="Bonapriso"></datalist>'
    h += '<div class="info"><b>Votre réservation</b><br>15 000 FCFA × 1 = 15 000 FCFA<br>Livraison : son prix est confirmé par téléphone (rien n\'est payé maintenant).<br><b>Total estimé hors livraison : 15 000 FCFA</b></div>'
    if limite:
        h += btn("Nous appeler") + btn("Retrouver une réservation", "sec")
    else:
        h += btn("Envoi en cours…" if envoi else "Réserver", "off" if envoi else "")
    if ferme:
        h += "<p class=\"petit\">Nous sommes fermés : votre réservation est enregistrée et sera traitée à l'ouverture, dans l'ordre d'arrivée.</p>"
    else:
        h += "<p class=\"petit\">Nous vous rappelons pendant nos horaires (lun–sam 8 h–19 h, heure de Douala), dans l'ordre d'arrivée ; aucun délai précis n'est garanti. Le produit est gardé pour vous jusqu'à l'heure limite indiquée sur votre confirmation, puis remis en vente automatiquement.</p>"
    h += "</form>"
    return h


def fiche_page(corps_form, extra_haut=""):
    return (
        entete("NÉVARYS", '<a href="#">Rechercher</a> · <a href="#">Ma réservation</a>')
        + extra_haut
        + '<div class="deux"><div>'
        + img("photo produit", "ban")
        + '</div><div class="cadre sanspad">'
        + f'<span class="surtitre">Parfums</span><h2 class="t">{e(PROD)}</h2><p class="prix">À partir de 15 000 FCFA</p>'
        + '<div class="mobile-seul">'
        + btn("Réserver ↓", "sec", href="#REF-FORM")
        + "</div>"
        + corps_form
        + "</div></div>"
        + '<p class="petit">Notes de tête, de cœur et de fond (texte fictif).</p>'
        + '<div class="info">Une question ? <a href="#numero-a-configurer">Appeler</a> · <a href="#numero-a-configurer">WhatsApp</a></div>'
    )


def build():
    E, sommaire = [], []

    def add(ident, titre, corps, notes, tags, classe="", bandeau=None):
        E.append(ecran(ident, titre, corps, notes, tags, classe, bandeau))
        sommaire.append((ident, titre))

    add(
        "B01",
        "Fiche produit + formulaire de réservation (mobile 390 px, un seul bloc)",
        fiche_page(formulaire()),
        [
            "Un seul bloc en une colonne : format et quantité, puis identité, puis lieu (A4 P2). 5 saisies : prénom, nom, téléphone, ville, quartier. « Tous les champs sont obligatoires » dit une fois en tête.",
            "Photo compacte (16/9) et bouton « Réserver ↓ » (ancre) pour amener le formulaire plus haut : HYPOTHÈSE HB-01 à mesurer (profondeur de défilement) ; la revue a mesuré le premier champ à ~812 px avec une photo 4/3.",
            "Libellés visibles, type=tel, autocomplete, inputmode ; ni compte, ni panier, ni e-mail, ni opérateur, ni paiement (DEC-203). Bouton « Réserver » (le mot « Confirmer » est réservé à l'agent, pour éviter la confusion client/agent).",
            "Total estimé hors livraison ; les frais ne sont PAS inventés. Les valeurs 4 h, 30 min et les horaires viennent de paramètres configurables (jamais codés en dur) ; ils sont montrés ici en exemple.",
            "Numéros d'appel et WhatsApp : exemple fictif non opérationnel ; en production les boutons sont masqués tant que le numéro n'est pas configuré (W05).",
        ],
        "PP1 ; DEC-203, AR-1, AR-2, AR-7",
    )
    add(
        "B02",
        "Même écran en version bureau (≥ 768 px : photo à gauche, formulaire à droite)",
        fiche_page(formulaire()),
        ["Le formulaire reste un seul bloc (pas d'étapes) ; l'ancre « Réserver ↓ » disparaît."],
        "PP1 ; AR-4",
        "moyen",
    )
    add(
        "B03",
        "Erreurs à la soumission (résumé avec liens, saisies conservées)",
        fiche_page(
            formulaire(
                erreurs={
                    "tel": "Entrez un numéro de téléphone à 9 chiffres (exemple : 6 00 00 00 00).",
                    "prenom": "Indiquez votre prénom.",
                },
                valeurs={"nom": "Mbarga", "quartier": "Akwa"},
            ),
            extra_haut='<div class="alerte" role="alert" tabindex="-1"><b>2 informations à corriger</b><a href="#prenom-b03">Prénom</a> · <a href="#tel-b03">Téléphone</a>. Vos autres réponses sont conservées.</div>',
        ),
        [
            "Validation à la soumission : résumé en tête (le focus y est déplacé) avec LIENS vers chaque champ, et message précis près de chaque champ (AR-3 ; A4 P9-P10).",
            "Le téléphone est validé APRÈS saisie complète, pas à chaque frappe ; format à 9 chiffres commençant par 6 (option, A6).",
            "L'erreur n'est pas signalée par la seule couleur : bordure épaisse + mot « Erreur : » + message (WCAG 3.3.1, 1.4.1). Un seul message assertif à la fois.",
        ],
        "PP1 ; AR-3",
    )
    add(
        "B04",
        "Ville hors liste (sans promesse de livraison)",
        fiche_page(formulaire(ville_autre=True)),
        [
            "« Autre ville » ouvre un champ libre ; message : aucune livraison n'est promise, vérification par le centre d'appels (DEC-227).",
            "Évite l'impasse « quartier absent = refus » du code actuel (A3).",
        ],
        "PP1, PP3 ; AR-2",
    )
    add(
        "B05",
        "Hors horaires d'ouverture",
        fiche_page(
            formulaire(ferme=True),
            extra_haut="<div class=\"alerte\" role=\"status\"><b>Nous sommes fermés.</b>Vous pouvez réserver. Nous ouvrons demain à 8 h (heure de Douala) ; votre réservation sera traitée à l'ouverture, dans l'ordre d'arrivée. Aucun délai précis n'est garanti.</div>",
        ),
        [
            "Option retenue pour la maquette (à valider, DR-2) : le décompte de détention commence à l'ouverture suivante ; alternative : détention prolongée jusqu'au rappel, plafonnée (AR-6).",
            "Risque : stock immobilisé la nuit ; atténué par le plafond par numéro, un plafond global par produit et la libération à l'expiration (R-01 de la revue).",
        ],
        "PP8 ; AR-6",
    )
    add(
        "B06",
        "Stock limité / format indisponible",
        fiche_page(
            formulaire(stock=2),
            extra_haut=info(
                "Le format 100 ml est indisponible pour le moment. Choisissez un autre format ou contactez-nous."
            ),
        ),
        [
            "La quantité est limitée au stock disponible ; le stock exact n'est pas affiché (« stock limité : 2 au maximum ») pour ne pas exposer l'inventaire (revue R-14).",
            "Produit entièrement indisponible : le formulaire est remplacé par « Indisponible » + autres produits + contact (A4 P16).",
        ],
        "PP9",
    )
    add(
        "B07",
        "3 réservations déjà actives pour ce numéro",
        fiche_page(formulaire(limite=True, valeurs={"tel": "6 00 00 00 00"})),
        [
            "Le message est placé AU-DESSUS du formulaire et le bouton « Réserver » est remplacé par « Nous appeler » (pas de bouton grisé) ; aucune information sur les autres réservations n'est affichée (pas de fuite).",
            "Plafond partagé et appliqué côté serveur (AR-6) ; limites complémentaires par appareil/IP et plafond global par produit à spécifier en phase E (revue R-01).",
        ],
        "PP9 ; AR-6",
    )
    add(
        "B08",
        "Envoi en cours, perte de connexion et double soumission",
        fiche_page(
            formulaire(
                envoi=True, valeurs={"prenom": "Awa", "nom": "Mbarga", "tel": "6 00 00 00 00", "quartier": "Akwa"}
            ),
            extra_haut='<div class="alerte" role="alert"><b>Connexion perdue</b>Vos informations sont conservées. Nous réessayons dès que la connexion revient.</div>'
            + btn("Réessayer"),
        ),
        [
            "Le bouton passe en « Envoi en cours… » (aria-disabled) après l'appui : pas de double envoi ; côté serveur, une clé d'idempotence renvoie la MÊME confirmation en cas de double soumission (A3 §12.2 g).",
            "En cas d'échec : formulaire rempli, bouton « Réessayer », aucun message technique.",
        ],
        "PP1, PP9 ; AR-3",
    )
    conf = (
        entete("NÉVARYS")
        + '<div class="alerte" role="status"><h2 class="t">Réservation enregistrée ✔</h2><p class="m4">Référence : <b>RSV-7K3Q-92</b></p>'
        + btn("Copier la référence", "sec petit-b", label="Copier la référence")
        + "</div>"
        + '<div class="carte"><b>Eau de parfum « Kaly » — 50 ml × 1</b><span>Total estimé hors livraison : 15 000 FCFA</span><span class="petit">Gardé pour vous jusqu\'à 18 h 02 (heure de Douala).</span></div>'
        + '<div class="carte"><h3 class="t">Et maintenant ?</h3><ol class="petit liste-num"><li>Nous vous appelons pendant nos horaires, dans l\'ordre d\'arrivée (aucun délai précis n\'est garanti).</li><li>Nous confirmons avec vous la disponibilité, la livraison et son prix.</li><li>Vous ne payez rien maintenant.</li></ol></div>'
        + '<div class="carte"><h3 class="t">Votre lien privé de suivi</h3><span class="petit casse">https://…/suivi/AbCdEf…(adresse longue et non devinable)</span>'
        + btn("Copier le lien privé", label="Copier le lien privé")
        + btn("Partager le lien", "sec")
        + "<p class=\"petit\"><b>Attention :</b> ce lien permet de <b>consulter</b> cette réservation. Ne le partagez qu'avec des personnes de confiance. L'annulation depuis un autre appareil demande une vérification. Vous pouvez aussi ne partager que la référence.</p></div>"
        + '<div class="rang">'
        + btn("Nous appeler", "sec")
        + btn("Écrire sur WhatsApp", "sec")
        + "</div>"
    )
    add(
        "B09",
        "Confirmation immédiate (autosuffisante : sans e-mail)",
        conf,
        [
            "Page qui se suffit à elle-même : référence copiable, ce qui se passe ensuite et quand, récapitulatif, contact direct, lien privé (GOV.UK, A4 P12). Heures cohérentes : reçue 14 h 02 → rappel avant 14 h 32 → détention jusqu'à 18 h 02 (exemple ; paramètres).",
            "Un titre h2 (pas un simple texte gras) ; le lien privé est présenté comme un secret : l'avertissement dit « consulter » et précise que l'annulation depuis un autre appareil demande une vérification (revue R-03, R-05) ; le message WhatsApp de partage est générique, sans donnée personnelle ; wa.me n'envoie rien automatiquement.",
            "Aucun lien « Créer mon espace » ici : le compte reste facultatif et hors de ce parcours (DEC-203). Aucun détail interne (états techniques, identifiants) n'est affiché.",
        ],
        "PP2 ; AR-7, AR-12",
    )
    conf_hh = (
        entete("NÉVARYS")
        + '<div class="alerte ok" role="status"><h2 class="t">Réservation enregistrée hors horaires ✔</h2><p class="m4">Référence : <b>RSV-7K3Q-93</b></p>'
        + btn("Copier la référence", "sec petit-b", label="Copier la référence RSV-7K3Q-93")
        + "</div>"
        + '<div class="carte"><b>Eau de parfum « Kaly » — 50 ml × 1</b><span class="petit">Nous sommes fermés (ouverture : demain 8 h, heure de Douala).</span></div>'
        + "<div class=\"carte\"><h3 class=\"t\">Et maintenant ?</h3><ol class=\"petit liste-num\"><li>Votre réservation sera traitée à l'ouverture, dans l'ordre d'arrivée. Aucun délai précis n'est garanti.</li><li>Le produit est gardé pour vous <b>au plus tard jusqu'à jeudi 18 h 02</b> (limite absolue). Passé ce moment sans rappel, il est remis en vente et nous vous le disons à l'ouverture.</li><li>Vous pouvez annuler à tout moment.</li></ol></div>"
        + btn("Copier le lien privé", label="Copier le lien privé de RSV-7K3Q-93")
        + "<p class=\"petit\">Aucun paiement n'est demandé. Ce lien permet de <b>consulter</b> la réservation ; l'annuler demande de passer par l'appareil d'origine ou une vérification.</p>"
    )
    add(
        "B09b",
        "Confirmation hors horaires (plafond absolu affiché, aucun délai promis)",
        conf_hh,
        [
            "Variante de B09 (DR-2) : la détention peut s'étendre jusqu'au rappel à l'ouverture mais reste plafonnée par un maximum ABSOLU paramétrable (W05) ; l'heure limite est affichée telle quelle, sans promesse de rappel.",
            "Paramètres chiffrés à valider au LOT 02 ; ils sont des exemples dans ce prototype.",
        ],
        "PP2, PP8 ; DR-2",
    )
    ligne_etat = '<ol class="frise" aria-label="Avancement"><li aria-current="step">Reçue<span class="petit"> (étape actuelle)</span></li><li>Confirmée</li><li>En préparation</li><li>En livraison</li><li>Livrée</li></ol>'

    def suivi(etat, extra=""):
        return (
            entete("NÉVARYS", '<a href="#">Ma réservation</a>')
            + f'<h2 class="t">Réservation RSV-7K3Q-92</h2>{etat}'
            + extra
            + '<div class="carte"><b>Eau de parfum « Kaly » — 50 ml × 1</b><span class="petit">Total estimé hors livraison : 15 000 FCFA</span></div>'
        )

    add(
        "B10",
        "Suivi sécurisé — états publics en langage simple",
        suivi(
            ligne_etat,
            btn("Partager ce lien", "sec")
            + btn("Annuler ma réservation", "tert")
            + btn("Nous contacter", "sec")
            + "<p class=\"petit\">Vous êtes sur l'appareil qui a fait la réservation : l'annulation est possible ici.</p>",
        ),
        [
            "États publics : Reçue, Confirmée, En préparation, En livraison, Livrée, Annulée, Expirée ; une liste ordonnée avec l'étape actuelle repérée aussi par le texte (pas seulement par la couleur). Table de correspondance interne → public : PARCOURS §11bis.",
            "Le lien n'est pas indexé et ne fuit pas par référent ni journal (AR-12). Annulation via le lien : voir B12.",
            "Distinction CONSULTATION / AUTORISATION d'annuler (DR-9) : le lien de consultation seul n'annule pas ; l'autorisation est liée à l'appareil d'origine (B10) ou à une vérification (B12b).",
        ],
        "PP2 ; AR-12",
    )
    add(
        "B11",
        "Lien perdu — récupération sécurisée",
        entete("NÉVARYS")
        + '<h2 class="t">Retrouver ma réservation</h2><div class="cadre sanspad">'
        + champ("Référence", "RSV-", ident="ref")
        + champ("Téléphone utilisé pour la réservation", "", type="tel", ident="tel2", autocomplete="tel-national")
        + btn("Demander un nouveau lien")
        + "</div>"
        + info(
            "Réponse identique que la référence existe ou non : « Si ces informations correspondent, nous vous rappelons au numéro enregistré. » Le centre d'appels vous rappelle au numéro enregistré et vérifie votre identité par des questions proportionnées (le produit réservé, le quartier) sans jamais lire vos informations à voix haute ; le nouveau lien remplace l'ancien, qui est révoqué."
        ),
        [
            "Option sans SMS : le centre d'appels rappelle UNIQUEMENT le numéro enregistré (jamais un autre numéro donné au téléphone), selon un script d'identification, avec journal (revue R-02). Limitation du débit des demandes.",
            "Si un SMS devient disponible, un code à usage unique pourra remplacer l'étape manuelle.",
        ],
        "PP2 ; AR-12",
    )
    add(
        "B12",
        "Annulation : appareil d'origine ou vérification indépendante (DR-9)",
        entete("NÉVARYS")
        + '<h2 class="t">Annuler ma réservation</h2><div class="alerte" role="alertdialog" aria-labelledby="t-ann"><b id="t-ann">Annuler cette réservation ?</b>Le produit sera remis en vente. Vous pourrez réserver à nouveau.</div>'
        + champ("Motif (facultatif)", "", ident="motif")
        + '<div class="rang">'
        + btn("Oui, annuler")
        + btn("Non, la garder", "sec")
        + "</div><hr>"
        + '<h3 class="t">Depuis un autre appareil</h3><div class="info">Ce lien permet de consulter la réservation, pas de l\'annuler. Pour annuler, nous vérifions que c\'est bien vous.</div>'
        + btn("Demander l'annulation", "sec")
        + '<p class="petit">Nous vous rappelons au numéro enregistré. Aucun numéro ni nom n\'est affiché ici. Plus tard : code de vérification par SMS, si disponible.</p>',
        [
            "Les 4 derniers chiffres du téléphone ne constituent PAS une authentification suffisante (DR-9) : ils sont retirés.",
            "Trois niveaux d'autorisation : consulter (lien), annuler depuis l'appareil d'origine (jeton d'annulation distinct, jamais dans le lien de partage), annuler ailleurs (vérification indépendante par rappel ; SMS à étudier).",
            "Fenêtre modale : nom accessible, focus déplacé dans la fenêtre puis rendu au bouton d'origine.",
        ],
        "PP2 ; DR-9",
    )
    add(
        "B12b",
        "Suivi ouvert sur un autre appareil : consulter, sans annuler directement",
        suivi(
            ligne_etat,
            btn("Demander l'annulation", "tert")
            + btn("Nous contacter", "sec")
            + '<p class="petit">Vous consultez cette réservation depuis un autre appareil : l\'annulation demande une vérification.</p>',
        ),
        ["Le lien de consultation partagé ne donne PAS le droit d'annuler (DR-9)."],
        "PP2 ; DR-9",
    )
    add(
        "B13",
        "Réservation expirée",
        suivi(
            "<p><b>Expirée</b> — la durée de détention est dépassée.</p>",
            "<div class=\"info\">Que s'est-il passé ? Nous n'avons pas pu vous joindre avant la fin du délai : le produit a été remis en vente. Ce que deviennent vos informations : durée de conservation à valider.</div>"
            + btn("Réserver à nouveau", href="#")
            + btn("Nous contacter", "sec"),
        ),
        [
            "Transposition de pages d'expiration GOV.UK (confiance faible, A4 P15) : dit ce qui s'est passé, ce qu'il advient des données, comment recommencer, contact avec horaires.",
            "Un avertissement avant expiration n'est possible que si un canal (appel, WhatsApp) existe.",
        ],
        "PP2, PP8",
    )
    add(
        "B14",
        "Mode d'achat « panier » (conservé, désactivable)",
        entete("NÉVARYS", '<a href="#">Panier</a>')
        + '<h2 class="t">Panier (mode conservé)</h2>'
        + info(
            "Le mode « panier » est CONSERVÉ pendant la migration et pilotable par paramètre ; panier, commande et paiement Mobile Money ne sont jamais obligatoires pour réserver. Écran existant non redessiné ici."
        )
        + '<div class="carte"><b>Paiement à la livraison</b><span class="petit">Compatible avec l\'architecture, désactivé au départ.</span></div>',
        ["Mode d'achat configurable : réservation (défaut V1), panier, les deux, catalogue seul."],
        "AR-4",
    )
    add(
        "B15",
        "Contact, informations légales, erreurs",
        entete("NÉVARYS", '<a href="#">Aide</a>')
        + '<h2 class="t">Nous contacter</h2><ul class="liste"><li><b>Appeler</b><span class="petit">Lun–sam 8 h–19 h, heure de Douala (exemple)</span></li><li><b>WhatsApp</b><span class="petit">Numéro professionnel configurable (exemple fictif, non opérationnel)</span></li><li><b>Retrouver ma réservation</b></li></ul>'
        + '<h3 class="t">Informations</h3><ul class="liste"><li>Conditions de réservation et de vente</li><li>Retours et rétractation (textes à venir)</li><li>Confidentialité et données personnelles</li><li>Mentions légales</li></ul>'
        + '<h2 class="t">Cette page est introuvable.</h2><p class="petit">Retournez à la boutique ou contactez-nous (avec nos horaires).</p>'
        + btn("Retour à la boutique", href="#"),
        [
            "Les liens FAQ / À propos / Collections, sans lien entrant aujourd'hui, sont rattachés au pied de page (A3).",
            "Page d'erreur : titre clair (h2/h1), 2-3 phrases, aucun code technique, issue utile ; pas de role=alert pour une page statique (A4 P16).",
        ],
        "PP9",
    )
    return E, sommaire


if __name__ == "__main__":
    E, S = build()
    print(len(E))
