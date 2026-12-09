"""Commandes invitées : panier serveur, commande figée, réservations, SAV.

Paiement (payments), livraison (champs logistiques), versement et retours
sont des notions séparées. Les montants sont des entiers en XAF.
"""

import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _


class Panier(models.Model):
    cle = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("panier")

    def __str__(self):
        return str(self.cle)


class LignePanier(models.Model):
    panier = models.ForeignKey(Panier, on_delete=models.CASCADE, related_name="lignes")
    variante = models.ForeignKey("catalog.Variante", on_delete=models.CASCADE, related_name="+")
    quantite = models.PositiveSmallIntegerField(default=1)
    selection = models.JSONField(default=list, blank=True)  # Box configurable : SKU choisis
    personnalisation = models.JSONField(default=dict, blank=True)  # cadeau : message, destinataire

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["panier", "variante"], name="ligne_panier_unique"),
            models.CheckConstraint(condition=models.Q(quantite__gte=1, quantite__lte=10), name="quantite_panier_1_10"),
        ]

    def __str__(self):
        return f"{self.quantite} × {self.variante}"


class StatutPaiement(models.TextChoices):
    EN_ATTENTE = "en_attente", _("Paiement en attente")
    PAYE = "paye", _("Paiement confirmé")
    ECHOUE = "echoue", _("Paiement refusé")
    EXPIRE = "expire", _("Paiement expiré")
    A_VERIFIER = "a_verifier", _("Paiement en cours de vérification")


class StatutLogistique(models.TextChoices):
    AUCUNE = "aucune", _("Aucune")
    A_PREPARER = "a_preparer", _("À préparer")
    EN_PREPARATION = "en_preparation", _("En préparation")
    EXPEDIEE = "expediee", _("Expédiée")
    LIVREE = "livree", _("Livrée")
    BLOQUEE = "bloquee", _("Préparation bloquée")
    # LOT 04 (R-49) : colis revenu au dépôt après un retour de livraison. Ni remboursement ni paiement.
    RETOURNEE = "retournee", _("Retournée au dépôt")


class Canal(models.TextChoices):
    WEB = "web", _("Boutique web")
    APP = "app", _("Application mobile")
    RESA = "resa", _("Réservation")  # DEC-274 : commande issue d'une demande de réservation convertie


class Operateur(models.TextChoices):
    MTN = "mtn", _("MTN MoMo")
    ORANGE = "orange", _("Orange Money")


