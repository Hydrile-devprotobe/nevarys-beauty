"""Phase C : services des demandes (comportement fonctionnel, hors concurrence)."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from catalog.models import Nature, Produit, Variante
from operations.models import OutboxMessage
from orders.tests.test_composition_d05 import creer_compose
from reservations import securite
from reservations import services as rs
from reservations.models import (
    DemandeReservation,
    DetentionDemande,
    Etat,
    EvenementDemande,
    JetonSuivi,
    LimiteAbus,
    StatutDetention,
)

from .outils import activer, catalogue, creer, donnees


def reserve(v):
    return Variante.objects.get(pk=v.pk).stock_reserve


class Creation(TestCase):
    def setUp(self):
        _m, self.zone, self.variante = catalogue(stock=5)
        activer()

    def test_desactive_par_defaut(self):
        rs.modifier_parametres({"mode_actif": False}, acteur=None)
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer()
        self.assertEqual(r.exception.code, "desactive")
        self.assertEqual(reserve(self.variante), 0)

    @override_settings(NEVARYS_RESA_CLE_HMAC="")
    def test_sans_cle_hmac_rien_n_est_accepte(self):
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer()
        self.assertEqual(r.exception.code, "configuration")

    @override_settings(NEVARYS_RESA_CLE_HMAC="trop-courte")
    def test_cle_trop_courte_refusee(self):
        self.assertFalse(securite.configuration_complete())

    def test_validation_des_champs(self):
        with self.assertRaises(rs.DemandeRefusee) as r:
            rs.creer_demande(
                donnees(prenom="", nom="R2D2", telephone="123", ville="", quartier="A", email="pas-un-mail", quantite=0)
            )
        self.assertEqual(r.exception.code, "saisie")
        self.assertEqual(
            set(r.exception.champs), {"prenom", "nom", "telephone", "ville", "quartier", "email", "quantite"}
        )

    def test_ville_hors_zone_conservee_en_texte(self):
        d = creer(ville="Kribi").demande
        self.assertIsNone(d.zone)
        self.assertEqual(d.ville, "Kribi")
        d2 = creer(ville="douala", telephone="699000222").demande
        self.assertEqual(d2.zone, self.zone)

    def test_email_facultatif_et_numero_normalise(self):
        d = creer(telephone="6 99 00 01 11").demande
        self.assertEqual(d.telephone, "+237699000111")
        self.assertEqual(d.email, "")
        self.assertEqual(d.telephone_hmac, securite.empreinte("tel", "+237699000111"))

    def test_quantite_max_parametrable(self):
        activer(quantite_max=2)
        with self.assertRaises(rs.DemandeRefusee):
            creer(quantite=3)

    def test_prix_change_refuse(self):
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(prix_attendu=9900)
        self.assertEqual(r.exception.code, "prix")
        self.assertEqual(reserve(self.variante), 0)

    def test_article_non_publie_ou_inconnu(self):
        with self.assertRaises(rs.DemandeRefusee):
            creer(sku="INCONNU-1")
        Produit.objects.update(statut="brouillon")
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer()
        self.assertEqual(r.exception.code, "indisponible")

    def test_cle_idempotence_mal_formee(self):
        with self.assertRaises(rs.DemandeRefusee):
            creer(cle="court")

    def test_rejeu_renvoie_la_meme_demande(self):
        a = creer(cle="cle-rejeu-0000000001")
        b = creer(cle="cle-rejeu-0000000001")
        self.assertTrue(b.rejoue)
        self.assertEqual(a.demande.pk, b.demande.pk)
        self.assertNotEqual(a.jeton, b.jeton)  # nouveau lien, l'ancien reste valide
        self.assertEqual(rs.demande_par_jeton(a.jeton).pk, a.demande.pk)
        self.assertEqual(reserve(self.variante), 1)

    def test_plafond_par_numero(self):
        for _ in range(3):
            creer()
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer()
        self.assertEqual(r.exception.code, "plafond")
        rs.annuler(DemandeReservation.objects.first().pk, motif="", par_client=True)
        creer()  # une place libérée

    def test_limite_reseau_persistante(self):
        activer(demandes_par_heure_reseau=1)
        creer(telephone="699000201")
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(telephone="699000202")
        self.assertEqual(r.exception.code, "limite")
        self.assertTrue(LimiteAbus.objects.filter(portee="reseau", compteur=2).exists())
        self.assertFalse(LimiteAbus.objects.filter(cle__contains="203.0.113").exists())  # empreinte, pas l'IP

    def test_assistee_sans_limite_reseau(self):
        activer(demandes_par_heure_reseau=1)
        for i in range(3):
            rs.creer_demande(donnees(telephone=f"69900030{i}"), canal="assistee", reseau="203.0.113.7")
        self.assertEqual(DemandeReservation.objects.filter(canal="assistee").count(), 3)

    def test_aucune_commande_ni_paiement(self):
        from orders.models import Commande
        from payments.models import TentativePaiement

        creer()
        self.assertFalse(Commande.objects.exists())
        self.assertFalse(TentativePaiement.objects.exists())

    def test_messages_en_file_seulement_si_adresse(self):
        creer()
        self.assertFalse(OutboxMessage.objects.exists())  # ni équipe configurée, ni e-mail client
        creer(telephone="699000301", email="client@example.com")
        self.assertEqual(list(OutboxMessage.objects.values_list("type", flat=True)), ["resa_accuse"])
        with self.settings(NEVARYS_RESA_EMAIL_EQUIPE="equipe@example.com"):
            creer(telephone="699000302")
        self.assertTrue(OutboxMessage.objects.filter(type="resa_nouvelle", destinataire="equipe@example.com").exists())


class CoffretsEtBox(TestCase):
    """R-43 : les Box ne se réservent jamais ; les coffrets seulement si le paramètre est activé."""

    def setUp(self):
        _m, _z, self.a = catalogue(stock=4, sku="A-1", slug="soin-a")
        _m, _z, self.b = catalogue(stock=3, sku="B-1", slug="soin-b")
        self.coffret = creer_compose("coffret-1", "CF-1", [(self.a, 1, False), (self.b, 2, False)])
        self.box = creer_compose(
            "box-1", "BX-1", [(self.a, 1, False), (self.b, 1, True)], nature=Nature.BOX, nb_choix=1
        )
        activer()

    def test_box_toujours_refusee(self):
        activer(coffrets_reservables=True)
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(sku="BX-1")
        self.assertIn("Box", r.exception.message)

    def test_coffret_refuse_par_defaut(self):
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(sku="CF-1")
        self.assertEqual(r.exception.code, "indisponible")
        self.assertEqual((reserve(self.a), reserve(self.b)), (0, 0))

    def test_coffret_active_retient_les_composants(self):
        activer(coffrets_reservables=True)
        d = creer(sku="CF-1").demande
        self.assertEqual(
            dict(d.detentions.values_list("variante__sku", "quantite")), {"A-1": 1, "B-1": 2}
        )  # détention sur les composants, pas sur le coffret
        self.assertEqual((reserve(self.a), reserve(self.b), reserve(self.coffret)), (1, 2, 0))
        with self.assertRaises(rs.DemandeRefusee) as r:
            creer(sku="CF-1", telephone="699000555")  # B : 3 - 2 = 1 < 2
        self.assertEqual(r.exception.code, "stock")
        rs.annuler(d.pk, motif="", par_client=True)
        self.assertEqual((reserve(self.a), reserve(self.b)), (0, 0))
        self.assertEqual(rs.verifier_invariants(), [])


class Transitions(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)
        activer()
        self.equipe = get_user_model().objects.create_user("logistique@example.com", "x" * 16)
        self.res = creer(quantite=2)
        self.d = self.res.demande

    def _echoir(self):
        DemandeReservation.objects.filter(pk=self.d.pk).update(detention_jusqu_a=timezone.now() - timedelta(minutes=1))

    def test_rappel_puis_confirmation_prolonge_jusqu_au_plafond(self):
        rs.noter_rappel(self.d.pk, acteur=self.equipe, joint=False, note="messagerie")
        d = rs.noter_rappel(self.d.pk, acteur=self.equipe, joint=True)
        self.assertEqual((d.etat, d.tentatives_rappel), (Etat.RAPPELEE, 2))
        d = rs.confirmer(self.d.pk, acteur=self.equipe)
        self.assertEqual(d.etat, Etat.CONFIRMEE)
        self.assertEqual(d.detention_jusqu_a, d.plafond_absolu_le)  # jamais au-delà du plafond
        self.assertEqual(reserve(self.variante), 2)
        with self.assertRaises(rs.DemandeRefusee):
            rs.confirmer(self.d.pk, acteur=self.equipe)

    def test_confirmation_d_une_demande_echue_libere_vraiment_le_stock(self):
        """Régression : l'expiration constatée doit être validée même si l'action est refusée."""
        self._echoir()
        with self.assertRaises(rs.DemandeRefusee) as r:
            rs.confirmer(self.d.pk, acteur=self.equipe)
        self.assertEqual(r.exception.code, "expiree")
        self.d.refresh_from_db()
        self.assertEqual(self.d.etat, Etat.EXPIREE)
        self.assertEqual(reserve(self.variante), 0)

    def test_rappel_d_une_demande_echue(self):
        self._echoir()
        with self.assertRaises(rs.DemandeRefusee):
            rs.noter_rappel(self.d.pk, acteur=self.equipe, joint=True)
        self.assertEqual(reserve(self.variante), 0)

    def test_annulation_equipe_exige_un_motif(self):
        with self.assertRaises(rs.DemandeRefusee) as r:
            rs.annuler(self.d.pk, motif="  ", acteur=self.equipe)
        self.assertEqual(r.exception.code, "motif")
        _d, fait = rs.annuler(self.d.pk, motif="Client injoignable", acteur=self.equipe)
        self.assertTrue(fait)
        _d, fait = rs.annuler(self.d.pk, motif="x", acteur=self.equipe)
        self.assertFalse(fait)  # idempotent
        self.assertEqual(reserve(self.variante), 0)
        self.assertEqual(DetentionDemande.objects.get().statut, StatutDetention.LIBEREE)

    def test_expiration_par_lots_et_reprise(self):
        self._echoir()
        self.assertGreater(rs.retard_expiration(), 0)
        self.assertEqual(rs.expirer(), {"resa_expirees": 1, "resa_expiration_erreurs": 0})
        self.assertEqual(rs.expirer(), {"resa_expirees": 0, "resa_expiration_erreurs": 0})  # idempotent
        self.assertEqual(rs.retard_expiration(), 0)
        self.assertEqual(reserve(self.variante), 0)

    def test_expiration_un_dimanche_et_reprise_apres_arret(self):
        """R-44 / R-37 : l'échéance est une durée, sans calendrier d'ouverture ; après un arrêt de la tâche,
        la reprise traite tout l'arriéré par lots à partir de l'état en base."""
        autres = [creer(telephone=f"69900070{i}").demande for i in range(3)]
        demain = timezone.localtime() + timedelta(days=1)  # toutes les détentions (4 h) sont échues
        dimanche = demain + timedelta(days=(6 - demain.weekday()) % 7)
        self.assertEqual(dimanche.weekday(), 6)
        self.assertEqual(
            rs.expirer(maintenant=dimanche, lot=2), {"resa_expirees": 2, "resa_expiration_erreurs": 0}
        )  # premier lot
        self.assertGreater(rs.retard_expiration(dimanche), 0)  # arriéré visible
        self.assertEqual(
            rs.expirer(maintenant=dimanche, lot=2), {"resa_expirees": 2, "resa_expiration_erreurs": 0}
        )  # reprise
        self.assertEqual(rs.retard_expiration(dimanche), 0)
        self.assertEqual(DemandeReservation.objects.filter(etat=Etat.EXPIREE).count(), 1 + len(autres))
        self.assertEqual(reserve(self.variante), 0)

    def test_cycle_alerte_si_retard(self):
        self._echoir()
        DemandeReservation.objects.filter(pk=self.d.pk).update(detention_jusqu_a=timezone.now() - timedelta(hours=1))
        with self.settings(NEVARYS_RESA_ALERTE_RETARD_SECONDES=0), self.assertLogs("nevarys.reservations", "ERROR"):
            # Une demande verrouillée ailleurs (SKIP LOCKED) n'est pas traitée : simulée en bloquant l'expiration.
            from unittest import mock

            with mock.patch.object(rs, "expirer", return_value={"resa_expirees": 0}):
                bilan = rs.cycle()
        self.assertGreater(bilan["resa_retard_s"], 3000)

    def test_expiration_paresseuse_a_la_lecture_du_suivi(self):
        self._echoir()
        d = rs.demande_par_jeton(self.res.jeton)
        self.assertEqual(d.etat, Etat.EXPIREE)
        self.assertEqual(reserve(self.variante), 0)

    def test_conversion_refusee_sans_habilitation(self):
        """DEC-274 approuvé : la conversion existe, mais reste refusée côté serveur sans la permission dédiée."""
        with self.assertRaises(rs.ConversionNonAutorisee) as r:
            rs.convertir_en_commande(self.d.pk, acteur=self.equipe, zone_id=None, accord_client=True)
        self.assertEqual(r.exception.code, "permission")
        self.assertEqual(reserve(self.variante), 2)
        self.d.refresh_from_db()
        self.assertIsNone(self.d.commande)

    def test_evenements_traces(self):
        rs.noter_rappel(self.d.pk, acteur=self.equipe, joint=True)
        rs.annuler(self.d.pk, motif="Rupture", acteur=self.equipe)
        types = list(EvenementDemande.objects.filter(demande=self.d).order_by("cree_le").values_list("type", flat=True))
        self.assertEqual(types, ["creee", "rappel", "annulee"])


class Jetons(TestCase):
    def setUp(self):
        _m, _z, self.variante = catalogue(stock=5)
        activer()
        self.res = creer(secret_appareil="secret-appareil-test-0001")

    def test_jeton_aleatoire_stocke_en_empreinte(self):
        self.assertGreaterEqual(len(self.res.jeton), 43)  # 32 octets en base64url
        j = JetonSuivi.objects.get()
        self.assertNotEqual(j.empreinte, self.res.jeton)
        self.assertEqual(j.empreinte, securite.empreinte("jeton", self.res.jeton))
        self.assertNotIn(self.res.jeton, str(DemandeReservation.objects.values().get()))

    def test_jeton_inconnu_mal_forme_expire_ou_revoque(self):
        self.assertIsNone(rs.demande_par_jeton("x" * 43))
        self.assertIsNone(rs.demande_par_jeton("<script>"))
        self.assertIsNone(rs.demande_par_jeton(""))
        JetonSuivi.objects.update(expire_le=timezone.now() - timedelta(seconds=1))
        self.assertIsNone(rs.demande_par_jeton(self.res.jeton))
        JetonSuivi.objects.update(expire_le=timezone.now() + timedelta(days=1))
        nouveau = rs.renouveler_jeton(self.res.demande.pk, acteur=None)
        self.assertIsNone(rs.demande_par_jeton(self.res.jeton))  # révoqué
        self.assertEqual(rs.demande_par_jeton(nouveau).pk, self.res.demande.pk)

    def test_rotation_de_cle(self):
        ancienne = "test-resa-" + "y" * 40
        with self.settings(NEVARYS_RESA_CLE_HMAC="nouvelle-cle-" + "z" * 40, NEVARYS_RESA_CLES_ANCIENNES=[ancienne]):
            self.assertEqual(rs.demande_par_jeton(self.res.jeton).pk, self.res.demande.pk)
        with self.settings(NEVARYS_RESA_CLE_HMAC="nouvelle-cle-" + "z" * 40, NEVARYS_RESA_CLES_ANCIENNES=[]):
            self.assertIsNone(rs.demande_par_jeton(self.res.jeton))

    def test_appareil_d_origine(self):
        d = self.res.demande
        self.assertTrue(rs.appareil_d_origine(d, "secret-appareil-test-0001"))
        self.assertFalse(rs.appareil_d_origine(d, "autre-appareil"))
        self.assertFalse(rs.appareil_d_origine(d, ""))
        self.assertNotIn("secret-appareil", d.appareil_hmac)

    def test_jeton_expire_apres_le_plafond(self):
        j = JetonSuivi.objects.get()
        self.assertEqual(j.expire_le, self.res.demande.plafond_absolu_le + timedelta(days=7))
