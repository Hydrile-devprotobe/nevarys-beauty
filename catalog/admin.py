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

    def _verrouillee(self, obj):
        return bool(obj and obj.produits.exists())

    def get_readonly_fields(self, request, obj=None):
        return ("slug", "famille") if self._verrouillee(obj) else ()

    def get_prepopulated_fields(self, request, obj=None):
        # Un champ en lecture seule ne peut pas être prérempli (sinon erreur 500 à l'édition).
        return {} if self._verrouillee(obj) else self.prepopulated_fields


@admin.register(ClasseFiscale)
class ClasseFiscaleAdmin(SansSuppression):
    list_display = ("libelle", "marche", "code", "taux_pb", "prix_ttc")
