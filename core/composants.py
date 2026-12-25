"""Registre des composants communs (E02-D) : nom, rôle, clavier, équivalent mobile, états montrés au catalogue.

32 entrées viennent de l'inventaire E01-D ; « panneau » est ajouté (surface commune aux 24 maquettes) : 33 au total.
"""

from typing import NamedTuple


class Composant(NamedTuple):
    cle: str
    nom: str
    usage: str
    clavier: str
    mobile: str
    etats: tuple[str, ...]


REGISTRE = tuple(
    Composant(*ligne)
    for ligne in (
        (
            "panneau",
            "Panneau",
            "Regrouper un sujet et ses actions.",
            "Aucun arrêt propre ; suit l'ordre du contenu.",
            "Card, Section",
            ("repos",),
        ),
        (
            "bouton",
            "Bouton",
            "Déclencher une action. Un seul bouton or par vue.",
            "Tab, Entrée ou Espace.",
            "Btn (kit)",
            ("repos", "désactivé", "chargement", "danger"),
        ),
        (
            "lien",
            "Lien",
            "Aller à une autre page. Toujours souligné dans un texte.",
            "Tab, Entrée.",
            "T avec rôle link",
            ("repos",),
        ),
        (
            "carte-produit",
            "Carte produit",
            "Présenter un article réel : visuel, nom, prix, stock.",
            "Un arrêt pour la fiche, un par action.",
            "ProductTile",
            ("repos", "rupture"),
        ),
        (
            "fiche-produit",
            "Fiche produit",
            "Choisir un format et acheter.",
            "Formats aux flèches, puis bouton d'achat.",
            "ProductScreen",
            ("repos", "indisponible"),
        ),
        (
            "menu",
            "Menu principal",
            "Rejoindre les entrées de la plateforme.",
            "Tab ; page active annoncée.",
            "TabBar",
            ("repos", "actif"),
        ),
        (
            "barre-basse",
            "Barre de navigation basse",
            "Garder les entrées à portée du pouce.",
            "Tab ; ne recouvre jamais l'élément ciblé.",
            "TabBar",
            ("repos", "actif"),
        ),
        (
            "tiroir",
            "Tiroir",
            "Filtres ou sac sans quitter la page.",
            "Focus retenu, Échap ferme, focus rendu.",
            "Modal en feuille",
            ("repos",),
        ),
        (
            "filtres",
            "Filtres",
            "Réduire une liste selon des données réelles.",
            "Tab, Espace pour cocher.",
            "FilterSheet",
            ("repos", "vide"),
        ),
        (
            "champ",
            "Formulaire et champ",
            "Saisir une donnée, avec aide et erreur reliées.",
            "Tab ; l'erreur est annoncée.",
            "Field",
            ("repos", "erreur", "désactivé"),
        ),
        (
            "selecteur",
            "Sélecteur",
            "Choisir une option parmi peu.",
            "Tab ou flèches selon le contrôle.",
            "Chip",
            ("repos", "actif"),
        ),
        (
            "tableau",
            "Tableau",
            "Comparer des lignes ; trois densités, mêmes droits.",
            "Tab d'un lien au suivant ; défilement au clavier.",
            "Row",
            ("repos", "vide"),
        ),
        (
            "graphique",
            "Graphique",
            "Montrer une évolution, toujours avec son tableau.",
            "Le tableau équivalent s'ouvre à Entrée.",
            "Line (valeurs)",
            ("repos", "vide"),
        ),
        (
            "indicateur",
            "Indicateur",
            "Un chiffre réel, son nom, sa période.",
            "Un arrêt s'il mène au détail.",
            "Card",
            ("repos", "alerte"),
        ),
        (
            "statut",
            "Badge et statut",
            "Dire un état par une icône et un mot.",
            "Aucun arrêt.",
            "Badge",
            ("ok", "attente", "erreur", "info", "désactivé"),
        ),
        (
            "notification",
            "Notification",
            "Confirmer un résultat donné par le serveur.",
            "Bouton Fermer atteignable ; les erreurs restent.",
            "ToastProvider",
            ("ok", "erreur"),
        ),
        (
            "dialogue",
            "Dialogue de confirmation",
            "Rappeler la conséquence avant une action sensible.",
            "Focus retenu, Échap annule.",
            "ConfirmProvider",
            ("repos",),
        ),
        (
            "vide",
            "État vide",
            "Dire ce qui manque et proposer la suite.",
            "Un arrêt sur l'action.",
            "EmptyState",
            ("vide",),
        ),
        (
            "chargement",
            "Chargement",
            "Réserver la place du contenu attendu.",
            "Aucun arrêt ; zone annoncée occupée.",
            "Skeleton",
            ("chargement",),
        ),
        (
            "erreur",
            "Erreur",
            "Dire ce qui a échoué et comment reprendre.",
            "Un arrêt sur Réessayer.",
            "ErrorState",
            ("erreur",),
        ),
        (
            "pagination",
            "Pagination",
            "Parcourir une longue liste.",
            "Tab ; page courante annoncée.",
            "FlatList",
            ("repos", "actif"),
        ),
        (
            "recherche",
            "Recherche",
            "Trouver un article, une commande, un client.",
            "⌘K ou Ctrl K dans WORKSHOP ; Entrée valide.",
            "SearchScreen",
            ("repos",),
        ),
        (
            "sac",
            "Sac",
            "Revoir les lignes, les totaux et continuer.",
            "Quantités puis suppression, puis achat.",
            "CartScreen",
            ("repos", "vide"),
        ),
        (
            "galerie",
            "Galerie",
            "Voir les photographies réelles du produit.",
            "Une vignette par arrêt.",
            "Photo",
            ("repos",),
        ),
        (
            "financier",
            "Composant financier",
            "Montant en FCFA entiers, avec son état.",
            "Aucun arrêt ; montant lu en entier.",
            "Price, Line",
            ("attente", "ok"),
        ),
        (
            "connexion",
            "Connexion",
            "Entrer dans un espace. Message identique en cas d'échec.",
            "Tab, Entrée valide ; collage permis.",
            "LoginScreen",
            ("repos", "erreur"),
        ),
        (
            "mfa",
            "Double authentification et passkey",
            "Prouver l'identité avec un second facteur.",
            "Code collable ; passkey en alternative.",
            "CodeScreen",
            ("repos",),
        ),
        (
            "sessions",
            "Sessions",
            "Voir les accès ouverts et les fermer.",
            "Un arrêt par session à fermer.",
            "SecurityScreen",
            ("repos",),
        ),
        (
            "reauthentification",
            "Réauthentification",
            "Redemander une preuve avant une action sensible.",
            "Focus sur le champ, Échap annule.",
            "ConfirmProvider",
            ("repos",),
        ),
        (
            "double-validation",
            "Double validation",
            "Deux personnes distinctes pour une décision financière.",
            "Un arrêt par décision.",
            "WORKSHOP seulement",
            ("attente",),
        ),
        (
            "alerte-securite",
            "Alerte de sécurité",
            "Signaler un accès inhabituel et l'action à faire.",
            "Un arrêt sur l'action.",
            "Badge et Card",
            ("attente",),
        ),
        (
            "permission",
            "Permission insuffisante",
            "Dire que l'accès manque, sans décrire la ressource.",
            "Un arrêt sur le retour.",
            "ErrorState",
            ("info",),
        ),
        (
            "transaction",
            "État de transaction",
            "Suivre une opération, étape par étape.",
            "Aucun arrêt ; étape courante annoncée.",
            "TimelineScreen",
            ("attente", "ok", "erreur"),
        ),
    )
)

MATIERES = (
    ("metal", "Métal brossé", "Action principale et filets."),
    ("verre", "Verre fumé", "Une seule surface flottante par vue."),
    ("satin", "Satin", "Bandeau éditorial."),
    ("pierre", "Pierre", "Surface de travail."),
    ("obsidienne", "Obsidienne", "Fond de page mis en valeur."),
)
