"""E02-L : rapprochement mesuré sur un volume fictif et concurrence financière (base de test jetable).

Usage : DATABASE_URL=… NEVARYS_TEST_DB=test_mesure DJANGO_SETTINGS_MODULE=nevarys.settings.test \\
        python scripts/e02/mesure_financiere.py [--commandes 400] [--fils 12] [--json sortie.json]

Crée la base de test désignée puis la détruit : aucune donnée existante n'est lue ni modifiée, aucun appel réseau.
Les durées dépendent de la machine : ce sont des mesures locales, pas des objectifs de production.
"""

import argparse
import json
import os
import sys
import threading
import time
from collections import Counter
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def chrono(fonction):
    debut = time.perf_counter()
    valeur = fonction()
    return valeur, round(time.perf_counter() - debut, 3)


def en_parallele(taches, fils):
    """Exécute les tâches sur `fils` connexions ; retourne (issues par type, durée)."""
    from django.db import connection

    file, verrou, issues = list(taches), threading.Lock(), Counter()

    def travailler():
        try:
            while True:
                with verrou:
                    if not file:
                        return
                    tache = file.pop()
                try:
                    tache()
                    issues["ok"] += 1
                except Exception as exc:  # noqa: BLE001 — chaque refus est compté par type
                    texte = str(exc).lower()
                    issues["interblocage" if "deadlock" in texte else type(exc).__name__] += 1
        finally:
            connection.close()

    def lancer():
        ouvriers = [threading.Thread(target=travailler) for _ in range(fils)]
        for o in ouvriers:
            o.start()
        for o in ouvriers:
            o.join()

    _, duree = chrono(lancer)
    return dict(issues), duree


def interblocages_base():
    from django.db import connection

    with connection.cursor() as c:
        c.execute("SELECT pg_stat_force_next_flush()")
        c.execute("SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()")
        return c.fetchone()[0]


