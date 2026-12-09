"""LOT 05, phase F : refus métier, créance à arbitrer, falsifications détectées, après-vente et écrans (couverture des
chemins financiers critiques)."""

from datetime import timedelta
from unittest import mock

from django.db import connection
from django.test import TestCase
from django.urls import reverse as _reverse
from django.utils import timezone

from accounts.roles import VENTES
from accounts.tests.outils import client_workshop, connecter, creer_compte
from commissions import apres_vente, rapprochement, services
from commissions.models import (
    Commission,
    Ecriture,
    LigneEcriture,
    NatureCompte,
    ParametresCommission,
    RegleCommission,
    SuiviEcartClos,
)

from .outils import rembourser, socle, vente


def reverse(nom, args=None):
    return _reverse(nom, args=args, urlconf="nevarys.urls_workshop")


def demain():
    return timezone.now() + timedelta(days=1)


class Refus(TestCase):
    def setUp(self):
        socle(self)

    def proposer(self, **kw):
        donnees = {
            "version": "H-X",
            "taux_pour_dix_mille": 500,
            "delai_validation_jours": 7,
            "effet_le": demain(),
            "motif": "Hypothèse de test fictive suffisamment motivée",
        }
        donnees.update(kw)
        return services.proposer_regle(self.e["finance"], **donnees)

    def test_refus_de_proposition(self):
        cas = {
            "motif": {"motif": "court"},
            "version": {"version": "  "},
            "delai": {"delai_validation_jours": 400},
            "plafond": {"plafond_par_vente": 0},
            "arrondi": {"arrondi": "bancaire"},
        }
        for code, kw in cas.items():
            with self.assertRaises(services.CommissionRefusee) as e:
                self.proposer(**kw)
            self.assertEqual(e.exception.code, code)
        self.proposer()
        with self.assertRaises(services.CommissionRefusee) as e:
            self.proposer()
        self.assertEqual(e.exception.code, "version")
        with self.assertRaises(services.CommissionRefusee) as e:
            services.proposer_regle(
                self.e["ventes"],
                version="V",
                taux_pour_dix_mille=1,
                delai_validation_jours=1,
                effet_le=demain(),
                motif="Sans permission de proposer une règle",
            )
        self.assertEqual(e.exception.code, "permission")

    def test_refus_d_approbation_et_de_retrait(self):
        r = self.proposer()
        services.approuver_regle(r.pk, acteur=self.e["direction"])
        with self.assertRaises(services.CommissionRefusee) as e:
            services.approuver_regle(r.pk, acteur=self.e["direction2"])
        self.assertEqual(e.exception.code, "etat")
        r2 = self.proposer(version="H-Y", effet_le=timezone.now() + timedelta(seconds=1))
        RegleCommission.objects.filter(pk=r2.pk).update(effet_le=timezone.now() - timedelta(seconds=5))
        with self.assertRaises(services.CommissionRefusee) as e:
            services.approuver_regle(r2.pk, acteur=self.e["direction"])
        self.assertEqual(e.exception.code, "retroactif")
        with self.assertRaises(services.CommissionRefusee) as e:
            services.retirer_regle(r.pk, acteur=self.e["direction"], motif="court")
        self.assertEqual(e.exception.code, "motif")
        with self.assertRaises(services.CommissionRefusee) as e:
            services.retirer_regle(r2.pk, acteur=self.e["direction"], motif="Retrait d'une règle non approuvée")
        self.assertEqual(e.exception.code, "etat")

    def test_refus_de_correction(self):
        commande, attribution = vente(self.marche, self.zone, self.a1)
        services.traiter_commande(commande.pk)

        def demander(nouvel, par=None, motif="Le client cite un autre lien, capture erronée", preuve="APPEL-1"):
            return services.demander_correction(
                attribution.pk, nouvel, acteur=par or self.e["ventes"], motif=motif, preuve=preuve
            )

        for kw, code in (({"motif": "court"}, "motif"), ({"preuve": "x"}, "preuve")):
            with self.assertRaises(services.CommissionRefusee) as e:
                demander(self.a2.pk, **kw)
            self.assertEqual(e.exception.code, code)
        for nouvel, code in ((999999, "affilie"), (self.a1.pk, "affilie")):
            with self.assertRaises(services.CommissionRefusee) as e:
                demander(nouvel)
            self.assertEqual(e.exception.code, code)
        proche = creer_compte(email=self.a2.email, role=VENTES)
        with self.assertRaises(services.CommissionRefusee) as e:
            demander(self.a2.pk, par=proche)
        self.assertEqual(e.exception.code, "separation")
        correction = demander(None)
        with self.assertRaises(services.CommissionRefusee) as e:
            services.decider_correction(correction.pk, acteur=proche, approuver=True)
        self.assertEqual(e.exception.code, "permission")
        services.decider_correction(
            correction.pk, acteur=self.e["finance"], approuver=False, motif="Preuve insuffisante ici"
        )
        with self.assertRaises(services.CommissionRefusee) as e:
            services.decider_correction(correction.pk, acteur=self.e["finance"], approuver=True)
        self.assertEqual(e.exception.code, "etat")
        services.decider_correction(demander(None).pk, acteur=self.e["finance"], approuver=True)
        with self.assertRaises(services.CommissionRefusee) as e:
            demander(self.a2.pk)
        self.assertEqual(e.exception.code, "etat")  # attribution retirée

    def test_eligibilite_sans_attribution_et_validation_immediate_si_delai_nul(self):
        from orders.models import Commande

        from .outils import regle

        commande, attribution = vente(self.marche, self.zone, self.a1)
        sans, _autre = vente(self.marche, self.zone, self.a2)
        nue = Commande.objects.create(
            **{
                f.name: getattr(sans, f.name)
                for f in sans._meta.concrete_fields
                if f.name not in ("id", "reference", "jeton_empreinte", "cle_idempotence")
            },
            reference="TNUE0000001",
            jeton_empreinte="nue-" + "0" * 20,
        )
        self.assertEqual(services.eligibilite(nue).motif, "sans_attribution")

        regle(
            self.e["finance"], self.e["direction"], version="H-ZERO", delai=0, effet=timezone.now() - timedelta(days=2)
        )
        c = services.traiter_commande(commande.pk)
        self.assertEqual(c.statut, "disponible")


