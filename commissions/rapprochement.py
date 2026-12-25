"""Rapprochement du sous-ledger : LECTURE SEULE par défaut, aucun correctif financier automatique.

Contrôles : équilibre global et par écriture (par devise), nombre de lignes, projection = ledger, cohérence des
états, au plus une commission active et un seul bénéficiaire net par vente, commission sur vente inéligible,
écart entre montant attendu et montant comptabilisé, soldes négatifs, identité charge = dû − créances.
Consigner (`enregistrer=True`) écrit une trace ; `arret_sur=True` suspend en plus les validations jusqu'à
levée explicite par une personne habilitée.
"""

from dataclasses import dataclass, field

from django.db import transaction
from django.db.models import Count, F, Q, Sum

from operations.models import AuditEvent, journaliser

from .models import (
    Commission,
    Compte,
    ControleRapprochement,
    Ecriture,
    LigneEcriture,
    NatureCompte,
    ParametresCommission,
    StatutCommission,
    TypeEcriture,
)


@dataclass
class Constat:
    gravite: str  # « critique » ou « avertissement »
    code: str
    detail: str
    reference: str = ""


@dataclass
class Resultat:
    constats: list = field(default_factory=list)
    controles: int = 0
    suivant: int = 0  # dernier identifiant de commission contrôlé une à une (reprise par lots)
    reste: bool = False  # vrai s'il reste des commissions à contrôler une à une

    @property
    def critiques(self):
        return [c for c in self.constats if c.gravite == "critique"]

    @property
    def avertissements(self):
        return [c for c in self.constats if c.gravite == "avertissement"]

    def ajouter(self, gravite, code, detail, reference=""):
        self.constats.append(Constat(gravite, code, detail, str(reference)))


def limite_rapprochement():
    """Taille maximale d'un lot de commissions contrôlées une à une (durée et mémoire bornées)."""
    from django.conf import settings

    return max(100, int(getattr(settings, "NEVARYS_RAPPROCHEMENT_LIMITE", 1500)))


def _signe(nature, sens):
    from .models import SENS_NORMAL

    return 1 if SENS_NORMAL[nature] == sens else -1


def rapprocher(*, apres=0, taille=None, agregats=True):
    """Revue architecture n° 4 : hors transaction englobante, s'exécute sur un INSTANTANÉ cohérent (REPEATABLE READ,
    lecture seule) — un traitement concurrent ne peut pas créer de faux constat critique.

    R-64 : le contrôle une à une des commissions est BORNÉ (`limite_rapprochement`). S'il en reste, le résultat porte un
    constat CRITIQUE « rapprochement_incomplet » : jamais de faux vert. Les agrégats SQL (équilibre, identités
    globales, retraits) sont toujours complets. Pour un volume plus grand : `rapprocher_par_lots`."""
    from django.db import connection

    if connection.in_atomic_block:
        r = _rapprocher(apres, taille, agregats)
    else:
        with transaction.atomic(), connection.cursor() as curseur:
            curseur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            r = _rapprocher(apres, taille, agregats)
    if r.reste:
        r.ajouter(
            "critique",
            "rapprochement_incomplet",
            f"commissions contrôlées une à une jusqu'à l'identifiant {r.suivant} seulement "
            "(exécuter le rapprochement par lots : commissions_rapprocher --par-lots)",
        )
    return r


def rapprocher_par_lots(taille=None):
    """Rapprochement COMPLET d'un grand volume : agrégats dans le premier lot, puis les commissions par lots, chacun
    dans son propre instantané (les contrôles par commission sont indépendants). Résultat fusionné."""
    taille = taille or limite_rapprochement()
    fusion = Resultat()
    apres, premier = 0, True
    while True:
        lot = _rapprocher_lot(apres, taille, agregats=premier, sans_borne=True)
        fusion.constats += lot.constats
        fusion.controles += lot.controles
        if not lot.reste:
            break
        apres, premier = lot.suivant, False
    return fusion


