"""E02 V02 : démarrage et temps de réponse de deux images, sur la même machine, mesures alternées.

Usage : python scripts/e02/mesure_pages.py <image_reference> <image_candidate>
Variables : PG_URL = postgres://utilisateur:motdepasse@127.0.0.1:port (bases jetables perf_reference et
perf_candidate déjà créées et vides). Données fictives, aucun service externe. Sortie non nulle si un p95 dépasse
celui de la référence de plus de 20 %.
"""

import http.client
import json
import os
import secrets
import statistics
import subprocess
import sys
import time

HOTE, ATELIER = "boutique.perf.nevarys.cm", "atelier.perf.nevarys.cm"
TOURS, PAR_TOUR, DEMARRAGES = 6, 40, 3


def docker(*args):
    return subprocess.run(["docker", *args], check=True, capture_output=True, text=True).stdout  # noqa: S603, S607


def environnement(nom):
    valeurs = {
        "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
        "NEVARYS_CLE_LIMITES": secrets.token_urlsafe(48),
        "NEVARYS_PROXY_COUNT": "0",
        "NEVARYS_ENV": "recette",
        "NEVARYS_BEAUTY_HOST": HOTE,
        "NEVARYS_WORKSHOP_HOST": ATELIER,
        "DATABASE_URL": f"{os.environ['PG_URL']}/perf_{nom}",
    }
    return [x for cle, valeur in valeurs.items() for x in ("-e", f"{cle}={valeur}")]


def demander(port, hote, chemin):
    connexion = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    debut = time.perf_counter()
    connexion.request("GET", chemin, headers={"Host": hote, "X-Forwarded-Proto": "https"})
    reponse = connexion.getresponse()
    corps = reponse.read()
    duree = (time.perf_counter() - debut) * 1000
    connexion.close()
    return reponse.status, duree, corps


def demarrer(nom, image, port, env):
    subprocess.run(["docker", "rm", "-f", f"perf-{nom}"], capture_output=True, check=False)  # noqa: S603, S607
    debut = time.perf_counter()
    docker("run", "-d", "--name", f"perf-{nom}", "--network", "host", "--no-healthcheck",
           "-e", f"GUNICORN_BIND=127.0.0.1:{port}", *env, image)  # fmt: skip
    while time.perf_counter() - debut < 60:
        try:
            if demander(port, "localhost", "/healthz")[0] == 200:
                return time.perf_counter() - debut
        except OSError:
            time.sleep(0.05)
    raise RuntimeError(f"{image} ne répond pas")


def p95(valeurs):
    return sorted(valeurs)[int(len(valeurs) * 0.95) - 1]


def main():
    versions = {"reference": (sys.argv[1], 8101), "candidate": (sys.argv[2], 8102)}
    envs, demarrages = {}, {}
    try:
        for nom, (image, port) in versions.items():
            envs[nom] = environnement(nom)
            for commande in (["migrate", "--noinput"], ["nevarys_seed_demo"]):
                docker("run", "--rm", "--network", "host", "--tmpfs", "/data:uid=10001,gid=10001", *envs[nom], image,
                       "python", "manage.py", *commande)  # fmt: skip
            demarrages[nom] = [demarrer(nom, image, port, envs[nom]) for _ in range(DEMARRAGES)]
        catalogue = json.loads(demander(8102, HOTE, "/api/catalog")[2])
        pages = [
            (HOTE, "/"),
            (HOTE, f"/produit/{catalogue['products'][0]['slug']}/"),
            (HOTE, "/api/catalog"),
            (HOTE, "/compte/connexion/"),
            (HOTE, "/commande/"),
            (ATELIER, "/comptes/connexion/"),
        ]
        mesures = {(nom, page): [] for nom in versions for page in pages}
        statuts = {(nom, page): set() for nom in versions for page in pages}
        for _, port in versions.values():
            for hote, chemin in pages * 5:  # mise en température, non comptée
                demander(port, hote, chemin)
        for tour in range(TOURS):
            for nom in sorted(versions, reverse=tour % 2 == 1):
                for page in pages:
                    for _ in range(PAR_TOUR):
                        statut, duree, _corps = demander(versions[nom][1], *page)
                        mesures[nom, page].append(duree)
                        statuts[nom, page].add(statut)
    finally:
        for nom in versions:
            subprocess.run(["docker", "rm", "-f", f"perf-{nom}"], capture_output=True, check=False)  # noqa: S603, S607

    for nom in versions:
        print(f"démarrage {nom} : médiane {statistics.median(demarrages[nom]):.2f} s sur {DEMARRAGES}")
    pire = 0.0
    print(f"{'page':34} {'statut':9} {'p50 réf.':>9} {'p50 V02':>9} {'p95 réf.':>9} {'p95 V02':>9} {'écart p95':>9}")
    for page in pages:
        ref, cand = mesures["reference", page], mesures["candidate", page]
        ecart = (p95(cand) / p95(ref) - 1) * 100
        pire = max(pire, ecart)
        codes = "/".join(str(s) for s in sorted(statuts["reference", page] | statuts["candidate", page]))
        print(f"{page[1][:34]:34} {codes:9} {statistics.median(ref):9.1f} {statistics.median(cand):9.1f} "
              f"{p95(ref):9.1f} {p95(cand):9.1f} {ecart:+8.0f}%")  # fmt: skip
    print(f"{TOURS * PAR_TOUR} requêtes par page et par version (ms) ; pire écart p95 : {pire:+.0f} %")
    sys.exit(1 if pire > 20 else 0)


if __name__ == "__main__":
    main()
