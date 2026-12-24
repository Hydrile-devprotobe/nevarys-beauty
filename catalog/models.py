"""Catalogue : marché, fiscalité, zones, catégories, collections, produits,
variantes SKU et prix par marché.

Un produit n'est vendu sur un marché que s'il est publié et qu'au moins une
variante active a un prix dans la devise de ce marché.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models.functions import Upper
from django.utils.translation import gettext_lazy as _


class Statut(models.TextChoices):
    BROUILLON = "brouillon", _("Brouillon")
    PUBLIE = "publie", _("Publié")
    ARCHIVE = "archive", _("Archivé")


class MarcheQuerySet(models.QuerySet):
    def actifs(self):
        codes = [c.upper() for c in settings.NEVARYS_MARCHES_ACTIFS]
        return self.filter(actif=True, code__in=codes)


class Marche(models.Model):
    """Profil de marché : pays, devise, langue, fuseau et opérateurs."""

    code = models.CharField(
        _("pays (ISO 3166-1)"), max_length=2, unique=True, validators=[RegexValidator(r"^[A-Z]{2}$")]
    )
    nom = models.CharField(_("nom"), max_length=80)
    devise = models.CharField(_("devise (ISO 4217)"), max_length=3, validators=[RegexValidator(r"^[A-Z]{3}$")])
    libelle_devise = models.CharField(_("libellé affiché"), max_length=12, default="FCFA")
    langue = models.CharField(_("langue"), max_length=8, default="fr")
    fuseau = models.CharField(_("fuseau horaire"), max_length=40, default="Africa/Douala")
    operateurs = models.JSONField(_("opérateurs Mobile Money"), default=list, blank=True)
    actif = models.BooleanField(_("actif"), default=False)
    meilleures_ventes_jours = models.PositiveSmallIntegerField(
        _("période des meilleures ventes (jours)"),
        default=30,
        validators=[MinValueValidator(1), MaxValueValidator(365)],
        help_text=_("Les ventes comptées sont celles des commandes payées sur cette période."),
    )

    objects = MarcheQuerySet.as_manager()

    class Meta:
        verbose_name = _("marché")
        verbose_name_plural = _("marchés")
        ordering = ["code"]

    def __str__(self):
        return f"{self.nom} ({self.code})"


def marche_actif():
    """Le marché servi par BEAUTY et l'API (un seul au MVP : CM)."""
    return Marche.objects.actifs().order_by("code").first()


class ClasseFiscale(models.Model):
    """Taux applicable par marché. Les prix affichés sont TTC."""

    marche = models.ForeignKey(Marche, on_delete=models.PROTECT, related_name="classes_fiscales")
    code = models.SlugField(_("code"), max_length=30)
    libelle = models.CharField(_("libellé"), max_length=80)
    taux_pb = models.PositiveIntegerField(
        _("taux (points de base)"), help_text=_("1925 = 19,25 %. À valider avec le statut fiscal de l'entreprise.")
    )
    prix_ttc = models.BooleanField(_("prix saisis TTC"), default=True)

    class Meta:
        verbose_name = _("classe fiscale")
        verbose_name_plural = _("classes fiscales")
        constraints = [models.UniqueConstraint(fields=["marche", "code"], name="classe_fiscale_unique")]

    def __str__(self):
        return f"{self.marche.code} · {self.libelle}"


class ZoneQuerySet(models.QuerySet):
    def livrables(self, marche):
        return self.filter(marche=marche, active=True, validee=True).order_by("ordre", "libelle")


class ZoneLivraison(models.Model):
    marche = models.ForeignKey(Marche, on_delete=models.PROTECT, related_name="zones")
    slug = models.SlugField(_("identifiant"), max_length=60)
    libelle = models.CharField(_("libellé"), max_length=80)
    frais = models.PositiveIntegerField(_("frais (montant entier)"))
    delai = models.CharField(_("délai annoncé"), max_length=40)
    quartiers = models.JSONField(_("quartiers desservis"), default=list, blank=True)
    validee = models.BooleanField(_("validée par la logistique"), default=False)
    active = models.BooleanField(_("active"), default=True)
    ordre = models.PositiveSmallIntegerField(default=0)
    est_demo = models.BooleanField(_("donnée de démonstration"), default=False)

    objects = ZoneQuerySet.as_manager()

    class Meta:
        verbose_name = _("zone de livraison")
        verbose_name_plural = _("zones de livraison")
        ordering = ["marche", "ordre", "libelle"]
        constraints = [models.UniqueConstraint(fields=["marche", "slug"], name="zone_unique_par_marche")]

    def __str__(self):
        return f"{self.libelle} ({self.marche.code})"