class Commande(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(_("référence"), max_length=16, unique=True)
    jeton_sel = models.CharField(max_length=32, editable=False)
    jeton_empreinte = models.CharField(max_length=64, unique=True, editable=False)
    cle_idempotence = models.CharField(max_length=100, unique=True, null=True, blank=True, editable=False)
    empreinte_requete = models.CharField(max_length=64, blank=True, editable=False)
    canal = models.CharField(_("canal"), max_length=8, choices=Canal.choices)
    marche = models.ForeignKey("catalog.Marche", on_delete=models.PROTECT, related_name="+")
    pays = models.CharField(_("pays"), max_length=2)
    devise = models.CharField(_("devise"), max_length=3)
    statut_paiement = models.CharField(
        _("paiement"), max_length=16, choices=StatutPaiement.choices, default=StatutPaiement.EN_ATTENTE, db_index=True
    )
    statut_logistique = models.CharField(
        _("logistique"), max_length=16, choices=StatutLogistique.choices, default=StatutLogistique.AUCUNE, db_index=True
    )
    # Coordonnées figées (données personnelles : jamais dans une URL ni un journal)
    nom = models.CharField(_("nom"), max_length=96)
    telephone = models.CharField(_("téléphone de livraison (E.164)"), max_length=16)
    # DEC-274 : facultatif pour les commandes issues d'une réservation (les formulaires historiques l'exigent toujours).
    email = models.EmailField(_("e-mail du reçu"), max_length=120, blank=True)
    zone = models.ForeignKey("catalog.ZoneLivraison", on_delete=models.PROTECT, related_name="+")
    zone_libelle = models.CharField(_("ville"), max_length=80)
    quartier = models.CharField(_("quartier"), max_length=80)
    repere = models.CharField(_("repère"), max_length=96, blank=True)
    # DEC-274 : vide pour une commande issue d'une réservation (aucune tentative de paiement créée à la conversion).
    operateur = models.CharField(_("opérateur"), max_length=8, choices=Operateur.choices, blank=True)
    # Montants figés (XAF, entiers, TTC)
    sous_total = models.PositiveIntegerField(_("sous-total"))
    frais_livraison = models.PositiveIntegerField(_("frais de livraison"))
    taxes_incluses = models.PositiveIntegerField(_("taxes incluses"), default=0)
    remise = models.PositiveIntegerField(_("remise promotionnelle"), default=0)
    code_promo = models.CharField(_("code promotionnel saisi"), max_length=30, blank=True)
    carte_cadeau = models.PositiveIntegerField(_("réglé par carte cadeau"), default=0)
    numerique = models.BooleanField(_("commande numérique (carte cadeau)"), default=False)
    total = models.PositiveIntegerField(_("total"))
    cgv_acceptees_le = models.DateTimeField(_("conditions acceptées le"), null=True, blank=True)
    politique_version = models.CharField(_("version des conditions"), max_length=40, blank=True)
    reservation_expire_le = models.DateTimeField(_("réservation jusqu'au"))
    annulee_le = models.DateTimeField(_("annulée le"), null=True, blank=True, db_index=True)
    annulation_par = models.CharField(_("annulée par"), max_length=10, blank=True)
    motif_annulation = models.CharField(_("motif de l'annulation"), max_length=200, blank=True)
    client = models.ForeignKey(
        "customers.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="commandes", editable=False
    )
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)
    maj_le = models.DateTimeField(auto_now=True)
    paye_le = models.DateTimeField(null=True, blank=True)
    anomalie = models.TextField(_("anomalie à résoudre"), blank=True)
    # Livraison
    transporteur = models.CharField(_("transporteur"), max_length=80, blank=True)
    numero_suivi = models.CharField(_("numéro de suivi transporteur"), max_length=80, blank=True)
    expediee_le = models.DateTimeField(null=True, blank=True)
    livree_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("commande")
        verbose_name_plural = _("commandes")
        ordering = ["-cree_le"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    total=models.F("sous_total")
                    - models.F("remise")
                    - models.F("carte_cadeau")
                    + models.F("frais_livraison")
                ),
                name="total_coherent",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    carte_cadeau__lte=models.F("sous_total") - models.F("remise") + models.F("frais_livraison")
                ),
                name="carte_cadeau_bornee",
            ),
            models.CheckConstraint(condition=models.Q(remise__lte=models.F("sous_total")), name="remise_bornee"),
        ]

    def __str__(self):
        return self.reference


class LigneCommande(models.Model):
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name="lignes")
    variante = models.ForeignKey("catalog.Variante", on_delete=models.PROTECT, related_name="lignes_commande")
    sku = models.CharField(max_length=40)
    produit_nom = models.CharField(max_length=120)
    variante_libelle = models.CharField(max_length=120)
    quantite = models.PositiveSmallIntegerField()
    prix_unitaire = models.PositiveIntegerField()
    taux_taxe_pb = models.PositiveIntegerField(default=0)
    taxe_incluse = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField()
    selection = models.JSONField(default=list, blank=True)
    personnalisation = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(total=models.F("prix_unitaire") * models.F("quantite")), name="ligne_total_coherent"
            )
        ]

    def __str__(self):
        return f"{self.quantite} × {self.sku}"


class StatutReservation(models.TextChoices):
    ACTIVE = "active", _("Active")
    CONVERTIE = "convertie", _("Convertie en vente")
    LIBEREE = "liberee", _("Libérée")


