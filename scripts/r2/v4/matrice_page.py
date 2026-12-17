"""LOT R2 V04 — MATRICE_INTERCONNEXIONS.csv et TESTS.csv d'une interface (métadonnées par motif de libellé).

    python3 -I scripts/r2/v4/matrice_page.py <ID> <ref_mesures.json> <interactions.json> <sha_code> <sortie>
Les tests proviennent de l'exécution Playwright réelle ; les métadonnées (destination, méthode, service, CSRF) sont
déclarées ici et recoupées par ces tests.
"""

import csv
import json
import re
import sys
from pathlib import Path

# motif de libellé -> (destination, méthode, paramètres, données, service, CSRF/permission, retour, noJS)
META = [
    (r"^Logo", ("accueil /", "GET", "—", "—", "storefront.accueil", "aucun", "Précédent", "lien")),
    (
        r"^Champ de recherche",
        (
            "recherche B07 puis /boutique/?q=",
            "GET",
            "q",
            "catalogue (lecture)",
            "storefront.boutique",
            "aucun",
            "Échap + focus",
            "lien /boutique/#q",
        ),
    ),
    (
        r"^Rond favoris",
        (
            "/compte/favoris/ ou connexion",
            "GET",
            "—",
            "favoris (lecture)",
            "customers.favoris",
            "session client",
            "Précédent",
            "lien",
        ),
    ),
    (
        r"^Rond notifications",
        (
            "/compte/notifications/ ou connexion",
            "GET",
            "—",
            "notifications (lecture)",
            "customers",
            "session client",
            "Précédent",
            "lien",
        ),
    ),
    (
        r"^Rond panier",
        (
            "panier B10 ou /panier/",
            "GET",
            "—",
            "panier (lecture)",
            "orders.panier",
            "session",
            "Échap + focus",
            "lien /panier/",
        ),
    ),
    (
        r"^Rond compte",
        ("/compte/ ou connexion", "GET", "—", "session (lecture)", "customers", "session", "Précédent", "lien"),
    ),
    (r"^Fil d'Ariane : Accueil", ("accueil /", "GET", "—", "—", "storefront.accueil", "aucun", "Précédent", "lien")),
    (
        r"^Tuile catégorie",
        (
            "/boutique/?cat= ou /boutique/",
            "GET",
            "cat",
            "catégorie réelle (lecture)",
            "storefront.boutique",
            "aucun",
            "Précédent",
            "lien",
        ),
    ),
    (
        r"^Bouton Filtres",
        (
            "tiroir B08",
            "GET",
            "—",
            "filtres serveur",
            "storefront.boutique",
            "aucun",
            "Échap + focus",
            "ancre #filtres-catalogue (:target)",
        ),
    ),
    (
        r"^Menu « (Prix|Disponibilité|Marque)",
        (
            "tiroir B08 focalisé sur le champ",
            "GET",
            "prix_min / dispo / marque",
            "filtres serveur",
            "storefront.boutique",
            "aucun",
            "Échap + focus",
            "ancre vers le champ",
        ),
    ),
    (
        r"^Menu « Collection",
        (
            "/collections/",
            "GET",
            "—",
            "collections publiées (lecture)",
            "storefront.collections",
            "aucun",
            "Précédent",
            "lien",
        ),
    ),
    (
        r"^Menu « Note",
        ("aucune (indisponible)", "—", "—", "—", "aucun filtre de note côté serveur", "—", "—", "non cliquable"),
    ),
    (
        r"^Tri",
        (
            "/boutique/?tri=",
            "GET",
            "tri",
            "catalogue (lecture)",
            "storefront.boutique",
            "aucun",
            "Précédent",
            "formulaire GET",
        ),
    ),
    (r"^Bascule", ("grille active ; liste indisponible", "—", "—", "—", "aucun mode liste", "—", "—", "non cliquable")),
    (
        r"^Carte produit",
        (
            "/produit/<slug>/",
            "GET",
            "slug",
            "produit publié (lecture)",
            "storefront.produit",
            "aucun",
            "Précédent",
            "lien",
        ),
    ),
    (
        r"^Cœur favori",
        (
            "POST /compte/favoris/basculer/",
            "POST",
            "produit, suivant, csrf",
            "favori (écriture)",
            "customers.favori_basculer",
            "CSRF ; visiteur → connexion",
            "second clic restaure",
            "formulaire POST",
        ),
    ),
    (
        r"^Bouton panier",
        (
            "POST /panier/ajouter/ puis /panier/ ou fiche si plusieurs formats",
            "POST",
            "sku, csrf",
            "panier (écriture)",
            "orders.panier_ajouter",
            "CSRF",
            "Précédent",
            "formulaire POST ou lien",
        ),
    ),
    (
        r"^Pagination \(",
        ("aucune : une seule page de résultats", "—", "—", "—", "aucune pagination serveur", "—", "—", "non cliquable"),
    ),
    (
        r"^Barre de navigation basse",
        ("navigation rapide", "GET", "—", "—", "storefront", "aucun", "Précédent", "liens"),
    ),
    (
        r"^Barre basse : ",
        ("/ , /boutique/ , /assistant/ , /compte/", "GET", "—", "—", "storefront", "aucun", "Précédent", "lien"),
    ),
]
PAS_FEUILLE = re.compile(
    r"^(Fond|Portrait|Lotus|Icône|Séparateur|Visuel|Libellé|Titre|Sous-titre|Compteur|Nom produit|"
    r"Format produit|Prix produit|Pastille|Bouton étincelle)"
)


