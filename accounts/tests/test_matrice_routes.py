"""E02-B — matrice rôles × routes de WORKSHOP, construite depuis l'URLconf et accounts.roles.

Aucune liste de routes tenue à la main : toute route ajoutée est couverte d’office et une route sans permission déclarée
fait échouer la suite."""

from django.test import TestCase
from django.urls import URLPattern, get_resolver

from accounts.roles import NOMS, ROLES

from .outils import client_workshop, connecter, creer_compte

# Routes sans permission de décorateur, chacune justifiée. Toute autre route doit déclarer la sienne.
SANS_DECORATEUR = {
    "healthz": "sonde sans donnée, masquée par le proxy",
    "readyz": "sonde sans donnée, masquée par le proxy",
    "comptes/connexion/": "avant authentification",
    "comptes/verification/": "second facteur",
    "comptes/enrolement/": "second facteur",
    "comptes/mfa/": "son propre second facteur",
    "comptes/passkeys/": "son propre second facteur",
    "comptes/deconnexion/": "sa propre session",
    "comptes/invitation/<str:jeton>/": "jeton à usage unique",
    "affichage/theme/": "préférence d'étude sans donnée, introuvable en production (testé ci-dessous)",
    "medias/<uuid:cle>/<slug:empreinte>/<int:largeur>.webp": "dérivé public, réservé à l'équipe sur cet hôte",
    "": "accueil : tuiles filtrées par permission",
    "affilies/corrections/": "contrôle interne à deux permissions alternatives (testé ci-dessous)",
    "<slug:cle>/": "contrôle interne section.permission",
}
# Pages dont le contrôle interne est PLUS strict que le décorateur : 403 attendu pour un rôle qui n'a que la permission
# déclarée. livraisons.liste exige aussi livrer_commandes ou traiter_expeditions.
PLUS_STRICTES = {"livraisons/": {"accounts.livrer_commandes", "accounts.traiter_expeditions"}}
VALEURS = {
    "int": "999999",
    "slug": "inexistant",
    "str": "inexistant",
    "uuid": "00000000-0000-4000-8000-000000000000",
    "path": "inexistant",
}


def routes(resolveur=None, prefixe=""):
    for p in (resolveur or get_resolver("nevarys.urls_workshop")).url_patterns:
        chemin = prefixe + str(p.pattern)
        if isinstance(p, URLPattern):
            yield chemin, p
        else:
            yield from routes(p, chemin)


def adresse(chemin, motif):
    for nom, convertisseur in motif.pattern.converters.items():
        type_ = type(convertisseur).__name__.replace("Converter", "").lower().replace("string", "str")
        chemin = chemin.replace(f"<{type_}:{nom}>", VALEURS[type_]).replace(f"<{nom}>", VALEURS["str"])
    return "/" + chemin


def permissions_du_role(role):
    return {f"{app}.{code}" for app, code in ROLES[role]}