class Reservation(models.Model):
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name="reservations")
    variante = models.ForeignKey("catalog.Variante", on_delete=models.PROTECT, related_name="reservations")
    quantite = models.PositiveSmallIntegerField()
    statut = models.CharField(max_length=10, choices=StatutReservation.choices, default=StatutReservation.ACTIVE)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["commande", "variante"], name="reservation_unique")]

    def __str__(self):
        return f"{self.commande} · {self.variante} × {self.quantite} ({self.statut})"


class EvenementCommande(models.Model):
    """Chronologie visible par l'équipe ; aucune donnée personnelle."""

    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name="evenements")
    type = models.CharField(max_length=40)
    libelle = models.CharField(max_length=200)
    acteur_libelle = models.CharField(max_length=120, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cree_le", "id"]

    def __str__(self):
        return f"{self.commande} · {self.libelle}"


class TypeSAV(models.TextChoices):
    RETOUR = "retour", _("Retour d'un article")
    RETRACTATION = "retractation", _("Rétractation")
    ECHANGE = "echange", _("Échange d'un article")
    REMBOURSEMENT = "remboursement", _("Demande de remboursement")
    LIVRAISON = "livraison", _("Problème de livraison")
    PRODUIT = "produit", _("Produit endommagé ou non conforme")
    AUTRE = "autre", _("Autre question")


class StatutSAV(models.TextChoices):
    OUVERTE = "ouverte", _("Reçue")
    EN_COURS = "en_cours", _("En cours de traitement")
    RETOUR_ATTENDU = "retour_attendu", _("Retour attendu")
    RETOUR_RECU = "retour_recu", _("Retour reçu, en inspection")
    CLOTUREE = "cloturee", _("Clôturée")
    REFUSEE = "refusee", _("Refusée")


class DemandeSAV(models.Model):
    numero = models.CharField(max_length=20, unique=True)
    commande = models.ForeignKey(Commande, on_delete=models.PROTECT, related_name="demandes_sav")
    type = models.CharField(_("type"), max_length=16, choices=TypeSAV.choices)
    message = models.TextField(_("message"), max_length=2000)
    articles = models.JSONField(_("articles concernés"), default=list, blank=True)
    statut = models.CharField(_("statut"), max_length=16, choices=StatutSAV.choices, default=StatutSAV.OUVERTE)
    resolution = models.TextField(_("résolution"), blank=True)
    inspection = models.JSONField(_("inspection des retours"), default=list, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("demande SAV")
        verbose_name_plural = _("demandes SAV")
        ordering = ["-cree_le"]

    def __str__(self):
        return self.numero


class TypePolitique(models.TextChoices):
    CGV = "cgv", _("Conditions générales de vente")
    RETOURS = "retours", _("Retours et remboursements")
    RETRACTATION = "retractation", _("Rétractation")
    LIVRAISON = "livraison", _("Livraison")
    CONFIDENTIALITE = "confidentialite", _("Confidentialité")
    CGU = "cgu", _("Conditions générales d'utilisation")


class Politique(models.Model):
    """Texte légal par marché, versionné. Affiché « provisoire » tant qu'il
    n'est pas validé localement (CGV, retours, rétractation)."""

    marche = models.ForeignKey("catalog.Marche", on_delete=models.PROTECT, related_name="politiques")
    type = models.CharField(max_length=20, choices=TypePolitique.choices)
    version = models.CharField(max_length=40)
    titre = models.CharField(max_length=120)
    contenu = models.TextField()
    validee = models.BooleanField(_("validée juridiquement"), default=False)
    validee_le = models.DateField(null=True, blank=True)
    validee_par = models.CharField(max_length=120, blank=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("politique")
        verbose_name_plural = _("politiques")
        constraints = [models.UniqueConstraint(fields=["marche", "type"], name="politique_unique_par_marche")]

    def __str__(self):
        return f"{self.marche.code} · {self.get_type_display()} ({self.version})"