class Creance(TestCase):
    def setUp(self):
        socle(self)
        self.commande, _a = vente(self.marche, self.zone, self.a1, sous_total=20000)
        services.traiter_commande(self.commande.pk)
        services.traiter_commande(self.commande.pk, maintenant=timezone.now() + timedelta(days=15))

    def test_reduction_apres_un_futur_retrait_devient_creance_a_arbitrer_sans_recuperation(self):
        rembourser(self.commande, 10000)
        with mock.patch.object(services, "solde_compte", return_value=0):  # disponible déjà retiré (LOT 06)
            services.traiter_commande(self.commande.pk, maintenant=timezone.now() + timedelta(days=16))
        c = Commission.objects.get()
        parts = services.parts_commission(c)
        self.assertEqual((c.montant_net, parts[NatureCompte.CREANCE]), (500, 500))
        r = rapprochement.rapprocher()
        self.assertFalse(r.critiques)
        self.assertIn("creance_a_arbitrer", [x.code for x in r.avertissements])

    def test_traitement_par_lot_isole_les_erreurs_et_les_incoherences(self):
        with mock.patch.object(services, "traiter_commande", side_effect=services.IncoherenceEvenement("x")):
            self.assertEqual(services.traiter_tout()["incoherences"], 1)
        with mock.patch.object(services, "traiter_commande", side_effect=RuntimeError("panne")):
            self.assertEqual(services.traiter_tout()["erreurs"], 1)


