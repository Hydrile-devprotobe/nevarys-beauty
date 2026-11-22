"""Référentiels du marché dans l'administration (Direction).

Produits, variantes, prix et stock se gèrent dans WORKSHOP, avec contrôles et
journal : ils ne sont pas exposés ici.
"""

from django.contrib import admin

from .models import Categorie, ClasseFiscale, Marche, ZoneLivraison


class SansSuppression(admin.ModelAdmin):
    def has_delete_permission(self, request, obj=None):
        return False  # désactiver plutôt que supprimer (références de commandes)


@admin.register(Marche)
class MarcheAdmin(SansSuppression):
    list_display = ("code", "nom", "devise", "libelle_devise", "fuseau", "actif")


@admin.register(ZoneLivraison)
class ZoneAdmin(SansSuppression):
    list_display = ("libelle", "marche", "frais", "delai", "validee", "active", "est_demo")
    list_filter = ("marche", "validee", "active")


@admin.register(Categorie)
class CategorieAdmin(SansSuppression):
    list_display = ("nom", "slug", "famille", "ordre")
    prepopulated_fields = {"slug": ("nom",)}

    def get_readonly_fields(self, request, obj=None):
        return ("slug", "famille") if obj and obj.produits.exists() else ()


@admin.register(ClasseFiscale)
class ClasseFiscaleAdmin(SansSuppression):
    list_display = ("libelle", "marche", "code", "taux_pb", "prix_ttc")
