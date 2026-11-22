from django.contrib import admin

from .models import Politique


@admin.register(Politique)
class PolitiqueAdmin(admin.ModelAdmin):
    """Textes légaux par marché : publiés « provisoires » tant qu'ils ne sont pas validés."""

    list_display = ("marche", "type", "version", "validee", "validee_le", "validee_par")
    list_filter = ("marche", "type", "validee")

    def has_delete_permission(self, request, obj=None):
        return False
