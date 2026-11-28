"""D17 — annulation selon l'état réel, retour guidé, échange, remboursement, justificatif PDF, files WORKSHOP."""

import re
from datetime import timedelta

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import CATALOGUE, DIRECTION, LOGISTIQUE
from accounts.tests.outils import client_beauty, client_workshop, connecter, creer_compte
from catalog.models import Variante
from inventory.models import MouvementStock, TypeMouvement
from operations.models import AuditEvent
from operations.outbox import traiter_file
from orders import apres_vente as av
from orders import services as cs
from orders.models import Commande, DemandeSAV, StatutReservation, TypeSAV
from payments import services as paiements
from payments.tests.outils import catalogue, passer_commande, prestataire_repond


def etat(commande, paiement, logistique, **extra):
    Commande.objects.filter(pk=commande.pk).update(statut_paiement=paiement, statut_logistique=logistique, **extra)
    commande.refresh_from_db()
    return commande


class Base(TestCase):
    def setUp(self):
        self.marche, self.zone, self.variante = catalogue(stock=20)
        self.zone.quartiers = ["Akwa", "Bonapriso"]
        self.zone.save()

    def commande(self, initier=True, quantite=1):
        c, t = passer_commande(self.marche, quantite=quantite, initier=initier)
        self.jeton = cs.jeton_de(c)
        return c

    def payer(self, commande):
        """Paiement confirmé par le chemin réel (prestataire simulé + notification)."""
        t = commande.tentatives.get()
        paiements.initier(t) if not t.reference_fournisseur else None
        prestataire_repond(t, "complete")
        commande.refresh_from_db()
        return commande

    def stock(self):
        return Variante.objects.get(pk=self.variante.pk)


class AnnulationEtatTests(Base):
    def test_matrice_des_etats(self):
        c = self.commande(initier=False)
        cas = [
            (("en_attente", "aucune"), True),
            (("paye", "a_preparer"), True),
            (("paye", "en_preparation"), False),
            (("paye", "expediee"), False),
            (("paye", "livree"), False),
            (("a_verifier", "bloquee"), False),
            (("echoue", "aucune"), False),
            (("expire", "aucune"), False),
        ]
        for (paiement, logistique), attendu in cas:
            etat(c, paiement, logistique)
            self.assertEqual(av.peut_annuler(c)[0], attendu, (paiement, logistique))
        etat(c, "paye", "a_preparer", annulee_le=timezone.now())
        self.assertFalse(av.peut_annuler(c)[0])

    def test_annulation_impayee_libere_le_stock_reserve_et_annule_la_tentative(self):
        c = self.commande()
        self.assertEqual(self.stock().stock_reserve, 1)
        av.annuler(c, par="client")
        c.refresh_from_db()
        self.assertIsNotNone(c.annulee_le)
        self.assertEqual((c.annulation_par, self.stock().stock_reserve, self.stock().stock_physique), ("client", 0, 20))
        self.assertFalse(c.tentatives.filter(active=True).exists())
        self.assertEqual(c.reservations.get().statut, StatutReservation.LIBEREE)

    def test_annulation_payee_avant_preparation_remet_en_stock_et_signale_le_remboursement(self):
        c = self.payer(self.commande())
        self.assertEqual((c.statut_paiement, c.statut_logistique), ("paye", "a_preparer"))
        self.assertEqual(self.stock().stock_physique, 19)
        av.annuler(c, par="client", motif="Changement d'avis")
        c.refresh_from_db()
        self.assertEqual(self.stock().stock_physique, 20)
        self.assertEqual(MouvementStock.objects.filter(type=TypeMouvement.ANNULATION).count(), 1)
        self.assertEqual(c.statut_logistique, "aucune")
        self.assertEqual(av.remboursement_du(c), c.total)

    def test_remboursement_du_diminue_apres_remboursement_manuel(self):
        c = self.payer(self.commande())
        av.annuler(c, par="client")
        direction = creer_compte(email="d@nevarys.test", role=DIRECTION)
        paiements.rembourser(c, direction, c.total, "Annulation", mode="manuel", moyen="MTN MoMo", preuve="REF-1")
        self.assertEqual(av.remboursement_du(c), 0)

    def test_annulation_double_et_etats_interdits_refusees_sans_effet(self):
        c = self.commande(initier=False)
        av.annuler(c, par="client")
        with self.assertRaises(av.ApresVenteRefuse):
            av.annuler(c, par="client")
        c2, _t = passer_commande(self.marche, telephone="+237699000001", initier=False)
        etat(c2, "paye", "en_preparation")
        with self.assertRaises(av.ApresVenteRefuse):
            av.annuler(c2, par="client")
        c2.refresh_from_db()
        self.assertIsNone(c2.annulee_le)

    def test_annulation_equipe_exige_un_motif(self):
        c = self.commande(initier=False)
        with self.assertRaises(av.ApresVenteRefuse):
            av.annuler(c, par="equipe", motif="  ")

    def test_refusee_si_le_prestataire_indique_un_succes(self):
        c = self.commande()
        t = c.tentatives.get()
        from payments.models import PaiementSimule

        PaiementSimule.objects.filter(reference_marchande=t.reference_marchande).update(statut="complete")
        with self.assertRaises(av.ApresVenteRefuse):
            av.annuler(c, par="client")
        c.refresh_from_db()
        self.assertIsNone(c.annulee_le)

    def test_paiement_tardif_apres_annulation_signale_un_remboursement(self):
        c = self.commande()
        av.annuler(c, par="client")
        t = c.tentatives.get()
        t.statut, t.active = "en_attente", True
        t.save()
        prestataire_repond(t, "complete")
        c.refresh_from_db()
        self.assertIn("après l'annulation", c.anomalie)
        self.assertEqual(c.statut_paiement, "a_verifier")
        from orders.services import CommandeRefusee

        with self.assertRaises(CommandeRefusee):
            cs.reaffecter_stock(c, creer_compte(email="d@nevarys.test", role=DIRECTION))

    def test_audit_evenement_et_e_mail(self):
        c = self.payer(self.commande())
        mail.outbox.clear()
        av.annuler(c, par="client", motif="Test")
        self.assertTrue(AuditEvent.objects.filter(action=AuditEvent.Action.COMMANDE_ANNULEE).exists())
        self.assertTrue(c.evenements.filter(type="annulee").exists())
        traiter_file()
        message = next(m for m in mail.outbox if "annulée" in m.subject)
        self.assertIn("remboursé manuellement", message.body)
        self.assertIn(self.jeton, message.body)

    def test_concurrence_deux_annulations_n_en_font_qu_une(self):
        c = self.payer(self.commande())
        av.annuler(c, par="client")
        c_stale = Commande.objects.get(pk=c.pk)
        c_stale.annulee_le = None  # vue périmée
        with self.assertRaises(av.ApresVenteRefuse):
            av.annuler(c_stale, par="client")
        self.assertEqual(self.stock().stock_physique, 20)  # remise en stock une seule fois