def _rapprocher_lot(apres, taille, agregats, sans_borne=False):
    from django.db import connection

    if connection.in_atomic_block:
        return _rapprocher(apres, taille, agregats, sans_borne)
    with transaction.atomic(), connection.cursor() as curseur:
        curseur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return _rapprocher(apres, taille, agregats, sans_borne)


def _controler_commissions(r, apres, taille):
    """Contrôle une à une les commissions (pk > apres), au plus `taille`. Retourne (dernier pk, reste à contrôler)."""
    from . import services

    suivant = apres
    lot = list(Commission.objects.filter(pk__gt=apres).order_by("pk").values_list("pk", flat=True)[: taille + 1])
    reste = len(lot) > taille
    for commission in (
        Commission.objects.select_related("commande", "regle", "affilie", "attribution")
        .filter(pk__in=lot[:taille])
        .order_by("pk")
        .iterator(chunk_size=200)
    ):
        suivant = commission.pk
        parts = services.parts_commission(commission)
        net = parts[NatureCompte.CHARGE]
        identite = parts[NatureCompte.ATTENTE] + parts[NatureCompte.DISPONIBLE] - parts[NatureCompte.CREANCE]
        if net != identite:
            r.ajouter("critique", "identite_commission", f"charge {net} ≠ dû − créance {identite}", commission.cle)
        if commission.montant_net != net:
            r.ajouter("critique", "projection", f"projection {commission.montant_net} ≠ ledger {net}", commission.cle)
        if net < 0 or net > commission.montant_initial:
            r.ajouter("critique", "net_hors_bornes", f"net {net}, initial {commission.montant_initial}", commission.cle)
        if commission.statut == StatutCommission.ANNULEE and net != 0:
            r.ajouter("critique", "annulee_non_nulle", f"net {net}", commission.cle)
        if commission.statut == StatutCommission.DISPONIBLE and parts[NatureCompte.ATTENTE] != 0:
            r.ajouter("critique", "validee_avec_attente", f"attente {parts[NatureCompte.ATTENTE]}", commission.cle)
        # Revue comptable C3 : contrôles NON tautologiques (l'équilibre des écritures ne les garantit pas).
        if commission.statut == StatutCommission.EN_ATTENTE and parts[NatureCompte.DISPONIBLE] != 0:
            r.ajouter(
                "critique", "attente_avec_disponible", f"disponible {parts[NatureCompte.DISPONIBLE]}", commission.cle
            )
        for nature in (NatureCompte.ATTENTE, NatureCompte.DISPONIBLE, NatureCompte.CREANCE):
            if parts[nature] < 0:
                r.ajouter("critique", "part_negative", f"{nature} {parts[nature]}", commission.cle)
        if commission.montant_initial != services.calculer_montant(commission.base_initiale, commission.regle):
            r.ajouter(
                "critique",
                "montant_initial_incoherent",
                f"initial {commission.montant_initial} ≠ calcul "
                f"({commission.base_initiale}, {commission.regle.version})",
                commission.cle,
            )
        if commission.statut != StatutCommission.ANNULEE:
            el = services.eligibilite(commission.commande)
            if not el.eligible or el.affilie is None or el.affilie.pk != commission.affilie_id:
                r.ajouter(
                    "avertissement", "a_compenser", f"vente non éligible pour cet affilié ({el.motif})", commission.cle
                )
            else:
                attendu = services.montant_attendu(commission)
                if attendu != net:
                    r.ajouter("avertissement", "a_ajuster", f"attendu {attendu}, comptabilisé {net}", commission.cle)
    return suivant, reste


