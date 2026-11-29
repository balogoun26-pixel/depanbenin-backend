from django.contrib import admin
from .models import ArtisanProfile


@admin.register(ArtisanProfile)
class ArtisanProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "metier",
        "ville",
        "quartier",
        "is_approved",
        "created_at",
    )

    list_filter = (
        "is_approved",
        "metier",
        "ville",
    )

    search_fields = (
        "user__nom_complet",
        "user__email",
        "user__telephone",
        "metier",
        "ville",
        "quartier",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    list_editable = ("is_approved",)
