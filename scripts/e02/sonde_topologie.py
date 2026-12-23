"""Client de la répétition topologique (E02-A) : lancé dans un conteneur à adresse IP choisie. Résultat JSON sur stdout.

sonde_topologie.py caddy <hôte> <ip caddy>    requêtes HTTPS à travers Caddy, avec X-Forwarded-For falsifiés
sonde_topologie.py origine <hôte> <ip web>    requêtes HTTP directes à Django, en contournant Caddy
sonde_topologie.py tcp <ip> <port>            le port est-il joignable depuis ce réseau ?
"""

import http.client
import json
import re
import socket
import ssl
import sys

ROUTES = {  # route : (méthode, chemin, corps, type, plafond par adresse)
    "devis": ("/api/cart/quote", "{}", "application/json", 120),
    "box": ("/api/boxes/inexistante/validate", "{}", "application/json", 120),
    "creer": ("/api/checkouts", "{}", "application/json", 30),
    "commande": ("/commande/", "", "application/x-www-form-urlencoded", 30),  # page web, protégée par CSRF
}


def requete(mode, hote, ip, chemin, corps=None, entetes=None, methode="POST"):
    if mode == "caddy":
        ctx = ssl.create_default_context()
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE  # AC interne jetable de la répétition
        brut = ctx.wrap_socket(socket.create_connection((ip, 443), 10), server_hostname=hote)
        cx = http.client.HTTPSConnection(hote, timeout=30)
        cx.sock = brut
    else:
        cx = http.client.HTTPConnection(ip, 8000, timeout=30)
    cx.request(methode, chemin, body=corps, headers={"Host": hote, "X-Forwarded-Proto": "https", **(entetes or {})})
    r = cx.getresponse()
    texte = r.read().decode("utf-8", "replace")
    cx.close()
    tetes = dict(r.getheaders())
    tetes["Set-Cookie"] = "\n".join(v for k, v in r.getheaders() if k.lower() == "set-cookie")
    return r.status, tetes, texte


def jeton_csrf(mode, hote, ip):
    """Jeton CSRF obtenu comme un navigateur : la page de connexion le pose en cookie."""
    _statut, tetes, _texte = requete(mode, hote, ip, "/compte/connexion/", methode="GET")
    jeton = re.search(r"(__Host-nevarys-csrf)=([^;]+)", tetes["Set-Cookie"])
    return {"Cookie": f"{jeton[1]}={jeton[2]}", "X-CSRFToken": jeton[2], "Origin": f"https://{hote}"}


def main():
    mode, a, b = sys.argv[1:4]
    if mode == "tcp":
        try:
            socket.create_connection((a, int(b)), 3).close()
            print(json.dumps({"joignable": True}))
        except OSError:
            print(json.dumps({"joignable": False}))
        return
    nom = sys.argv[4] if len(sys.argv) > 4 else "creer"
    prefixe = sys.argv[5] if len(sys.argv) > 5 else "tournant"
    chemin, corps, type_, plafond = ROUTES[nom]
    statuts, dernier = [], None
    protection = jeton_csrf(mode, a, b) if nom == "commande" else {}
    for i in range(plafond + 2):
        entetes = {"Content-Type": type_, **protection}
        if prefixe == "tournant":  # le client change d'adresse prétendue à chaque requête, et empile les sauts
            entetes["X-Forwarded-For"] = f"9.9.{i // 250}.{i % 250}, 8.8.8.{i % 250}"
        elif prefixe == "malforme":
            entetes["X-Forwarded-For"] = "pas-une-ip,,;"
        statut, tetes, texte = requete(mode, a, b, chemin, corps, entetes)
        statuts.append(statut)
        dernier = (tetes, texte)
    premier_429 = statuts.index(429) + 1 if 429 in statuts else None
    print(
        json.dumps(
            {
                "route": nom,
                "plafond": plafond,
                "premier_refus": premier_429,
                "statut_sous_plafond": sorted(set(statuts[: plafond - 1])),
                "retry_after": dernier[0].get("Retry-After"),
                "corps_429": dernier[1][:200],
                "serveur_masque": "Server" not in dernier[0],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
