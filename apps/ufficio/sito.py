"""I due pannelli: /ufficio/ per il titolare dell'azienda, /superadmin/ per AB Flow."""
from django.contrib import admin
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect

from apps.utenti.models import Utente


class SitoUfficio(admin.AdminSite):
    site_header = "Ufficio"
    site_title = "Rapportini – Ufficio"
    index_title = "Pannello ufficio"
    enable_nav_sidebar = False
    site_url = None
    index_template = "ufficio/index.html"

    def has_permission(self, request):
        utente = request.user
        return utente.is_active and utente.is_authenticated and utente.e_titolare and utente.azienda.attiva

    def login(self, request, extra_context=None):
        if request.user.is_authenticated:
            return redirect("smista")
        return redirect_to_login(request.get_full_path())

    def password_change(self, request, extra_context=None):
        from apps.demo.protezione import account_protetto

        if account_protetto(request.user):
            from django.contrib import messages

            messages.warning(request, "Nella demo la password degli utenti di prova non si può cambiare.")
            return redirect("ufficio:index")
        return super().password_change(request, extra_context)

    def each_context(self, request):
        contesto = super().each_context(request)
        azienda = getattr(request, "azienda", None)
        if azienda is not None:
            contesto["site_header"] = azienda.ragione_sociale
            contesto["site_title"] = f"{azienda.ragione_sociale} – Rapportini"
        return contesto


class SitoSuperadmin(admin.AdminSite):
    site_header = "AB Flow – Superadmin"
    site_title = "Superadmin AB Flow"
    index_title = "Aziende e impostazioni"
    site_url = None

    def has_permission(self, request):
        utente = request.user
        return utente.is_active and utente.is_authenticated and utente.is_superuser and utente.azienda_id is None

    def login(self, request, extra_context=None):
        if request.user.is_authenticated:
            return redirect("smista")
        return redirect_to_login(request.get_full_path())


sito_ufficio = SitoUfficio(name="ufficio")
sito_superadmin = SitoSuperadmin(name="superadmin")


class FiltroUtenteAzienda(admin.RelatedFieldListFilter):
    """Filtro per campi che puntano a Utente: mostra solo gli utenti dell'azienda."""

    def field_choices(self, field, request, model_admin):
        return [(u.pk, str(u)) for u in Utente.objects.filter(azienda_id=request.user.azienda_id)]


class AdminAzienda(admin.ModelAdmin):
    """Base per le pagine dell'ufficio: tutto è limitato all'azienda del titolare."""

    def get_queryset(self, request):
        return super().get_queryset(request).filter(azienda_id=request.user.azienda_id)

    def _e_titolare(self, request, obj=None):
        utente = request.user
        if not utente.e_titolare:
            return False
        return obj is None or obj.azienda_id == utente.azienda_id

    def has_module_permission(self, request):
        return self._e_titolare(request)

    def has_view_permission(self, request, obj=None):
        return self._e_titolare(request, obj)

    def has_add_permission(self, request):
        return self._e_titolare(request)

    def has_change_permission(self, request, obj=None):
        return self._e_titolare(request, obj)

    def has_delete_permission(self, request, obj=None):
        return self._e_titolare(request, obj)

    def save_model(self, request, obj, form, change):
        obj.azienda_id = request.user.azienda_id
        super().save_model(request, obj, form, change)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.related_model is Utente:
            kwargs["queryset"] = Utente.objects.filter(azienda_id=request.user.azienda_id, is_active=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class InlineAzienda(admin.TabularInline):
    extra = 0

    def _e_titolare(self, request, obj=None):
        return request.user.e_titolare

    def has_view_permission(self, request, obj=None):
        return self._e_titolare(request)

    def has_add_permission(self, request, obj=None):
        return self._e_titolare(request)

    def has_change_permission(self, request, obj=None):
        return self._e_titolare(request)

    def has_delete_permission(self, request, obj=None):
        return self._e_titolare(request)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.related_model is Utente:
            kwargs["queryset"] = Utente.objects.filter(azienda_id=request.user.azienda_id, is_active=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
