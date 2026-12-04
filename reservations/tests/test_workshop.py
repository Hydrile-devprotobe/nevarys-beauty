"""Phase E : WORKSHOP des demandes de réservation (droits serveur, actions, réglages, outbox)."""

import re

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import set_urlconf

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog.models import Variante
from operations.models import OutboxMessage
from operations.outbox import traiter_file
from reservations import services as rs
from reservations.models import CanalEntree, DemandeReservation, Etat, HistoriqueParametres, PlageHoraire
from workshop.menu import a_traiter

from .outils import activer, catalogue, creer


def _nav(role, email):
    nav = client_workshop()
    connecter(nav, creer_compte(email=email, role=role))
    return nav


class Droits(TestCase):
    def setUp(self):
        catalogue(stock=5)
        activer()
        self.demande = creer(quantite=1).demande

    def test_sans_droit_403_partout(self):
        nav = _nav(CATALOGUE, "cat@nevarys.test")
        for url in (
            "/reservations/",
            "/reservations/nouvelle/",
            "/reservations/reglages/",
            f"/reservations/{self.demande.pk}/",
        ):
            self.assertEqual(nav.get(url).status_code, 403, url)
        reponse = nav.post(f"/reservations/{self.demande.pk}/action/", {"action": "confirmer"})
        self.assertEqual(reponse.status_code, 403)
        self.demande.refresh_from_db()
        self.assertEqual(self.demande.etat, Etat.RECUE)

    def test_logistique_traite_mais_ne_regle_pas(self):
        nav = _nav(LOGISTIQUE, "log@nevarys.test")
        page = nav.get("/reservations/")
        self.assertContains(page, self.demande.reference)
        self.assertIn("no-store", page["Cache-Control"])
        self.assertNotContains(page, "/reservations/reglages/")
        self.assertEqual(nav.get("/reservations/reglages/").status_code, 403)
        self.assertEqual(nav.post("/reservations/reglages/", {"action": "parametres"}).status_code, 403)

    def test_anonyme_redirige_vers_connexion(self):
        reponse = client_workshop().get("/reservations/")
        self.assertEqual(reponse.status_code, 302)
        self.assertNotIn(self.demande.reference, reponse.content.decode())

    def test_compteur_a_traiter_et_menu(self):
        direction = creer_compte(email="dir@nevarys.test", role=DIRECTION)
        set_urlconf("nevarys.urls_workshop")
        self.addCleanup(set_urlconf, None)
        compteurs = a_traiter(direction)
        self.assertEqual(compteurs["reservations"]["nombre"], 1)
        self.assertEqual(compteurs["reservations"]["url"], "/reservations/?etat=recue")
        catalogue_seul = creer_compte(email="cat2@nevarys.test", role=CATALOGUE)
        self.assertNotIn("reservations", a_traiter(catalogue_seul))
        nav = client_workshop()
        connecter(nav, direction)
        self.assertContains(nav.get("/commandes/"), 'href="/reservations/"')


