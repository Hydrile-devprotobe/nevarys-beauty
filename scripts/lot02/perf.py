"""LOT 02 — mesure de latence (p50/p95/max) des pages de réservation contre un serveur local.

Usage : python scripts/lot02/perf.py --beauty http://127.0.0.1:PORT --sku SKU --slug SLUG \
        --compte EMAIL --mdp MOTDEPASSE [-n 100]
Requêtes séquentielles (un seul client) : mesure la latence serveur, pas la tenue en charge.
Base jetable et données fictives uniquement. Bibliothèque standard seulement.
"""

import argparse
import http.cookiejar
import re
import statistics
import time
import urllib.parse
import urllib.request


class Navigateur:
    def __init__(self, base, hote):
        if not base.startswith(("http://127.0.0.1", "http://localhost")):
            raise SystemExit("mesure réservée à un serveur local (http://127.0.0.1 ou http://localhost)")
        self.base, self.hote = base, hote
        self.jar = http.cookiejar.CookieJar()
        self.ouvreur = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar), SansRedirection)

    def requete(self, chemin, donnees=None):
        corps = urllib.parse.urlencode(donnees).encode() if donnees is not None else None
        # Schéma et hôte vérifiés à la construction (serveur local http uniquement).
        req = urllib.request.Request(self.base + chemin, data=corps, headers={"Host": self.hote})  # noqa: S310
        if donnees is not None:
            req.add_header("Referer", f"http://{self.hote}{chemin}")
            req.add_header("Origin", f"http://{self.hote}")
        # Les cookies sont posés pour l'hôte de l'URL ; on les renvoie explicitement pour l'hôte virtuel.
        req.add_header("Cookie", "; ".join(f"{c.name}={c.value}" for c in self.jar))
        debut = time.perf_counter()
        try:
            rep = self.ouvreur.open(req, timeout=30)
            statut, html = rep.status, rep.read().decode()
        except urllib.error.HTTPError as erreur:
            statut, html = erreur.code, erreur.read().decode()
        return (time.perf_counter() - debut) * 1000, statut, html

    def csrf(self, html):
        return re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html).group(1)


class SansRedirection(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def resume(nom, durees, statuts):
    durees = sorted(durees)
    p95 = durees[max(0, int(len(durees) * 0.95) - 1)]
    print(
        f"{nom:<42} n={len(durees):<4} p50={statistics.median(durees):6.1f} ms  p95={p95:6.1f} ms  "
        f"max={durees[-1]:6.1f} ms  statuts={sorted(set(statuts))}"
    )
    return p95


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--beauty", required=True)
    a.add_argument("--sku", required=True)
    a.add_argument("--slug", required=True)
    a.add_argument("--compte", required=True)
    a.add_argument("--mdp", required=True)
    a.add_argument("-n", type=int, default=100)
    o = a.parse_args()
    resultats = {}

    def mesurer(nom, fn):
        durees, statuts = [], []
        for i in range(o.n):
            ms, statut = fn(i)
            durees.append(ms)
            statuts.append(statut)
        resultats[nom] = resume(nom, durees, statuts)

    client = Navigateur(o.beauty, "beauty.localhost")
    mesurer("BEAUTY GET fiche produit", lambda i: client.requete(f"/produit/{o.slug}/")[:2])
    mesurer("BEAUTY GET formulaire", lambda i: client.requete(f"/reserver/{o.sku}/")[:2])

    def envoyer(i):
        _ms, _s, html = client.requete(f"/reserver/{o.sku}/")
        prix = re.search(r'name="prix" value="(\d+)"', html).group(1)
        promos = re.search(r'name="promos" value="([^"]*)"', html)
        donnees = {
            "csrfmiddlewaretoken": client.csrf(html),
            "quantite": "1",
            "prenom": "Perf",
            "nom": "Fictive",
            "telephone": f"69{i:07d}",
            "ville": "Douala",
            "quartier": "Akwa",
            "email": "",
            "cle": f"cle-perf-{time.time_ns()}",
            "prix": prix,
            "promos": promos.group(1) if promos else "",
        }
        ms, statut, _h = client.requete(f"/reserver/{o.sku}/", donnees)
        return ms, statut

    mesurer("BEAUTY POST demande (création + stock)", envoyer)
    mesurer("BEAUTY GET suivi (session)", lambda i: client.requete("/reservation/suivi/")[:2])

    equipe = Navigateur(o.beauty, "workshop.localhost")
    _ms, _s, html = equipe.requete("/comptes/connexion/")
    _ms, statut, _h = equipe.requete(
        "/comptes/connexion/", {"csrfmiddlewaretoken": equipe.csrf(html), "username": o.compte, "password": o.mdp}
    )
    assert statut == 302, f"connexion WORKSHOP refusée ({statut})"
    _ms, _s, html = equipe.requete("/reservations/")
    fiche = re.search(r'href="(/reservations/[0-9a-f-]{36}/)"', html).group(1)
    mesurer("WORKSHOP GET file (30 par page)", lambda i: equipe.requete("/reservations/")[:2])
    mesurer("WORKSHOP GET fiche", lambda i: equipe.requete(fiche)[:2])
    mesurer("WORKSHOP GET réglages", lambda i: equipe.requete("/reservations/reglages/")[:2])
    mesurer("WORKSHOP GET alertes locales", lambda i: equipe.requete("/reservations/alertes/")[:2])
    pire = max(resultats.values())
    print(f"p95 le plus élevé : {pire:.1f} ms (objectif < 500 ms) : {'OK' if pire < 500 else 'DÉPASSÉ'}")
    raise SystemExit(0 if pire < 500 else 1)


if __name__ == "__main__":
    main()