class AnnulationWebTests(Base):
    def test_page_et_confirmation(self):
        c = self.commande(initier=False)
        nav = client_beauty()
        page = nav.get(f"/suivi/{self.jeton}/annuler/")
        self.assertContains(page, "Annuler cette commande ?")
        self.assertContains(page, "data-confirmer=")
        nav.post(f"/suivi/{self.jeton}/annuler/", {"motif": "Erreur"})
        c.refresh_from_db()
        self.assertIsNotNone(c.annulee_le)
        self.assertContains(nav.get(f"/suivi/{self.jeton}/"), "Commande annulée")

    def test_suivi_annule_ne_pretend_pas_que_le_paiement_est_un_succes_a_recu(self):
        c = self.payer(self.commande())
        av.annuler(c, par="client")
        page = client_beauty().get(f"/suivi/{self.jeton}/").content.decode()
        self.assertIn("Cette commande a été annulée", page)
        self.assertNotIn("Un reçu vous est envoyé", page)
        self.assertNotIn("Merci. Le paiement", page)
        c2, _t = passer_commande(self.marche, telephone="+237699000007", initier=False)
        jeton2 = cs.jeton_de(c2)
        av.annuler(c2, par="client")
        page = client_beauty().get(f"/suivi/{jeton2}/").content.decode()
        self.assertIn("Cette commande a été annulée", page)
        self.assertNotIn("délai de validation est dépassé", page)

    def test_etat_non_annulable_redirige_avec_explication(self):
        c = self.commande(initier=False)
        etat(c, "paye", "expediee")
        reponse = client_beauty().get(f"/suivi/{self.jeton}/annuler/", follow=True)
        self.assertContains(reponse, "préparation a commencé")
        self.assertEqual(client_beauty().post(f"/suivi/{self.jeton}/annuler/").status_code, 302)
        c.refresh_from_db()
        self.assertIsNone(c.annulee_le)

    def test_jeton_invalide_404_et_csrf(self):
        self.assertEqual(client_beauty().get("/suivi/jeton-bidon/annuler/").status_code, 404)
        from django.test import Client

        brut = Client(enforce_csrf_checks=True, HTTP_HOST="beauty.localhost")
        self.commande(initier=False)
        self.assertEqual(brut.post(f"/suivi/{self.jeton}/annuler/").status_code, 403)

    def test_suivi_propose_les_bons_boutons(self):
        c = self.commande(initier=False)
        etat(c, "paye", "a_preparer")
        page = client_beauty().get(f"/suivi/{self.jeton}/").content.decode()
        self.assertIn("Annuler la commande", page)
        self.assertNotIn("Retourner un article", page)
        etat(c, "paye", "livree", livree_le=timezone.now())
        page = client_beauty().get(f"/suivi/{self.jeton}/").content.decode()
        self.assertNotIn(f"/suivi/{self.jeton}/annuler/", page)
        self.assertIn("Retourner un article", page)
        self.assertIn("Échanger un article", page)
        self.assertIn("Justificatif (PDF)", page)


