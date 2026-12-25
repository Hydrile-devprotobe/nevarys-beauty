"""Évaluation et application des promotions (D06).

Règles : une seule promotion s'applique par défaut (la plus avantageuse) ; plusieurs seulement si TOUTES sont
cumulables ; la remise ne dépasse jamais le sous-total ; les limites d'usage se vérifient sous verrou à la création de
la commande ; les utilisations d'une commande échouée, expirée ou annulée ne comptent plus.
"""

import secrets
from dataclasses import dataclass, field

from django.db.models import Count, Q
from django.utils import timezone
from django.utils.translation import gettext as _

from .models import Banniere, Promotion, StatutPromotion, TypePromotion, TypeRemise, UtilisationPromotion

ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


@dataclass
class Evaluation:
    remise: int = 0
    appliquees: list = field(default_factory=list)  # [(promotion, montant)]
    repartition: dict = field(default_factory=dict)  # {variante_id: part de remise}
    erreur_code: str = ""
    code_reconnu: bool = False
    code: str = ""

    @property
    def code_applique(self):
        return bool(self.code) and any(promo.code == self.code for promo, _m in self.appliquees)


def generer_code(longueur=8):
    for _essai in range(20):
        code = "".join(secrets.choice(ALPHABET) for _ in range(longueur))
        if not Promotion.objects.filter(code=code).exists():
            return code
    raise RuntimeError("Impossible de générer un code unique")


def _comptees(utilisations_):
    """Seules comptent les commandes non échouées, non expirées et non annulées."""
    return utilisations_.exclude(
        Q(commande__statut_paiement__in=["echoue", "expire"]) | Q(commande__annulee_le__isnull=False)
    )


def utilisations(promotion, email=None):
    qs = _comptees(UtilisationPromotion.objects.filter(promotion=promotion))
    if email:
        qs = qs.filter(commande__email__iexact=email)
    return qs.count() + _retenues_par_demandes(promotion, email)


def _retenues_par_demandes(promotion, email=None):
    """Demandes de réservation actives ayant retenu cette promotion (DEC-297) : elles comptent dans les limites
    tant qu'elles ne sont pas terminées ; une fois converties, c'est la commande qui compte (jamais les deux)."""
    from reservations.models import ETATS_ACTIFS, RemiseDemande

    qs = RemiseDemande.objects.filter(promotion=promotion, demande__etat__in=ETATS_ACTIFS)
    if email:
        qs = qs.filter(demande__email__iexact=email)
    return qs.count()


def utilisations_par_promotion(promotions):
    """Mêmes comptes que `utilisations`, lus en deux requêtes pour une liste (affichage seulement)."""
    from reservations.models import ETATS_ACTIFS, RemiseDemande

    totaux = dict.fromkeys((p.pk for p in promotions), 0)
    for qs in (
        _comptees(UtilisationPromotion.objects.filter(promotion_id__in=totaux)),
        RemiseDemande.objects.filter(promotion_id__in=totaux, demande__etat__in=ETATS_ACTIFS),
    ):
        for ligne in qs.values("promotion_id").annotate(n=Count("pk")):
            totaux[ligne["promotion_id"]] += ligne["n"]
    return totaux


def epuisee(promotion, email=None):
    """Raison pour laquelle la promotion n'est pas utilisable par cette adresse (chaîne vide : utilisable)."""
    if promotion.reserve_a and (not email or email.strip().lower() != promotion.reserve_a.lower()):
        return _("Ce code est personnel : il est réservé à un autre compte.")
    if promotion.niveau_minimum:
        from loyalty import services as fidelite

        if not fidelite.niveau_suffisant(email, promotion.niveau_minimum):
            return _("Offre réservée aux membres NÉVARYS PRIVILÈGE du niveau %(n)s et au-delà.") % {
                "n": promotion.get_niveau_minimum_display()
            }
    return _limites(promotion, email)


def _limites(promotion, email=None):
    if promotion.limite_globale is not None and utilisations(promotion) >= promotion.limite_globale:
        return _("Cette promotion n'est plus disponible.")
    if (
        email
        and promotion.limite_par_client is not None
        and utilisations(promotion, email) >= promotion.limite_par_client
    ):
        return _("Vous avez déjà utilisé cette promotion.")
    return ""