def _rapprocher(apres=0, taille=None, agregats=True, sans_borne=False):
    from . import services

    r = Resultat()
    if agregats:
        # 1. Équilibre global par devise.
        r.controles += 1
        for ligne in LigneEcriture.objects.values("devise").annotate(
            d=Sum("montant", filter=Q(sens="debit")), c=Sum("montant", filter=Q(sens="credit"))
        ):
            if (ligne["d"] or 0) != (ligne["c"] or 0):
                r.ajouter(
                    "critique", "desequilibre_global", f"{ligne['devise']} : débits {ligne['d']} ≠ crédits {ligne['c']}"
                )

        # 2. Équilibre et complétude de chaque écriture.
        r.controles += 1
        for e in (
            Ecriture.objects.annotate(
                nb=Count("lignes"),
                d=Sum("lignes__montant", filter=Q(lignes__sens="debit")),
                c=Sum("lignes__montant", filter=Q(lignes__sens="credit")),
            )
            .filter(Q(nb__lt=2) | ~Q(d=F("c")))
            .values("pk", "cle_evenement", "nb", "d", "c")
        ):
            r.ajouter(
                "critique",
                "ecriture_invalide",
                f"{e['nb']} ligne(s), débits {e['d']} / crédits {e['c']}",
                e["cle_evenement"],
            )

    r.controles += 1
    r.suivant, r.reste = _controler_commissions(r, apres, taille or limite_rapprochement())
    if agregats:
        # 3 bis. Comptes des lignes : uniquement la charge et les comptes de L'AFFILIÉ de la commission.
        r.controles += 1
        for ligne in (
            LigneEcriture.objects.filter(ecriture__commission__isnull=False, compte__affilie__isnull=False)
            .exclude(compte__affilie=F("ecriture__commission__affilie"))
            .values("ecriture__cle_evenement")[:50]
        ):
            r.ajouter(
                "critique",
                "compte_etranger",
                "ligne sur le compte d'un autre affilié",
                ligne["ecriture__cle_evenement"],
            )

        # 3 ter. Exhaustivité : vente éligible, programme actif, règle applicable, sans commission active.
        r.controles += 1
        if ParametresCommission.objects.filter(pk=1, programme_actif=True).exists():
            from affiliation.models import AttributionVente

            actives = set(
                Commission.objects.exclude(statut=StatutCommission.ANNULEE).values_list("commande_id", flat=True)
            )
            for attribution in AttributionVente.objects.filter(commande__isnull=False).select_related("commande")[
                :2000
            ]:
                if attribution.commande_id in actives:
                    continue
                el = services.eligibilite(attribution.commande)
                if el.eligible and services.regle_applicable(attribution.fige_le) is not None:
                    r.ajouter(
                        "avertissement", "a_calculer", "vente éligible sans commission", attribution.commande.reference
                    )

        # 4. Au plus une commission active et un seul bénéficiaire net par vente.
        r.controles += 1
        doublons = (
            Commission.objects.exclude(statut=StatutCommission.ANNULEE)
            .values("commande_id")
            .annotate(n=Count("id"))
            .filter(n__gt=1)
        )
        for d in doublons:
            r.ajouter("critique", "double_commission_active", f"{d['n']} commissions actives", d["commande_id"])
        for d in (
            Commission.objects.filter(montant_net__gt=0)
            .values("commande_id")
            .annotate(n=Count("affilie", distinct=True))
            .filter(n__gt=1)
        ):
            r.ajouter("critique", "double_beneficiaire", f"{d['n']} affiliés avec un net positif", d["commande_id"])

        # 5. Soldes de comptes : aucun dû négatif ; identité charge = Σ dû − Σ créances.
        r.controles += 1
        totaux = {n: 0 for n in NatureCompte.values}
        for ligne in LigneEcriture.objects.values("compte_id", "compte__nature", "compte__code", "sens").annotate(
            t=Sum("montant")
        ):
            totaux[ligne["compte__nature"]] += _signe(ligne["compte__nature"], ligne["sens"]) * ligne["t"]
        for compte in Compte.objects.exclude(nature=NatureCompte.CHARGE).iterator():
            solde = services.solde_compte(compte)
            if solde < 0:
                r.ajouter("critique", "solde_negatif", f"{compte.code} : {solde}", compte.code)
            if compte.nature == NatureCompte.CREANCE and solde > 0:
                r.ajouter("avertissement", "creance_a_arbitrer", f"{compte.code} : {solde} XAF", compte.code)
        du = (
            totaux[NatureCompte.ATTENTE]
            + totaux[NatureCompte.DISPONIBLE]
            + totaux[NatureCompte.RESERVE]
            + totaux[NatureCompte.VERSE]
            + totaux[NatureCompte.FRAIS]
            - totaux[NatureCompte.CREANCE]
        )
        if totaux[NatureCompte.CHARGE] != du:
            r.ajouter("critique", "identite_globale", f"charge {totaux[NatureCompte.CHARGE]} ≠ dû − créances {du}")

        # 6. Écritures orphelines (sans commission) : interdites dans ce sous-ledger.
        r.controles += 1
        # (les écritures de retrait portent une référence de retrait et sont contrôlées par retraits.rapprochement).
        # Une écriture de retrait = type de retrait ET référence de retrait ; toute autre combinaison sans commission
        # est orpheline.
        types_retrait = [t for t in TypeEcriture.values if t.startswith("ret_")]
        orphelines = Ecriture.objects.filter(commission__isnull=True).exclude(
            type__in=types_retrait, retrait_ref__gt=""
        )
        for e in orphelines.values("cle_evenement")[:50]:
            r.ajouter("critique", "ecriture_orpheline", "écriture sans commission", e["cle_evenement"])
        # LOT 06 : conservation des fonds, états, doublons et relevé simulé des retraits.
        from retraits.rapprochement import controler as controler_retraits

        controler_retraits(r, sans_borne=sans_borne)
    return r


