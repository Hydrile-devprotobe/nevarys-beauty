"""Exploration des interfaces réellement accessibles, par surface et par rôle (GET uniquement).

Base locale JETABLE seulement (jamais recette ni production) :

    PYTHONPATH=scripts/responsive DJANGO_SETTINGS_MODULE=audit_settings NEVARYS_MFA_OBLIGATOIRE=0 \\
      uv run python manage.py shell -c "exec(open('scripts/interface-audit/explorer.py').read())"

Écrit var/interface-audit/exploration.json : pour chaque (rôle, URL) le code HTTP, les gabarits rendus,
le titre, les liens internes, les formulaires, les liens « # », les mentions d'attente et les liens morts.
"""

import json
import re
from collections import deque
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

from django.conf import settings
from django.test import Client
from django.test.utils import setup_test_environment

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import MOT_DE_PASSE, creer_compte

setup_test_environment()  # expose response.templates
BEAUTY, WORKSHOP = settings.NEVARYS_BEAUTY_HOST, settings.NEVARYS_WORKSHOP_HOST
ATTENTE = re.compile(r"(arrive au lot|à venir|bientôt disponible|en construction|lorem ipsum|TODO)", re.I)
EXCLUS = re.compile(
    r"/(deconnexion|paiements/notifications|api/checkouts|healthz|readyz)|/medias/[0-9a-f-]{36}/[0-9a-f]+/\d+\.webp"
)
MAX_PAR_ROLE = 400


class Analyse(HTMLParser):
    def __init__(self):
        super().__init__()
        self.liens, self.formulaires, self.diese, self.titre, self._t = [], [], [], "", False
        self.boutons_inactifs = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and "href" in a:
            if a["href"] in ("#", "") or a["href"].startswith("javascript:"):
                self.diese.append(a.get("class", ""))
            else:
                self.liens.append(a["href"])
        elif tag == "form":
            self.formulaires.append({"method": (a.get("method") or "get").lower(), "action": a.get("action", "")})
        elif tag == "title":
            self._t = True
        elif tag in ("button", "input") and ("disabled" in a or a.get("aria-disabled") == "true"):
            self.boutons_inactifs += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._t = False

    def handle_data(self, data):
        if self._t:
            self.titre += data.strip()


def comptes():
    sortie = {}
    for email, role in (
        ("direction@nevarys.test", DIRECTION),
        ("catalogue@nevarys.test", CATALOGUE),
        ("logistique@nevarys.test", LOGISTIQUE),
    ):
        from django.contrib.auth import get_user_model

        user = get_user_model().objects.filter(email=email).first() or creer_compte(email=email, role=role)
        sortie[role] = user
    return sortie


def explorer(nom, hote, client, depart):
    vus, file, pages = set(), deque(depart), []
    while file and len(vus) < MAX_PAR_ROLE:
        url = file.popleft()
        if url in vus or EXCLUS.search(url):
            continue
        vus.add(url)
        r = client.get(url, HTTP_HOST=hote)
        entree = {"role": nom, "hote": hote, "url": url, "statut": r.status_code}
        if r.status_code in (301, 302):
            entree["redirige"] = r.get("Location")
        ctype = r.get("Content-Type", "")
        if "text/html" in ctype:
            html = r.content.decode()
            p = Analyse()
            p.feed(html)
            entree.update(
                titre=p.titre,
                gabarits=sorted(
                    {
                        t.name
                        for t in getattr(r, "templates", []) or []
                        if t.name and not t.name.startswith(("django/", "includes/icone"))
                    }
                ),
                formulaires=p.formulaires,
                liens_diese=p.diese,
                boutons_inactifs=p.boutons_inactifs,
                attente=sorted(set(m.group(0) for m in ATTENTE.finditer(re.sub(r"<[^>]+>", " ", html)))),
            )
            for lien in p.liens:
                lien, _f = urldefrag(urljoin(url, lien))
                u = urlparse(lien)
                if u.netloc and u.netloc.split(":")[0] != hote:
                    continue
                chemin = u.path + (("?" + u.query) if u.query else "")
                if chemin.startswith("/static/") or not chemin.startswith("/"):
                    continue
                # Variations de filtres : une seule valeur de chaque paramètre suffit à l'inventaire.
                if u.query and any(chemin.split("?")[0] + "?" + u.query.split("=")[0] in v for v in vus):
                    continue
                file.append(chemin)
            entree["liens"] = len(p.liens)
        pages.append(entree)
    return pages


resultats = []
anonyme = Client(raise_request_exception=False)
resultats += explorer(
    "anonyme", BEAUTY, anonyme, ["/", "/boutique/", "/panier/", "/suivi/", "/aide/", "/n-existe-pas/"]
)
f = json.loads(Path("var/responsive/fixtures.json").read_text())
resultats += explorer(
    "anonyme",
    BEAUTY,
    anonyme,
    [f"/suivi/{f[k]['jeton']}/" for k in ("payee", "attente", "echouee")]
    + [f"/suivi/{f['payee']['jeton']}/sav/", f"/paiement-simule/{f['attente']['fournisseur']}/"],
)
resultats += explorer(
    "anonyme", WORKSHOP, Client(raise_request_exception=False), ["/", "/comptes/connexion/", "/catalogue/", "/admin/"]
)
for role, user in comptes().items():
    c = Client(raise_request_exception=False)
    r = c.post("/comptes/connexion/", {"username": user.email, "password": MOT_DE_PASSE}, HTTP_HOST=WORKSHOP)
    assert r.status_code == 302, (role, r.status_code)
    resultats += explorer(role, WORKSHOP, c, ["/", "/reglages/", "/admin/", "/comptes/mfa/", "/n-existe-pas/"])
sortie = Path("var/interface-audit/exploration.json")
sortie.parent.mkdir(parents=True, exist_ok=True)
sortie.write_text(json.dumps(resultats, ensure_ascii=False, indent=1))
print(f"{len(resultats)} pages explorées → {sortie}")
