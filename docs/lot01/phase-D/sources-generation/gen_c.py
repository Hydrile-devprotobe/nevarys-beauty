from gen_beauty import PROD
from lib import *


def champs_form(prefix="", compact=False):
    """Formulaire de réservation : mêmes champs dans les trois variantes."""
    h = (
        '<fieldset class="vertical"><legend class="petit"><b>Format</b></legend>'
        + option("50 ml — 15 000 FCFA", True, nom="v" + prefix)
        + option("100 ml — 24 000 FCFA", False, nom="v" + prefix)
        + "</fieldset>"
    )
    h += '<div class="ligne"><span><b>Quantité</b></span>' + stepper(1) + "</div>"
    h += (
        '<div class="rang">'
        + champ("Prénom", "", ident="prenom", autocomplete="given-name")
        + champ("Nom", "", ident="nom", autocomplete="family-name")
        + "</div>"
    )
    h += champ(
        "Téléphone",
        "",
        aide=None if compact else "Exemple : 6 00 00 00 00 (9 chiffres). Nous vous rappelons à ce numéro.",
        type="tel",
        ident="tel",
        autocomplete="tel-national",
        extra='inputmode="tel"',
    )
    h += (
        '<fieldset class="vertical"><legend class="petit"><b>Ville</b></legend><div class="rang">'
        + option("Douala", True, nom="ville" + prefix)
        + option("Yaoundé", False, nom="ville" + prefix)
        + option("Autre ville", False, nom="ville" + prefix)
        + "</div></fieldset>"
    )
    h += champ(
        "Quartier",
        "",
        aide=None
        if compact
        else "Écrivez votre quartier : des suggestions apparaissent. S'il n'y est pas, écrivez-le quand même : nous le vérifierons par téléphone.",
        ident="quartier",
        extra='list="quartiers" autocomplete="off"',
    )
    h += '<datalist id="quartiers"><option value="Akwa"><option value="Bonanjo"></datalist>'
    return h


RAPPEL = "Nous vous rappelons pendant nos horaires, dans l'ordre d'arrivée (aucun délai précis n'est garanti). Gardé pour vous jusqu'à l'heure limite de votre confirmation, puis remis en vente automatiquement."


def vitrine(titre=PROD):
    return (
        f'<span class="surtitre">Parfums</span><h2 class="t">{e(titre)}</h2><p class="prix">À partir de 15 000 FCFA</p>'
    )


