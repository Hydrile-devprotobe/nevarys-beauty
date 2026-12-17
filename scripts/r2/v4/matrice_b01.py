"""LOT R2 V04 — MATRICE_INTERCONNEXIONS.csv et TESTS.csv de B01 : une ligne par contrôle / événement.

    python3 -I scripts/r2/v4/matrice_b01.py <objets_ref.json> <interactions.json> <sha_code> <sortie>
Les lignes de tests proviennent de l'exécution Playwright réelle (interactions.json) ; les métadonnées de comportement
(destination, méthode, service, CSRF, repli sans JS) sont déclarées ici et recoupées par ces tests.
"""

import csv
import json
import sys
from pathlib import Path

PEUT = "GET"
META = {
    # id : (destination, méthode, paramètres, données, service réel, CSRF/permission, retour/annulation, noJS)
    "B01-C003": (
        "accueil /",
        "GET",
        "—",
        "lecture panier (pastille)",
        "storefront.accueil",
        "aucun",
        "navigateur : Précédent",
        "lien",
    ),
    "B01-C004": ("accueil /", "GET", "—", "—", "storefront.accueil", "aucun", "Précédent", "lien"),
    "B01-C006": (
        "boutique /boutique/",
        "GET",
        "—",
        "catalogue publié (lecture)",
        "storefront.boutique",
        "aucun",
        "Précédent",
        "lien",
    ),
    "B01-C007": (
        "concierge /assistant/",
        "GET",
        "—",
        "état du service (lecture)",
        "assistant",
        "aucun",
        "Précédent",
        "lien",
    ),
    "B01-C008": (
        "compte /compte/ ou /compte/connexion/",
        "GET",
        "—",
        "session client (lecture)",
        "customers",
        "session",
        "Précédent",
        "lien",
    ),
    "B01-C010": (
        "recherche B07 (dialog) puis /boutique/?q=",
        "GET",
        "q",
        "catalogue publié (lecture)",
        "storefront.boutique",
        "aucun",
        "Échap, restitution du focus",
        "lien /boutique/#q",
    ),
    "B01-C011": (
        "favoris /compte/favoris/ ou connexion",
        "GET",
        "—",
        "favoris du client (lecture)",
        "customers.favoris",
        "session client",
        "Précédent",
        "lien",
    ),
    "B01-C012": (
        "panier B10 (dialog) ou /panier/",
        "GET",
        "—",
        "panier de session (lecture)",
        "orders.panier",
        "session",
        "Échap, restitution du focus",
        "lien /panier/",
    ),
    "B01-C013": ("affichage seul", "—", "—", "quantité du panier (lecture)", "orders.panier", "—", "—", "affiché"),
    "B01-C022": (
        "collection / campagne / boutique",
        "GET",
        "—",
        "campagne ou collection en cours (lecture)",
        "campaigns, storefront",
        "aucun",
        "Précédent",
        "lien",
    ),
    "B01-C024": ("boutique /boutique/", "GET", "—", "—", "storefront.boutique", "aucun", "Précédent", "lien"),
    "B01-C026": (
        "résultats /boutique/?q=",
        "GET",
        "q (max 80)",
        "catalogue publié (lecture)",
        "storefront.boutique",
        "aucun ; saisie échappée",
        "Précédent",
        "formulaire GET",
    ),
    "B01-C032": (
        "boutique filtrée /boutique/?cat=",
        "GET",
        "cat",
        "catégorie réelle (lecture)",
        "storefront.boutique",
        "aucun",
        "Précédent",
        "lien",
    ),
    "B01-C038": (
        "boutique filtrée /boutique/?cat=",
        "GET",
        "cat",
        "catégorie réelle (lecture)",
        "storefront.boutique",
        "aucun",
        "Précédent",
        "lien",
    ),
    "B01-C036": (
        "même destination que la carte 1",
        "GET",
        "cat",
        "—",
        "storefront.boutique",
        "aucun",
        "Précédent",
        "lien (dans la carte)",
    ),
    "B01-C042": (
        "même destination que la carte 2",
        "GET",
        "cat",
        "—",
        "storefront.boutique",
        "aucun",
        "Précédent",
        "lien (dans la carte)",
    ),
    "B01-C116": (
        "boutique /boutique/ (remplace « Page 1 sur 50 », sans pagination serveur)",
        "GET",
        "—",
        "—",
        "storefront.boutique",
        "aucun",
        "Précédent",
        "lien",
    ),
    "B01-C124": (
        "assistant /assistant/ si le service est actif ; sinon élément non cliquable",
        "GET",
        "—",
        "état du service (lecture)",
        "assistant (fermé ici)",
        "aucun",
        "—",
        "lien si actif",
    ),
    "B01-C129": (
        "privilège /compte/fidelite/ ou connexion",
        "GET",
        "—",
        "fidélité du client (lecture)",
        "customers.fidelite",
        "session client",
        "Précédent",
        "lien",
    ),
}
for k in range(1, 6):
    META[f"B01-C0{46 + k + 1:02d}"] = (
        "boutique /boutique/?cat= (catégorie réelle) ou /boutique/",
        "GET",
        "cat",
        "catégorie (lecture)",
        "storefront.boutique",
        "aucun",
        "Précédent",
        "lien",
    )