def consigner(resultat, *, acteur=None, arret_sur=False):
    """Écrit la trace d'un rapprochement ; en cas de constat critique et sur demande, active l'arrêt sûr."""
    with transaction.atomic():
        controle = ControleRapprochement.objects.create(
            lance_par=acteur if getattr(acteur, "pk", None) else None,
            critiques=len(resultat.critiques),
            avertissements=len(resultat.avertissements),
            resume=[c.__dict__ for c in resultat.constats[:200]],
            arret_sur=bool(arret_sur and resultat.critiques),
        )
        if controle.arret_sur:
            p = ParametresCommission.objects.select_for_update().get(pk=ParametresCommission.courants().pk)
            p.bloque_par_rapprochement, p.motif_blocage = True, f"Rapprochement {controle.pk} : constat critique"
            p.save(update_fields=["bloque_par_rapprochement", "motif_blocage", "maj_le"])
        journaliser(
            AuditEvent.Action.COMMISSION,
            acteur=acteur,
            acteur_libelle="" if getattr(acteur, "pk", None) else "système",
            cible=controle,
            operation="rapprochement",
            critiques=controle.critiques,
            avertissements=controle.avertissements,
            arret_sur=controle.arret_sur,
        )
    return controle


def lever_arret(*, acteur, motif):
    from .services import PERM_RAPPROCHER, CommissionRefusee, _exiger, _texte

    _exiger(acteur, PERM_RAPPROCHER)
    motif = _texte(motif, 200)
    if len(motif) < 20:
        raise CommissionRefusee("motif", "Motif détaillé obligatoire (20 caractères minimum).")
    if rapprocher_par_lots().critiques:  # complet, quel que soit le volume (R-64)
        raise CommissionRefusee("critique", "Des constats critiques subsistent : arrêt sûr maintenu.")
    with transaction.atomic():
        p = ParametresCommission.objects.select_for_update().get(pk=ParametresCommission.courants().pk)
        p.bloque_par_rapprochement, p.motif_blocage = False, ""
        p.save(update_fields=["bloque_par_rapprochement", "motif_blocage", "maj_le"])
        journaliser(AuditEvent.Action.COMMISSION, acteur=acteur, operation="arret_sur_leve", motif=motif)