def build_formulaires():
    E, S = [], []

    def add(i, t, c, n, tg, cl="", b=None):
        E.append(ecran(i, t, c, n, tg, cl, b))
        S.append((i, t))

    ent = entete("NÉVARYS", '<a href="#">Rechercher</a> · <a href="#">Ma réservation</a>')
    # Variante A : formulaire intégré compact
    a = (
        ent
        + img("photo produit", "ban")
        + vitrine()
        + '<form id="formulaire" class="cadre sanspad" aria-labelledby="titre-a"><h3 class="t" id="titre-a">Réserver — sans paiement</h3>'
        + champs_form("a", True)
        + '<div class="info"><b>Votre réservation</b> : 15 000 FCFA × 1 = 15 000 FCFA. Livraison : prix confirmé par téléphone. <b>Total estimé hors livraison : 15 000 FCFA.</b></div>'
        + btn("Réserver")
        + f'<p class="petit">{RAPPEL}</p></form>'
        + '<p class="petit">Notes de tête, de cœur et de fond (texte fictif).</p>'
        + '<div class="info">Une question ? <a href="#numero-a-configurer">Appeler</a> · <a href="#numero-a-configurer">WhatsApp</a> (numéros configurables, exemples non opérationnels)</div>'
    )
    add(
        "F-A",
        "Variante A — formulaire intégré compact sur la fiche (mobile)",
        a,
        [
            "Un seul écran : photo 16/9, titre, prix, puis le formulaire ; aides courtes ; pas de bouton intermédiaire. Mesures de position : tableau de comparaison du rapport.",
            "Avantages : zéro étape supplémentaire, saisies toujours visibles ; inconvénient : le bas du formulaire dépasse l'écran (défilement).",
        ],
        "PP1 ; DR-10",
    )
    # Variante B : bouton persistant + feuille
    b = (
        ent
        + img("photo produit", "ban")
        + vitrine()
        + '<ul class="liste"><li>Réserver sans payer, sans compte.</li><li>Nous vous rappelons pour confirmer.</li><li>Gardé pour vous pendant une durée limitée.</li></ul><p class="petit">Notes de tête, de cœur et de fond (texte fictif).</p>'
        + '<div class="barre-persistante"><span class="prix">15 000 FCFA</span>'
        + btn("Réserver")
        + "</div>"
    )
    add(
        "F-B1",
        "Variante B — bouton persistant « Réserver » (mobile, feuille fermée)",
        b,
        [
            "Le bouton reste visible en bas de l'écran (sticky) : l'action est atteignable sans défilement ; le focus n'est jamais masqué par la barre (WCAG 2.4.11 : marge de défilement à prévoir).",
            "Le formulaire s'ouvre dans une feuille accessible (F-B2).",
        ],
        "PP1 ; DR-10",
    )
    bf = (
        ent
        + '<div class="voile"><div class="feuille" role="dialog" aria-modal="true" aria-labelledby="titre-b"><span class="poignee" aria-hidden="true"></span><div class="ligne"><h3 class="t" id="titre-b">Réserver — sans paiement</h3>'
        + btn("Fermer", "sec petit-b", label="Fermer le formulaire")
        + "</div>"
        + '<form class="cadre sanspad" aria-labelledby="titre-b">'
        + champs_form("b", True)
        + '<div class="info">Total estimé hors livraison : 15 000 FCFA. Livraison : prix confirmé par téléphone.</div>'
        + btn("Réserver")
        + f'<p class="petit">{RAPPEL}</p></form></div></div>'
    )
    add(
        "F-B2",
        "Variante B — feuille de formulaire ouverte (dialogue modal accessible)",
        bf,
        [
            "Dialogue modal : role=dialog, aria-modal, titre associé, focus placé sur le premier champ puis rendu au bouton « Réserver » à la fermeture, Échap ferme, saisies conservées si on ferme et rouvre ; fond inerte.",
            "Risques : clavier virtuel qui masque le bouton (feuille défilante), perte de contexte du produit ; à tester sur Android.",
        ],
        "PP1 ; DR-10",
    )
    # Variante C : écran dédié
    c1 = (
        ent
        + img("photo produit", "ban")
        + vitrine()
        + '<ul class="liste"><li>Réserver sans payer, sans compte.</li><li>Nous vous rappelons pour confirmer.</li></ul>'
        + btn("Réserver", href="#")
        + '<p class="petit">Notes de tête, de cœur et de fond (texte fictif).</p>'
    )
    add(
        "F-C1",
        "Variante C — fiche avec bouton menant à un écran dédié (mobile)",
        c1,
        [
            "La fiche reste légère ; « Réserver » ouvre une page dédiée /reserver (adresse indicative), utile aussi pour les liens WhatsApp et affiliés."
        ],
        "PP1 ; DR-10",
    )
    c2 = (
        entete("NÉVARYS", '<a href="#">← Retour au produit</a>')
        + '<h2 class="t">Réserver — sans paiement</h2><div class="carte"><b>Eau de parfum « Kaly »</b><span class="petit">15 000 FCFA — le format se choisit ci-dessous</span></div>'
        + '<form class="cadre sanspad" aria-label="Réserver">'
        + champs_form("c", True)
        + '<div class="info">Total estimé hors livraison : 15 000 FCFA. Livraison : prix confirmé par téléphone.</div>'
        + btn("Réserver")
        + f'<p class="petit">{RAPPEL}</p></form>'
    )
    add(
        "F-C2",
        "Variante C — écran dédié de réservation (mobile)",
        c2,
        [
            "Le formulaire commence en haut de l'écran ; le bouton de retour conserve le contexte. Coût : une navigation de plus ; avantage : lisibilité et faible hauteur avant le premier champ."
        ],
        "PP1 ; DR-10",
    )
    return E, S


def accueil_c4():
    E, S = [], []

    def add(i, t, c, n, tg, cl="", b=None):
        E.append(ecran(i, t, c, n, tg, cl, b))
        S.append((i, t))

    from gen_autres import carte_produit, cats, recherche

    base = entete("NÉVARYS", '<a href="#">Rechercher</a> · <a href="#">Ma réservation</a>')
    reass = '<p class="petit"><b>Réservez sans payer.</b> Nous vous rappelons pour confirmer, puis nous convenons ensemble de la livraison.</p>'
    c4 = (
        base
        + recherche()
        + cats()
        + reass
        + '<h3 class="t">Meilleures ventes</h3><div class="grille">'
        + carte_produit("Produit A")
        + carte_produit("Produit B")
        + carte_produit("Produit C")
        + carte_produit("Produit D")
        + "</div>"
    )
    add(
        "C4-M",
        "Variante C4 « Boutique d'abord + réassurance courte » — mobile 390 px",
        c4,
        [
            "C2 avec une ligne de réassurance C3 (DR-1) : garde la découverte immédiate tout en expliquant le principe. À comparer, pas à choisir."
        ],
        "PP1 ; DR-1",
    )
    c4d = (
        base
        + '<div class="deux">'
        + recherche()
        + cats()
        + "</div>"
        + reass
        + '<h2 class="t">Meilleures ventes</h2><div class="grille quatre">'
        + "".join(carte_produit(f"Produit {x}") for x in "ABCDEFGH")
        + "</div>"
    )
    add("C4-D", "Variante C4 — bureau", c4d, ["Même principe en grille de 8 produits."], "DR-1", "large")
    return E, S


