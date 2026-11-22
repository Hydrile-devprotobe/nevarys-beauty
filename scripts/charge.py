#!/usr/bin/env python3
"""Test de charge NÉVARYS, sans dépendance (Python 3.11+), depuis une autre machine.

Consultations simultanées (cible : p95 catalogue < 500 ms, < 1 % de 5xx) :

  python3 scripts/charge.py consultations --base https://boutique.<domaine>.cm \\
      --utilisateurs 20 --duree 900 --json resultat.json

Dernier SKU en concurrence (cible : un seul achat accepté, zéro anomalie) ;
préparer d'abord le disponible du SKU à 1 dans WORKSHOP (mouvement motivé) :

  python3 scripts/charge.py dernier-sku --base https://boutique.<domaine>.cm \\
      --sku ECLAT-30 --concurrents 20 --stock-attendu 1

Recette locale derrière Caddy (autorité interne) : --resoudre 127.0.0.1 --non-verifie.
Le scénario d'achat ne s'exécute qu'avec le prestataire simulé (recette) : il
crée de vraies commandes en attente, jamais de paiement.
"""

# ruff: noqa: S311 — aléa de simulation de parcours, sans usage cryptographique
import argparse
import http.client
import json
import random
import socket
import ssl
import statistics
import sys
import threading
import time
import uuid
from collections import defaultdict
from urllib.parse import urlsplit


class Client:
    """Une connexion persistante par utilisateur virtuel (comme un navigateur)."""

    def __init__(self, base, resoudre=None, non_verifie=False, delai=15):
        url = urlsplit(base)
        self.hote, self.https = url.hostname, url.scheme == "https"
        self.port = url.port or (443 if self.https else 80)
        self.resoudre, self.delai = resoudre, delai
        self.contexte = ssl.create_default_context()
        if non_verifie:
            self.contexte.check_hostname = False
            self.contexte.verify_mode = ssl.CERT_NONE
        self.connexion = None

    def _connecter(self):
        brut = socket.create_connection((self.resoudre or self.hote, self.port), timeout=self.delai)
        if self.https:
            brut = self.contexte.wrap_socket(brut, server_hostname=self.hote)  # SNI = hôte public
        connexion = http.client.HTTPConnection(self.hote, self.port, timeout=self.delai)
        connexion.sock = brut
        return connexion

    def requete(self, methode, chemin, corps=None, entetes=None):
        for essai in (1, 2):
            try:
                if self.connexion is None:
                    self.connexion = self._connecter()
                self.connexion.request(
                    methode,
                    chemin,
                    body=corps,
                    headers={"Host": self.hote, "User-Agent": "nevarys-charge", **(entetes or {})},
                )
                reponse = self.connexion.getresponse()
                contenu = reponse.read()
                if reponse.getheader("Connection", "").lower() == "close":
                    self.connexion.close()
                    self.connexion = None
                return reponse.status, contenu
            except (OSError, http.client.HTTPException):
                if self.connexion:
                    self.connexion.close()
                self.connexion = None
                if essai == 2:
                    return 0, b""
        return 0, b""


def percentile(valeurs, p):
    if not valeurs:
        return 0.0
    valeurs = sorted(valeurs)
    return valeurs[min(len(valeurs) - 1, int(round(p / 100 * (len(valeurs) - 1))))]


def consultations(args):
    initial = Client(args.base, args.resoudre, args.non_verifie)
    statut, contenu = initial.requete("GET", "/api/catalog")
    if statut != 200:
        sys.exit(f"Catalogue inaccessible ({statut}).")
    catalogue = json.loads(contenu)
    produits = [p["id"] for p in catalogue["products"]] or [""]
    images = [urlsplit(p["imageUrl"]).path for p in catalogue["products"] if p.get("imageUrl")]
    parcours = [
        ("accueil", lambda: "/", 20),
        ("boutique", lambda: "/boutique/", 20),
        ("fiche", lambda: f"/produit/{random.choice(produits)}/", 20),
        ("api_catalogue", lambda: "/api/catalog", 25),
        ("image", lambda: random.choice(images) if images else "/", 15),
    ]
    poids = [p[2] for p in parcours]
    mesures = defaultdict(list)
    codes = defaultdict(int)
    verrou = threading.Lock()
    fin = time.monotonic() + args.duree

    def utilisateur():
        client = Client(args.base, args.resoudre, args.non_verifie)
        while time.monotonic() < fin:
            nom, chemin, _p = random.choices(parcours, weights=poids)[0]
            debut = time.perf_counter()
            statut, _c = client.requete("GET", chemin())
            duree = (time.perf_counter() - debut) * 1000
            with verrou:
                mesures[nom].append(duree)
                codes[statut] += 1
            time.sleep(random.uniform(args.pause_min, args.pause_max))  # temps de lecture

    fils = [threading.Thread(target=utilisateur, daemon=True) for _ in range(args.utilisateurs)]
    for i, fil in enumerate(fils):
        fil.start()
        time.sleep(min(1.0, 10 / args.utilisateurs) if i < len(fils) - 1 else 0)  # montée progressive
    for fil in fils:
        fil.join()

    total = sum(codes.values())
    erreurs_5xx = sum(n for c, n in codes.items() if c >= 500 or c == 0)
    catalogue_ms = mesures["boutique"] + mesures["fiche"] + mesures["api_catalogue"]
    resultat = {
        "utilisateurs": args.utilisateurs,
        "duree_s": args.duree,
        "requetes": total,
        "debit_rps": round(total / args.duree, 2),
        "codes": dict(sorted((str(k), v) for k, v in codes.items())),
        "taux_5xx_pct": round(100 * erreurs_5xx / total, 3) if total else 100,
        "p95_catalogue_ms": round(percentile(catalogue_ms, 95), 1),
        "routes": {
            nom: {
                "n": len(v),
                "p50_ms": round(percentile(v, 50), 1),
                "p95_ms": round(percentile(v, 95), 1),
                "p99_ms": round(percentile(v, 99), 1),
                "moyenne_ms": round(statistics.fmean(v), 1) if v else 0,
            }
            for nom, v in mesures.items()
        },
    }
    resultat["cibles"] = {
        "p95_catalogue_lt_500ms": resultat["p95_catalogue_ms"] < 500,
        "5xx_lt_1pct": resultat["taux_5xx_pct"] < 1,
    }
    return resultat