META["B01-C047"] = ("boutique /boutique/", "GET", "—", "—", "storefront.boutique", "aucun", "Précédent", "lien")
for k in range(1, 11):
    b = 56 + 6 * (k - 1)
    META[f"B01-C{b:03d}"] = (
        "fiche /produit/<slug>/",
        "GET",
        "slug",
        "produit publié (lecture)",
        "storefront.produit",
        "aucun",
        "Précédent",
        "lien",
    )
    META[f"B01-C{b + 2:03d}"] = (
        "favori : POST /compte/favoris/basculer/ puis retour /",
        "POST",
        "produit, suivant, csrfmiddlewaretoken",
        "favori du client (écriture)",
        "customers.favori_basculer",
        "CSRF ; visiteur : redirigé vers la connexion",
        "second clic restaure l'état",
        "formulaire POST",
    )


def main(objets, inter, sha, sortie):
    objs = json.load(open(objets, encoding="utf-8"))
    tests = json.load(open(inter, encoding="utf-8"))
    out = Path(sortie)
    par_obj = {}
    for t in tests:
        par_obj.setdefault(t["obj"], []).append(t)
    with open(out / "MATRICE_INTERCONNEXIONS.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "id_interface",
                "id_objet",
                "libelle",
                "bbox_native",
                "type",
                "etat_initial",
                "declencheur",
                "role_hote",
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
                "preuve",
                "sha_code",
                "statut",
                "arbitrage",
            ]
        )
        for o in objs:
            ident = o["id"]
            m = META.get(ident)
            x0, y0, x1, y1 = o["bbox"]
            bbox = f"{x0},{y0},{x1 - x0},{y1 - y0}"
            ts = par_obj.get(ident, [])
            ok = sum(t["statut"] == "PASS" for t in ts)
            bloque = any(t["statut"] == "BLOQUÉ SERVICE" for t in ts)
            if m is None:
                w.writerow(
                    [
                        "B01",
                        ident,
                        o["libelle"],
                        bbox,
                        o["type"],
                        "visible",
                        "aucun (décoratif ou texte)",
                        "BEAUTY (anonyme et client)",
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
                        "capture native",
                        sha,
                        "DÉCORATIF / TEXTE" if not ts else ("PASS" if ok == len(ts) else "FAIL"),
                        "visuel décoratif : asset à confirmer" if o["type"] == "image" else "",
                    ]
                )
                continue
            absent = ident in ("B01-C051", "B01-C052")
            statut = (
                "BLOQUÉ SERVICE" if bloque else ("PASS" if ts and ok == len(ts) else ("FAIL" if ts else "NON TESTÉ"))
            )
            if absent and not ts:
                statut = "NON APPLICABLE (catégorie absente du catalogue)"
            decl = (
                "clic, tap, clavier (Entrée), submit"
                if o["type"] in ("bouton", "lien", "champ", "carte")
                else "lecture"
            )
            w.writerow(
                [
                    "B01",
                    ident,
                    o["libelle"],
                    bbox,
                    o["type"],
                    "actif",
                    decl,
                    "BEAUTY (anonyme et client)",
                    m[0],
                    m[1],
                    m[2],
                    m[3],
                    m[4],
                    m[5],
                    m[6],
                    m[7],
                    len(ts),
                    ok,
                    "interactions.json (Playwright)",
                    sha,
                    statut,
                    "pagination : « Page 1 sur 50 » non reproductible sans pagination serveur"
                    if ident == "B01-C116"
                    else (
                        "service assistant non configuré : état honnête"
                        if ident == "B01-C124"
                        else (
                            "catégorie absente du catalogue réel : puce non rendue, aucune donnée inventée"
                            if absent and not ts
                            else ""
                        )
                    ),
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
                    "B01",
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
    n = {s: sum(t["statut"] == s for t in tests) for s in ("PASS", "FAIL", "BLOQUÉ SERVICE")}
    print(len(objs), "objets ;", len(tests), "tests ;", n)


if __name__ == "__main__":
    main(*sys.argv[1:5])
