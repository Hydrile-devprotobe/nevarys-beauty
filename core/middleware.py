"""En-têtes de sécurité et refus des entrées impossibles, communs aux deux interfaces."""

from django.core.exceptions import BadRequest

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