class Actions(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)
        activer()
        self.demande = creer(quantite=2).demande
        self.nav = _nav(LOGISTIQUE, "log@nevarys.test")
        self.url = f"/reservations/{self.demande.pk}/action/"

    def _etat(self):
        self.demande.refresh_from_db()
        return self.demande.etat

    def test_fiche_complete_et_conversion_apres_confirmation_seulement(self):
        """DEC-274 approuvé : le formulaire de conversion n'apparaît qu'une fois la demande confirmée ; avant, le
        serveur refuse quand même (l'interface n'est jamais le seul contrôle)."""
        page = self.nav.get(f"/reservations/{self.demande.pk}/")
        self.assertContains(page, "+237699000111")  # coordonnées visibles de l'équipe habilitée
        self.assertContains(page, "Confirmez d’abord la demande")
        self.assertNotContains(page, 'value="convertir"')
        self.assertIn("no-store", page["Cache-Control"])
        reponse = self.nav.post(self.url, {"action": "convertir", "accord_client": "1"}, follow=True)
        self.assertContains(reponse, "Seule une demande confirmée")
        self.assertEqual(self._etat(), Etat.RECUE)

    def test_rappel_puis_confirmation(self):
        reponse = self.nav.post(self.url, {"action": "rappel", "joint": "0", "note": "messagerie pleine"})
        self.assertEqual(reponse.status_code, 303)
        self.assertEqual(self._etat(), Etat.RAPPELEE)
        self.assertEqual(self.demande.tentatives_rappel, 1)
        page = self.nav.get(f"/reservations/{self.demande.pk}/")
        self.assertContains(page, "messagerie pleine")  # note interne visible dans WORKSHOP
        self.assertContains(page, "log@nevarys.test")
        self.assertContains(page, "<strong>Appel</strong> (Reçue, rappel à faire → Rappel tenté)")
        self.nav.post(self.url, {"action": "confirmer"})
        self.assertEqual(self._etat(), Etat.CONFIRMEE)
        self.assertEqual(self.demande.detention_jusqu_a, self.demande.plafond_absolu_le)
        # Une confirmation de plus est refusée proprement.
        reponse = self.nav.post(self.url, {"action": "confirmer"}, follow=True)
        self.assertContains(reponse, "Confirmation impossible")

    def test_annulation_motivee_rend_le_stock(self):
        reponse = self.nav.post(self.url, {"action": "annuler", "motif": ""}, follow=True)
        self.assertContains(reponse, "motif est obligatoire")
        self.assertEqual(self._etat(), Etat.RECUE)
        self.nav.post(self.url, {"action": "annuler", "motif": "client a renoncé"})
        self.assertEqual(self._etat(), Etat.ANNULEE)
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 0)
        self.assertEqual(rs.verifier_invariants(), [])
        self.assertNotContains(self.nav.get(f"/reservations/{self.demande.pk}/"), "Confirmer la demande")

    def test_nouveau_lien_affiche_une_fois_et_fonctionne(self):
        reponse = self.nav.post(self.url, {"action": "lien"})
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("no-store", reponse["Cache-Control"])
        lien = re.search(r'value="(http[^"]+/reservation/suivi/([^/"]+)/)"', reponse.content.decode())
        self.assertIsNotNone(lien)
        jeton = lien.group(2)
        self.assertNotIn(jeton, str(self.nav.session.items()))  # ni en session, ni dans un message
        self.assertNotContains(self.nav.get(f"/reservations/{self.demande.pk}/"), jeton)
        self.assertEqual(client_beauty().get(f"/reservation/suivi/{jeton}/").status_code, 303)

    def test_detail_expire_une_demande_echue(self):
        from datetime import timedelta

        from django.utils import timezone

        passe = timezone.now() - timedelta(minutes=1)
        DemandeReservation.objects.filter(pk=self.demande.pk).update(detention_jusqu_a=passe)
        page = self.nav.get(f"/reservations/{self.demande.pk}/")
        self.assertContains(page, "Expirée")
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 0)
        reponse = self.nav.post(self.url, {"action": "rappel", "joint": "1"}, follow=True)
        self.assertContains(reponse, "impossible")

    def test_filtres_et_tri_par_echeance(self):
        autre = creer(quantite=1, telephone="699000222", cle="cle-test-autre-000001").demande
        page = self.nav.get("/reservations/").content.decode()
        self.assertLess(page.index(self.demande.reference), page.index(autre.reference))
        self.nav.post(self.url, {"action": "annuler", "motif": "test"})
        self.assertNotContains(self.nav.get("/reservations/"), self.demande.reference)
        self.assertContains(self.nav.get("/reservations/?etat=terminees"), self.demande.reference)
        self.assertContains(self.nav.get("/reservations/?etat=inconnu"), autre.reference)


class SaisieAssistee(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=3)
        activer()
        self.nav = _nav(LOGISTIQUE, "log@nevarys.test")
        self.donnees = {
            "sku": "serum-30",
            "quantite": "1",
            "prenom": "Awa",
            "nom": "Fictive",
            "telephone": "699000333",
            "ville": "Douala",
            "quartier": "Akwa",
            "email": "",
            "origine": "appel",
            "cle": "cle-assistee-0000000001",
        }

    def test_creation_assistee_idempotente(self):
        reponse = self.nav.post("/reservations/nouvelle/", self.donnees)
        self.assertEqual(reponse.status_code, 303)
        demande = DemandeReservation.objects.get()
        self.assertEqual((demande.canal, demande.origine), (CanalEntree.ASSISTEE, "appel"))
        self.assertEqual(demande.cree_par.email, "log@nevarys.test")
        self.assertEqual(Variante.objects.get(pk=self.variante.pk).stock_reserve, 1)
        self.nav.post("/reservations/nouvelle/", self.donnees)  # double clic
        self.assertEqual(DemandeReservation.objects.count(), 1)

    def test_stock_insuffisant_et_saisie_invalide(self):
        reponse = self.nav.post("/reservations/nouvelle/", {**self.donnees, "quantite": "9"})
        self.assertEqual(reponse.status_code, 409)
        reponse = self.nav.post("/reservations/nouvelle/", {**self.donnees, "prenom": "", "cle": "x" * 20})
        self.assertEqual(reponse.status_code, 400)
        self.assertFalse(DemandeReservation.objects.exists())


