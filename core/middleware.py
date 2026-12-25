"""En-têtes de sécurité et refus des entrées impossibles, communs aux deux interfaces."""

import uuid

from django.conf import settings
from django.core.exceptions import BadRequest

from .journal import requete_courante

POLITIQUE_CONTENU = "; ".join(
    [
        "default-src 'self'",
        "img-src 'self' data:",
        "style-src 'self'",
        "script-src 'self'",
        "font-src 'self'",
        "connect-src 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "object-src 'none'",
    ]
)


class IdentifiantRequeteMiddleware:
    """Un identifiant par requête, renvoyé dans X-Request-ID et écrit sur chaque ligne de journal.

    Toujours produit ici : la valeur envoyée par le client n'est jamais reprise. Les fichiers statiques n'en portent
    pas : ils n'ont pas de trace à corréler, et l'en-tête pesait sur les budgets de poids de chaque page.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.id_requete = uuid.uuid4().hex
        jeton = requete_courante.set(request.id_requete)
        try:
            response = self.get_response(request)
        finally:
            requete_courante.reset(jeton)
        if not request.path_info.startswith(settings.STATIC_URL):
            response.headers["X-Request-ID"] = request.id_requete
        return response


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", POLITIQUE_CONTENU)
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        if getattr(request, "surface", None) == "workshop":
            # Portail interne : jamais indexé, jamais mis en cache partagé.
            response.headers.setdefault("X-Robots-Tag", "noindex, nofollow")
            response.headers.setdefault("Cache-Control", "no-store")
        return response


class OctetNulMiddleware:
    """Refuse (400) un octet nul dans l'adresse ou un formulaire. PostgreSQL ne sait pas l'enregistrer : chaque
    recherche ou filtre recopié dans une requête SQL répondait par une erreur 500. Aucune saisie légitime n'en contient.

    Les vues exemptées de CSRF (API, notifications de paiement) lisent le corps brut : lire le formulaire avant elles
    le consommerait. Elles valident elles-mêmes ce qu'elles reçoivent.
    """

    FORMULAIRES = ("application/x-www-form-urlencoded", "multipart/form-data")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, vue, args, kwargs):
        nul = "\0" in request.path_info or any("\0" in v for _cle, liste in request.GET.lists() for v in liste)
        formulaire = request.content_type in self.FORMULAIRES and not getattr(vue, "csrf_exempt", False)
        if not nul and request.method == "POST" and formulaire:
            nul = any("\0" in v for _cle, liste in request.POST.lists() for v in liste)
        if nul:
            raise BadRequest("Octet nul dans la demande.")
