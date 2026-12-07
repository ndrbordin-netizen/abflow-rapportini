"""Pannello /superadmin/ riservato ad AB Flow."""
from axes.admin import AccessAttemptAdmin, AccessFailureLogAdmin, AccessLogAdmin
from axes.models import AccessAttempt, AccessFailureLog, AccessLog
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.ufficio.sito import sito_superadmin
from apps.utenti.models import Squadra, Utente

from .models import Azienda


class UtenteInline(admin.TabularInline):
    model = Utente
    fields = ("username", "email", "first_name", "last_name", "ruolo", "is_active")
    readonly_fields = fields
    extra = 0
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Azienda, site=sito_superadmin)
class AziendaAdmin(admin.ModelAdmin):
    list_display = ("ragione_sociale", "piva", "attiva", "creata_il", "numero_utenti")
    list_filter = ("attiva",)
    search_fields = ("ragione_sociale", "piva")
    inlines = [UtenteInline]
    actions = ["esporta_dati"]

    @admin.display(description="utenti")
    def numero_utenti(self, obj):
        return obj.utenti.count()

    def delete_model(self, request, obj):
        from .gdpr import cancella_azienda

        cancella_azienda(obj)

    def delete_queryset(self, request, queryset):
        from .gdpr import cancella_azienda

        for azienda in queryset:
            cancella_azienda(azienda)

    @admin.action(description="Esporta tutti i dati delle aziende selezionate (GDPR)")
    def esporta_dati(self, request, queryset):
        from .gdpr import risposta_esportazione

        return risposta_esportazione(queryset)


@admin.register(Utente, site=sito_superadmin)
class UtenteSuperadmin(UserAdmin):
    list_display = ("username", "email", "azienda", "ruolo", "is_active", "is_superuser")
    list_filter = ("azienda", "ruolo", "is_active", "is_superuser")
    fieldsets = UserAdmin.fieldsets + (("Azienda", {"fields": ("azienda", "ruolo", "squadra")}),)
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("username", "email", "azienda", "ruolo", "password1", "password2"),
        }),
    )


@admin.register(Squadra, site=sito_superadmin)
class SquadraSuperadmin(admin.ModelAdmin):
    list_display = ("nome", "azienda", "caposquadra")
    list_filter = ("azienda",)

    def get_queryset(self, request):
        return Squadra.tutti.select_related("azienda", "caposquadra")

    def has_add_permission(self, request):
        return False  # le squadre si creano dal pannello ufficio dell'azienda


sito_superadmin.register(AccessAttempt, AccessAttemptAdmin)
sito_superadmin.register(AccessLog, AccessLogAdmin)
sito_superadmin.register(AccessFailureLog, AccessFailureLogAdmin)