def dernier_sku(args):
    client = Client(args.base, args.resoudre, args.non_verifie)
    statut, contenu = client.requete("GET", "/api/catalog")
    catalogue = json.loads(contenu)
    variante = next((v for p in catalogue["products"] for v in p["variants"] if v["sku"] == args.sku), None)
    if variante is None:
        sys.exit(f"SKU {args.sku} absent du catalogue.")
    zone = next(z for z in catalogue["zones"] if z.get("areas"))
    corps = {
        "country": "CM",
        "currency": "XAF",
        "zoneId": zone["id"],
        "operator": "mtn",
        "acceptedTerms": True,
        "expectedAmount": variante["amount"] + zone["fee"],
        "customer": {
            "name": "Charge Recette",
            "phone": "699000000",
            "area": zone["areas"][0],
            "landmark": "",
            "email": "charge@example.com",
        },
        "lines": [{"sku": args.sku, "quantity": 1, "expectedUnitAmount": variante["amount"]}],
    }
    barriere = threading.Barrier(args.concurrents)
    resultats = []
    verrou = threading.Lock()

    def acheteur():
        c = Client(args.base, args.resoudre, args.non_verifie)
        barriere.wait()
        debut = time.perf_counter()
        statut, contenu = c.requete(
            "POST",
            "/api/checkouts",
            json.dumps(corps).encode(),
            {"Content-Type": "application/json", "Idempotency-Key": f"charge-{uuid.uuid4()}"},
        )
        with verrou:
            resultats.append((statut, round((time.perf_counter() - debut) * 1000, 1), contenu[:200]))

    fils = [threading.Thread(target=acheteur) for _ in range(args.concurrents)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join()
    acceptes = sum(1 for s, _d, _c in resultats if s == 201)
    refuses = sum(1 for s, _d, _c in resultats if s == 409)
    autres = [(s, c.decode(errors="replace")) for s, _d, c in resultats if s not in (201, 409)]
    _s, apres = client.requete("GET", "/api/catalog")
    disponible = next(
        (v["available"] for p in json.loads(apres)["products"] for v in p["variants"] if v["sku"] == args.sku), None
    )
    return {
        "sku": args.sku,
        "concurrents": args.concurrents,
        "acceptes_201": acceptes,
        "refuses_409": refuses,
        "autres": autres,
        "disponible_apres": disponible,
        "latence_max_ms": max(d for _s, d, _c in resultats),
        "cibles": {
            "zero_anomalie_stock": acceptes == args.stock_attendu and not autres and disponible is False,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = parser.add_subparsers(dest="mode", required=True)
    for nom in ("consultations", "dernier-sku"):
        p = sous.add_parser(nom)
        p.add_argument("--base", required=True, help="https://<hôte BEAUTY>")
        p.add_argument("--resoudre", help="Adresse IP à joindre (SNI et Host restent l'hôte public).")
        p.add_argument("--non-verifie", action="store_true", help="Certificat non vérifié (recette, TLS interne).")
        p.add_argument("--json", help="Écrire le résultat dans ce fichier.")
    c = sous.choices["consultations"]
    c.add_argument("--utilisateurs", type=int, default=20)
    c.add_argument("--duree", type=int, default=900, help="Secondes (900 = 15 min).")
    c.add_argument("--pause-min", type=float, default=1.0)
    c.add_argument("--pause-max", type=float, default=3.0)
    d = sous.choices["dernier-sku"]
    d.add_argument("--sku", required=True)
    d.add_argument("--concurrents", type=int, default=20)
    d.add_argument("--stock-attendu", type=int, default=1)
    args = parser.parse_args()
    resultat = consultations(args) if args.mode == "consultations" else dernier_sku(args)
    texte = json.dumps(resultat, ensure_ascii=False, indent=2)
    print(texte)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as sortie:
            sortie.write(texte)
    return 0 if all(resultat["cibles"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