def _eligible(promotion, variante, categories, produits):
    if not categories and not produits:
        return True
    produit = variante.produit
    return produit.pk in produits or produit.categorie_id in categories


def calculer(promotion, lignes, sous_total):
    """(montant, {variante_id: part}) ; (0, {}) si la promotion ne s'applique pas à ce panier."""
    if promotion.minimum_panier and sous_total < promotion.minimum_panier:
        return 0, {}
    categories = set(promotion.categories.values_list("pk", flat=True))
    produits = set(promotion.produits.values_list("pk", flat=True))
    eligibles = [
        (x["variante"], x["total"]) for x in lignes if _eligible(promotion, x["variante"], categories, produits)
    ]
    base = sum(t for _v, t in eligibles)
    if base <= 0:
        return 0, {}
    if promotion.type_remise == TypeRemise.POURCENTAGE:
        montant = base * promotion.valeur // 100
    else:
        montant = min(promotion.valeur, base)
    if promotion.plafond is not None:
        montant = min(montant, promotion.plafond)
    montant = min(montant, base)
    if montant <= 0:
        return 0, {}
    parts, reste = {}, montant
    for i, (v, total) in enumerate(eligibles):
        part = reste if i == len(eligibles) - 1 else montant * total // base
        part = min(part, total, reste)
        parts[v.pk] = parts.get(v.pk, 0) + part
        reste -= part
    return montant, parts


def en_vigueur(maintenant=None):
    """Promotions actives dans leur période (les limites d'usage se contrôlent à part)."""
    maintenant = maintenant or timezone.now()
    return (
        Promotion.objects.filter(statut=StatutPromotion.ACTIVE)
        .filter(Q(debut__isnull=True) | Q(debut__lte=maintenant))
        .filter(Q(fin__isnull=True) | Q(fin__gt=maintenant))
    )


