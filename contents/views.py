"""BEAUTY — conseils et tutoriels (B108, B109, B110), FAQ (B106), À propos (B111)."""

import re
from itertools import groupby

from django.conf import settings
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET

from core.pages import contexte_page

from . import services
from .models import CategorieFAQ, Contenu, QuestionFAQ, TypeContenu


@require_GET
def liste(request):
    type_ = request.GET.get("type", "")
    qs = services.visibles().exclude(type=TypeContenu.PAGE).select_related("visuel")
    if type_ in (TypeContenu.ARTICLE, TypeContenu.TUTORIEL, TypeContenu.VIDEO):
        qs = qs.filter(type=type_)
    else:
        type_ = ""
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    return render(
        request,
        "contents/liste.html",
        {
            **contexte_page(request),
            "page": page,
            "type": type_,
            "types": TypeContenu.choices[:3],
            "titre_page": _("Conseils et tutoriels"),
        },
    )


@require_GET
def detail(request, slug):
    contenu = get_object_or_404(Contenu.objects.select_related("visuel"), slug=slug)
    if not contenu.visible:
        raise Http404
    services.compter_vue(request, contenu)
    voisins = services.visibles().exclude(pk=contenu.pk).exclude(type=TypeContenu.PAGE).filter(type=contenu.type)[:3]
    return render(
        request,
        "contents/detail.html",
        {**contexte_page(request), "contenu": contenu, "voisins": voisins, "titre_page": contenu.titre},
    )


def _plage(entete, taille):
    m = re.match(r"^bytes=(\d*)-(\d*)$", entete or "")
    if not m or (not m.group(1) and not m.group(2)):
        return None
    if m.group(1):
        debut = int(m.group(1))
        fin = int(m.group(2)) if m.group(2) else taille - 1
    else:  # « bytes=-N » : les N derniers octets
        debut, fin = max(0, taille - int(m.group(2))), taille - 1
    fin = min(fin, taille - 1)
    return (debut, fin) if 0 <= debut <= fin else False


@require_GET
def video(request, slug):
    """Flux vidéo avec requêtes Range (nécessaire à Safari et aux avancées rapides). Contenu visible uniquement."""
    contenu = get_object_or_404(Contenu, slug=slug, type=TypeContenu.VIDEO)
    chemin = settings.NEVARYS_VIDEOS_ROOT / (contenu.video_cle or "absent")
    if not contenu.visible or not chemin.exists():
        raise Http404
    taille = chemin.stat().st_size
    plage = _plage(request.headers.get("Range"), taille)
    if plage is False:
        reponse = HttpResponse(status=416)
        reponse["Content-Range"] = f"bytes */{taille}"
        return reponse
    if plage is None:
        reponse = FileResponse(open(chemin, "rb"), content_type=contenu.video_type)  # noqa: SIM115
    else:
        debut, fin = plage

        def morceaux():
            with open(chemin, "rb") as f:
                f.seek(debut)
                restant = fin - debut + 1
                while restant > 0:
                    bloc = f.read(min(65536, restant))
                    if not bloc:
                        break
                    restant -= len(bloc)
                    yield bloc

        reponse = StreamingHttpResponse(morceaux(), status=206, content_type=contenu.video_type)
        reponse["Content-Range"] = f"bytes {debut}-{fin}/{taille}"
        reponse["Content-Length"] = str(fin - debut + 1)
    reponse["Accept-Ranges"] = "bytes"
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Cache-Control"] = "public, max-age=3600"
    return reponse


@require_GET
def faq(request):
    questions = QuestionFAQ.objects.filter(publiee=True)
    groupes = [(CategorieFAQ(cle).label, list(items)) for cle, items in groupby(questions, key=lambda q: q.categorie)]
    return render(
        request,
        "contents/faq.html",
        {**contexte_page(request), "groupes": groupes, "titre_page": _("Questions fréquentes")},
    )


@require_GET
def a_propos(request):
    page = services.visibles(TypeContenu.PAGE).filter(slug="a-propos").select_related("visuel").first()
    return render(
        request, "contents/a_propos.html", {**contexte_page(request), "contenu": page, "titre_page": _("À propos")}
    )