class Falsifications(TestCase):
    """Un administrateur peut désactiver les protections : le rapprochement doit alors DÉTECTER la falsification."""

    def setUp(self):
        socle(self)
        self.commande, _a = vente(self.marche, self.zone, self.a1)
        self.c = services.traiter_commande(self.commande.pk)

    def sans_protections(self, sql, params=None):
        with connection.cursor() as cur:
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cur.execute("ALTER TABLE commissions_ligneecriture DISABLE TRIGGER USER")
            cur.execute("ALTER TABLE commissions_ecriture DISABLE TRIGGER USER")
            cur.execute(sql, params or [])
            cur.execute("ALTER TABLE commissions_ligneecriture ENABLE TRIGGER USER")
            cur.execute("ALTER TABLE commissions_ecriture ENABLE TRIGGER USER")

    def codes(self):
        return {c.code for c in rapprochement.rapprocher().critiques}

    def test_ligne_falsifiee_desequilibre_detecte(self):
        ligne = LigneEcriture.objects.filter(sens="credit").first()
        self.sans_protections("UPDATE commissions_ligneecriture SET montant = montant + 7 WHERE id = %s", [ligne.pk])
        self.assertTrue({"desequilibre_global", "ecriture_invalide"} <= self.codes())

    def test_ecriture_orpheline_et_solde_negatif_detectes(self):
        charge = services.compte(NatureCompte.CHARGE)
        disponible = services.compte(NatureCompte.DISPONIBLE, self.a1)
        self.sans_protections(
            "INSERT INTO commissions_ecriture (cle_evenement, type, motif, empreinte, simulation, cree_le, "
            "auteur_libelle, reference_source, retrait_ref) "
            "VALUES ('falsifiee', 'reprise', 'x', '0', true, now(), '', '', '') RETURNING id"
        )
        e = Ecriture.objects.get(cle_evenement="falsifiee")
        self.sans_protections(
            "INSERT INTO commissions_ligneecriture (ecriture_id, compte_id, sens, montant, devise) VALUES "
            "(%s, %s, 'debit', 5000, 'XAF'), (%s, %s, 'credit', 5000, 'XAF')",
            [e.pk, disponible.pk, e.pk, charge.pk],
        )
        self.assertTrue({"ecriture_orpheline", "solde_negatif"} <= self.codes())

    def test_projection_et_etat_falsifies_detectes(self):
        with connection.cursor() as cur:
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cur.execute("ALTER TABLE commissions_commission DROP CONSTRAINT commission_annulee_a_zero")
            cur.execute("ALTER TABLE commissions_commission DROP CONSTRAINT commission_net_borne")
        Commission.objects.filter(pk=self.c.pk).update(statut="annulee", montant_net=5000)
        self.assertTrue({"projection", "annulee_non_nulle"} <= self.codes())  # net du ledger : 1 000, ≠ 0 et ≠ 5 000


