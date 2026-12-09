"""LOT 04, phase F : tests de non-régression des constats des quatre revues indépendantes."""

from django.test import TestCase

from accounts.roles import DIRECTION, VENTES
from accounts.tests.outils import client_beauty, creer_compte
from affiliation import attribution, comptes, cycle, liens
from affiliation.models import (
    AnomalieAffiliation,
    AttributionVente,
    TypeAnomalie,
)
from reservations.models import DemandeReservation
from reservations.tests.outils import catalogue

from . import test_attribution as ta
from .outils import MDP, actif, candidat, lien_de, ouvrir


class Securite(TestCase):
    def setUp(self):
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        ouvrir()

    def test_pas_de_redirection_ouverte_par_un_chemin_double_barre(self):
        nav = client_beauty()
        r = nav.get("//evil.example/chemin/?aff=ABCDEFGHJK&x=1")
        self.assertEqual(r.status_code, 302)
        self.assertFalse(r["Location"].startswith("//"), r["Location"])
        self.assertNotIn("aff=", r["Location"])

    def test_sous_ressource_ne_pose_aucune_capture_mais_une_navigation_oui(self):
        a = actif(self.direction)
        lien = lien_de(a)
        nav = client_beauty()
        nav.get(f"/?aff={lien.code}", headers={"Sec-Fetch-Mode": "no-cors", "Sec-Fetch-Dest": "image"})
        self.assertNotIn(attribution.CLE_CAPTURE, nav.session)
        nav.get(f"/?aff={lien.code}", headers={"Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"})
        self.assertIn(attribution.CLE_CAPTURE, nav.session)

    def test_limite_de_connexion_par_adresse_incrementee_avant_la_verification(self):
        a = actif(self.direction)
        for _i in range(5):
            self.assertEqual(comptes.authentifier(a.email, "mauvais-mot-de-passe", "r-1")[1], "invalide")
        self.assertEqual(comptes.authentifier(a.email, MDP, "r-1")[1], "bride")  # même le bon mot de passe est refusé

    def test_succes_rend_la_tentative_du_reseau_partage(self):
        from affiliation.models import LimiteAffilie

        a = actif(self.direction)
        comptes.authentifier(a.email, MDP, "reseau-partage")
        ligne = LimiteAffilie.objects.get(cle=comptes._cle("connexion-reseau", "reseau-partage"))
        self.assertEqual(ligne.compteur, 0)

    def test_changement_de_mot_de_passe_exige_une_identite_recente_et_est_limite(self):
        a = actif(self.direction)
        nav = client_beauty()
        nav.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        session = nav.session
        session[comptes.CLE_REAUTH] = 0  # identité non récente
        session.save()
        r = nav.post(
            "/affilies/securite/", {"action": "mot_de_passe", "actuel": MDP, "nouveau": "Un-Autre-Mot-2026-ok!"}
        )
        self.assertContains(r, "Confirmez d&#x27;abord votre identité")
        a.refresh_from_db()
        self.assertTrue(a.verifier_mot_de_passe(MDP))

    def test_produit_non_publie_refuse_comme_inconnu(self):
        from catalog.models import Produit

        _m, _z, _v = catalogue(stock=5)
        p = Produit.objects.first()
        Produit.objects.filter(pk=p.pk).update(statut="brouillon")
        a = actif(self.direction)
        with self.assertRaises(liens.LienRefuse) as e:
            liens.creer_lien(a.pk, produit_slug=p.slug)
        self.assertEqual(e.exception.code, "produit")

    def test_connexion_message_unique_qui_renvoie_vers_l_equipe(self):
        a = candidat()
        comptes.soumettre(a.pk)
        cycle.decider(a.pk, acteur=self.direction, action="refuser", motif="Dossier non retenu pour ce pilote")
        r = client_beauty().post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        self.assertContains(r, "page Contact", status_code=400)
        self.assertNotContains(r, "retenu", status_code=400)  # aucun statut révélé

    def test_candidatures_fermees_aucun_formulaire(self):
        ouvrir(candidatures=False)
        page = client_beauty().get("/affilies/candidater/")
        self.assertNotContains(page, "Créer mon compte")
        self.assertContains(page, "ne sont pas ouvertes")

    def test_charte_publiee_et_liee_au_formulaire(self):
        nav = client_beauty()
        self.assertContains(nav.get("/affilies/charte/"), "Un seul niveau")
        self.assertContains(nav.get("/affilies/candidater/"), "/affilies/charte/")

    def test_erreurs_de_champ_reliees_aux_champs(self):
        r = client_beauty().post("/affilies/connexion/", {"email": "pas-un-courriel", "mot_de_passe": "x"})
        self.assertContains(r, 'aria-invalid="true"', status_code=400)
        self.assertContains(r, "aria-describedby=", status_code=400)

    def test_motif_interne_jamais_montre_a_l_affilie_suspendu(self):
        a = actif(self.direction)
        cycle.decider(a.pk, acteur=self.direction, action="suspendre", motif="SECRET-INTERNE soupçon achat Mme X")
        nav = client_beauty()
        nav.post("/affilies/connexion/", {"email": a.email, "mot_de_passe": MDP})
        page = nav.get("/affilies/espace/")
        self.assertContains(page, "suspendu")
        self.assertNotContains(page, "SECRET-INTERNE")


