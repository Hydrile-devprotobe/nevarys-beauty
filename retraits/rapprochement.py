"""Rapprochement des retraits SIMULÉS (lecture seule, dans l'instantané du rapprochement des commissions).

Compare : ledger (réservé, versé, frais), demandes, tentatives, relevé du prestataire simulé (`PayoutSimule`) :
références, états, devises, montants, frais, doublons, opérations manquantes, réserves bloquées, écarts de projection.
Aucun correctif automatique : toute divergence est un constat à instruire (suspension, investigation, compensation
approuvée, reprise)."""

from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from commissions.models import Ecriture, LigneEcriture, NatureCompte

from .models import (
    ETATS_FONDS_RESERVES,
    DemandeRetrait,
    EtatTentative,
    IncidentRetrait,
    ParametresRetrait,
    PayoutSimule,
    TentativeVirement,
)


def _soldes_par_affilie(nature):
    """{affilie_id: solde dans le sens normal (crédit)} d'une nature de compte, en une requête."""
    resultat = {}
    for ligne in (
        LigneEcriture.objects.filter(compte__nature=nature)
        .values("compte__affilie_id")
        .annotate(d=Sum("montant", filter=Q(sens="debit")), c=Sum("montant", filter=Q(sens="credit")))
    ):
        resultat[ligne["compte__affilie_id"]] = (ligne["c"] or 0) - (ligne["d"] or 0)
    return resultat