class Reglages(TestCase):
    def setUp(self):
        catalogue(stock=5)
        self.nav = _nav(DIRECTION, "dir@nevarys.test")

    def _parametres(self, **valeurs):
        base = {
            "action": "parametres",
            "detention_minutes": "240",
            "plafond_absolu_minutes": "1440",
            "max_actives_par_numero": "3",
            "objectif_rappel_minutes": "30",
            "quantite_max": "10",
            "demandes_par_heure_reseau": "20",
            "part_non_verifiee_pct": "50",
            "quantite_verification_renforcee": "3",
            "seuil_alerte_demandes_heure": "30",
            "reexamen_heures": "48",
            "prolongation_heures": "24",
            "prolongations_max": "2",
            "telephone_contact": "",
            "whatsapp_contact": "",
            "message_horaires": "",
        }
        base.update(valeurs)
        return {k: v for k, v in base.items() if v is not None}

    def test_activation_historisee_avec_auteur(self):
        page = self.nav.get("/reservations/reglages/")
        self.assertContains(page, "Désactivé")
        self.assertIn("no-store", page["Cache-Control"])
        reponse = self.nav.post("/reservations/reglages/", self._parametres(mode_actif="on", detention_minutes="180"))
        self.assertEqual(reponse.status_code, 302)
        historique = HistoriqueParametres.objects.get()
        self.assertEqual(historique.auteur.email, "dir@nevarys.test")
        self.assertEqual((historique.avant["mode_actif"], historique.apres["mode_actif"]), (False, True))
        self.assertEqual(historique.apres["detention_minutes"], 180)
        page = self.nav.get("/reservations/reglages/")
        self.assertContains(page, "/reserver/SERUM-30/?o=lien")  # lien produit à partager
        self.assertContains(page, "dir@nevarys.test")

    def test_valeur_invalide_refusee_sans_historique(self):
        reponse = self.nav.post("/reservations/reglages/", self._parametres(detention_minutes="0"))
        self.assertEqual(reponse.status_code, 400)
        self.assertFalse(HistoriqueParametres.objects.exists())

    def test_plages_horaires_historisees(self):
        self.nav.post(
            "/reservations/reglages/", {"action": "plage", "jour": "0", "ouverture": "09:00", "fermeture": "17:00"}
        )
        plage = PlageHoraire.objects.get()
        self.nav.post("/reservations/reglages/", {"action": "supprimer_plage", "plage": str(plage.pk)})
        self.assertFalse(PlageHoraire.objects.exists())
        self.assertEqual(HistoriqueParametres.objects.count(), 2)
        self.assertEqual(HistoriqueParametres.objects.order_by("cree_le").first().apres, {"plages": ["0:09:00-17:00"]})


@override_settings(NEVARYS_RESA_EMAIL_EQUIPE="equipe-test@example.com")
class Messages(TestCase):
    def setUp(self):
        catalogue(stock=5)
        activer()

    def test_accuse_client_et_alerte_equipe_rendus_par_l_outbox(self):
        resultat = creer(quantite=1, email="awa.fictive@example.com")
        self.assertEqual(OutboxMessage.objects.count(), 2)
        self.assertEqual(traiter_file(), 2)
        par_destinataire = {m.to[0]: m for m in mail.outbox}
        accuse = par_destinataire["awa.fictive@example.com"]
        equipe = par_destinataire["equipe-test@example.com"]
        reference = resultat.demande.reference
        self.assertIn(reference, accuse.subject)
        self.assertIn("Aucun paiement", accuse.body)
        self.assertIn(reference, equipe.body)
        self.assertIn("WORKSHOP", equipe.body)
        for message in (accuse, equipe):
            self.assertNotIn(resultat.jeton, message.body)  # aucun jeton de suivi par e-mail
        self.assertNotIn("699000111", equipe.body)  # pas de numéro dans l'e-mail équipe
        # Rejeu de la même demande : aucune nouvelle intention.
        rs.renouveler_jeton(resultat.demande.pk, acteur=None)
        self.assertEqual(OutboxMessage.objects.count(), 2)

    @override_settings(NEVARYS_RESA_EMAIL_EQUIPE="")
    def test_sans_adresse_equipe_ni_email_client_aucun_message(self):
        creer(quantite=1)
        self.assertFalse(OutboxMessage.objects.exists())