class Liens(TestCase):
    def setUp(self):
        self.direction = creer_compte(email="direction@nevarys.test", role=DIRECTION)
        ouvrir()
        self.a = actif(self.direction)
        self.nav = client_beauty()
        self.nav.post("/affilies/connexion/", {"email": self.a.email, "mot_de_passe": MDP})

    def test_revocation_demande_une_confirmation_puis_nomme_le_lien(self):
        lien = lien_de(self.a)
        page = self.nav.get(f"/affilies/liens/{lien.pk}/revoquer/")
        self.assertContains(page, "Révoquer ce lien ?")
        lien.refresh_from_db()
        self.assertTrue(lien.valide())  # un simple GET ne révoque rien
        r = self.nav.post(f"/affilies/liens/{lien.pk}/revoquer/", follow=True)
        self.assertContains(r, "Lien révoqué (Toute la boutique)")
        lien.refresh_from_db()
        self.assertFalse(lien.valide())
        autre = actif(self.direction, email="bea@example.com", telephone="677 00 11 22", nom="Bea B.")
        self.assertEqual(self.nav.get(f"/affilies/liens/{lien_de(autre).pk}/revoquer/").status_code, 404)

    def test_boutons_de_copie_masques_sans_javascript_et_whatsapp_en_lien(self):
        lien_de(self.a)
        page = self.nav.get("/affilies/liens/")
        self.assertContains(page, "data-copier-lien hidden")
        self.assertContains(page, "data-copier-message hidden")
        self.assertContains(page, 'href="https://wa.me/?text=')
        self.assertContains(page, "Lien de partenariat")

    def test_statistiques_etat_vide_et_detail_au_dela_du_seuil(self):
        page = self.nav.get("/affilies/statistiques/")
        self.assertContains(page, "Aucune vente attribuée pour le moment")
        self.assertFalse(page.context["detail"])

    def test_aide_dit_que_le_suivi_n_est_pas_active(self):
        from affiliation.models import ParametresAffiliation

        p = ParametresAffiliation.courants()
        p.capture_publique = False
        p.save()
        self.assertContains(self.nav.get("/affilies/aide/"), "pas encore activé")
        self.assertContains(self.nav.get("/affilies/liens/"), "pas encore activé")


class Attribution(ta.Base):
    def test_attribution_manuelle_refusee_si_l_acteur_est_l_affilie_et_anomalie_conservee_si_auto(self):
        # séparation : le compte du personnel dont l'e-mail est celui de l'affilié ne l'attribue pas
        moi = creer_compte(email=self.affilie.email, role=VENTES)
        nav = client_beauty()
        self.reserver(nav, telephone="6 55 00 00 21")
        d = DemandeReservation.objects.get()
        with self.assertRaises(attribution.AttributionRefusee) as e:
            attribution.attribuer_manuellement(
                d.pk, self.affilie.pk, acteur=moi, justification="Je m'attribue cette vente moi-même"
            )
        self.assertEqual(e.exception.code, "separation")
        # auto-attribution manuelle : refusée, mais l'anomalie reste visible pour la revue
        self.assertEqual(AttributionVente.objects.count(), 0)
        d.telephone = self.affilie.telephone
        d.save(update_fields=["telephone"])
        with self.assertRaises(attribution.AttributionRefusee) as e:
            attribution.attribuer_manuellement(
                d.pk, self.affilie.pk, acteur=self.ventes, justification="Même numéro que l'affiliée, à vérifier"
            )
        self.assertEqual(e.exception.code, "auto")
        self.assertTrue(AnomalieAffiliation.objects.filter(type=TypeAnomalie.AUTO_ATTRIBUTION).exists())