class Famille(models.TextChoices):
    COSMETIQUE = "cosmetique", _("Cosmétique")
    PARFUM = "parfum", _("Parfum")
    TEXTILE = "textile", _("Textile")
    COMPOSE = "compose", _("Coffret ou Box (composé)")


class Nature(models.TextChoices):
    SIMPLE = "simple", _("Produit")
    COFFRET = "coffret", _("Coffret")
    BOX = "box", _("Box")


class Categorie(models.Model):
    nom = models.CharField(_("nom"), max_length=80)
    slug = models.SlugField(_("slug"), max_length=80, unique=True)
    famille = models.CharField(_("famille réglementaire"), max_length=20, choices=Famille.choices)
    ordre = models.PositiveSmallIntegerField(default=0)
    meta_description = models.CharField(_("métadescription"), max_length=160, blank=True)

    class Meta:
        verbose_name = _("catégorie")
        verbose_name_plural = _("catégories")
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom


class CodeFiscal(models.TextChoices):
    STANDARD = "standard", _("Taux normal")
    EXONERE = "exonere", _("Exonéré")


class ProduitQuerySet(models.QuerySet):
    def vendus(self, marche):
        """Publiés avec au moins une variante active au prix du marché."""
        if marche is None:
            return self.none()
        return self.filter(
            statut=Statut.PUBLIE,
            variantes__actif=True,
            variantes__prix__marche=marche,
        ).distinct()


class Marque(models.Model):
    """Marque administrable. Aucune marque n'est créée par le système : saisie par Catalogue et Communication."""

    nom = models.CharField(_("nom"), max_length=80, unique=True)
    slug = models.SlugField(_("identifiant"), max_length=90, unique=True)
    actif = models.BooleanField(_("visible dans les filtres"), default=True)
    ordre = models.PositiveSmallIntegerField(_("ordre"), default=0)

    class Meta:
        verbose_name = _("marque")
        verbose_name_plural = _("marques")
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom


class FamilleOlfactive(models.Model):
    """Famille olfactive administrable (boisée, florale, ambrée…). Aucune valeur imposée par le système."""

    nom = models.CharField(_("nom"), max_length=60, unique=True)
    slug = models.SlugField(_("identifiant"), max_length=70, unique=True)
    actif = models.BooleanField(_("visible dans les filtres"), default=True)
    ordre = models.PositiveSmallIntegerField(_("ordre"), default=0)

    class Meta:
        verbose_name = _("famille olfactive")
        verbose_name_plural = _("familles olfactives")
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom


class Produit(models.Model):
    nom = models.CharField(_("nom"), max_length=120)
    slug = models.SlugField(
        _("slug"), max_length=140, unique=True, help_text=_("Stable : ne change pas quand le nom change.")
    )
    categorie = models.ForeignKey(
        Categorie, on_delete=models.PROTECT, related_name="produits", verbose_name=_("catégorie")
    )
    statut = models.CharField(
        _("statut"), max_length=12, choices=Statut.choices, default=Statut.BROUILLON, db_index=True
    )
    accroche = models.CharField(
        _("description courte"),
        max_length=200,
        blank=True,
        help_text=_("Sert aussi de métadescription. Aucune allégation non prouvée."),
    )
    description = models.TextField(_("description"), blank=True)
    usage = models.TextField(_("conseils d'utilisation"), blank=True)
    est_demo = models.BooleanField(_("fiche de démonstration"), default=False)
    nature = models.CharField(_("nature"), max_length=8, choices=Nature.choices, default=Nature.SIMPLE, db_index=True)
    nb_choix = models.PositiveSmallIntegerField(
        _("articles à choisir (Box configurable)"),
        default=0,
        help_text=_(
            "0 : composition fixe. Sinon le client choisit ce nombre d'articles parmi ceux marqués « au choix »."
        ),
    )
    marque = models.ForeignKey(
        Marque, null=True, blank=True, on_delete=models.PROTECT, related_name="produits", verbose_name=_("marque")
    )
    famille_olfactive = models.ForeignKey(
        FamilleOlfactive,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="produits",
        verbose_name=_("famille olfactive"),
    )

    # Cosmétique et parfum : dossier fournisseur
    fonction = models.CharField(_("fonction"), max_length=200, blank=True)
    inci = models.TextField(_("liste INCI"), blank=True)
    precautions = models.TextField(_("précautions"), blank=True)
    dossier_fournisseur = models.CharField(_("référence du dossier fournisseur"), max_length=120, blank=True)
    # Parfum
    concentration = models.CharField(
        _("format (concentration)"), max_length=60, blank=True, help_text=_("Eau de parfum, eau de toilette, brume…")
    )
    notes = models.TextField(_("notes approuvées"), blank=True)
    zones_autorisees = models.ManyToManyField(
        ZoneLivraison,
        blank=True,
        related_name="produits_autorises",
        verbose_name=_("zones autorisées (transport)"),
        help_text=_("Accord du transporteur par zone (obligatoire pour un parfum)."),
    )
    # Textile
    composition = models.CharField(_("composition"), max_length=200, blank=True)
    guide_mesures = models.TextField(_("guide des mesures"), blank=True)
    # Fiscalité et livraison
    code_fiscal = models.CharField(
        _("fiscalité"), max_length=20, choices=CodeFiscal.choices, default=CodeFiscal.STANDARD
    )
    matiere_dangereuse = models.BooleanField(_("matière dangereuse au transport"), default=False)

    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)
    publie_le = models.DateTimeField(null=True, blank=True)

    objects = ProduitQuerySet.as_manager()

    class Meta:
        verbose_name = _("produit")
        verbose_name_plural = _("produits")
        ordering = ["nom"]

    def __str__(self):
        return self.nom

    @property
    def famille(self):
        return self.categorie.famille