class ApresVenteEtEcrans(TestCase):
    def setUp(self):
        from livraisons.models import Encaissement, ResolutionEcart

        socle(self)
        self.commande, _a = vente(self.marche, self.zone, self.a1, payee=False)
        enc = Encaissement.objects.create(commande=self.commande, montant_du=self.commande.total, statut="ecart_clos")
        self.resolution = ResolutionEcart.objects.create(
            encaissement=enc,
            nature="a_recouvrer",
            ecart=-500,
            motif="Manquant à recouvrer auprès du livreur",
            statut="approuvee",
            demandee_par=self.e["finance"],
            decidee_par=self.e["direction"],
            decidee_le=timezone.now(),
        )

    def test_solder_un_ecart_separation_et_note(self):
        self.assertEqual(list(apres_vente.ecarts_a_suivre()), [self.resolution])
        for acteur, note, code in (
            (self.e["finance2"], "court", "note"),
            (self.e["finance"], "Recouvré en espèces", "separation"),
        ):
            with self.assertRaises(services.CommissionRefusee) as e:
                apres_vente.solder_ecart(self.resolution.pk, acteur=acteur, note=note)
            self.assertEqual(e.exception.code, code)
        apres_vente.solder_ecart(self.resolution.pk, acteur=self.e["finance2"], note="Recouvré en espèces, reçu R-12")
        with self.assertRaises(services.CommissionRefusee) as e:
            apres_vente.solder_ecart(self.resolution.pk, acteur=self.e["finance2"], note="Deuxième solde refusé")
        self.assertEqual(e.exception.code, "etat")
        self.assertEqual(SuiviEcartClos.objects.get().statut, "solde")

    def test_ecrans_apres_vente_regles_rapprochement_et_detail(self):
        nav = client_workshop()
        connecter(nav, self.e["finance2"])
        url = reverse("workshop:commissions_apres_vente")
        self.assertContains(nav.get(url), self.commande.reference)
        nav.post(url, {"action": "solder", "resolution": self.resolution.pk, "note": "Recouvré, reçu de caisse R-9"})
        self.assertEqual(SuiviEcartClos.objects.get().statut, "solde")
        retour, _a = vente(self.marche, self.zone, self.a2)
        retour.statut_logistique = "retournee"
        retour.save(update_fields=["statut_logistique"])
        nav.post(
            url,
            {
                "action": "proposer",
                "commande": retour.reference,
                "type": "avoir",
                "montant": "1000",
                "motif": "Avoir proposé au client après retour",
            },
        )
        from commissions.models import DossierRemboursementSimule

        d = DossierRemboursementSimule.objects.get()
        nav.post(url, {"action": "approuver", "dossier": d.pk, "confirme": "oui"})
        d.refresh_from_db()
        self.assertEqual(d.statut, "demandee")  # l'auteur ne décide pas
        nav.post(url, {"action": "inconnue"})
        nav.post(url, {"action": "proposer", "commande": "INCONNUE"})
        direction = client_workshop()
        connecter(direction, self.e["direction"])
        regle = RegleCommission.objects.get()
        r = direction.post(
            reverse("workshop:commissions_regles"),
            {"action": "retirer", "regle": regle.pk, "motif": "Fin du pilote fictif", "confirme": "oui"},
        )
        self.assertEqual(r.status_code, 302)
        regle.refresh_from_db()
        self.assertEqual(regle.statut, "retiree")
        r = direction.post(
            reverse("workshop:commissions_regles"),
            {"action": "programme", "actif": "oui", "motif": "Relance du pilote fictif", "confirme": "oui"},
            follow=True,
        )
        self.assertContains(r, "Aucune règle approuvée")
        finance = client_workshop()
        connecter(finance, self.e["finance"])
        r = finance.post(reverse("workshop:commissions_regles"), {"action": "proposer", "effet_le": ""})
        self.assertContains(r, 'id="e-err"', status_code=400)  # erreur affichée près du champ, saisie conservée
        r = finance.post(
            reverse("workshop:commissions_regles"),
            {
                "action": "proposer",
                "version": "H-ERR",
                "taux_pourcent": "abc",
                "delai_validation_jours": "7",
                "effet_le": "2099-01-01T10:00",
                "motif": "Hypothèse de saisie illisible refusée",
            },
        )
        self.assertContains(r, 'id="t-err"', status_code=400)
        self.assertContains(r, 'value="H-ERR"', status_code=400)
        self.assertFalse(RegleCommission.objects.filter(version="H-ERR").exists())
        self.assertEqual(
            finance.post(
                reverse("workshop:commissions_regles"),
                {
                    "action": "proposer",
                    "version": "H-OK",
                    "taux_pourcent": "5,25",
                    "delai_validation_jours": "7",
                    "effet_le": "2099-01-01T10:00",
                    "motif": "Hypothèse fictive à 5,25 % sur sept jours",
                },
            ).status_code,
            302,
        )
        self.assertEqual(RegleCommission.objects.get(version="H-OK").taux_pour_dix_mille, 525)
        direction.post(
            reverse("workshop:commissions_regles"), {"action": "approuver", "regle": 999999, "confirme": "oui"}
        )
        rap = reverse("workshop:commissions_rapprochement")
        direction.post(rap, {"action": "consigner", "arret_sur": "oui"})
        ParametresCommission.objects.update(bloque_par_rapprochement=True)
        direction.post(
            rap, {"action": "lever", "motif": "Contrôle repris, aucun constat critique"}
        )  # sans confirmation
        self.assertTrue(ParametresCommission.courants().bloque_par_rapprochement)
        r = direction.post(
            rap, {"action": "lever", "motif": "Contrôle repris, aucun constat critique", "confirme": "oui"}
        )
        self.assertEqual(r.status_code, 302)
        self.assertFalse(ParametresCommission.courants().bloque_par_rapprochement)
        c, _a = vente(self.marche, self.zone, self.a1)
        self.assertEqual(direction.get(reverse("workshop:commissions") + "?statut=en_attente").status_code, 200)
        corr = reverse("workshop:commissions_corrections")
        direction.post(corr, {"action": "demander", "type": "transfert", "commande": "INCONNUE"})
        direction.post(corr, {"action": "demander", "commande": c.reference, "nouvel_affilie": "XXXXXX"})  # type absent
        direction.post(
            corr, {"action": "demander", "type": "transfert", "commande": c.reference, "nouvel_affilie": "XXXXXX"}
        )
        direction.post(corr, {"action": "approuver", "correction": 999999, "confirme": "oui"})
        self.assertEqual(direction.get(corr).status_code, 200)


