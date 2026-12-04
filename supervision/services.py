"""Mesures réelles de l'état de la plateforme (D14). Chaque contrôle est exécuté à la demande ; un contrôle qui ne
peut pas être réalisé est affiché « inconnu », jamais « ok »."""

import shutil
import time
from datetime import timedelta

from django.conf import settings
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

from .models import PassageTache, SauvegardeDeclaree

SEUIL_BATTEMENT = timedelta(minutes=5)  # la boucle passe toutes les 30 s ; au-delà de 5 minutes, elle est à l'arrêt
SEUIL_SAUVEGARDE = timedelta(hours=36)
LIBELLE_RESA = "Expiration des réservations"


def _controle(cle, libelle, etat, detail=""):
    return {"cle": cle, "libelle": libelle, "etat": etat, "detail": detail}  # etat : ok | alerte | inconnu


def base_de_donnees():
    debut = time.perf_counter()
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        ms = round((time.perf_counter() - debut) * 1000, 1)
        return _controle("db", "Base de données", "ok" if ms < 500 else "alerte", f"répond en {ms} ms")
    except Exception as exc:  # noqa: BLE001
        return _controle("db", "Base de données", "alerte", type(exc).__name__)


def migrations():
    try:
        plan = MigrationExecutor(connection).migration_plan(MigrationExecutor(connection).loader.graph.leaf_nodes())
        return _controle(
            "migrations",
            "Migrations",
            "ok" if not plan else "alerte",
            "à jour" if not plan else f"{len(plan)} en attente",
        )
    except Exception as exc:  # noqa: BLE001
        return _controle("migrations", "Migrations", "inconnu", type(exc).__name__)


def taches(maintenant=None):
    maintenant = maintenant or timezone.now()
    dernier = PassageTache.objects.first()
    if dernier is None:
        return _controle("taches", "Tâches de fond", "inconnu", "aucun passage enregistré")
    age = maintenant - dernier.cree_le
    if age > SEUIL_BATTEMENT:
        return _controle(
            "taches", "Tâches de fond", "alerte", f"dernier passage il y a {int(age.total_seconds() // 60)} min"
        )
    return _controle(
        "taches",
        "Tâches de fond",
        "ok" if dernier.ok else "alerte",
        "dernier passage réussi" if dernier.ok else "dernier passage en échec",
    )


def messages_sortants():
    from operations.models import OutboxMessage, StatutMessage

    echecs = OutboxMessage.objects.filter(statut=StatutMessage.ECHEC).count()
    attente = OutboxMessage.objects.filter(statut=StatutMessage.EN_ATTENTE).count()
    return _controle(
        "outbox",
        "Messages sortants",
        "alerte" if echecs else "ok",
        f"{attente} en attente, {echecs} en échec définitif",
    )


def stockage():
    controles = []
    for cle, chemin in (
        ("media", settings.NEVARYS_MEDIA_ROOT),
        ("pieces", settings.NEVARYS_PIECES_ROOT),
        ("rapports", settings.NEVARYS_RAPPORTS_ROOT),
        ("videos", settings.NEVARYS_VIDEOS_ROOT),
    ):
        existe = chemin.exists()
        controles.append(
            _controle(
                f"dossier-{cle}",
                f"Dossier {cle}",
                "ok" if existe else "inconnu",
                "présent" if existe else "pas encore créé (aucun fichier)",
            )
        )
    try:
        usage = shutil.disk_usage(settings.BASE_DIR)
        libre = round(usage.free * 100 / usage.total)
        controles.append(
            _controle(
                "disque",
                "Espace disque",
                "ok" if libre >= 15 else "alerte",
                f"{libre} % libre ({usage.free // 2**30} Go)",
            )
        )
    except OSError as exc:
        controles.append(_controle("disque", "Espace disque", "inconnu", type(exc).__name__))
    return controles


def integrations_externes():
    from entreprise.diagnostic import integrations

    return [
        _controle(i["cle"], i["nom"], "ok" if i["actif"] else "inconnu", f"{i['mode']} — {i['note']}")
        for i in integrations()
    ]


def sauvegardes(maintenant=None):
    maintenant = maintenant or timezone.now()
    derniere = SauvegardeDeclaree.objects.first()
    if derniere is None:
        return _controle("sauvegarde", "Sauvegardes", "alerte", "aucune sauvegarde déclarée")
    age = maintenant - derniere.effectuee_le
    if age > SEUIL_SAUVEGARDE:
        return _controle("sauvegarde", "Sauvegardes", "alerte", f"dernière sauvegarde déclarée il y a {age.days} j")
    return _controle(
        "sauvegarde",
        "Sauvegardes",
        "ok",
        "dernière sauvegarde déclarée récente" + ("" if derniere.restauration_testee else " ; restauration non testée"),
    )


def reservations(maintenant=None):
    """R-37 : l'expiration des demandes rend le stock détenu. Un retard signifie du stock bloqué à tort."""
    try:
        from reservations import securite
        from reservations import services as resa

        if (
            not resa.ParametresReservation.courant().mode_actif
            and not resa.DemandeReservation.objects.filter(etat__in=resa.ETATS_ACTIFS).exists()
        ):
            return _controle("reservations", LIBELLE_RESA, "ok", "parcours désactivé, aucune détention")
        retard = resa.retard_expiration(maintenant)
        seuil = settings.NEVARYS_RESA_ALERTE_RETARD_SECONDES
        if not securite.configuration_complete():
            return _controle("reservations", LIBELLE_RESA, "alerte", "clé HMAC dédiée absente")
        if retard > seuil:
            return _controle("reservations", LIBELLE_RESA, "alerte", f"détention échue depuis {retard} s")
        return _controle("reservations", LIBELLE_RESA, "ok", "à jour")
    except Exception as exc:  # noqa: BLE001
        return _controle("reservations", LIBELLE_RESA, "inconnu", type(exc).__name__)


def etat_global():
    controles = [
        base_de_donnees(),
        migrations(),
        taches(),
        messages_sortants(),
        reservations(),
        sauvegardes(),
    ] + stockage()
    return {
        "controles": controles,
        "integrations": integrations_externes(),
        "alertes": sum(c["etat"] == "alerte" for c in controles),
    }


def enregistrer_passage(ok, duree_s, bilan, erreur=""):
    """Appelé par la boucle de tâches. Ne doit jamais interrompre la boucle."""
    try:
        PassageTache.objects.create(
            ok=ok,
            duree_ms=int(duree_s * 1000),
            bilan={k: v for k, v in (bilan or {}).items() if isinstance(v, int | float | str)},
            erreur=erreur[:200],
        )
        ancien = PassageTache.objects.order_by("-cree_le").values_list("pk", flat=True)[2000:2001]
        if ancien:
            PassageTache.objects.filter(pk__lte=ancien[0]).delete()
    except Exception:  # noqa: BLE001, S110
        pass