def mesurer(n, fils):
    from types import SimpleNamespace

    from django.utils import timezone

    from commissions import rapprochement
    from commissions import services as ledger
    from commissions.tests.outils import socle, vente
    from payments import services as paiements
    from payments.fournisseurs import simule
    from payments.models import ModeRemboursement, PaiementSimule, StatutTentative, TentativePaiement
    from payments.tests.outils import passer_commande
    from retraits import services as retraits
    from retraits.tests.outils import beneficiaire_verifie
    from storefront import invariants

    contexte = SimpleNamespace()
    socle(contexte)
    from catalog.models import Variante

    Variante.objects.update(stock_physique=n * 4)
    direction = contexte.e["direction"]
    mesures = {"commandes": n, "fils": fils}

    commandes = [passer_commande(contexte.marche, telephone=f"+23769{i:07d}") for i in range(n)]
    moitie, reste = commandes[: n // 2], commandes[n // 2 :]
    PaiementSimule.objects.filter(reference_marchande__in=[t.reference_marchande for _c, t in moitie]).update(
        statut="complete"
    )

    def notifier(tentative, identifiant):
        paiement = PaiementSimule.objects.get(reference_marchande=tentative.reference_marchande)
        corps, signature = simule.notification(paiement, "payment.complete", identifiant)
        return lambda: paiements.traiter_notification("simule", corps, {"X-Notch-Signature": signature})

    # Chaque paiement : deux notifications identiques et une distincte, toutes simultanées.
    # Les numéros finissant par 0009 simulent un délai avant création : aucun paiement à notifier pour eux.
    connus = set(PaiementSimule.objects.values_list("reference_marchande", flat=True))
    mesures["paiements_sans_creation"] = n - len(connus)
    taches = [
        notifier(t, i)
        for _c, t in moitie
        if t.reference_marchande in connus
        for i in (f"a-{t.pk}", f"a-{t.pk}", f"b-{t.pk}")
    ]
    avant = interblocages_base()
    mesures["notifications_simultanees"] = dict(zip(("issues", "duree_s"), en_parallele(taches, fils), strict=True))
    mesures["paiements_confirmes"] = TentativePaiement.objects.filter(statut=StatutTentative.REUSSIE).count()

    bilan, duree = chrono(lambda: paiements.reconcilier(timezone.now() + timedelta(minutes=2)))
    mesures["rapprochement_paiements"] = {"candidates": len(reste), "bilan": bilan, "duree_s": duree}

    # Double saisie simultanée de chaque remboursement, et deux montants qui dépassent ensemble le total.
    taches = []
    for commande, _t in moitie[:50]:
        for preuve, montant in (("P1", 1000), ("P1", 1000), ("P2", commande.total), ("P3", commande.total)):
            taches.append(
                lambda c=commande, p=preuve, m=montant: paiements.rembourser(
                    c, direction, m, "mesure", mode=ModeRemboursement.MANUEL, preuve=f"{p}-{c.pk}"
                )
            )
    mesures["remboursements_simultanes"] = dict(zip(("issues", "duree_s"), en_parallele(taches, fils), strict=True))

    ecarts, duree = chrono(invariants.controler)
    mesures["controle_invariants"] = {"ecarts": len(ecarts), "duree_s": duree}

    # Ledger : commissions sur des ventes fictives, puis retraits simultanés sur le même solde.
    ventes = [vente(contexte.marche, contexte.zone, contexte.a1)[0] for _ in range(n)]
    _, duree = chrono(lambda: [ledger.traiter_commande(c.pk) for c in ventes])
    mesures["commissions_creees"] = {"ventes": n, "duree_s": duree}
    _, duree = chrono(
        lambda: [ledger.traiter_commande(c.pk, maintenant=timezone.now() + timedelta(days=30)) for c in ventes]
    )
    mesures["commissions_validees"] = {"duree_s": duree}

    from retraits.models import ParametresRetrait

    p = ParametresRetrait.courants()
    p.actif = True
    p.save()
    from affiliation.models import Affilie

    Affilie.objects.filter(pk=contexte.a1.pk).update(email_verifie_le=timezone.now())
    beneficiaire_verifie(contexte.a1)
    disponible = retraits.soldes(contexte.a1)["disponible"]
    montant = min(200000, max(2000, disponible // 3))
    taches = [lambda i=i: retraits.demander_retrait(contexte.a1.pk, montant, f"m-{i}") for i in range(fils * 4)]
    mesures["retraits_simultanes"] = dict(zip(("issues", "duree_s"), en_parallele(taches, fils), strict=True))
    soldes = retraits.soldes(contexte.a1)
    mesures["solde_retraits"] = {"disponible_initial": disponible, "montant_demande": montant, **soldes}

    resultat, duree = chrono(rapprochement.rapprocher_par_lots)
    mesures["rapprochement_ledger"] = {
        "controles": resultat.controles,
        "critiques": len(resultat.critiques),
        "duree_s": duree,
    }
    mesures["interblocages_postgresql"] = interblocages_base() - avant
    return mesures


def main():
    analyse = argparse.ArgumentParser(description=__doc__)
    analyse.add_argument("--commandes", type=int, default=400)
    analyse.add_argument("--fils", type=int, default=12)
    analyse.add_argument("--json")
    options = analyse.parse_args()

    import django

    django.setup()
    from django.db import connections
    from django.test.utils import setup_databases, setup_test_environment, teardown_databases

    setup_test_environment()
    bases = setup_databases(verbosity=0, interactive=False, aliases=["default"])
    try:
        mesures = mesurer(options.commandes, options.fils)
    finally:
        connections.close_all()
        teardown_databases(bases, verbosity=0)
    texte = json.dumps(mesures, ensure_ascii=False, indent=2, default=str)
    print(texte)
    if options.json:
        with open(options.json, "w", encoding="utf-8") as fichier:
            fichier.write(texte + "\n")
    anomalies = (
        mesures["interblocages_postgresql"]
        + mesures["controle_invariants"]["ecarts"]
        + mesures["rapprochement_ledger"]["critiques"]
    )
    raise SystemExit(1 if anomalies else 0)


if __name__ == "__main__":
    main()