class Variante(models.Model):
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT, related_name="variantes")
    sku = models.CharField(
        _("SKU"),
        max_length=40,
        validators=[
            RegexValidator(r"^[A-Z0-9][A-Z0-9-]{1,38}[A-Z0-9]$", _("Majuscules, chiffres et tirets (ex. ECLAT-30)."))
        ],
    )
    contenance = models.CharField(
        _("format ou contenance"), max_length=40, blank=True, help_text=_("Quantité nette : 30 ml, 50 g…")
    )
    taille = models.CharField(_("taille"), max_length=20, blank=True)
    couleur = models.CharField(_("couleur"), max_length=40, blank=True)
    poids_g = models.PositiveIntegerField(_("poids expédié (g)"), null=True, blank=True)
    actif = models.BooleanField(_("en vente"), default=True)
    ordre = models.PositiveSmallIntegerField(default=0)
    stock_physique = models.IntegerField(_("stock physique"), default=0, editable=False)
    stock_reserve = models.IntegerField(_("stock réservé"), default=0, editable=False)
    seuil_alerte = models.PositiveIntegerField(_("seuil de stock bas"), default=2)

    class Meta:
        verbose_name = _("variante")
        verbose_name_plural = _("variantes")
        ordering = ["produit", "ordre", "sku"]
        constraints = [
            models.UniqueConstraint(
                Upper("sku"),
                name="sku_unique_insensible_casse",
                violation_error_message=_("Ce SKU existe déjà dans le catalogue."),
            ),
            models.CheckConstraint(condition=models.Q(stock_physique__gte=0), name="stock_physique_positif"),
            models.CheckConstraint(condition=models.Q(stock_reserve__gte=0), name="stock_reserve_positif"),
            models.CheckConstraint(
                condition=models.Q(stock_reserve__lte=models.F("stock_physique")), name="reserve_inferieur_au_physique"
            ),
        ]

    def __str__(self):
        return self.sku

    def save(self, *args, **kwargs):
        self.sku = (self.sku or "").strip().upper()
        super().save(*args, **kwargs)

    @property
    def libelle(self):
        return " · ".join(x for x in (self.contenance, self.taille, self.couleur) if x) or self.sku

    @property
    def est_composee(self):
        return self.composants.exists()

    @property
    def disponible(self):
        """Stock vendable. Un coffret ou une Box se calcule d'après ses composants (aucun stock propre).

        composants_lus : lecture groupée posée par une page de liste, pour l'affichage seulement. Sans elle (vente,
        réservation, API), la composition est toujours relue en base.
        """
        liens = getattr(self, "composants_lus", None)
        if liens is None:
            liens = list(self.composants.select_related("composant"))
        if not liens:
            return max(0, self.stock_physique - self.stock_reserve)
        fixes = [lien for lien in liens if not lien.optionnel]
        choix = [lien for lien in liens if lien.optionnel]
        dispo = min((lien.composant.disponible // lien.quantite for lien in fixes), default=None)
        if choix:
            n = max(1, self.produit.nb_choix)
            unites = [lien.composant.disponible // lien.quantite for lien in choix]
            if sum(1 for u in unites if u >= 1) < min(n, len(choix)):
                return 0
            borne = sum(unites) // n
            dispo = borne if dispo is None else min(dispo, borne)
        return max(0, dispo or 0)

    @property
    def etat_stock(self):
        if not self.actif:
            return "inactif"
        if self.disponible == 0:
            return "rupture"
        if self.disponible <= self.seuil_alerte:
            return "bas"
        return "en_stock"


class Prix(models.Model):
    """Prix TTC en unités entières de la devise du marché (XAF : sans décimales)."""

    variante = models.ForeignKey(Variante, on_delete=models.CASCADE, related_name="prix")
    marche = models.ForeignKey(Marche, on_delete=models.PROTECT, related_name="prix")
    montant = models.PositiveIntegerField(_("montant"), validators=[MinValueValidator(1)])
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("prix")
        verbose_name_plural = _("prix")
        constraints = [
            models.UniqueConstraint(fields=["variante", "marche"], name="un_prix_par_marche"),
            models.CheckConstraint(condition=models.Q(montant__gt=0), name="prix_strictement_positif"),
        ]

    def __str__(self):
        return f"{self.variante.sku} · {self.montant} {self.marche.devise}"


class ImageProduit(models.Model):
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, related_name="images")
    media = models.ForeignKey("medias.Media", on_delete=models.PROTECT, related_name="images_produit")
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = _("image de produit")
        verbose_name_plural = _("images de produit")
        ordering = ["ordre", "id"]
        constraints = [models.UniqueConstraint(fields=["produit", "media"], name="image_unique_par_produit")]

    def __str__(self):
        return f"{self.produit} · {self.media}"


class Collection(models.Model):
    nom = models.CharField(_("nom"), max_length=120)
    slug = models.SlugField(_("slug"), max_length=140, unique=True)
    surtitre = models.CharField(_("surtitre"), max_length=60, blank=True, default="Collection")
    accroche = models.CharField(_("accroche"), max_length=200, blank=True)
    statut = models.CharField(_("statut"), max_length=12, choices=Statut.choices, default=Statut.BROUILLON)
    mise_en_avant = models.BooleanField(_("ouverture de l'accueil"), default=False)
    visuel = models.ForeignKey(
        "medias.Media",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="collections",
        verbose_name=_("visuel d'ouverture"),
    )
    produits = models.ManyToManyField(Produit, through="CollectionProduit", related_name="collections")
    est_demo = models.BooleanField(_("collection de démonstration"), default=False)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("collection")
        verbose_name_plural = _("collections")
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class CollectionProduit(models.Model):
    collection = models.ForeignKey(Collection, on_delete=models.CASCADE)
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "id"]
        constraints = [models.UniqueConstraint(fields=["collection", "produit"], name="produit_unique_par_collection")]

    def __str__(self):
        return f"{self.collection} · {self.produit}"


class ComposantVariante(models.Model):
    """Composition d'un coffret ou d'une Box : la variante vendue consomme ses composants (stock calculé)."""

    parent = models.ForeignKey(Variante, on_delete=models.CASCADE, related_name="composants")
    composant = models.ForeignKey(Variante, on_delete=models.PROTECT, related_name="utilise_dans")
    quantite = models.PositiveSmallIntegerField(_("quantité par unité vendue"), default=1)
    optionnel = models.BooleanField(
        _("au choix du client"), default=False, help_text=_("Box configurable : le client choisit parmi ces articles.")
    )

    class Meta:
        ordering = ["optionnel", "id"]
        constraints = [
            models.UniqueConstraint(fields=["parent", "composant"], name="composant_unique"),
            models.CheckConstraint(condition=models.Q(quantite__gte=1), name="composant_quantite_positive"),
            models.CheckConstraint(condition=~models.Q(parent=models.F("composant")), name="composant_distinct"),
        ]

    def __str__(self):
        return f"{self.parent_id} ⊃ {self.quantite} × {self.composant_id}"