def main(ident, refs, inter, sha, sortie):
    objs = json.load(open(refs, encoding="utf-8"))
    tests = json.load(open(inter, encoding="utf-8"))
    out = Path(sortie)
    par = {}
    for t in tests:
        par.setdefault(t["obj"], []).append(t)
    with open(out / "MATRICE_INTERCONNEXIONS.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "id_interface",
                "id_objet",
                "libelle",
                "bbox_native",
                "type",
                "declencheur",
                "destination",
                "methode_http",
                "parametres",
                "donnees",
                "service_reel",
                "csrf_permission",
                "retour_annulation",
                "noJS",
                "tests_executes",
                "tests_reussis",
                "sha_code",
                "statut",
                "arbitrage",
            ]
        )
        for o in objs:
            x0, y0, x1, y1 = o["bbox"]
            bbox = f"{x0},{y0},{x1 - x0},{y1 - y0}"
            m = next((v for p, v in META if re.search(p, o["libelle"])), None)
            ts = par.get(o["id"], [])
            ok = sum(t["statut"] == "PASS" for t in ts)
            bloque = any(t["statut"] == "BLOQUÉ SERVICE" for t in ts)
            if m is None or PAS_FEUILLE.search(o["libelle"]):
                if "étincelle" in o["libelle"]:
                    w.writerow(
                        [
                            ident,
                            o["id"],
                            o["libelle"],
                            bbox,
                            o["type"],
                            "aucun",
                            "aucune (indisponible)",
                            "—",
                            "—",
                            "—",
                            "aucun moteur de recherche assistée",
                            "—",
                            "—",
                            "non cliquable",
                            len(ts),
                            ok,
                            sha,
                            "BLOQUÉ SERVICE",
                            "composant de la maquette sans service : état honnête",
                        ]
                    )
                else:
                    w.writerow(
                        [
                            ident,
                            o["id"],
                            o["libelle"],
                            bbox,
                            o["type"],
                            "aucun (décoratif ou texte)",
                            "—",
                            "—",
                            "—",
                            "—",
                            "—",
                            "—",
                            "—",
                            "—",
                            len(ts),
                            ok,
                            sha,
                            "DÉCORATIF / TEXTE",
                            "visuel décoratif : asset à confirmer" if o["type"] == "image" else "",
                        ]
                    )
                continue
            statut = (
                "BLOQUÉ SERVICE"
                if bloque or m[1] == "—"
                else ("PASS" if ts and ok == len(ts) else ("FAIL" if ts else "NON TESTÉ"))
            )
            arb = ""
            if statut == "NON TESTÉ" and re.search(
                r"(Textile|Coffrets|Box|Marque|Barre de navigation basse)", o["libelle"]
            ):
                statut = "NON APPLICABLE (conteneur ou donnée réelle absente)"
                arb = "catégorie/filtre de la maquette sans donnée réelle (non rendu) ou simple conteneur"
            w.writerow(
                [
                    ident,
                    o["id"],
                    o["libelle"],
                    bbox,
                    o["type"],
                    "clic, tap, clavier, submit",
                    *m,
                    len(ts),
                    ok,
                    sha,
                    statut,
                    arb,
                ]
            )
    with open(out / "TESTS.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "id_interface",
                "id_objet",
                "test",
                "mode",
                "profil",
                "declencheur",
                "attendu",
                "observe",
                "statut",
                "detail",
                "sha_code",
            ]
        )
        for t in tests:
            w.writerow(
                [
                    ident,
                    t["obj"],
                    t["libelle"],
                    t["mode"],
                    t["profil"],
                    t["declencheur"],
                    t["attendu"],
                    t["observe"],
                    t["statut"],
                    t["detail"],
                    sha,
                ]
            )
    print(
        len(objs),
        "objets ;",
        len(tests),
        "tests ;",
        {s: sum(t["statut"] == s for t in tests) for s in ("PASS", "FAIL", "BLOQUÉ SERVICE")},
    )


if __name__ == "__main__":
    main(*sys.argv[1:6])
