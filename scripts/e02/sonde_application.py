"""E02-M : parcours essentiels et session client vus du réseau interne (bibliothèque standard seule).

sonde_application.py parcours <url> <hôte boutique> <hôte atelier>
sonde_application.py connexion <url> <hôte boutique>            -> affiche le cookie de session obtenu
sonde_application.py session <url> <hôte boutique> <cookie>     -> affiche le statut de l'espace client
"""

import http.client
import re
import sys
import urllib.parse

COOKIE_SESSION, COOKIE_CSRF = "__Host-nevarys-session", "__Host-nevarys-csrf"


def requete(url, hote, chemin, methode="GET", corps=None, cookies=None):
    cible = urllib.parse.urlsplit(url)
    connexion = http.client.HTTPConnection(cible.hostname, cible.port, timeout=20)
    entetes = {"Host": hote, "X-Forwarded-Proto": "https", "Referer": f"https://{hote}{chemin}"}
    if cookies:
        entetes["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
    if corps is not None:
        entetes["Content-Type"] = "application/x-www-form-urlencoded"
        entetes["Origin"] = f"https://{hote}"
    connexion.request(methode, chemin, body=corps, headers=entetes)
    reponse = connexion.getresponse()
    texte = reponse.read().decode("utf-8", "replace")
    recus = {}
    for nom, valeur in reponse.getheaders():
        if nom.lower() == "set-cookie":
            cle, _, reste = valeur.partition("=")
            recus[cle] = reste.split(";", 1)[0]
    connexion.close()
    return reponse.status, texte, recus


def parcours(url, boutique, atelier):
    ok = True
    for hote, chemin, attendu in (
        ("localhost", "/healthz", 200),
        ("localhost", "/readyz", 200),
        (boutique, "/", 200),
        (boutique, "/boutique/", 200),
        (boutique, "/produit/serum-test/", 200),
        (boutique, "/compte/connexion/", 200),
        (atelier, "/comptes/connexion/", 200),
        (atelier, "/", 302),
    ):
        statut = requete(url, hote, chemin)[0]
        ok &= statut == attendu
        print(f"{'OK   ' if statut == attendu else 'ÉCHEC'} {hote}{chemin} -> {statut} (attendu {attendu})")
    return ok


def connexion(url, boutique):
    _statut, page, cookies = requete(url, boutique, "/compte/connexion/")
    jeton = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
    corps = urllib.parse.urlencode(
        {
            "csrfmiddlewaretoken": jeton,
            "email": "cliente.exercice@nevarys.test",
            "mot_de_passe": "Exercice-Fictif-2026!",
        }
    )
    statut, _page, recus = requete(
        url, boutique, "/compte/connexion/", "POST", corps, {COOKIE_CSRF: cookies[COOKIE_CSRF]}
    )
    if statut != 302 or COOKIE_SESSION not in recus:
        raise SystemExit(f"connexion impossible (statut {statut})")
    print(recus[COOKIE_SESSION])


if __name__ == "__main__":
    mode, url, boutique = sys.argv[1:4]
    if mode == "parcours":
        raise SystemExit(0 if parcours(url, boutique, sys.argv[4]) else 1)
    if mode == "connexion":
        connexion(url, boutique)
    else:
        print(requete(url, boutique, "/compte/", cookies={COOKIE_SESSION: sys.argv[4]})[0])