class MatriceRoutesTests(TestCase):
    def test_toute_route_declare_sa_permission(self):
        connues = set().union(*(permissions_du_role(role) for role in NOMS))
        sans, protegees = set(), 0
        for chemin, motif in routes():
            if chemin.startswith("admin/"):
                continue  # administration Django : ModelAdmin et a_acces_workshop, testée séparément
            requises = getattr(motif.callback, "permissions_requises", None)
            if requises is None:
                sans.add(chemin)
            else:
                protegees += 1
                self.assertLessEqual(set(requises), connues, chemin)  # une faute de frappe refuserait tout le monde
        self.assertEqual(sans, set(SANS_DECORATEUR))
        self.assertGreater(protegees, 180)

    def test_theme_d_etude_introuvable_en_production(self):
        """Seule route d'affichage sans permission : fermée par défaut, puis limitée à deux valeurs et à POST."""
        appel = {"path": "/affichage/theme/", "data": {"theme": "quiet"}}
        equipe = client_workshop()
        with self.settings(NEVARYS_THEMES_ETUDE=False):
            self.assertNotEqual(equipe.post(**appel).status_code, 204)
            connecter(equipe, creer_compte("theme@example.com", NOMS[0]))
            self.assertEqual(equipe.post(**appel).status_code, 404)
        with self.settings(NEVARYS_THEMES_ETUDE=True):
            self.assertEqual(equipe.post(**{**appel, "data": {"theme": "x"}}).status_code, 400)
            self.assertEqual(equipe.post(**appel).status_code, 204)

    def test_chaque_role_est_refuse_sur_chaque_route_hors_de_ses_permissions(self):
        """403 côté serveur, en GET et en POST, pour tout couple rôle × route non autorisé."""
        controles = 0
        for i, role in enumerate(NOMS):
            permises = permissions_du_role(role)
            client = client_workshop()
            connecter(client, creer_compte(email=f"r{i}@nevarys.test", role=role))
            for chemin, motif in routes():
                requises = getattr(motif.callback, "permissions_requises", None)
                if requises is None or set(requises) <= permises:
                    continue
                url = adresse(chemin, motif)
                self.assertNotIn("<", url)
                statuts = {client.get(url).status_code, client.post(url).status_code}
                controles += 1
                # 405 : méthode refusée avant le contrôle de droit ; l'autre méthode doit alors répondre 403.
                self.assertTrue(403 in statuts and statuts <= {403, 405}, f"{role} {url} : {statuts}")
        self.assertGreater(controles, 500)

    def test_chaque_role_ouvre_les_pages_de_ses_permissions(self):
        """Contre-épreuve : la matrice n'est pas verte parce que tout serait refusé."""
        for i, role in enumerate(NOMS):
            permises = permissions_du_role(role)
            client = client_workshop()
            connecter(client, creer_compte(email=f"o{i}@nevarys.test", role=role))
            self.assertEqual(client.get("/").status_code, 200, role)
            for chemin, motif in routes():
                requises = getattr(motif.callback, "permissions_requises", None)
                if requises is None or not set(requises) <= permises or motif.pattern.converters:
                    continue
                statut = client.get(adresse(chemin, motif)).status_code
                if chemin in PLUS_STRICTES and not PLUS_STRICTES[chemin] & permises:
                    self.assertEqual(statut, 403, f"{role} {chemin}")
                    continue
                self.assertNotIn(statut, (403, 500), f"{role} {chemin}")

    def test_anonyme_redirige_partout(self):
        client = client_workshop()
        for chemin, motif in routes():
            if chemin.startswith("admin/") or getattr(motif.callback, "permissions_requises", None) is None:
                continue
            url = adresse(chemin, motif)
            for reponse in (client.get(url), client.post(url)):
                self.assertEqual(reponse.status_code, 302, url)
                self.assertTrue(reponse["Location"].startswith("/comptes/connexion/"), url)

    def test_corrections_d_attribution_refusees_sans_l_une_des_permissions(self):
        for i, role in enumerate(NOMS):
            client = client_workshop()
            connecter(client, creer_compte(email=f"c{i}@nevarys.test", role=role))
            autorise = bool(
                permissions_du_role(role)
                & {"commissions.voir_commissions", "commissions.demander_correction_attribution"}
            )
            self.assertEqual(client.get("/affilies/corrections/").status_code, 200 if autorise else 403, role)

    def test_administration_django_refusee_sans_gestion_de_l_equipe(self):
        """Toutes les adresses /admin/ (index, listes, ajouts, fiches, historiques) pour chaque rôle non habilité."""
        controles = 0
        for i, role in enumerate(NOMS):
            if "accounts.gerer_equipe" in permissions_du_role(role):
                continue
            client = client_workshop()
            connecter(client, creer_compte(email=f"a{i}@nevarys.test", role=role))
            for chemin, motif in routes():
                if not chemin.startswith("admin/") or "(?P" in chemin:
                    continue
                reponse = client.get(adresse(chemin, motif))
                controles += 1
                # Jamais 200 : refus (403), absence (404) ou renvoi vers la connexion ou l'accueil.
                self.assertIn(reponse.status_code, (302, 403, 404), f"{role} {chemin}")
        self.assertGreater(controles, 300)
