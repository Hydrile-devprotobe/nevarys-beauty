#!/usr/bin/env python3
"""Vérification HTTP de recette, sans dépendance.

Interroge un serveur NÉVARYS en fixant l'en-tête Host, comme le ferait Caddy.

  Local :       python scripts/verifier_http.py --base http://127.0.0.1:8000
  Production :  python scripts/verifier_http.py --base http://127.0.0.1:8000 --production \
                    --beauty boutique.exemple.cm --workshop atelier.exemple.cm
"""

import argparse
import http.client
import sys
from urllib.parse import urlsplit


def requete(base, hote, chemin, https=False, methode="GET", corps=None, extra=None):
    url = urlsplit(base)
    connexion = http.client.HTTPConnection(url.hostname, url.port or 80, timeout=10)
    entetes = {"Host": hote, "User-Agent": "nevarys-verification"}
    if https:
        entetes["X-Forwarded-Proto"] = "https"  # ce qu'ajoute Caddy
    entetes.update(extra or {})
    connexion.request(methode, chemin, body=corps, headers=entetes)
    reponse = connexion.getresponse()
    corps = reponse.read().decode("utf-8", "replace")
    resultat = (
        reponse.status,
        dict((k.lower(), v) for k, v in reponse.getheaders()),
        reponse.headers.get_all("Set-Cookie") or [],
        corps,
    )
    connexion.close()
    return resultat


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--beauty", default="beauty.localhost")
    parser.add_argument("--workshop", default="workshop.localhost")
    parser.add_argument("--sonde", default="localhost")
    parser.add_argument("--production", action="store_true", help="HTTPS attendu derrière Caddy.")
    parser.add_argument("--catalogue", action="store_true", help="Données de démonstration chargées (lot 2).")
    parser.add_argument("--achat", action="store_true", help="Routes d'achat invité (lot 3), sans paiement.")
    parser.add_argument("--campagnes", action="store_true", help="Campagne de démonstration en cours (lot 4).")
    args = parser.parse_args()
    https = args.production
    echecs = 0

    def verifier(libelle, hote, chemin, statut, contient=None, location=None, controle=None, **options):
        nonlocal echecs
        code, entetes, cookies, corps = requete(args.base, hote, chemin, https=https, **options)
        ok = code == statut
        ok = ok and (contient is None or contient in corps)
        ok = ok and (location is None or entetes.get("location", "").startswith(location))
        ok = ok and (controle is None or controle(entetes, cookies, corps))
        echecs += not ok
        print(f"{'OK ' if ok else 'ÉCHEC'}  {code}  {hote}{chemin}  — {libelle}")

    verifier("sonde de processus", args.sonde, "/healthz", 200, contient="ok")
    verifier("sonde de base de données", args.sonde, "/readyz", 200, contient="pret")
    verifier("hôte de sonde : aucune page", args.sonde, "/", 404)
    verifier("BEAUTY répond", args.beauty, "/", 200, contient="NÉVARYS BEAUTY")
    verifier("BEAUTY : aucune administration", args.beauty, "/admin/", 404)
    verifier("BEAUTY : aucune connexion staff", args.beauty, "/comptes/connexion/", 404)
    verifier(
        "WORKSHOP : connexion",
        args.workshop,
        "/comptes/connexion/",
        200,
        contient="NÉVARYS WORKSHOP",
        controle=lambda e, c, _: "noindex" in e.get("x-robots-tag", ""),
    )
    verifier("WORKSHOP : anonyme renvoyé à la connexion", args.workshop, "/", 302, location="/comptes/connexion/")
    verifier("WORKSHOP : administration protégée", args.workshop, "/admin/", 302, location="/comptes/connexion/")
    verifier("hôte inattendu refusé", "inattendu.invalid", "/", 400)
    verifier("hôte inattendu refusé (sonde)", "inattendu.invalid", "/healthz", 400)
    verifier("statiques servis", args.beauty, "/static/css/nevarys.css", 200, contient="--prune-nuit")
    verifier(
        "politique de sécurité du contenu",
        args.beauty,
        "/",
        200,
        controle=lambda e, c, _: "default-src 'self'" in e.get("content-security-policy", ""),
    )
    if args.catalogue:
        import json

        def contrat(e, c, corps):
            donnees = json.loads(corps)
            return (
                donnees["currency"] == "XAF"
                and donnees["products"]
                and donnees["zones"]
                and all(isinstance(v["amount"], int) for p in donnees["products"] for v in p["variants"])
            )

        verifier("GET /catalog (contrat mobile, XAF)", args.beauty, "/api/catalog", 200, controle=contrat)
        verifier("collection publiée", args.beauty, "/collection/rituel-eclat/", 200, contient="Rituel Éclat")
        verifier("fiche publiée", args.beauty, "/produit/ambre-de-nuit/", 200, contient="Ambre de Nuit")
        verifier("brouillon invisible", args.beauty, "/produit/foulard-signature/", 404)
        verifier("famille sans produit publié masquée", args.beauty, "/boutique/?cat=vestiaire", 404)
        verifier("robots.txt", args.beauty, "/robots.txt", 200, contient="Disallow: /panier")
    if args.achat:
        json_api = {"Content-Type": "application/json"}
        verifier("panier invité", args.beauty, "/panier/", 200, contient="panier")
        verifier("retrouver une commande", args.beauty, "/suivi/", 200, contient="Suivi de commande")
        verifier("jeton de suivi inconnu", args.beauty, "/suivi/jeton-invente/", 404)
        verifier(
            "POST /checkouts sans Idempotency-Key refusé",
            args.beauty,
            "/api/checkouts",
            422,
            methode="POST",
            corps="{}",
            extra=json_api,
        )
        verifier(
            "GET /checkouts/{id} sans jeton",
            args.beauty,
            "/api/checkouts/00000000-0000-4000-8000-000000000000",
            404,
        )
        verifier(
            "notification non signée refusée",
            args.beauty,
            "/paiements/notifications/notchpay/",
            403,
            methode="POST",
            corps='{"id":"evt_x","type":"payment.complete","data":{}}',
            extra=json_api,
        )
        verifier("WORKSHOP : commandes protégées", args.workshop, "/commandes/", 302, location="/comptes/connexion/")
    if args.campagnes:
        import re

        _c, _e, _k, accueil = requete(args.base, args.beauty, "/", https=https)
        # Le visuel suit le texte dans le bloc d'ouverture (gabarit V5) : première image publiée après data-campagne.
        visuel = re.search(r'data-campagne="\d+".*?<img src="(/medias/[^"]+)"', accueil, re.DOTALL)
        verifier("accueil piloté par la campagne en cours", args.beauty, "/", 200, contient="data-campagne=")
        if visuel:
            verifier(
                "visuel de campagne publié, URL versionnée cacheable",
                args.beauty,
                visuel.group(1),
                200,
                controle=lambda e, c, _: (
                    "immutable" in e.get("cache-control", "") and e.get("content-type") == "image/webp"
                ),
            )
            faux = re.sub(r"/medias/([^/]+)/[^/]+/", r"/medias/\1/version-inconnue/", visuel.group(1))
            verifier("ancienne version d'un visuel refusée", args.beauty, faux, 404)
        else:
            echecs += 1
            print("ÉCHEC  —  visuel de campagne introuvable sur l'accueil")
        verifier("aucune route campagne sur BEAUTY", args.beauty, "/campagnes/", 404)
        verifier("WORKSHOP : campagnes protégées", args.workshop, "/campagnes/", 302, location="/comptes/connexion/")
        verifier("WORKSHOP : médiathèque protégée", args.workshop, "/medias/", 302, location="/comptes/connexion/")
    if args.production:
        verifier(
            "cookie CSRF __Host- et Secure",
            args.workshop,
            "/comptes/connexion/",
            200,
            controle=lambda e, c, _: any(x.startswith("__Host-nevarys-csrf=") and "Secure" in x for x in c),
        )
        verifier(
            "HSTS", args.beauty, "/", 200, controle=lambda e, c, _: "max-age=" in e.get("strict-transport-security", "")
        )
        https = False
        verifier("HTTP redirigé vers HTTPS", args.beauty, "/", 301, location=f"https://{args.beauty}/")
        verifier("sonde accessible en HTTP interne", args.sonde, "/healthz", 200)
        verifier("métriques en HTTP interne", args.sonde, "/metriques", 200, contient="nevarys_commandes_a_preparer")
    print(f"\n{'Recette HTTP réussie' if not echecs else f'{echecs} vérification(s) en échec'}.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
