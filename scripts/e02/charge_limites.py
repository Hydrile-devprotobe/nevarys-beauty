"""E02-A A02 — charge synthétique BORNÉE du limiteur, multi-processus, sur une base PostgreSQL jetable.

Usage : DATABASE_URL=… DJANGO_SETTINGS_MODULE=nevarys.settings.test python scripts/e02/charge_limites.py
        [--processus 8] [--duree 5] [--lignes 25000] [--json sortie.json]
Crée puis supprime sa propre base (charge_<pid>) : aucune donnée existante n'est touchée. Aucun appel réseau externe.
Crée puis supprime sa propre base (charge_<pid>) : aucune donnée existante n’est touchée. Aucun appel réseau externe.
de verrou observées. Durée totale d'environ une minute.
"""

import argparse
import json
import multiprocessing as mp
import os
import sys
import time
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
FENETRE = timedelta(minutes=10)


def preparer(nom_base):
    import django
    from django.conf import settings

    settings.DATABASES["default"]["NAME"] = nom_base
    django.setup()


def travailleur(nom_base, scenario, n, duree, depart, sortie):
    preparer(nom_base)
    from customers import services as s

    s.consommer("chauffe", f"{scenario}{n}", None, FENETRE)
    depart.wait()
    latences, admis, refus, erreurs, i, fin = [], 0, 0, 0, 0, time.perf_counter() + duree
    while time.perf_counter() < fin:
        i += 1
        valeur, maximum = {
            "connues": (f"c{(n * 7919 + i) % 5000}", None),
            "nouvelles": (f"n{n}-{i}", None),
            "refusees": ("cible-unique", 5),
            "meme_ligne": ("chaude", None),
        }[scenario]
        t = time.perf_counter()
        try:
            decision = s.consommer(scenario, valeur, maximum, FENETRE)
            admis, refus = admis + decision.autorise, refus + (not decision.autorise)
        except s.LimiteIndisponible:
            erreurs += 1
        latences.append((time.perf_counter() - t) * 1000)
    sortie.put((latences, admis, refus, erreurs))


def centile(valeurs, p):
    return round(valeurs[min(len(valeurs) - 1, int(len(valeurs) * p))], 2)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--processus", type=int, default=8)
    a.add_argument("--duree", type=float, default=5)
    a.add_argument("--lignes", type=int, default=25000)
    a.add_argument("--json")
    o = a.parse_args()
    import django
    from django.conf import settings
    from django.core.management import call_command
    from django.db import connection
    from django.utils import timezone

    nom = f"charge_{os.getpid()}"
    django.setup()
    with connection.cursor() as c:
        c.execute(f'CREATE DATABASE "{nom}"')
    connection.close()
    settings.DATABASES["default"]["NAME"] = connection.settings_dict["NAME"] = nom
    bilan = {"processus": o.processus, "duree_s": o.duree, "lignes_initiales": o.lignes, "scenarios": {}}
    try:
        call_command("migrate", "customers", verbosity=0, interactive=False)
        from customers import services as s
        from customers.models import LimiteClient

        def cle(portee, valeur):
            return s._cles_de_lecture(portee, valeur)[0]

        maintenant = timezone.now()
        LimiteClient.objects.bulk_create(
            [LimiteClient(cle=cle("connues", f"c{i}"), debut=maintenant, compteur=1) for i in range(o.lignes)],
            batch_size=2000,
        )
        LimiteClient.objects.filter(cle=s.CLE_BUDGET).update(compteur=o.lignes)
        with connection.cursor() as c:
            c.execute("SELECT version()")
            bilan["postgresql"] = c.fetchone()[0].split(" on ")[0]
        ctx = mp.get_context("spawn")
        for scenario in ("connues", "nouvelles", "meme_ligne", "refusees"):
            depart, sortie = ctx.Event(), ctx.Queue()
            with connection.cursor() as c:
                c.execute("SELECT pg_current_wal_lsn()")
                lsn = c.fetchone()[0]
            fils = [
                ctx.Process(target=travailleur, args=(nom, scenario, n, o.duree, depart, sortie))
                for n in range(o.processus)
            ]
            for f in fils:
                f.start()
            time.sleep(2.5)  # imports et connexions terminés avant le départ commun
            depart.set()
            attentes = 0
            for _ in range(int(o.duree / 0.25)):
                time.sleep(0.25)
                with connection.cursor() as c:
                    c.execute(
                        "SELECT count(*) FROM pg_stat_activity"
                        " WHERE datname = current_database() AND wait_event_type = 'Lock'"
                    )
                    attentes = max(attentes, c.fetchone()[0])
            res = [sortie.get(timeout=60) for _ in fils]
            for f in fils:
                f.join(30)
            lat = sorted(x for r in res for x in r[0])
            with connection.cursor() as c:
                c.execute("SELECT pg_wal_lsn_diff(pg_current_wal_lsn(), %s)", [lsn])
                wal = int(c.fetchone()[0])
            bilan["scenarios"][scenario] = {
                "operations": len(lat),
                "debit_par_s": round(len(lat) / o.duree),
                "p50_ms": centile(lat, 0.5),
                "p95_ms": centile(lat, 0.95),
                "p99_ms": centile(lat, 0.99),
                "admises": sum(r[1] for r in res),
                "refusees": sum(r[2] for r in res),
                "indisponibles": sum(r[3] for r in res),
                "wal_octets_par_operation": round(wal / max(1, len(lat))),
                "attentes_verrou_max": attentes,
            }
        reelles = LimiteClient.objects.exclude(cle__startswith=s.PREFIXE_CONFIG).count()
        bilan["budget_exact"] = reelles == LimiteClient.objects.get(cle=s.CLE_BUDGET).compteur
        with connection.cursor() as c:
            c.execute("SELECT pg_total_relation_size('customers_limiteclient')")
            bilan["taille_table_et_index_octets"] = c.fetchone()[0]
        bilan["identites"] = reelles
        LimiteClient.objects.exclude(cle__startswith=s.PREFIXE_CONFIG).update(debut=maintenant - timedelta(days=1))
        t = time.perf_counter()
        bilan["purge_lignes"] = s.purger_limites(timezone.now())
        bilan["purge_s"] = round(time.perf_counter() - t, 2)
    finally:
        connection.close()
        settings.DATABASES["default"]["NAME"] = connection.settings_dict["NAME"] = "postgres"
        with connection.cursor() as c:
            c.execute(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)')
    texte = json.dumps(bilan, indent=2, ensure_ascii=False)
    if o.json:
        with open(o.json, "w", encoding="utf-8") as f:
            f.write(texte + "\n")
    print(texte)
    return 0 if bilan["budget_exact"] else 1


if __name__ == "__main__":
    sys.exit(main())
