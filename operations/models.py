from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class AuditEvent(models.Model):
    """Événement tracé : qui, quoi, sur quoi, quand (UTC)."""

    class Action(models.TextChoices):
        COMPTE_CREE = "compte_cree", _("Compte créé")
        CONNEXION = "connexion", _("Connexion avec MFA")
        DECONNEXION = "deconnexion", _("Déconnexion")
        MFA_ACTIVE = "mfa_active", _("MFA activé")
        CODE_SECOURS_UTILISE = "code_secours_utilise", _("Code de secours utilisé")
        CODES_SECOURS_REGENERES = "codes_secours_regeneres", _("Codes de secours régénérés")
        MFA_REINITIALISE = "mfa_reinitialise", _("MFA réinitialisé")
        MOT_DE_PASSE_MODIFIE = "mot_de_passe_modifie", _("Mot de passe d'équipe modifié")
        ROLES_MODIFIES = "roles_modifies", _("Rôles modifiés")
        PRODUIT_CREE = "produit_cree", _("Produit créé")
        PRODUIT_MODIFIE = "produit_modifie", _("Produit modifié")
        PRODUIT_PUBLIE = "produit_publie", _("Produit publié")
        PRODUIT_REFUSE = "produit_refuse", _("Publication refusée")
        PRODUIT_ARCHIVE = "produit_archive", _("Produit archivé")
        PRIX_MODIFIE = "prix_modifie", _("Prix modifié")
        MEDIA_AJOUTE = "media_ajoute", _("Visuel ajouté")
        COLLECTION_CREEE = "collection_creee", _("Collection créée")
        COLLECTION_MODIFIEE = "collection_modifiee", _("Collection modifiée")
        STOCK_AJUSTE = "stock_ajuste", _("Stock ajusté")
        DONNEES_DEMO = "donnees_demo", _("Données de démonstration chargées")
        COMMANDE_LOGISTIQUE = "commande_logistique", _("Étape logistique")
        PAIEMENT_RAPPROCHE = "paiement_rapproche", _("Paiement rapproché")
        ANOMALIE_RESOLUE = "anomalie_resolue", _("Anomalie résolue")
        REMBOURSEMENT = "remboursement", _("Remboursement")
        VERSEMENT_IMPORTE = "versement_importe", _("Versement importé")
        SAV_MODIFIE = "sav_modifie", _("Demande SAV traitée")
        MEDIA_MODIFIE = "media_modifie", _("Visuel documenté")
        MEDIA_PUBLIE = "media_publie", _("Visuel publié")
        MEDIA_RETIRE = "media_retire", _("Visuel retiré")
        MEDIA_NETTOYE = "media_nettoye", _("Objets média orphelins supprimés")
        CAMPAGNE_CREEE = "campagne_creee", _("Campagne créée")
        CAMPAGNE_MODIFIEE = "campagne_modifiee", _("Campagne modifiée")
        CAMPAGNE_PROGRAMMEE = "campagne_programmee", _("Campagne programmée")
        CAMPAGNE_PUBLIEE = "campagne_publiee", _("Campagne publiée")
        CAMPAGNE_RETIREE = "campagne_retiree", _("Campagne retirée")
        REFERENTIEL_MODIFIE = "referentiel_modifie", _("Marque ou famille olfactive modifiée")
        AVIS_MODERE = "avis_modere", _("Avis modéré")
        AVIS_REPONDU = "avis_repondu", _("Réponse à un avis")
        CRM_ACCES = "crm_acces", _("Consultation de données clients (CRM)")
        CRM_NOTE = "crm_note", _("Note client ajoutée ou supprimée")
        ENTREPRISE_MODIFIEE = "entreprise_modifiee", _("Informations d'entreprise modifiées")
        COMMANDE_ANNULEE = "commande_annulee", _("Commande annulée")
        SAV_DEPOSE = "sav_depose", _("Demande après-vente déposée")
        ABONNEMENT = "abonnement", _("Abonnement modifié")
        BOX_MODIFIEE = "box_modifiee", _("Coffret, Box ou formule modifié")
        PROMOTION = "promotion", _("Promotion modifiée")
        FIDELITE = "fidelite", _("Programme PRIVILÈGE")
        CARTE_CADEAU = "carte_cadeau", _("Carte cadeau")
        MESSAGERIE = "messagerie", _("Messagerie et notifications")
        CONTENU = "contenu", _("Contenu éditorial")
        RAPPORT = "rapport", _("Rapport")
        SUPERVISION = "supervision", _("Supervision")
        LOGISTIQUE = "logistique", _("Logistique avancée")
        CLIENT_INSCRIT = "client_inscrit", _("Compte client créé")
        CLIENT_VERIFIE = "client_verifie", _("E-mail client vérifié")
        CLIENT_MDP_MODIFIE = "client_mdp_modifie", _("Mot de passe client modifié")
        CLIENT_SESSIONS_FERMEES = "client_sessions_fermees", _("Sessions client fermées")
        CLIENT_DONNEES_EXPORTEES = "client_donnees_exportees", _("Données client exportées")
        CLIENT_SUPPRIME = "client_supprime", _("Compte client supprimé et anonymisé")
        # LOT 03
        EQUIPE = "equipe", _("Équipe : invitation, rôles, suspension, révocation")
        CENTRE_APPELS = "centre_appels", _("Centre d'appels")
        LIVRAISON = "livraison", _("Livraison")
        ENCAISSEMENT = "encaissement", _("Encaissement à la livraison (simulation)")
        # LOT 04
        AFFILIATION = "affiliation", _("Affiliation : candidature, statut, lien, attribution")
        # LOT 05
        COMMISSION = "commission", _("Commissions (simulation) : règles, ledger, corrections, rapprochement")

    cree_le = models.DateTimeField(_("horodatage"), auto_now_add=True, db_index=True)
    acteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("acteur"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    acteur_libelle = models.CharField(_("acteur (libellé)"), max_length=254, blank=True)
    action = models.CharField(_("action"), max_length=40, choices=Action.choices, db_index=True)
    cible_type = models.CharField(_("type de cible"), max_length=60, blank=True)
    cible_id = models.CharField(_("identifiant de cible"), max_length=64, blank=True)
    details = models.JSONField(_("détails"), default=dict, blank=True)

    class Meta:
        verbose_name = _("événement d'audit")
        verbose_name_plural = _("journal d'audit")
        ordering = ["-cree_le"]
        default_permissions = ("view",)

    def __str__(self):
        return f"{self.cree_le:%Y-%m-%d %H:%M} {self.get_action_display()} — {self.acteur_libelle}"


def journaliser(action, acteur=None, cible=None, acteur_libelle="", **details):
    """Ajoute un événement. Ne jamais passer de secret, mot de passe ou code."""
    return AuditEvent.objects.create(
        action=action,
        acteur=acteur if getattr(acteur, "pk", None) else None,
        acteur_libelle=acteur_libelle or (acteur.get_username() if getattr(acteur, "pk", None) else ""),
        cible_type=cible._meta.label if cible is not None else "",
        cible_id=str(cible.pk) if cible is not None else "",
        details=details,
    )


class StatutMessage(models.TextChoices):
    EN_ATTENTE = "en_attente", _("En attente")
    ENVOYE = "envoye", _("Envoyé")
    ECHEC = "echec", _("Échec définitif")


class OutboxMessage(models.Model):
    """Intention d'envoi (reçu, accusé, expédition…), écrite dans la même
    transaction que l'événement métier. La clé de déduplication garantit un
    seul message par intention ; l'envoi est repris avec un nombre borné
    d'essais par le processus de tâches."""

    type = models.CharField(max_length=40)
    cle_dedup = models.CharField(max_length=120, unique=True)
    destinataire = models.EmailField(max_length=120)
    contexte = models.JSONField(default=dict)
    statut = models.CharField(
        max_length=12, choices=StatutMessage.choices, default=StatutMessage.EN_ATTENTE, db_index=True
    )
    tentatives = models.PositiveSmallIntegerField(default=0)
    prochain_essai = models.DateTimeField(db_index=True)
    derniere_erreur = models.CharField(max_length=200, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    envoye_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("message sortant")
        verbose_name_plural = _("messages sortants")
        ordering = ["prochain_essai"]

    def __str__(self):
        return f"{self.type} ({self.get_statut_display()})"