def controler(r, *, maintenant=None, sans_borne=False):
    maintenant = maintenant or timezone.now()
    # Lecture seule : jamais de création de ligne (le rapprochement s'exécute dans une transaction READ ONLY).
    p = ParametresRetrait.objects.filter(pk=1).first() or ParametresRetrait()
    from commissions.rapprochement import limite_rapprochement

    limite = limite_rapprochement() * 20  # contrôles agrégés : bien moins coûteux que ceux par commission
    if not sans_borne and DemandeRetrait.objects.count() > limite:
        r.ajouter(
            "critique",
            "rapprochement_incomplet",
            f"plus de {limite} retraits : les contrôles par retrait ne sont pas exécutés (traiter par lots)",
        )
        return
    demandes = list(
        DemandeRetrait.objects.all().values(
            "pk",
            "reference",
            "affilie_id",
            "statut",
            "montant_brut",
            "frais",
            "montant_net",
            "devise",
            "reference_fournisseur",
            "cree_le",
        )
    )

    # Succès tardifs régularisés (R-70) : incident clos par une résolution « régularisé » (quatre yeux).
    regularises = set(
        IncidentRetrait.objects.filter(issue_proposee="regularise", clos_le__isnull=False).values_list(
            "demande__reference", flat=True
        )
    )
    par_reference = {d["reference"]: d for d in demandes}

    # 1. Conservation : réserve du ledger = Σ des demandes à fonds réservés, par affilié.
    r.controles += 1
    attendu = {}
    for d in demandes:
        if d["statut"] in ETATS_FONDS_RESERVES:
            attendu[d["affilie_id"]] = attendu.get(d["affilie_id"], 0) + d["montant_brut"]
    reel = _soldes_par_affilie(NatureCompte.RESERVE)
    for affilie_id in sorted(set(attendu) | {k for k, v in reel.items() if v}):
        if attendu.get(affilie_id, 0) != reel.get(affilie_id, 0):
            r.ajouter(
                "critique",
                "reserve_discordante",
                f"affilié {affilie_id} : ledger {reel.get(affilie_id, 0)} ≠ demandes {attendu.get(affilie_id, 0)} XAF",
                str(affilie_id),
            )

    # 2. Versé et frais : Σ nets et Σ frais des retraits réussis.
    r.controles += 1
    verse_attendu, frais_attendus = {}, 0
    for d in demandes:
        if d["statut"] == "reussi" or (d["statut"] == "echec" and d["reference"] in regularises):
            verse_attendu[d["affilie_id"]] = verse_attendu.get(d["affilie_id"], 0) + d["montant_net"]
            frais_attendus += d["frais"]
    verse_reel = _soldes_par_affilie(NatureCompte.VERSE)
    for affilie_id in sorted(set(verse_attendu) | {k for k, v in verse_reel.items() if v}):
        if verse_attendu.get(affilie_id, 0) != verse_reel.get(affilie_id, 0):
            r.ajouter(
                "critique",
                "verse_discordant",
                f"affilié {affilie_id} : ledger {verse_reel.get(affilie_id, 0)} "
                f"≠ réussis {verse_attendu.get(affilie_id, 0)} XAF",
                str(affilie_id),
            )
    frais_reels = sum(_soldes_par_affilie_globale(NatureCompte.FRAIS).values())
    if frais_reels != frais_attendus:
        r.ajouter("critique", "frais_discordants", f"ledger {frais_reels} ≠ retraits réussis {frais_attendus} XAF")

    # 3. Écritures de retrait ↔ demandes ↔ états.
    r.controles += 1
    par_ref = {}
    for e in Ecriture.objects.exclude(retrait_ref="").values("retrait_ref", "type").annotate(n=Count("id")):
        par_ref.setdefault(e["retrait_ref"], {})[e["type"]] = e["n"]
    refs = {d["reference"]: d for d in demandes}
    for ref in par_ref:
        if ref not in refs:
            r.ajouter("critique", "ecriture_retrait_orpheline", "écriture de retrait sans demande", ref)
    for ref, d in refs.items():
        types = par_ref.get(ref, {})
        if types.get("ret_reserve", 0) != 1:
            r.ajouter("critique", "reserve_absente", "demande sans écriture de réservation unique", ref)
        libere = types.get("ret_libere", 0)
        regle = types.get("ret_regle", 0)
        if (d["statut"] in ("echec", "rejete", "annule")) != (libere == 1) or libere > 1:
            r.ajouter("critique", "liberation_discordante", f"état {d['statut']} ≠ libérations {libere}", ref)
        if (d["statut"] == "reussi") != (regle == 1) or regle > 1:
            r.ajouter("critique", "reglement_discordant", f"état {d['statut']} ≠ règlements {regle}", ref)
        regul = types.get("ret_regularise", 0)
        if (ref in regularises and d["statut"] == "echec") != (regul == 1) or regul > 1:
            r.ajouter("critique", "regularisation_discordante", f"régularisations {regul} ≠ décision enregistrée", ref)

    # 3 bis. Contenu de chaque écriture de retrait : comptes de l'affilié de la demande et montants exacts.
    r.controles += 1
    reel = {}
    for ligne in (
        LigneEcriture.objects.exclude(ecriture__retrait_ref="")
        .values("ecriture__retrait_ref", "ecriture__type", "compte__nature", "compte__affilie_id", "sens")
        .annotate(t=Sum("montant"))
    ):
        cle = (
            ligne["ecriture__retrait_ref"],
            ligne["ecriture__type"],
            ligne["compte__nature"],
            ligne["compte__affilie_id"],
            ligne["sens"],
        )
        reel[cle] = ligne["t"]
    attendu_lignes = {}
    for ref in regularises:  # écriture de régularisation : disponible + créance = brut ; versé et frais exacts
        d = par_reference.get(ref)
        if d is None:
            continue
        a = d["affilie_id"]
        debits = sum(reel.pop((ref, "ret_regularise", nature, a, "debit"), 0) for nature in ("disponible", "creance"))
        if debits != d["montant_brut"]:
            r.ajouter("critique", "regularisation_incoherente", f"débits {debits} ≠ brut {d['montant_brut']} XAF", ref)
        attendu_lignes[(ref, "ret_regularise", "verse", a, "credit")] = d["montant_net"]
        if d["frais"]:
            attendu_lignes[(ref, "ret_regularise", "frais", None, "credit")] = d["frais"]
    for ref, d in refs.items():
        a, brut = d["affilie_id"], d["montant_brut"]
        attendu_lignes[(ref, "ret_reserve", "disponible", a, "debit")] = brut
        attendu_lignes[(ref, "ret_reserve", "reserve", a, "credit")] = brut
        if d["statut"] in ("echec", "rejete", "annule"):
            attendu_lignes[(ref, "ret_libere", "reserve", a, "debit")] = brut
            attendu_lignes[(ref, "ret_libere", "disponible", a, "credit")] = brut
        if d["statut"] == "reussi":
            attendu_lignes[(ref, "ret_regle", "reserve", a, "debit")] = brut
            attendu_lignes[(ref, "ret_regle", "verse", a, "credit")] = d["montant_net"]
            if d["frais"]:
                attendu_lignes[(ref, "ret_regle", "frais", None, "credit")] = d["frais"]
    for cle in sorted(set(reel) | set(attendu_lignes), key=str):
        if reel.get(cle) != attendu_lignes.get(cle):
            r.ajouter(
                "critique",
                "ecriture_retrait_incoherente",
                f"{cle[1]} {cle[4]} {cle[2]} (affilié {cle[3]}) : {reel.get(cle)} ≠ attendu {attendu_lignes.get(cle)}",
                cle[0],
            )

    # 4. Doublons de référence prestataire et émissions multiples (jamais deux sorties pour un retrait).
    r.controles += 1
    vus = {}
    for d in demandes:
        if d["reference_fournisseur"]:
            vus.setdefault(d["reference_fournisseur"], []).append(d["reference"])
    for ref_f, liste in vus.items():
        if len(liste) > 1:
            r.ajouter("critique", "reference_prestataire_dupliquee", f"{ref_f} : {len(liste)} retraits", ref_f)
    for op in PayoutSimule.objects.filter(emissions__gt=1).values("reference_marchande"):
        r.ajouter("critique", "emission_multiple", "même référence émise plusieurs fois", op["reference_marchande"])

    # 5. Relevé du prestataire simulé ↔ demandes : états, montants, devises, opérations manquantes.
    r.controles += 1
    ops = {
        o["reference_marchande"]: o
        for o in PayoutSimule.objects.values("reference_marchande", "statut", "montant", "montant_rapporte", "devise")
    }
    for t in TentativeVirement.objects.exclude(etat=EtatTentative.REFUSEE).select_related("demande"):
        d, op = t.demande, ops.get(t.cle)
        if op is None:
            if d.statut in ("reussi", "en_attente"):
                r.ajouter(
                    "critique", "operation_inconnue", f"{d.statut} sans opération chez le prestataire", d.reference
                )
            continue
        if d.statut == "reussi":
            if op["statut"] != "success":
                r.ajouter("critique", "succes_non_confirme", f"réussi ≠ prestataire {op['statut']}", d.reference)
            if op["montant_rapporte"] != d.montant_net or op["devise"] != d.devise:
                r.ajouter(
                    "critique",
                    "ecart_montant_prestataire",
                    f"{op['montant_rapporte']} ≠ {d.montant_net} XAF",
                    d.reference,
                )
        elif d.statut == "echec" and d.reference in regularises:
            # succès tardif déjà régularisé : le relevé du prestataire doit TOUJOURS le confirmer (pas d'inversion)
            if op["statut"] != "success" or op["montant_rapporte"] != d.montant_net or op["devise"] != d.devise:
                r.ajouter(
                    "critique",
                    "regularisation_non_confirmee",
                    f"prestataire « {op['statut']} », {op['montant_rapporte']} {op['devise']} ≠ {d.montant_net} XAF",
                    d.reference,
                )
        elif op["statut"] == "success" and d.statut in ("echec", "rejete", "annule"):
            # fonds libérés alors que le prestataire a payé : double sortie possible, à instruire sans délai
            r.ajouter(
                "critique", "succes_sur_retrait_libere", f"prestataire « success », retrait {d.statut}", d.reference
            )
        elif op["statut"] == "success" and d.statut not in ("reussi",):
            r.ajouter("avertissement", "succes_a_traiter", f"prestataire « success », retrait {d.statut}", d.reference)
        elif op["statut"] == "failed" and d.statut in ("en_attente", "incertain"):
            r.ajouter("avertissement", "echec_a_traiter", f"prestataire « failed », retrait {d.statut}", d.reference)

    # 6. Réserves bloquées, émissions orphelines, incidents ouverts (avertissements à instruire).
    r.controles += 1
    seuil = maintenant - timedelta(days=p.jours_reserve_ancienne)
    for d in demandes:
        if d["statut"] in ETATS_FONDS_RESERVES and d["cree_le"] < seuil:
            r.ajouter(
                "avertissement",
                "reserve_ancienne",
                f"{d['statut']} depuis plus de {p.jours_reserve_ancienne} j",
                d["reference"],
            )
        if d["statut"] == "incertain":
            r.ajouter("avertissement", "issue_incertaine", "fonds conservés, investigation requise", d["reference"])
    limite = maintenant - timedelta(minutes=p.delai_incertitude_minutes)
    for t in TentativeVirement.objects.filter(etat=EtatTentative.EN_COURS, cree_le__lt=limite).select_related(
        "demande"
    ):
        r.ajouter("avertissement", "emission_orpheline", "émission sans réponse enregistrée", t.demande.reference)
    for i in IncidentRetrait.objects.filter(clos_le__isnull=True).select_related("demande")[:50]:
        r.ajouter(
            "avertissement", "incident_ouvert", f"{i.get_type_display()}", i.demande.reference if i.demande else ""
        )


def _soldes_par_affilie_globale(nature):
    """Comptes globaux (frais) : {compte_id: solde créditeur}."""
    resultat = {}
    for ligne in (
        LigneEcriture.objects.filter(compte__nature=nature)
        .values("compte_id")
        .annotate(d=Sum("montant", filter=Q(sens="debit")), c=Sum("montant", filter=Q(sens="credit")))
    ):
        resultat[ligne["compte_id"]] = (ligne["c"] or 0) - (ligne["d"] or 0)
    return resultat
