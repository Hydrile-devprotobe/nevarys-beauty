"""E02 V02 §7 (R-95) : tous les appelants appliquent la frontière de confiance des proxys d'A02."""

import ipaddress
from pathlib import Path

from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings

from accounts.tests.outils import client_beauty
from core.reseau import INDETERMINEE, ip_axes, ip_client

RACINE = Path(__file__).resolve().parents[2]
PROXY = "10.89.17.10"
ETRANGER = "203.0.113.50"


@override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_PROXIES_APPROUVES=[PROXY])
class FrontiereDeConfiance(SimpleTestCase):
    def requete(self, pair, xff=None):
        entetes = {"REMOTE_ADDR": pair}
        if xff is not None:
            entetes["HTTP_X_FORWARDED_FOR"] = xff
        return RequestFactory().get("/", **entetes)

    def test_acces_direct_l_en_tete_falsifie_est_ignore(self):
        for xff in ("198.51.100.1", "127.0.0.1", f"198.51.100.1, {PROXY}", "n'importe quoi"):
            self.assertEqual(ip_client(self.requete(ETRANGER, xff)), ETRANGER, xff)

    def test_derriere_le_proxy_approuve_seule_la_derniere_entree_compte(self):
        self.assertEqual(ip_client(self.requete(PROXY, "1.2.3.4, 198.51.100.7")), "198.51.100.7")

    def test_derriere_le_proxy_sans_en_tete_jamais_l_adresse_du_proxy(self):
        for xff in (None, "", "pas-une-adresse"):
            self.assertEqual(ip_client(self.requete(PROXY, xff)), INDETERMINEE, repr(xff))

    def test_ipv6_regroupee_par_64_et_ipv4_mappee(self):
        a = ip_client(self.requete(PROXY, "2001:db8:1:2::1"))
        self.assertEqual(a, ip_client(self.requete(PROXY, "2001:db8:1:2:ffff::9")))
        self.assertEqual(a, "2001:db8:1:2::/64")
        self.assertEqual(ip_client(self.requete(PROXY, "::ffff:198.51.100.7")), "198.51.100.7")

    def test_adresse_pour_axes_reste_une_adresse_valide(self):
        for xff in ("2001:db8:1:2::1", "198.51.100.7", None):
            ipaddress.ip_address(ip_axes(self.requete(PROXY, xff)))


class AucunAutreLecteurDesEnTetes(SimpleTestCase):
    def test_seul_core_reseau_lit_l_adresse_de_la_requete(self):
        fautifs = []
        for chemin in RACINE.rglob("*.py"):
            relatif = chemin.relative_to(RACINE)
            if (
                relatif.parts[0] in (".venv", "node_modules", "mobile", "scripts", "docs", "var")
                or "tests" in relatif.parts
            ):
                continue
            texte = chemin.read_text(encoding="utf-8")
            if relatif.as_posix() != "core/reseau.py" and ("HTTP_X_FORWARDED_FOR" in texte or "REMOTE_ADDR" in texte):
                fautifs.append(relatif.as_posix())
        self.assertEqual(fautifs, [])


@override_settings(NEVARYS_PROXY_COUNT=1, NEVARYS_PROXIES_APPROUVES=[PROXY])
class AccesDirectSurLesParcours(TestCase):
    """Un client qui contourne le proxy ne remet pas ses compteurs à zéro en changeant X-Forwarded-For."""

    def refus(self, url, donnees, message, essais):
        nav = client_beauty()
        for i in range(essais):
            reponse = nav.post(url, donnees(i), REMOTE_ADDR=ETRANGER, HTTP_X_FORWARDED_FOR=f"198.51.100.{i}")
            if message in reponse.content.decode():
                return i
        return None

    def test_messagerie_de_contact(self):
        donnees = {"nom": "Essai", "email": "essai@example.com", "sujet": "Question", "texte": "Ceci est un essai."}
        self.assertEqual(self.refus("/contact/", lambda i: donnees, "Trop de messages", 10), 6)

    def test_inscription_cliente(self):
        def donnees(i):
            return {"email": f"c{i}@example.com", "mot_de_passe": "Prune-et-Or-2026-client!", "cgv": "on"}

        self.assertEqual(self.refus("/compte/inscription/", donnees, "Trop de tentatives", 15), 10)
