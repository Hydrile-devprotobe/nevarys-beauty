"""Contenus (D11) : publication contrôlée (droits vérifiés, visuel publiable, vidéo valide), planification,
archivage, vidéos hébergées par NÉVARYS, comptage des vues, statistiques."""

import uuid

from django.conf import settings
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _

from operations.models import AuditEvent, journaliser

from .models import Contenu, StatutContenu, TypeContenu


class ContenuRefuse(Exception):
    pass


def slug_unique(titre):
    base = slugify(titre)[:120] or "contenu"
    slug, n = base, 2
    while Contenu.objects.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


def controles(contenu):
    """Ce qui manque pour publier (liste de phrases ; vide : publiable)."""
    manques = []
    if not contenu.titre.strip():
        manques.append(_("titre"))
    if contenu.type != TypeContenu.VIDEO and len(contenu.corps.strip()) < 50:
        manques.append(_("texte (50 caractères au moins)"))
    if contenu.type != TypeContenu.PAGE and not contenu.chapo.strip():
        manques.append(_("chapeau"))
    if not contenu.droits_verifies or not contenu.droits_note.strip():
        manques.append(_("droits vérifiés et leur origine"))
    if contenu.visuel_id and not contenu.visuel.publiable:
        manques.append(_("visuel publiable (texte alternatif, droits)"))
    if contenu.type == TypeContenu.VIDEO and not (
        contenu.video_cle and (settings.NEVARYS_VIDEOS_ROOT / contenu.video_cle).exists()
    ):
        manques.append(_("fichier vidéo"))
    return manques


@transaction.atomic
def publier(contenu, utilisateur, quand=None):
    contenu = Contenu.objects.select_for_update(of=("self",)).select_related("visuel").get(pk=contenu.pk)
    manques = controles(contenu)
    if manques:
        raise ContenuRefuse(_("Publication impossible. Manque : %(m)s.") % {"m": ", ".join(str(m) for m in manques)})
    maintenant = timezone.now()
    quand = quand or maintenant
    contenu.publie_le = quand
    contenu.statut = StatutContenu.PUBLIE if quand <= maintenant else StatutContenu.PLANIFIE
    contenu.save()
    journaliser(AuditEvent.Action.CONTENU, acteur=utilisateur, cible=contenu, evenement=contenu.statut)
    return contenu


def depublier(contenu, utilisateur, archiver=False):
    contenu.statut = StatutContenu.ARCHIVE if archiver else StatutContenu.BROUILLON
    contenu.save(update_fields=["statut", "maj_le"])
    journaliser(
        AuditEvent.Action.CONTENU, acteur=utilisateur, cible=contenu, evenement="archive" if archiver else "depublie"
    )


def visibles(type_=None):
    qs = Contenu.objects.filter(
        statut__in=[StatutContenu.PUBLIE, StatutContenu.PLANIFIE], publie_le__lte=timezone.now()
    )
    if type_:
        qs = qs.filter(type=type_)
    return qs


def compter_vue(request, contenu):
    """Une vue par session et par contenu (les rechargements ne gonflent pas les statistiques)."""
    vues = request.session.get("contenus_vus", [])
    if contenu.pk in vues:
        return
    Contenu.objects.filter(pk=contenu.pk).update(vues=F("vues") + 1)
    request.session["contenus_vus"] = (vues + [contenu.pk])[-200:]


def statistiques():
    total = Contenu.objects.aggregate(t=Sum("vues"))["t"] or 0
    par_type = {t: Contenu.objects.filter(type=t).aggregate(v=Sum("vues"))["v"] or 0 for t in TypeContenu.values}
    return {
        "total_vues": total,
        "par_type": [(TypeContenu(t).label, v) for t, v in par_type.items()],
        "top": list(visibles().order_by("-vues")[:10]),
        "publies": visibles().count(),
        "brouillons": Contenu.objects.filter(statut=StatutContenu.BROUILLON).count(),
        "planifies": Contenu.objects.filter(statut=StatutContenu.PLANIFIE, publie_le__gt=timezone.now()).count(),
    }


# --- Vidéos hébergées par NÉVARYS ------------------------------------------------------------------------------------


def enregistrer_video(contenu, fichier):
    """Valide (taille, signature MP4/WebM) puis écrit sous un nom opaque. L'ancien fichier est supprimé."""
    if fichier.size > settings.NEVARYS_VIDEO_MAX_OCTETS:
        raise ContenuRefuse(_("Vidéo trop lourde : 80 Mo au maximum."))
    debut = fichier.read(16)
    fichier.seek(0)
    if debut[4:8] == b"ftyp":
        type_ = "video/mp4"
    elif debut.startswith(b"\x1aE\xdf\xa3"):
        type_ = "video/webm"
    else:
        raise ContenuRefuse(_("Format refusé : MP4 ou WebM uniquement."))
    racine = settings.NEVARYS_VIDEOS_ROOT
    racine.mkdir(parents=True, exist_ok=True)
    cle = uuid.uuid4().hex
    with open(racine / cle, "wb") as sortie:
        for morceau in fichier.chunks():
            sortie.write(morceau)
    ancienne = contenu.video_cle
    contenu.video_cle, contenu.video_type, contenu.video_taille = cle, type_, fichier.size
    contenu.save(update_fields=["video_cle", "video_type", "video_taille", "maj_le"])
    if ancienne:
        (racine / ancienne).unlink(missing_ok=True)