def evaluer(lignes, code="", email="", maintenant=None, verrou=False, publiques_seulement=False):
    """`lignes` : [{"variante": Variante, "total": int}]. Retourne une Evaluation (jamais d'exception).

    `publiques_seulement` (réservation, DEC-297) : seules les promotions publiques sans code, non personnelles et
    sans niveau de fidélité ni limite par client sont candidates (le demandeur n'est pas identifié : une limite
    par client ne pourrait pas être appliquée)."""
    resultat = Evaluation(code=(code or "").strip().upper())
    sous_total = sum(x["total"] for x in lignes)
    if sous_total <= 0:
        return resultat
    candidates = en_vigueur(maintenant)
    if publiques_seulement:
        candidates = candidates.filter(public=True, reserve_a="", niveau_minimum="", limite_par_client__isnull=True)
        resultat.code = ""
    if verrou:  # création de commande : on fige l'état des promotions avant de compter les usages
        ids = list(candidates.values_list("pk", flat=True))
        if resultat.code:
            ids += list(Promotion.objects.filter(code=resultat.code).values_list("pk", flat=True))
        list(Promotion.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
    retenues = []
    for promo in candidates.filter(type__in=[TypePromotion.AUTOMATIQUE, TypePromotion.FLASH]).order_by("pk"):
        if epuisee(promo, email):
            continue
        montant, parts = calculer(promo, lignes, sous_total)
        if montant:
            retenues.append((promo, montant, parts))
    if resultat.code:
        promo = candidates.filter(type=TypePromotion.CODE, code=resultat.code).first()
        if promo is None:
            resultat.erreur_code = _("Ce code n'est pas valable.")
        else:
            resultat.code_reconnu = True
            raison = epuisee(promo, email)
            montant, parts = calculer(promo, lignes, sous_total)
            if raison:
                resultat.erreur_code = raison
            elif not montant:
                resultat.erreur_code = (
                    _("Ce code s'applique à partir de %(m)s FCFA d'achats.")
                    % {"m": f"{promo.minimum_panier:,}".replace(",", " ")}
                    if promo.minimum_panier and sous_total < promo.minimum_panier
                    else _("Ce code ne s'applique à aucun article de votre panier.")
                )
            else:
                retenues.append((promo, montant, parts))
    if not retenues:
        return resultat
    if len(retenues) > 1 and all(p.cumulable for p, _m, _p in retenues):
        choisies = retenues
    else:
        meilleure = max(retenues, key=lambda r: (r[1], r[0].type == TypePromotion.CODE, -r[0].pk))
        choisies = [meilleure]
        if resultat.code_reconnu and not resultat.erreur_code and meilleure[0].code != resultat.code:
            resultat.erreur_code = _("Ce code n'est pas cumulable avec la promotion en cours, plus avantageuse.")
    total = sum(m for _p, m, _x in choisies)
    facteur = min(1.0, sous_total / total) if total else 1.0  # jamais plus que le sous-total
    for promo, montant, parts in choisies:
        montant = int(montant * facteur)
        resultat.appliquees.append((promo, montant))
        for variante_id, part in parts.items():
            resultat.repartition[variante_id] = resultat.repartition.get(variante_id, 0) + int(part * facteur)
    resultat.remise = min(sum(m for _p, m in resultat.appliquees), sous_total)
    return resultat


def enregistrer(commande, evaluation):
    for promo, montant in evaluation.appliquees:
        UtilisationPromotion.objects.create(commande=commande, promotion=promo, montant=montant)


# --- Affichage public -------------------------------------------------------------------------------------------------


def publiques(maintenant=None):
    """Promotions listées sur /promotions/ : actives (en cours ou à venir proche), publiques, non codes secrets."""
    maintenant = maintenant or timezone.now()
    return (
        Promotion.objects.filter(statut=StatutPromotion.ACTIVE, public=True, reserve_a="", niveau_minimum="")
        .filter(Q(fin__isnull=True) | Q(fin__gt=maintenant))
        .exclude(type=TypePromotion.CODE, afficher_code=False, public=False)
        .order_by("fin", "-pk")
    )


def affichables(maintenant=None):
    """Promotions qui changent un prix affiché (automatique ou flash, en pourcentage, sans plancher), de la plus
    forte à la plus faible, avec leurs cibles. Chargées une seule fois pour toute une liste de produits."""
    liste = list(
        en_vigueur(maintenant)
        .filter(
            type__in=[TypePromotion.AUTOMATIQUE, TypePromotion.FLASH],
            type_remise=TypeRemise.POURCENTAGE,
            minimum_panier=0,
        )
        .order_by("-valeur")
    )
    categories, produits = {}, {}
    for cibles, lien, champ in (
        (categories, Promotion.categories.through, "categorie_id"),
        (produits, Promotion.produits.through, "produit_id"),
    ):
        for promo_id, cible in lien.objects.filter(promotion__in=liste).values_list("promotion_id", champ):
            cibles.setdefault(promo_id, set()).add(cible)
    return [(p, categories.get(p.pk, set()), produits.get(p.pk, set())) for p in liste if not epuisee(p)]


def promotion_de_produit(produit, maintenant=None, chargees=None):
    """Promotion affichée sur ce produit. `chargees` : résultat d'affichables(), pour une liste de produits."""
    for promo, categories, produits in affichables(maintenant) if chargees is None else chargees:
        if (not categories and not produits) or produit.pk in produits or produit.categorie_id in categories:
            return promo
    return None


def prix_remise(prix, promotion):
    """Prix après la remise en pourcentage (plafond appliqué) : jamais un prix inventé, toujours le prix en vigueur."""
    remise = prix * promotion.valeur // 100
    if promotion.plafond is not None:
        remise = min(remise, promotion.plafond)
    return max(0, prix - remise)


def banniere_active(maintenant=None):
    maintenant = maintenant or timezone.now()
    return (
        Banniere.objects.filter(actif=True)
        .filter(Q(debut__isnull=True) | Q(debut__lte=maintenant))
        .filter(Q(fin__isnull=True) | Q(fin__gt=maintenant))
        .select_related("promotion")
        .first()
    )