def build_systeme():
    E, S = [], []

    def add(i, t, c, n, tg, cl="", b=None):
        E.append(ecran(i, t, c, n, tg, cl, b))
        S.append((i, t))

    # Palette
    sw = [
        ("Nocturne", "#120A18", "fond de page"),
        ("Impérial", "#230D30", "fond de marque ; texte sur or"),
        ("Or champagne", "#E6C477", "accent d'action unique"),
        ("Blanc soyeux", "#FAF4FA", "texte principal"),
        ("Magenta signature", "#E500A4", "décor et grands textes seulement"),
        ("Magenta sombre", "#C4008C", "fond de bouton d'accent (texte blanc)"),
    ]
    tab = (
        '<table class="t"><caption>Couleurs de marque (valeurs du dépôt)</caption><thead><tr><th scope="col">Nom</th><th scope="col">Valeur</th><th scope="col">Usage</th></tr></thead><tbody>'
        + "".join(f'<tr><th scope="row">{n}</th><td>{v}</td><td>{u}</td></tr>' for n, v, u in sw)
        + "</tbody></table>"
    )
    add(
        "S01",
        "Couleurs, typographie et logo",
        entete("NÉVARYS")
        + '<h2 class="t">Imperial Nocturne — jetons</h2>'
        + tab
        + '<h3 class="t">Typographie</h3><p>Titres : Playfair Display. Texte : Manrope. Échelle : 14 · 16 · 18 · 22 · 28 · 36 px ; texte courant 16 px ; plancher 14 px.</p>'
        + '<h3 class="t">Logo : référence canonique proposée</h3><div class="grille"><div class="carte"><img src="../../../../static/img/nevarys-beauty-ivoire.svg" alt="Logo NÉVARYS BEAUTY (version claire)" width="150" height="41"><span class="petit">static/img : or #E6C477, ivoire #FAF4FA</span></div><div class="carte"><img src="../../../../static/img/monogramme-nevarys-or.svg" alt="Monogramme NÉVARYS or" width="60" height="60"><span class="petit">Monogramme or</span></div></div>'
        + '<p class="petit">Proposition : prendre comme référence le jeu de static/img (couleurs = jetons), aligner la version sombre #24072E sur le violet impérial #230D30 (écart minime) et retirer les doublons divergents de identite/ (or #E8B74E, ivoire #FFF8EC). Aucune nouvelle identité ; aucune modification de fichier de logo n\'est faite ici.</p>',
        [
            "Logo : 3 des 6 SVG diffèrent entre identite/ et static/img (A1). La référence canonique proposée est une décision à valider, sans changement de logo."
        ],
        "AR-10 ; DEC-235",
    )
    # boutons et champs : états
    bt = (
        '<h2 class="t">Boutons</h2><div class="cadre sanspad">'
        + btn("Principal : Réserver")
        + btn("Secondaire : Copier le lien", "sec")
        + btn("Tertiaire : Annuler", "tert")
        + btn("Désactivé : Envoi en cours…", "off")
        + btn("Accent (grande action rare)", "accent")
        + "</div>"
        + '<h2 class="t">Champs et choix</h2><div class="cadre sanspad">'
        + champ("Champ au repos", "", ident="r1", aide="Aide courte sous le libellé.")
        + champ("Champ en erreur", "abc", erreur="Message précis, constructif, sans blâme.", ident="r2")
        + '<fieldset class="vertical"><legend><b>Options</b></legend>'
        + option("Option sélectionnée", True, nom="s")
        + option("Option disponible", False, nom="s")
        + option("Option indisponible", False, True, nom="s")
        + "</fieldset>"
        + stepper(2)
        + "</div>"
    )
    add(
        "S02",
        "Boutons, champs, options : états (repos, erreur, désactivé) et focus visible",
        bt,
        [
            "Focus : anneau 3 px or clair #FFE1A0 avec écart de 2 px, visible sur toutes les surfaces ; testé par script (clavier).",
            "Désactivé = aria-disabled avec texte lisible (contraste ≥ 7:1), jamais invisible.",
            "Le magenta n'est jamais utilisé comme texte normal.",
        ],
        "DEC-235, DEC-251",
    )
    st = (
        '<h2 class="t">États et statuts</h2><div class="rang">'
        + badge("Reçue", True)
        + badge("Confirmée")
        + badge("En attente")
        + badge("À vérifier", False, True)
        + badge("Échoué", False, True)
        + "</div>"
        + '<div class="alerte" role="alert"><b>Alerte critique</b>Incident de sécurité (exemple fictif). <a href="#">Ouvrir le journal de sécurité</a></div>'
        + '<div class="alerte ok" role="status"><b>Réservation enregistrée</b>Confirmation affichée avec référence et lien.</div>'
        + '<h3 class="t">Chargement (squelette)</h3><div class="carte" aria-busy="true"><span class="squelette bloc"></span><span class="squelette"></span><span class="squelette"></span></div><p class="petit" role="status">Chargement en cours… (le mouvement est supprimé si l\'utilisateur préfère moins d\'animation)</p>'
        + '<h3 class="t">État vide</h3><div class="vide"><h4 class="m0">Aucune réservation à rappeler</h4><p class="petit m0">Les nouvelles réservations apparaîtront ici.</p></div>'
        + '<h3 class="t">Erreur de chargement</h3><div class="alerte" role="alert"><b>Impossible de charger cette page</b>Vérifiez votre connexion et réessayez. Vos informations ne sont pas perdues.</div>'
        + btn("Réessayer", "sec")
    )
    add(
        "S03",
        "États : statuts, alertes, chargement, vide, erreur",
        st,
        [
            "Chaque état = couleur + mot + symbole ; un seul message assertif à la fois (role=alert), les autres en role=status."
        ],
        "PP9",
    )
    pm = (
        entete("WORKSHOP", '<a href="#">Compte</a>')
        + '<h2 class="t">Permissions et consultation seule</h2><div class="alerte ok" role="status"><b>Consultation seule</b>Vous pouvez consulter cette page mais pas modifier. Les boutons d\'action ne sont pas affichés.</div>'
        + '<ul class="liste"><li><div class="ligne"><b>Retrait R-0412</b>'
        + badge("Demandé", True)
        + '</div><span class="petit">20 000 FCFA · MTN MoMo ****0000</span></li></ul>'
        + '<div class="vide"><h4 class="m0">Accès refusé</h4><p class="petit m0">Votre rôle ne donne pas accès à cette page. Les actions que vous pouvez faire sont sur l\'Accueil.</p>'
        + btn("Retour à l'accueil", "sec", href="#")
        + "</div>"
    )
    add(
        "S04",
        "Consultation seule et accès refusé (permissions côté serveur)",
        pm,
        [
            "En consultation seule, les écrans d'action montrent les données sans les boutons d'action (cas C-18 de la phase B) ; l'accès refusé est géré côté serveur, pas seulement masqué."
        ],
        "DEC-206",
    )
    pied = (
        entete("NÉVARYS")
        + '<p class="petit">Exemple de pied de page (tous les écrans publics) :</p><div class="pied"><ul><li><a href="#">Aide</a></li><li><a href="#">Conditions de réservation et de vente</a></li><li><a href="#">Retours et rétractation</a></li><li><a href="#">Confidentialité</a></li><li><a href="#">Mentions légales</a></li><li><a href="#">À propos</a></li></ul><div class="rang">'
        + btn("Nous appeler", "sec")
        + btn("Écrire sur WhatsApp", "sec")
        + '</div><p class="petit m0">Heures d\'ouverture (exemple) : lun–sam 8 h–19 h, heure de Douala. Les boutons d\'appel et WhatsApp sont masqués tant que les numéros ne sont pas configurés.</p><p class="petit m0">© NÉVARYS BEAUTY — textes juridiques à venir.</p></div>'
    )
    add(
        "S05",
        "Pied de page",
        pied,
        [
            "Rattache FAQ, À propos et textes légaux (aujourd'hui sans lien entrant : A3) ; contacts masqués tant que non configurés."
        ],
        "PP9",
    )
    pied2 = (
        entete("NÉVARYS")
        + '<p class="petit">Numéros configurés (exemple fictif) : les boutons de contact apparaissent.</p><div class="pied"><ul><li><a href="#">Aide</a></li><li><a href="#">À propos</a></li><li><a href="#">Mentions légales</a></li></ul>'
        + btn("Nous appeler", "sec", href="#numero-a-configurer")
        + btn("Écrire sur WhatsApp", "sec", href="#numero-a-configurer")
        + '</div><p class="petit m0">Dans le prototype interactif, un numéro FICTIF (+237 6 00 00 00 00) est saisi dans les paramètres ; aucun message n\'est envoyé automatiquement.</p>'
    )
    add(
        "S05b",
        "Pied de page — numéros configurés",
        pied2,
        [
            "Deuxième état de S05 : contacts visibles. Les liens pointent ici vers une explication, jamais vers un faux numéro."
        ],
        "PP9",
    )
    return E, S