class FalsificationsDEtat(TestCase):
    def setUp(self):
        socle(self)
        self.commande, self.attribution = vente(self.marche, self.zone, self.a1, sous_total=20000)
        self.c = services.traiter_commande(self.commande.pk)

    def codes(self, gravite="critiques"):
        return {c.code for c in getattr(rapprochement.rapprocher(), gravite)}

    def test_etat_valide_sans_ecriture_de_validation_et_bornes(self):
        Commission.objects.filter(pk=self.c.pk).update(statut="disponible")
        self.assertIn("validee_avec_attente", self.codes())
        with connection.cursor() as cur:
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cur.execute("ALTER TABLE commissions_commission DROP CONSTRAINT commission_net_borne")
            cur.execute("ALTER TABLE commissions_commission DISABLE TRIGGER USER")  # identité immuable (0002)
        Commission.objects.filter(pk=self.c.pk).update(montant_initial=10)
        with connection.cursor() as cur:
            cur.execute("ALTER TABLE commissions_commission ENABLE TRIGGER USER")
        self.assertIn("net_hors_bornes", self.codes())

    def test_montant_a_ajuster_signale_avant_traitement(self):
        rembourser(self.commande, 4000)
        self.assertIn("a_ajuster", self.codes("avertissements"))
        services.traiter_commande(self.commande.pk)
        self.assertFalse(rapprochement.rapprocher().constats)

    def test_double_commission_et_double_beneficiaire_detectes(self):
        with connection.cursor() as cur:
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cur.execute("DROP INDEX IF EXISTS une_commission_active_par_commande")
            cur.execute(
                "ALTER TABLE commissions_commission DROP CONSTRAINT IF EXISTS une_commission_active_par_commande"
            )
        Commission.objects.create(
            cle=f"{self.commande.pk}:{self.a2.pk}:9",
            commande=self.commande,
            attribution=self.attribution,
            affilie=self.a2,
            regle=self.c.regle,
            generation=9,
            base_initiale=20000,
            montant_initial=1000,
            montant_net=1000,
            eligible_le=self.c.eligible_le,
            disponible_a_partir_du=self.c.disponible_a_partir_du,
        )
        self.assertTrue({"double_commission_active", "double_beneficiaire"} <= self.codes())