class RetourEchangeTests(Base):
    def livree(self, quantite=2):
        c = self.commande(initier=False, quantite=quantite)
        return etat(c, "paye", "livree", livree_le=timezone.now(), paye_le=timezone.now())

    def post(self, type_demande="retour", **champs):
        return client_beauty().post(f"/suivi/{self.jeton}/retour/{type_demande}/", champs)

    def test_retour_guide_cree_la_demande_avec_motifs(self):
        c = self.livree()
        reponse = self.post(**{"quantite-SERUM-30": "1", "motif-SERUM-30": "defaut", "message": "Flacon fuit"})
        self.assertEqual(reponse.status_code, 302)
        d = DemandeSAV.objects.get()
        self.assertEqual((d.type, d.commande_id), (TypeSAV.RETOUR, c.pk))
        self.assertEqual(d.articles, [{"sku": "SERUM-30", "quantite": 1, "motif": "defaut"}])
        traiter_file()
        self.assertTrue(any(d.numero in m.body for m in mail.outbox))

    def test_quantites_cumulees_bornees_a_la_commande(self):
        self.livree(quantite=2)
        self.post(**{"quantite-SERUM-30": "2", "motif-SERUM-30": "defaut"})
        reponse = self.post(**{"quantite-SERUM-30": "1", "motif-SERUM-30": "defaut"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Quantité invalide")
        self.assertEqual(DemandeSAV.objects.count(), 1)

    def test_demande_refusee_libere_la_quantite(self):
        self.livree(quantite=1)
        self.post(**{"quantite-SERUM-30": "1", "motif-SERUM-30": "defaut"})
        DemandeSAV.objects.update(statut="refusee")
        self.assertEqual(self.post(**{"quantite-SERUM-30": "1", "motif-SERUM-30": "defaut"}).status_code, 302)
        self.assertEqual(DemandeSAV.objects.count(), 2)

    def test_motif_et_quantite_obligatoires_et_valeurs_hostiles_refusees(self):
        self.livree()
        for champs in (
            {"quantite-SERUM-30": "1", "motif-SERUM-30": ""},
            {"quantite-SERUM-30": "1", "motif-SERUM-30": "pirate"},
            {"quantite-SERUM-30": "0", "motif-SERUM-30": "defaut"},
            {"quantite-SERUM-30": "abc", "motif-SERUM-30": "defaut"},
            {"quantite-SERUM-30": "-3", "motif-SERUM-30": "defaut"},
            {},
        ):
            self.assertEqual(self.post(**champs).status_code, 200, champs)
        self.assertEqual(DemandeSAV.objects.count(), 0)

    def test_pas_de_retour_avant_livraison_ni_apres_annulation(self):
        c = self.commande(initier=False)
        etat(c, "paye", "expediee")
        self.assertEqual(self.post(**{"quantite-SERUM-30": "1", "motif-SERUM-30": "defaut"}).status_code, 302)
        etat(c, "paye", "livree", livree_le=timezone.now(), annulee_le=timezone.now())
        self.assertEqual(self.post(**{"quantite-SERUM-30": "1", "motif-SERUM-30": "defaut"}).status_code, 302)
        self.assertEqual(DemandeSAV.objects.count(), 0)

    @override_settings(NEVARYS_RETOUR_JOURS=7)
    def test_delai_configurable(self):
        c = self.livree()
        etat(c, "paye", "livree", livree_le=timezone.now() - timedelta(days=8))
        self.assertFalse(av.retour_possible(c)[0])
        etat(c, "paye", "livree", livree_le=timezone.now() - timedelta(days=3))
        self.assertTrue(av.retour_possible(c)[0])

    def test_aucun_delai_invente_par_defaut(self):
        c = self.livree()
        etat(c, "paye", "livree", livree_le=timezone.now() - timedelta(days=900))
        self.assertTrue(av.retour_possible(c)[0])
        self.assertContains(client_beauty().get(f"/suivi/{self.jeton}/retour/retour/"), "texte provisoire")

    def test_echange_enregistre_le_remplacement_et_refuse_un_sku_etranger(self):
        from catalog.models import Prix, Variante

        autre = Variante.objects.create(produit=self.variante.produit, sku="SERUM-50", contenance="50 ml")
        Prix.objects.create(variante=autre, marche=self.marche, montant=20000)
        self.livree(quantite=1)
        reponse = self.post(
            "echange", **{"quantite-SERUM-30": "1", "motif-SERUM-30": "ne_convient_pas", "souhait-SERUM-30": "SERUM-50"}
        )
        self.assertEqual(reponse.status_code, 302)
        d = DemandeSAV.objects.get()
        self.assertEqual(d.type, TypeSAV.ECHANGE)
        self.assertEqual(d.articles[0]["souhait"], "SERUM-50")
        DemandeSAV.objects.all().delete()
        reponse = self.post(
            "echange", **{"quantite-SERUM-30": "1", "motif-SERUM-30": "defaut", "souhait-SERUM-30": "AUTRE-PRODUIT"}
        )
        self.assertContains(reponse, "Remplacement indisponible")

    def test_page_echange_explique_retour_puis_nouvelle_commande(self):
        self.livree()
        page = client_beauty().get(f"/suivi/{self.jeton}/retour/echange/").content.decode()
        self.assertIn("retour puis nouvelle commande", page)
        self.assertIn("Aucun crédit", page)

    def test_type_inconnu_404_et_jeton_invalide_404(self):
        self.livree()
        self.assertEqual(client_beauty().get(f"/suivi/{self.jeton}/retour/pirate/").status_code, 404)
        self.assertEqual(client_beauty().get("/suivi/jeton-bidon/retour/retour/").status_code, 404)


class RemboursementEtSuiviTests(Base):
    def test_demande_de_remboursement(self):
        self.payer(self.commande())
        nav = client_beauty()
        self.assertContains(nav.get(f"/suivi/{self.jeton}/remboursement/"), "traités manuellement")
        self.assertEqual(
            nav.post(f"/suivi/{self.jeton}/remboursement/", {"message": "x"}).status_code, 200
        )  # trop court
        self.assertEqual(
            nav.post(f"/suivi/{self.jeton}/remboursement/", {"message": "Produit reçu abîmé"}).status_code, 302
        )
        d = DemandeSAV.objects.get()
        self.assertEqual((d.type, d.articles), (TypeSAV.REMBOURSEMENT, []))
        # une seule demande ouverte à la fois
        reponse = nav.post(f"/suivi/{self.jeton}/remboursement/", {"message": "Deuxième demande"})
        self.assertContains(reponse, "déjà en cours")

    def test_refusee_sans_paiement_confirme(self):
        self.commande(initier=False)
        reponse = client_beauty().post(f"/suivi/{self.jeton}/remboursement/", {"message": "Je veux un remboursement"})
        self.assertContains(reponse, "Aucun paiement confirmé")
        self.assertEqual(DemandeSAV.objects.count(), 0)
        self.assertEqual(client_beauty().get(f"/suivi/{self.jeton}/remboursement/").status_code, 302)

    def test_deja_integralement_rembourse(self):
        c = self.payer(self.commande())
        paiements.rembourser(
            c,
            creer_compte(email="d@nevarys.test", role=DIRECTION),
            c.total,
            "Test",
            mode="manuel",
            moyen="MoMo",
            preuve="R1",
        )
        reponse = client_beauty().post(f"/suivi/{self.jeton}/remboursement/", {"message": "Encore un remboursement"})
        self.assertContains(reponse, "intégralement remboursée")

    def test_suivi_sav_statut_resolution_et_remboursements_visibles(self):
        c = self.payer(self.commande())
        client_beauty().post(f"/suivi/{self.jeton}/remboursement/", {"message": "Produit reçu abîmé"})
        DemandeSAV.objects.update(statut="en_cours", resolution="Nous vous contactons demain.")
        paiements.rembourser(
            c,
            creer_compte(email="d@nevarys.test", role=DIRECTION),
            1000,
            "Geste",
            mode="manuel",
            moyen="MoMo",
            preuve="R1",
        )
        page = client_beauty().get(f"/suivi/{self.jeton}/").content.decode()
        self.assertIn("En cours de traitement", page)
        self.assertIn("Nous vous contactons demain.", page)
        self.assertIn("Remboursements", page)
        self.assertIn("Demande de remboursement", page)


class JustificatifTests(Base):
    def test_pdf_valide_provisoire_pour_commande_payee(self):
        c = self.payer(self.commande())
        reponse = client_beauty().get(f"/suivi/{self.jeton}/justificatif.pdf")
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertIn("attachment", reponse["Content-Disposition"])
        self.assertIn("no-store", reponse["Cache-Control"])
        pdf = reponse.content
        self.assertTrue(pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF"))
        self.assertIn(c.reference.encode(), pdf)
        self.assertIn(b"NE VAUT PAS FACTURE FISCALE", pdf)
        self.assertIn(b"startxref", pdf)
        # table xref cohérente : l'offset annoncé pointe sur « xref »
        debut = int(re.search(rb"startxref\n(\d+)", pdf).group(1))
        self.assertEqual(pdf[debut : debut + 4], b"xref")

    @override_settings(NEVARYS_FACTURE_DEFINITIVE=True)
    def test_mention_provisoire_retiree_seulement_si_valide(self):
        self.payer(self.commande())
        self.assertNotIn(
            b"NE VAUT PAS FACTURE FISCALE", client_beauty().get(f"/suivi/{self.jeton}/justificatif.pdf").content
        )

    def test_aucune_donnee_de_contact_dans_le_pdf(self):
        self.payer(self.commande())
        pdf = client_beauty().get(f"/suivi/{self.jeton}/justificatif.pdf").content
        self.assertNotIn(b"699000000", pdf)
        self.assertNotIn(b"client@example.com", pdf)

    def test_montants_et_lignes(self):
        c = self.payer(self.commande())
        pdf = client_beauty().get(f"/suivi/{self.jeton}/justificatif.pdf").content
        self.assertIn(b"Serum Test", pdf)
        self.assertIn(f"{c.total:,}".replace(",", " ").encode(), pdf)

    def test_refuse_si_non_paye_ou_jeton_invalide(self):
        self.commande(initier=False)
        self.assertEqual(client_beauty().get(f"/suivi/{self.jeton}/justificatif.pdf").status_code, 404)
        self.assertEqual(client_beauty().get("/suivi/jeton-bidon/justificatif.pdf").status_code, 404)

    def test_annulee_mentionnee(self):
        c = self.payer(self.commande())
        av.annuler(c, par="client")
        self.assertIn(b"COMMANDE ANNULEE", client_beauty().get(f"/suivi/{self.jeton}/justificatif.pdf").content)

    def test_pagination_longue_commande(self):
        from orders.pdf import justificatif

        c = self.payer(self.commande())
        from orders.models import LigneCommande

        for i in range(60):
            LigneCommande.objects.create(
                commande=c,
                variante=self.variante,
                sku=f"X{i}",
                produit_nom=f"Article {i}",
                variante_libelle="30 ml",
                quantite=1,
                prix_unitaire=100,
                total=100,
            )
        pdf = justificatif(c)
        self.assertGreaterEqual(pdf.count(b"/Type /Page "), 2)
        debut = int(re.search(rb"startxref\n(\d+)", pdf).group(1))
        self.assertEqual(pdf[debut : debut + 4], b"xref")

    def test_caracteres_speciaux_echappes(self):
        from orders.pdf import _esc

        self.assertEqual(_esc("a(b)c\\d"), b"a\\(b\\)c\\\\d")
        self.assertEqual(_esc("é€"), "é€".encode("cp1252"))
        self.assertEqual(_esc("日本"), b"??")


class FilesWorkshopTests(Base):
    def connecte(self, role, email="d@nevarys.test"):
        nav = client_workshop()
        connecter(nav, creer_compte(email=email, role=role))
        return nav

    def test_file_des_annulees_et_exclusion_des_autres_files(self):
        c = self.payer(self.commande())
        av.annuler(c, par="client")
        nav = self.connecte(DIRECTION)
        self.assertContains(nav.get("/commandes/?file=annulees"), c.reference)
        self.assertNotContains(nav.get("/commandes/?file=payees"), c.reference)
        self.assertNotContains(nav.get("/commandes/?file=apreparer"), c.reference)

    def test_annulation_par_l_equipe(self):
        c = self.commande(initier=False)
        nav = self.connecte(LOGISTIQUE, "l@nevarys.test")
        refus = nav.post(f"/commandes/{c.reference}/", {"action": "annuler", "motif": ""}, follow=True)
        self.assertContains(refus, "motif est obligatoire")
        nav.post(f"/commandes/{c.reference}/", {"action": "annuler", "motif": "Stock défectueux"})
        c.refresh_from_db()
        self.assertEqual((c.annulation_par, c.motif_annulation), ("equipe", "Stock défectueux"))
        self.assertContains(nav.get(f"/commandes/{c.reference}/"), "Commande annulée")

    def test_catalogue_ne_peut_pas_annuler(self):
        c = self.commande(initier=False)
        nav = self.connecte(CATALOGUE, "c@nevarys.test")
        self.assertEqual(nav.post(f"/commandes/{c.reference}/", {"action": "annuler", "motif": "x"}).status_code, 403)
        c.refresh_from_db()
        self.assertIsNone(c.annulee_le)

    def test_remboursement_a_effectuer_visible_dans_le_detail(self):
        c = self.payer(self.commande())
        av.annuler(c, par="client")
        page = self.connecte(DIRECTION).get(f"/commandes/{c.reference}/").content.decode()
        self.assertIn("Remboursement à effectuer", page)

    def test_files_sav_par_type_avec_compteurs(self):
        c = self.payer(self.commande())
        etat(c, "paye", "livree", livree_le=timezone.now())
        nav_b = client_beauty()
        nav_b.post(f"/suivi/{self.jeton}/retour/retour/", {"quantite-SERUM-30": "1", "motif-SERUM-30": "defaut"})
        DemandeSAV.objects.create(numero="SAV-ECHANGE", commande=c, type="echange", message="x", articles=[])
        DemandeSAV.objects.create(numero="SAV-RECLAM", commande=c, type="livraison", message="x")
        nav = self.connecte(DIRECTION)
        self.assertContains(nav.get("/sav/?file=retours"), "SAV-")
        page = nav.get("/sav/?file=echanges").content.decode()
        self.assertIn("SAV-ECHANGE", page)
        self.assertNotIn("SAV-RECLAM", page)
        self.assertIn("SAV-RECLAM", nav.get("/sav/?file=reclamations").content.decode())
        self.assertIn("Retours <span", nav.get("/sav/").content.decode())

    def test_detail_sav_montre_motif_et_souhait(self):
        c = self.payer(self.commande())
        DemandeSAV.objects.create(
            numero="SAV-ECH",
            commande=c,
            type="echange",
            message="x",
            articles=[{"sku": "SERUM-30", "quantite": 1, "motif": "defaut", "souhait": "SERUM-50"}],
        )
        page = self.connecte(DIRECTION).get("/sav/SAV-ECH/").content.decode()
        self.assertIn("remplacement souhaité : SERUM-50", page)
        self.assertIn("Aucun crédit automatique", page)

    def test_justificatif_workshop_selon_permission(self):
        c = self.payer(self.commande())
        self.assertEqual(
            self.connecte(LOGISTIQUE, "l@nevarys.test").get(f"/commandes/{c.reference}/justificatif.pdf").status_code,
            200,
        )
        self.assertEqual(
            self.connecte(CATALOGUE, "c@nevarys.test").get(f"/commandes/{c.reference}/justificatif.pdf").status_code,
            403,
        )
        c2, _t = passer_commande(self.marche, telephone="+237699000002", initier=False)
        self.assertEqual(
            self.connecte(DIRECTION, "d2@nevarys.test").get(f"/commandes/{c2.reference}/justificatif.pdf").status_code,
            404,
        )
