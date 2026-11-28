from django import template

from workshop.menu import a_traiter, menu_pour

register = template.Library()


@register.simple_tag(takes_context=True)
def menu_workshop(context):
    """Menu regroupé, entrée courante et compteurs « À traiter » (calculés une fois par requête)."""
    request = context.get("request")
    user = context.get("user")
    if request is None or user is None or not user.is_authenticated:
        return {"groupes": [], "courante": None, "a_traiter": {}}
    cache = getattr(request, "_nx_a_traiter", None)
    if cache is None:
        cache = a_traiter(user)
        request._nx_a_traiter = cache
    groupes, courante = menu_pour(user, context.get("actif"), cache)
    return {"groupes": groupes, "courante": courante, "a_traiter": cache}
